"""Natural Earth 지도 자료.

- 읽기: GeoJSON(.geojson/.json), Shapefile(.shp), Natural Earth 배포용 zip(.zip 안의 .shp)
- 가공: 나라 다각형(채우기·강조), 해안선, 국경선(나라 다각형의 공유 변), 1차 행정구역 경계선, 큰 호수
- 저장: P-Tr 캐시(.npz) — 한 번 만들면 다음부터 바로 불러옴
- 내려받기: naciscdn.org(공식, zip) → GitHub natural-earth-vector(GeoJSON) 순서로 시도

Qt에 의존하지 않음(테스트·명령행에서도 사용 가능).
"""
import datetime
import json
import os
import re
import shutil
import sys
import tempfile
import time
import urllib.request

import numpy as np

LEVELS = ('110m', '50m', '10m')
LEVEL_SCALE = {'110m': 110e6, '50m': 50e6, '10m': 10e6}
CACHE_VERSION = 1

# 관점(point-of-view)판 — Natural Earth 1:10m 나라 경계에만 있음
POVS = [
    ('', 'Default (de facto)'), ('arg', 'Argentina'), ('bdg', 'Bangladesh'), ('bra', 'Brazil'),
    ('chn', 'China'), ('deu', 'Germany'), ('egy', 'Egypt'), ('esp', 'Spain'), ('fra', 'France'),
    ('gbr', 'United Kingdom'), ('grc', 'Greece'), ('idn', 'Indonesia'), ('ind', 'India'), ('isr', 'Israel'),
    ('ita', 'Italy'), ('jpn', 'Japan'), ('kor', 'South Korea'), ('mar', 'Morocco'), ('nep', 'Nepal'),
    ('nld', 'Netherlands'), ('pak', 'Pakistan'), ('pol', 'Poland'), ('prt', 'Portugal'),
    ('pse', 'Palestine'), ('rus', 'Russia'), ('sau', 'Saudi Arabia'), ('swe', 'Sweden'),
    ('tur', 'Turkey'), ('twn', 'Taiwan'), ('ukr', 'Ukraine'), ('usa', 'United States'), ('vnm', 'Vietnam'),
]
POV_NAMES = dict(POVS)

LAYERS = {  # 레이어: (파일 이름 뒷부분, 분류, 꼭 필요한지)
    'countries': ('admin_0_countries', 'cultural', True),
    'coast': ('coastline', 'physical', True),
    'lakes': ('lakes', 'physical', False),
    'adm1': ('admin_1_states_provinces_lines', 'cultural', False),
}
LAKE_MAX_RANK = {'10m': 4, '50m': 99, '110m': 99}

NE_PAGE = 'https://www.naturalearthdata.com/downloads/'
_RX_FILE = re.compile(r'ne_(10m|50m|110m)_(admin_0_countries(?:_([a-z]{3}))?|coastline|lakes|'
                      r'admin_1_states_provinces_lines)(?=\.|$)', re.I)


class Cancelled(Exception):
    pass


# ───────────────────────── 위치 ─────────────────────────
def resource_path(rel):
    base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


def data_dir():
    """내려받은 지도 자료(캐시)를 두는 폴더. PTR_DATA_DIR로 바꿀 수 있음."""
    d = os.environ.get('PTR_DATA_DIR')
    if not d:
        if sys.platform.startswith('win'):
            base = os.environ.get('APPDATA') or os.path.expanduser('~')
        elif sys.platform == 'darwin':
            base = os.path.expanduser('~/Library/Application Support')
        else:
            base = os.environ.get('XDG_DATA_HOME') or os.path.expanduser('~/.local/share')
        d = os.path.join(base, 'P-Tr', 'naturalearth')
    os.makedirs(d, exist_ok=True)
    return d


def cache_path(level, folder=None):
    if level == '110m-builtin':
        return resource_path(os.path.join('data', 'ne_110m.npz'))
    return os.path.join(folder or data_dir(), f'ne_{level}.npz')


def file_stem(level, layer, pov=''):
    base = LAYERS[layer][0]
    if layer == 'countries' and pov:
        base += '_' + pov
    return f'ne_{level}_{base}'


def source_urls(level, layer, pov=''):
    stem = file_stem(level, layer, pov)
    cat = LAYERS[layer][1]
    return [f'https://naciscdn.org/naturalearth/{level}/{cat}/{stem}.zip',
            f'https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/{stem}.geojson']


def identify(path):
    """파일 이름으로 (해상도, 레이어, 관점) 판별. 모르면 None."""
    m = _RX_FILE.search(os.path.basename(path))
    if not m:
        return None
    level, kind, pov = m.group(1).lower(), m.group(2).lower(), (m.group(3) or '').lower()
    if kind.startswith('admin_0_countries'):
        if pov and pov not in POV_NAMES:   # 예: _lakes 같은 다른 파생판
            return None
        return level, 'countries', pov
    layer = {'coastline': 'coast', 'lakes': 'lakes', 'admin_1_states_provinces_lines': 'adm1'}[kind]
    return level, layer, ''


# ───────────────────────── 읽기 ─────────────────────────
def read_features(path):
    """[(geometry dict, 속성 dict(키는 대문자)), …]"""
    low = path.lower()
    if low.endswith(('.geojson', '.json')):
        with open(path, encoding='utf-8') as fp:
            d = json.load(fp)
        feats = d['features'] if d.get('type') == 'FeatureCollection' else [d]
        return [(f.get('geometry'), {str(k).upper(): v for k, v in (f.get('properties') or {}).items()})
                for f in feats]
    import shapefile  # pyshp
    try:
        r = shapefile.Reader(path, encodingErrors='replace')
    except TypeError:  # 오래된 pyshp
        r = shapefile.Reader(path)
    out = []
    try:
        names = [f[0] for f in r.fields[1:]]
        for sr in r.iterShapeRecords():
            try:
                g = sr.shape.__geo_interface__
            except Exception:  # noqa: BLE001 — 빈 도형
                continue
            props = {str(k).upper(): v for k, v in zip(names, list(sr.record))}
            out.append((g, props))
    finally:
        r.close()
    return out


def _polys(g):
    """geometry → [ [외곽 링, 구멍 링…], … ] (각 링 = [(x, y), …])"""
    if not g:
        return []
    t = g.get('type')
    if t == 'Polygon':
        return [g['coordinates']]
    if t == 'MultiPolygon':
        return list(g['coordinates'])
    if t == 'GeometryCollection':
        return [p for gg in g.get('geometries', []) for p in _polys(gg)]
    return []


def _lines(g):
    if not g:
        return []
    t = g.get('type')
    if t == 'LineString':
        return [g['coordinates']]
    if t == 'MultiLineString':
        return list(g['coordinates'])
    if t in ('Polygon', 'MultiPolygon'):
        return [r for p in _polys(g) for r in p]
    if t == 'GeometryCollection':
        return [l for gg in g.get('geometries', []) for l in _lines(gg)]
    return []


def _arr(coords):
    a = np.asarray([c[:2] for c in coords], dtype=np.float64)
    return a if a.ndim == 2 and len(a) >= 2 else None


# ───────────────────────── 국경선 만들기 ─────────────────────────
_Q = 1e6  # 좌표 비교 정밀도 (1e-6°)


def _qkey(xy):
    """(n,2) 좌표 → 정수 키 (x, y를 1e-6° 단위로 합친 int64)"""
    xi = np.round((xy[:, 0] + 180.0) * _Q).astype(np.int64)
    yi = np.round((xy[:, 1] + 90.0) * _Q).astype(np.int64)
    return xi * (1 << 28) + yi


def _unkey(k):
    return np.stack([(k >> 28) / _Q - 180.0, (k & ((1 << 28) - 1)) / _Q - 90.0], axis=1)


def derive_borders(country_rings, coast_lines):
    """나라 다각형에서 국경선(육상 경계)을 뽑는다.
    country_rings: [(나라 번호, 링 (n,2)), …], coast_lines: [(n,2), …]
    - 두 나라가 같이 쓰는 변 → 국경
    - 한 나라만 쓰는 변 중 해안선 위가 아니고, 바로 옆에 다른 나라가 있는 변 → 국경(관점판 경계 차이 보정)
    """
    ka, kb, cid = [], [], []
    for c, r in country_rings:
        k = _qkey(r)
        ka.append(k[:-1])
        kb.append(k[1:])
        cid.append(np.full(len(r) - 1, c, np.int64))
    if not ka:
        return []
    ka, kb, cid = np.concatenate(ka), np.concatenate(kb), np.concatenate(cid)
    ok = ka != kb
    ka, kb, cid = ka[ok], kb[ok], cid[ok]
    lo, hi = np.minimum(ka, kb), np.maximum(ka, kb)
    seg = np.stack([lo, hi, cid], axis=1)
    seg = np.unique(seg, axis=0)                      # (변, 나라) 중복 제거
    pair, idx, cnt = np.unique(seg[:, :2], axis=0, return_index=True, return_counts=True)
    shared = pair[cnt >= 2]
    single = pair[cnt == 1]
    single_c = seg[idx[cnt == 1], 2]
    # 해안선 위 변 제외
    ck = np.unique(np.concatenate([_qkey(l) for l in coast_lines])) if coast_lines else np.zeros(0, np.int64)
    coastal = np.isin(single[:, 0], ck) & np.isin(single[:, 1], ck)
    single, single_c = single[~coastal], single_c[~coastal]
    keep = []
    if len(single):
        # 0.05° 격자에 나라 번호 → 다른 나라가 옆에 있으면 국경
        allk = np.concatenate([_qkey(r) for _, r in country_rings])
        allc = np.concatenate([np.full(len(r), c, np.int64) for c, r in country_rings])
        xy = _unkey(allk)
        cell = (np.floor(xy[:, 0] / 0.05).astype(np.int64) << 32) + np.floor(xy[:, 1] / 0.05).astype(np.int64)
        grid = {}
        for k, c in zip(cell.tolist(), allc.tolist()):
            grid.setdefault(k, set()).add(c)

        def near_other(p, c):
            gx, gy = int(np.floor(p[0] / 0.05)), int(np.floor(p[1] / 0.05))
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    s = grid.get(((gx + dx) << 32) + gy + dy)
                    if s and (len(s) > 1 or c not in s):
                        return True
            return False

        pa, pb = _unkey(single[:, 0]), _unkey(single[:, 1])
        for i in range(len(single)):
            if abs(pa[i, 0]) >= 179.9999 and abs(pb[i, 0]) >= 179.9999:  # 날짜변경선에서 잘린 변
                continue
            c = int(single_c[i])
            if near_other(pa[i], c) and near_other(pb[i], c):
                keep.append(single[i])
    edges = np.vstack([shared] + ([np.array(keep)] if keep else [])) if len(shared) or keep else np.zeros((0, 2), np.int64)
    # 날짜변경선 위 변 제외
    pa, pb = _unkey(edges[:, 0]), _unkey(edges[:, 1])
    on180 = (np.abs(pa[:, 0]) >= 179.9999) & (np.abs(pb[:, 0]) >= 179.9999)
    return _chain(edges[~on180])


def _chain(edges):
    """변 목록(키 쌍) → 이어진 선들 [(n,2), …]"""
    if not len(edges):
        return []
    adj = {}
    for i, (a, b) in enumerate(edges.tolist()):
        adj.setdefault(a, []).append(i)
        adj.setdefault(b, []).append(i)
    used = np.zeros(len(edges), bool)
    E = edges.tolist()
    out = []

    def walk(start, e0):
        path = [start]
        node, e = start, e0
        while e is not None:
            used[e] = True
            a, b = E[e]
            node = b if a == node else a
            path.append(node)
            nxt = [x for x in adj[node] if not used[x]]
            e = nxt[0] if len(adj[node]) == 2 and nxt else None
        return path

    # 끝점(차수 ≠ 2)에서 시작
    for n, es in adj.items():
        if len(es) != 2:
            for e in es:
                if not used[e]:
                    out.append(walk(n, e))
    for e in range(len(E)):            # 남은 고리
        if not used[e]:
            out.append(walk(E[e][0], e))
    return [_unkey(np.array(p, np.int64)) for p in out if len(p) >= 2]


# ───────────────────────── 캐시 만들기 ─────────────────────────
def _pack_lines(lines):
    lines = [np.asarray(l, np.float64) for l in lines if l is not None and len(l) >= 2]
    off = np.cumsum([0] + [len(l) for l in lines]).astype(np.int64)
    xy = np.concatenate(lines).astype(np.float32) if lines else np.zeros((0, 2), np.float32)
    return xy, off


def build_cache(files, level, pov='', out_path=None, progress=None, source=''):
    """files: {레이어: 경로}. countries·coast는 꼭 있어야 함. → 캐시(.npz) 경로"""
    def step(msg, frac):
        if progress:
            progress(msg, frac)

    for lay, (_, _, req) in LAYERS.items():
        if req and lay not in files:
            raise ValueError(f'missing layer: {lay}')
    step('countries', 0.05)
    feats = read_features(files['countries'])
    codes, names, poly_cty, rings, ring_poly = [], [], [], [], []
    cidx = {}
    for g, p in feats:
        code = str(p.get('ADM0_A3') or p.get('ISO_A3') or p.get('ADMIN') or p.get('NAME') or '?')
        name = str(p.get('NAME_EN') or p.get('NAME') or p.get('ADMIN') or code)
        if code not in cidx:
            cidx[code] = len(codes)
            codes.append(code)
            names.append(name)
        for poly in _polys(g):
            pi = len(poly_cty)
            poly_cty.append(cidx[code])
            for r in poly:
                a = _arr(r)
                if a is not None and len(a) >= 4:
                    rings.append(a)
                    ring_poly.append(pi)
    step('coastline', 0.35)
    coast = [a for g, _ in read_features(files['coast']) for l in _lines(g) for a in [_arr(l)] if a is not None]
    step('borders', 0.5)
    cr = [(poly_cty[ring_poly[i]], rings[i]) for i in range(len(rings))]
    ata = cidx.get('ATA')
    borders = derive_borders([(c, r) for c, r in cr if c != ata], coast)
    lakes, lake_poly = [], []
    if files.get('lakes'):
        step('lakes', 0.75)
        lim = LAKE_MAX_RANK.get(level, 99)
        n = 0
        for g, p in read_features(files['lakes']):
            rank = p.get('SCALERANK')
            try:
                if rank is not None and int(rank) > lim:
                    continue
            except (TypeError, ValueError):
                pass
            for poly in _polys(g):
                for r in poly:
                    a = _arr(r)
                    if a is not None and len(a) >= 4:
                        lakes.append(a)
                        lake_poly.append(n)
                n += 1
    adm1, adm1_c, adm1_codes = [], [], []
    if files.get('adm1'):
        step('admin-1', 0.85)
        ai = {}
        for g, p in read_features(files['adm1']):
            code = str(p.get('ADM0_A3') or '?')
            if code not in ai:
                ai[code] = len(adm1_codes)
                adm1_codes.append(code)
            for l in _lines(g):
                a = _arr(l)
                if a is not None:
                    adm1.append(a)
                    adm1_c.append(ai[code])
    step('saving', 0.95)
    cxy, coff = _pack_lines(rings)
    kxy, koff = _pack_lines(coast)
    bxy, boff = _pack_lines(borders)
    lxy, loff = _pack_lines(lakes)
    axy, aoff = _pack_lines(adm1)
    meta = {'version': CACHE_VERSION, 'level': level, 'pov': pov,
            'built': datetime.date.today().isoformat(),
            'layers': sorted(files),
            'source': source or (f'Natural Earth 1:{level[:-1]}m'
                                 + (f' ({POV_NAMES.get(pov, pov)} point of view)' if pov else ''))}
    out_path = out_path or cache_path(level)
    tmp = out_path + '.part'
    with open(tmp, 'wb') as fp:
        np.savez_compressed(
            fp, meta=np.array(json.dumps(meta)),
            cty_codes=np.array(codes), cty_names=np.array(names), cty_poly=np.array(poly_cty, np.int32),
            cty_xy=cxy, cty_off=coff, cty_ring_poly=np.array(ring_poly, np.int32),
            coast_xy=kxy, coast_off=koff, border_xy=bxy, border_off=boff,
            lake_xy=lxy, lake_off=loff, lake_poly=np.array(lake_poly, np.int32),
            adm1_xy=axy, adm1_off=aoff, adm1_cty=np.array(adm1_c, np.int32), adm1_codes=np.array(adm1_codes))
    os.replace(tmp, out_path)
    step('done', 1.0)
    return out_path


def read_meta(path):
    try:
        with np.load(path, allow_pickle=False) as z:
            return json.loads(str(z['meta']))
    except Exception:  # noqa: BLE001
        return None


# ───────────────────────── 캐시 불러오기 ─────────────────────────
def _split(xy, off):
    xy = xy.astype(np.float64)
    parts = [xy[off[i]:off[i + 1]] for i in range(len(off) - 1)]
    if not parts:
        return [], []
    mins_x = np.minimum.reduceat(xy[:, 0], off[:-1]) if len(xy) else []
    maxs_x = np.maximum.reduceat(xy[:, 0], off[:-1]) if len(xy) else []
    mins_y = np.minimum.reduceat(xy[:, 1], off[:-1]) if len(xy) else []
    maxs_y = np.maximum.reduceat(xy[:, 1], off[:-1]) if len(xy) else []
    bbs = list(zip(mins_x.tolist(), maxs_x.tolist(), mins_y.tolist(), maxs_y.tolist()))
    return parts, bbs


class MapLayer:
    """한 해상도의 지도 자료 (mapdraw가 쓰는 형식)."""

    def __init__(self, path):
        with np.load(path, allow_pickle=False) as z:
            self.meta = json.loads(str(z['meta']))
            self.level = self.meta['level']
            self.source = self.meta.get('source', '')
            codes = [str(c) for c in z['cty_codes']]
            names = [str(n) for n in z['cty_names']]
            rings, _ = _split(z['cty_xy'], z['cty_off'])
            ring_poly = z['cty_ring_poly']
            poly_cty = z['cty_poly']
            polys = {}
            for r, pi in zip(rings, ring_poly.tolist()):
                polys.setdefault(pi, []).append(r)
            self.countries = {c: {'name': n, 'polys': []} for c, n in zip(codes, names)}
            for pi, rs in sorted(polys.items()):
                ext = rs[0]
                bb = (ext[:, 0].min(), ext[:, 0].max(), ext[:, 1].min(), ext[:, 1].max())
                self.countries[codes[int(poly_cty[pi])]]['polys'].append((rs, bb))
            c, bb = _split(z['coast_xy'], z['coast_off'])
            self.coast = list(zip(c, bb))
            b, bb = _split(z['border_xy'], z['border_off'])
            self.borders = list(zip(b, bb))
            lk, _ = _split(z['lake_xy'], z['lake_off'])
            lp = {}
            for r, pi in zip(lk, z['lake_poly'].tolist()):
                lp.setdefault(pi, []).append(r)
            self.lakes = [(rs, (rs[0][:, 0].min(), rs[0][:, 0].max(), rs[0][:, 1].min(), rs[0][:, 1].max()))
                          for _, rs in sorted(lp.items())]
            a, bb = _split(z['adm1_xy'], z['adm1_off'])
            acodes = [str(x) for x in z['adm1_codes']]
            self.adm1 = {}
            for arr, b_, ci in zip(a, bb, z['adm1_cty'].tolist()):
                self.adm1.setdefault(acodes[ci], []).append((arr, b_))


# ───────────────────────── 내려받기 ─────────────────────────
CONNECT_TIMEOUT = 8     # 주소 하나에 연결을 기다리는 시간(초)
READ_TIMEOUT = 20       # 연결 뒤 응답이 멈춰 있을 때 기다리는 시간(초)
SLOW_HOST = 15          # 응답 시작까지 이보다 오래 걸린 서버는 이번 작업에서 건너뜀(초)


def _fast_connect(address, timeout=None, source_address=None, *args, **kwargs):
    """IPv4 주소를 먼저, 주소마다 짧게 기다리며 연결.
    (IPv6 경로가 막힌 환경에서 기본 연결은 주소마다 제한 시간을 다 채운 뒤에야 다음 주소로 넘어감)"""
    import socket
    host, port = address
    infos = socket.getaddrinfo(host, port, 0, socket.SOCK_STREAM)
    infos.sort(key=lambda a: 0 if a[0] == socket.AF_INET else 1)
    err = None
    for fam, typ, proto, _, sa in infos:
        sock = socket.socket(fam, typ, proto)
        try:
            sock.settimeout(min(CONNECT_TIMEOUT, timeout or CONNECT_TIMEOUT))
            if source_address:
                sock.bind(source_address)
            sock.connect(sa)
            sock.settimeout(timeout if timeout is not None else READ_TIMEOUT)
            return sock
        except OSError as e:
            err = e
            sock.close()
    raise err or OSError(f'cannot connect to {host}')


def _opener():
    import http.client

    class Conn(http.client.HTTPSConnection):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            self._create_connection = _fast_connect

    class Handler(urllib.request.HTTPSHandler):
        def https_open(self, req):
            return self.do_open(Conn, req, context=getattr(self, '_context', None))

    return urllib.request.build_opener(Handler())


def download(url, dest, progress=None, cancelled=None, timeout=READ_TIMEOUT, log=None):
    req = urllib.request.Request(url, headers={'User-Agent': 'P-Tr (distribution map program)'})
    t0 = time.time()
    with _opener().open(req, timeout=timeout) as r:
        first = time.time() - t0
        total = int(r.headers.get('Content-Length') or 0)
        if log:
            log(f'  response {getattr(r, "status", "?")} after {first:.1f}s, {total} bytes')
        got = 0
        with open(dest + '.part', 'wb') as fp:
            while True:
                if cancelled and cancelled():
                    raise Cancelled()
                chunk = r.read(1 << 16)
                if not chunk:
                    break
                fp.write(chunk)
                got += len(chunk)
                if progress:
                    progress(got, total)
    if total and got < total:
        raise OSError(f'incomplete download ({got} of {total} bytes)')
    os.replace(dest + '.part', dest)
    if log:
        log(f'  done in {time.time() - t0:.1f}s')
    return dest, first


def _file_logger(folder):
    path = os.path.join(folder, 'download.log')

    def log(msg):
        try:
            with open(path, 'a', encoding='utf-8') as fp:
                fp.write(f'{datetime.datetime.now():%Y-%m-%d %H:%M:%S}  {msg}\n')
        except OSError:
            pass
    return log


def install_level(level, pov='', progress=None, cancelled=None, folder=None, log=None):
    """인터넷에서 받아 캐시를 만든다. progress(메시지, 0–1). → (캐시 경로, 메타)
    서버는 naciscdn.org(zip) → GitHub(GeoJSON) 순서. 한 서버가 실패하거나 느리면 남은 파일은 다음 서버에서 받는다."""
    folder = folder or data_dir()
    flog = _file_logger(folder)
    if log is None:
        log = flog
    else:
        user_log = log
        log = lambda m: (user_log(m), flog(m))  # noqa: E731
    log(f'--- install 1:{level} {pov or "default"}')
    work = tempfile.mkdtemp(prefix='ptr_ne_')
    pov = pov if level == '10m' else ''
    skip_hosts = set()
    try:
        files = {}
        lays = list(LAYERS)
        for i, lay in enumerate(lays):
            got = None
            errs = []
            stem = file_stem(level, lay, pov)
            urls = source_urls(level, lay, pov)
            for url in urls:
                last = url == urls[-1]
                host = urllib.request.urlparse(url).netloc
                if host in skip_hosts:
                    continue
                name = os.path.join(work, os.path.basename(url))
                if progress:
                    progress(f'{stem}  — {host}', i / len(lays) * 0.7)

                def prog(n, total, i=i):
                    if progress:
                        f = (n / total) if total else 0
                        progress(f'{stem}  {n / 1e6:.1f} MB  — {host}', (i + f) / len(lays) * 0.7)
                try:
                    log(f'GET {url}')
                    got, first = download(url, name, prog, cancelled, log=log)
                    read_features(got)[:1]   # 읽히는지 확인
                    if first > SLOW_HOST and not last:
                        skip_hosts.add(host)
                        log(f'  slow host, skip {host} for the rest')
                    break
                except Cancelled:
                    raise
                except Exception as e:  # noqa: BLE001
                    log(f'  failed: {e!r}')
                    errs.append(f'{url}: {e}')
                    if not last:
                        skip_hosts.add(host)
                    got = None
            if got:
                files[lay] = got
            elif LAYERS[lay][2]:
                raise RuntimeError('download failed:\n' + '\n'.join(errs))
            else:
                log('skip ' + lay + ': ' + '; '.join(errs))

        def bprog(msg, f):
            if progress:
                progress(msg, 0.7 + 0.3 * f)
        out = build_cache(files, level, pov, cache_path(level, folder), bprog)
        log(f'cache written: {out}')
        return out, read_meta(out)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def import_files(paths, folder=None, progress=None):
    """사용자가 내려받은 Natural Earth 파일(.zip/.shp/.geojson, 또는 폴더)로 캐시를 만든다.
    → ([(해상도, 관점)], [건너뛴 이유…])"""
    found = []
    for p in paths:
        if os.path.isdir(p):
            for root, _, fs in os.walk(p):
                found += [os.path.join(root, f) for f in fs]
        else:
            found.append(p)
    groups = {}
    for p in found:
        if not p.lower().endswith(('.zip', '.shp', '.geojson', '.json')):
            continue
        idn = identify(p)
        if not idn:
            continue
        level, lay, pov = idn
        g = groups.setdefault(level, {'pov': '', 'files': {}})
        if lay in g['files']:
            # 같은 레이어가 둘 이상(shp·zip, 기본판·관점판): 관점판을 우선, 나머지는 먼저 나온 것
            if not (lay == 'countries' and pov and not g['pov']):
                continue
        if lay == 'countries':
            g['pov'] = pov
        g['files'][lay] = p
    done, skipped = [], []
    levels = [l for l in LEVELS if l in groups]
    for n, level in enumerate(levels):
        g = groups[level]
        miss = [l for l, (_, _, req) in LAYERS.items() if req and l not in g['files']]
        if miss:
            skipped.append((level, miss))
            continue

        def prog(msg, f, n=n):
            if progress:
                progress(f'1:{level[:-1]}m · {msg}', (n + f) / len(levels))
        build_cache(g['files'], level, g['pov'] or '', cache_path(level, folder), prog)
        done.append((level, g['pov'] or ''))
    return done, skipped


def installed(folder=None):
    """{해상도: 메타} — 내장 110m 포함"""
    out = {}
    m = read_meta(cache_path('110m-builtin'))
    if m:
        m['builtin'] = True
        out['110m-builtin'] = m
    for level in LEVELS:
        p = cache_path(level, folder)
        if os.path.exists(p):
            m = read_meta(p)
            if m:
                m['size'] = os.path.getsize(p)
                m['path'] = p
                out[level] = m
    return out


def remove_level(level, folder=None):
    p = cache_path(level, folder)
    if os.path.exists(p):
        os.remove(p)


# ───────────────────────── 해상도 고르기 ─────────────────────────
def map_scale(ext, width_cm):
    """지도 축척의 분모 (예: 2.8e7 = 1:28,000,000)"""
    lon0, lon1, lat0, lat1 = ext
    import math
    mid = math.radians((lat0 + lat1) / 2)
    km = (lon1 - lon0) * 111.32 * max(math.cos(mid), 0.05)
    return km * 1e5 / max(float(width_cm), 1.0)


def recommended_level(ext, width_cm):
    s = map_scale(ext, width_cm)
    if s <= 3.5e7:
        return '10m'
    if s <= 9e7:
        return '50m'
    return '110m'


if __name__ == '__main__':   # 명령행: python nedata.py <파일·폴더…>  → 캐시 만들기
    t = time.time()
    res = import_files(sys.argv[1:], progress=lambda m, f: print(f'{f*100:5.1f}%  {m}'))
    print(res, f'{time.time() - t:.1f}s', data_dir())
