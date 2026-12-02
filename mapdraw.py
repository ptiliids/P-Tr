"""지도 데이터 로드·자르기·투영과 matplotlib 렌더링."""
import math
import os
import sys

import logging
import re
import numpy as np

import nedata
from matplotlib.collections import LineCollection
from matplotlib.lines import Line2D
from matplotlib.patches import PathPatch, Rectangle
from matplotlib.path import Path
from matplotlib.ticker import FixedLocator
from matplotlib import patheffects

logging.getLogger('matplotlib.font_manager').setLevel(logging.ERROR)
CM = 1 / 2.54

MARKERS = [  # (표시 이름, matplotlib 코드)
    ('● 원', 'o'), ('■ 사각형', 's'), ('▲ 삼각형', '^'), ('▼ 역삼각형', 'v'),
    ('◆ 마름모', 'D'), ('★ 별', '*'), ('⬟ 오각형', 'p'), ('⬢ 육각형', 'h'),
    ('✚ 십자', 'P'), ('✖ X', 'X'), ('◀ 왼삼각', '<'), ('▶ 오른삼각', '>'),
]
MARKER_NAME = {c: n for n, c in MARKERS}
MARKER_CODE = {n: c for n, c in MARKERS}

PALETTE = ['#d62728', '#1f77b4', '#2ca02c', '#ff7f0e', '#9467bd', '#8c564b',
           '#e377c2', '#17becf', '#bcbd22', '#7f7f7f', '#000000', '#ffffff']
CYCLE_MARKERS = ['o', '^', 's', 'D', 'v', 'p', 'h', '*', 'P', 'X']
# 컬러 기호 세트: 모두 원, 서로 잘 구별되는 20색 (20종을 넘으면 다음 모양으로)
COLOR_SET = ['#d62728', '#1f77b4', '#2ca02c', '#ff7f0e', '#9467bd', '#8c564b', '#e377c2', '#17becf',
             '#bcbd22', '#7f7f7f', '#ff9896', '#aec7e8', '#98df8a', '#ffbb78', '#c5b0d5', '#c49c94',
             '#f7b6d2', '#9edae5', '#dbdb8d', '#393b79']


def color_set_style(i):
    return CYCLE_MARKERS[(i // len(COLOR_SET)) % len(CYCLE_MARKERS)], COLOR_SET[i % len(COLOR_SET)]

# 흑백 인쇄용 기호 세트: (marker, filled)
BW_SET = [('o', True), ('o', False), ('^', True), ('^', False), ('s', True), ('s', False),
          ('D', True), ('D', False), ('v', True), ('v', False), ('*', True), ('P', True)]

PRESETS = {  # 이름: (lon_min, lon_max, lat_min, lat_max) — 큰 지역만. 세부 범위는 [범위 저장…]으로
    '자동 (데이터 범위)': None,
    '세계': (-180.0, 180.0, -58.0, 84.0),
    '동아시아': (100.0, 150.0, 18.0, 55.0),
    '동남아시아': (92.0, 142.0, -11.5, 24.0),
    '남아시아': (60.0, 98.0, 5.0, 38.0),
    '서아시아·중앙아시아': (25.0, 90.0, 12.0, 55.0),
    '유럽': (-25.0, 45.0, 34.0, 72.0),
    '아프리카': (-20.0, 55.0, -36.0, 38.0),
    '북아메리카': (-170.0, -50.0, 7.0, 75.0),
    '중앙아메리카·카리브해': (-118.0, -58.0, 6.0, 33.0),
    '남아메리카': (-92.0, -30.0, -57.0, 14.0),
    '오세아니아': (110.0, 180.0, -50.0, 2.0),
}

DETAIL_LEVELS = ['자동', '1:110m', '1:50m', '1:10m']
ADM1_OPTIONS = ['없음', '선택한 나라', '모든 국가']
_LEGACY_ADM1 = {'한국(남·북)만': 'KOR, PRK', '한국·일본': 'KOR, PRK, JPN'}


def parse_codes(text):
    """'KOR, PRK jpn' → ['KOR', 'PRK', 'JPN']"""
    return [c for c in re.split(r'[\s,;/]+', str(text or '').upper()) if c]


def normalize_settings(st):
    """예전(0.9) 설정을 1.0 형식으로 (제자리에서 고침)."""
    a = st.get('adm1')
    if a in _LEGACY_ADM1:
        st['adm1'] = '선택한 나라'
        st['adm1_codes'] = _LEGACY_ADM1[a]
    elif a not in ADM1_OPTIONS:
        st['adm1'] = '없음'
    if st.get('highlight_korea') and not parse_codes(st.get('highlight_codes')):
        st['highlight_codes'] = 'KOR'
    if st.get('detail') not in DETAIL_LEVELS:
        st['detail'] = '자동'
    return st


def resource_path(rel):
    base = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, rel)


class MapData:
    """내장 1:110m 세계 지도 + 내려받은 1:50m·1:10m (nedata 캐시). 범위·출력 크기에 맞춰 해상도를 고른다."""

    def __init__(self, folder=None):
        self.folder = folder
        self.builtin = nedata.MapLayer(nedata.cache_path('110m-builtin'))
        self.source = self.builtin.source
        self._layers = {}
        self.refresh()

    def refresh(self):
        """설치 상태를 다시 읽는다 (받기·불러오기·삭제 뒤)."""
        self.installed = {lv: m for lv, m in nedata.installed(self.folder).items() if lv in nedata.LEVELS}
        self._layers = {}

    def available(self):
        return ['110m'] + [lv for lv in ('50m', '10m') if lv in self.installed]

    def layer(self, level):
        if level not in self._layers:
            if level in self.installed:
                try:
                    self._layers[level] = nedata.MapLayer(self.installed[level]['path'])
                except Exception:  # noqa: BLE001 — 깨진 캐시
                    self._layers[level] = self.builtin if level == '110m' else None
            else:
                self._layers[level] = self.builtin if level == '110m' else None
        return self._layers[level]

    def pick(self, st, ext):
        """→ (MapLayer, 쓴 해상도, 알맞은 해상도)"""
        d = st.get('detail', '자동')
        want = d.replace('1:', '') if d in DETAIL_LEVELS[1:] else nedata.recommended_level(ext, st.get('width_cm', 16))
        avail = self.available()
        order = {'10m': ['10m', '50m', '110m'], '50m': ['50m', '10m', '110m'], '110m': ['110m']}[want]
        for lv in order:
            if lv in avail and self.layer(lv) is not None:
                return self.layer(lv), lv, want
        return self.builtin, '110m', want

    def adm1_lines(self, code):
        """행정구역 경계선: 가장 자세한 자료에서"""
        for lv in ('10m', '50m', '110m'):
            if lv in self.available():
                L = self.layer(lv)
                if L is not None and code in L.adm1:
                    return L.adm1[code]
        return []

    def adm1_codes(self):
        out = set()
        for lv in self.available():
            L = self.layer(lv)
            if L is not None:
                out |= set(L.adm1)
        return out

    def country_list(self):
        """[(코드, 이름)] — 가장 자세한 자료 기준, 이름순"""
        L = self.layer(self.available()[-1]) or self.builtin
        return sorted(((c, v['name']) for c, v in L.countries.items()), key=lambda x: x[1])


def _bbox(a):
    return (a[:, 0].min(), a[:, 0].max(), a[:, 1].min(), a[:, 1].max())


def _bb_hit(bb, box):
    return not (bb[1] < box[0] or bb[0] > box[1] or bb[3] < box[2] or bb[2] > box[3])


def _bb_inside(bb, box):
    return bb[0] >= box[0] and bb[1] <= box[1] and bb[2] >= box[2] and bb[3] <= box[3]


# ---------- 자르기 ----------
def _clip_ring(P, box):
    """Sutherland–Hodgman (사각형) — numpy 벡터화."""
    x0, x1, y0, y1 = box
    edges = ((0, x0, True), (0, x1, False), (1, y0, True), (1, y1, False))
    if len(P) and np.allclose(P[0], P[-1]):
        P = P[:-1]
    for axis, val, lower in edges:
        if len(P) < 3:
            return None
        cur = P
        prev = np.roll(P, 1, axis=0)
        ci = cur[:, axis] >= val if lower else cur[:, axis] <= val
        pi = prev[:, axis] >= val if lower else prev[:, axis] <= val
        with np.errstate(divide='ignore', invalid='ignore', over='ignore'):
            t = (val - prev[:, axis]) / (cur[:, axis] - prev[:, axis])
            I = prev + (cur - prev) * t[:, None]
        s0 = np.where((ci & pi)[:, None], cur, I)
        v0 = ci | pi
        v1 = ci & ~pi
        out = np.stack([s0, cur], axis=1).reshape(-1, 2)
        mask = np.stack([v0, v1], axis=1).reshape(-1)
        P = out[mask]
    if len(P) < 3:
        return None
    return np.vstack([P, P[:1]])


def _clip_line(L, box):
    if len(L) < 2:
        return []
    x0, x1, y0, y1 = box
    a, b = L[:-1], L[1:]
    keep = ~((np.maximum(a[:, 0], b[:, 0]) < x0) | (np.minimum(a[:, 0], b[:, 0]) > x1) |
             (np.maximum(a[:, 1], b[:, 1]) < y0) | (np.minimum(a[:, 1], b[:, 1]) > y1))
    if keep.all():
        return [L]
    if not keep.any():
        return []
    idx = np.flatnonzero(np.diff(np.concatenate([[0], keep.astype(int), [0]])))
    return [L[s:e + 1] for s, e in zip(idx[::2], idx[1::2])]


# ---------- 투영 ----------
class Projection:
    def __init__(self, kind, mid_lat):
        self.kind = kind
        self.mid_lat = mid_lat

    def fwd(self, lon, lat):
        lon = np.asarray(lon, float)
        lat = np.asarray(lat, float)
        if self.kind == 'merc':
            lat = np.clip(lat, -85, 85)
            y = np.degrees(np.log(np.tan(np.pi / 4 + np.radians(lat) / 2)))
            return lon, y
        return lon, lat

    def inv_lat(self, y):
        if self.kind == 'merc':
            return np.degrees(2 * np.arctan(np.exp(np.radians(y))) - np.pi / 2)
        return y

    def pts(self, a):
        x, y = self.fwd(a[:, 0], a[:, 1])
        return np.column_stack([x, y])

    @property
    def aspect(self):
        if self.kind == 'merc':
            return 1.0
        return 1.0 / math.cos(math.radians(self.mid_lat))


def _poly_path(polys, proj):
    verts, codes = [], []
    for rings in polys:
        for r in rings:
            p = proj.pts(r)
            verts.append(p)
            c = np.full(len(p), Path.LINETO, dtype=np.uint8)
            c[0] = Path.MOVETO
            c[-1] = Path.CLOSEPOLY
            codes.append(c)
    if not verts:
        return None
    return Path(np.vstack(verts), np.concatenate(codes))


def _clip_polys(items, box):
    out = []
    for rings, bb in items:
        if not _bb_hit(bb, box):
            continue
        if _bb_inside(bb, box):
            out.append(rings)
            continue
        cr = [c for c in (_clip_ring(r, box) for r in rings) if c is not None]
        if cr:
            out.append(cr)
    return out


def _clip_lines(items, box):
    out = []
    for L, bb in items:
        if not _bb_hit(bb, box):
            continue
        if _bb_inside(bb, box):
            out.append(L)
        else:
            out += _clip_line(L, box)
    return out


# ---------- 범위·눈금 ----------
def auto_extent(lons, lats):
    if len(lons) == 0:   # 데이터가 없을 때(처음 실행 등)는 세계 전체
        return PRESETS['세계']
    x0, x1, y0, y1 = min(lons), max(lons), min(lats), max(lats)
    span = max(x1 - x0, y1 - y0, 1.5)
    pad = max(span * 0.12, 0.5)
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    hx = max((x1 - x0) / 2 + pad, span * 0.35)
    hy = max((y1 - y0) / 2 + pad, span * 0.3)
    return (cx - hx, cx + hx, max(cy - hy, -85), min(cy + hy, 85))


def nice_step(span, target=5):
    for s in (0.1, 0.2, 0.25, 0.5, 1, 2, 2.5, 5, 10, 15, 20, 30, 45, 60, 90):
        if span / s <= target + 1:
            return s
    return 90


def fmt_deg(v, axis, decimals):
    h = ('N' if v > 0 else 'S' if v < 0 else '') if axis == 'lat' else ('E' if v > 0 else 'W' if v < 0 else '')
    return f'{abs(v):.{decimals}f}°{h}'


def _ticks(lo, hi, step):
    start = math.ceil(lo / step - 1e-9) * step
    vals = []
    v = start
    while v <= hi + 1e-9:
        vals.append(round(v, 6))
        v += step
    return vals


def _nice_km(km):
    e = 10 ** math.floor(math.log10(km))
    for m in (5, 2, 1):
        if m * e <= km:
            return m * e
    return e


DEFAULT_SETTINGS = {
    'preset': '자동 (데이터 범위)',
    'extent': [100.0, 150.0, 18.0, 55.0],
    'projection': 'pc',  # pc | merc
    'width_cm': 16.0,
    'size_inch': False,
    'dpi': 600,
    'font': 'Arial',
    'font_size': 8.0,
    'land_color': '#f2f2f2',
    'sea_color': '#ffffff',
    'highlight_korea': False,
    'highlight_codes': '',
    'detail': '자동',
    'korea_color': '#dcdcdc',
    'line_color': '#000000',
    'coast_lw': 0.5,
    'show_borders': True,
    'border_lw': 0.5,
    'border_dash': True,
    'adm1': '없음',  # 없음 | 선택한 나라 | 모든 국가
    'adm1_codes': '',
    'adm1_lw': 0.25,
    'adm1_color': '#808080',
    'show_lakes': True,
    'show_ticks': True,
    'show_grid': False,
    'tick_step': 0.0,  # 0 = 자동
    'show_scale': True,
    'scale_pos': '왼쪽 아래',
    'show_north': False,
    'scale_halo': False,
    'halo_color': '#ffffff',
    'halo_lw': 2.0,
    'legend_pos': '오른쪽 아래',  # 없음 포함
    'legend_frame': True,
    'legend_size': 8.0,
    'dedupe': True,
    'size_by_count': False,
    'count_max_size': 28.0,
    'count_min_size': 3.0,
    'count_scale': '자동',
    'point_alpha': 1.0,
    'count_legend_pos': '왼쪽 위',
    'count_legend_values': '',
    'count_unit': 'specimens',
    'count_legend_title': '',
    'label_genus': True,
    'label_subgenus': False,
    'label_subspecies': True,
    'label_epithet': True,
    'label_author': False,
    'label_abbrev': False,
    'cluster': False,
    'cluster_km': 2.5,
    'big_below': True,
    'pie': False,
    'pie_km': 1.0,
    'pie_scale': 1.3,
    'frame_lw': 0.8,
}

LEGEND_LOC = {'오른쪽 아래': 'lower right', '왼쪽 아래': 'lower left', '오른쪽 위': 'upper right',
              '왼쪽 위': 'upper left', '없음': None}


ROMAN_WORDS = {'sp.', 'spp.', 'sp', 'spp', 'cf.', 'cf', 'aff.', 'aff', 'nr.', 'ssp.', 'subsp.',
               'var.', 'f.', 'n.', 'nov.', 'gen.', 'comb.', 'stat.', 'sensu', 's.l.', 's.str.',
               's.', 'l.', 'str.', 'et', 'al.', '&', 'and', 'group', 'gr.', 'complex', 'cplx.'}
OPEN_NEXT = {'cf.', 'cf', 'aff.', 'aff', 'subsp.', 'ssp.', 'var.', 'f.', 'nr.'}


def _mt_escape(t):
    for a, b in (('\\', r'\backslash '), ('$', r'\$'), ('_', r'\_'), ('%', r'\%'), ('#', r'\#'),
                 ('&', r'\&'), ('{', r'\{'), ('}', r'\}'), ('^', r'\^{}'), ('~', r'\sim ')):
        t = t.replace(a, b)
    return t


def legend_text(label, mode):
    """mode: 자동(학명만) | 전체 | 정체 -> (text, fontstyle)"""
    if mode == '전체':
        return label.replace('$', r'\$'), 'italic'
    if mode == '정체':
        return label.replace('$', r'\$'), 'normal'
    toks = label.split(' ')
    out = []
    italic = True
    for i, t in enumerate(toks):
        core = t.strip('()[],;:')
        low = core.lower()
        it = False
        if not core:
            it = False
        elif i == 0:  # 첫 단어 = 속 (줄임 'N.' 포함)
            it = core.replace('-', '').replace('.', '').isalpha() and all(ord(c) < 0x250 for c in core)
        elif low in ROMAN_WORDS or t.lower() in ROMAN_WORDS:
            it = False
            italic = low in OPEN_NEXT or t.lower() in OPEN_NEXT
        elif any(ch.isdigit() for ch in core) or '"' in core or "'" in core:
            it = False
        elif i > 0 and core[:1].isupper() and not (t.startswith('(') and i == 1):
            italic = False  # 저자명 시작
        elif italic and core.replace('-', '').replace('.', '').isalpha() and all(ord(c) < 0x250 for c in core):
            it = True
        if it and i == 1 and t.startswith('(') and t.endswith(')'):   # 아속: 괄호는 바로, 이름만 이탤릭
            out.append('(' + '$\\mathit{' + _mt_escape(t[1:-1]) + '}$' + ')')
        elif it:
            out.append('$\\mathit{' + _mt_escape(t) + '}$')
        else:
            out.append(t.replace('$', r'\$'))
    return ' '.join(out), 'normal'


COUNT_SCALES = ['자동', '면적 ∝ 개체 수', '제곱근', '로그']


def count_scale_mode(st, counts):
    """점 크기 스케일. '자동'이면 개체 수 분포의 치우침(최댓값/중앙값)으로 고른다."""
    mode = st.get('count_scale', '자동')
    if mode in COUNT_SCALES[1:]:
        return mode
    if not counts or max(counts) <= 1:
        return '면적 ∝ 개체 수'
    ratio = max(counts) / max(float(np.median(counts)), 1.0)
    if ratio >= 30:
        return '로그'
    if ratio >= 6:
        return '제곱근'
    return '면적 ∝ 개체 수'


def bubble_size_func(mode, cmax, dmin, dmax):
    """개체 수 -> 점 지름(pt).
    면적 ∝ 개체 수: 최댓값 기준 면적 비례(가장 작은 점 크기 밑으로는 고정).
    제곱근·로그: 개체 수 1 = 가장 작은 점, 최댓값 = 가장 큰 점, 그 사이 면적을 √n·log n 비율로 나눈다."""
    cmax = max(float(cmax), 1.0)
    if mode == '면적 ∝ 개체 수' or cmax <= 1:
        return lambda c: max(dmin, dmax * math.sqrt(max(c, 0) / cmax))
    g = math.sqrt if mode == '제곱근' else math.log
    g1, gm = g(1.0), g(cmax)
    amin, amax = dmin ** 2, dmax ** 2

    def f(c):
        c = min(max(float(c), 1.0), cmax)
        return math.sqrt(amin + (amax - amin) * (g(c) - g1) / (gm - g1))
    return f


def count_legend_values(st, data_max):
    """크기 범례에 쓸 개체 수 값. 직접 입력(쉼표 구분)이 없으면 자동."""
    txt = str(st.get('count_legend_values', '') or '')
    vals = sorted({int(v) for v in re.findall(r'\d+', txt) if int(v) > 0})
    if vals:
        return vals
    nice = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000, 5000, 10000]
    cand = [v for v in nice if v <= max(data_max, 1)]
    if data_max > cand[-1] * 1.25:
        cand.append(int(data_max))
    if len(cand) <= 4:
        return cand
    pick = sorted({cand[round(k * (len(cand) - 1) / 3)] for k in range(4)})
    return pick


def legend_entry(sp, s):
    """종 스타일 -> (범례 문자열, fontstyle). 직접 고친 이름이 없으면 속·종·명명자 조합(sci, author_label)을 쓴다."""
    mode = s.get('italic', '자동(학명만)')
    if s.get('custom_label') or ('sci' not in s and 'author_label' not in s):
        return legend_text(s.get('label') or sp, mode)
    sci = s.get('sci', '')
    author = s.get('author_label', '')
    if mode != '자동(학명만)':
        return legend_text(f'{sci} {author}'.strip() or sp, mode)
    text = legend_text(sci, mode)[0] if sci else ''
    if author:
        text = f"{text} {author.replace('$', chr(92) + '$')}".strip()
    return (text or sp), 'normal'


def apply_rc(st):
    import matplotlib as mpl
    f = st['font']
    mpl.rcParams.update({
        'font.family': [f, 'DejaVu Sans'], 'mathtext.fontset': 'custom', 'mathtext.rm': f,
        'mathtext.it': f + ':italic', 'mathtext.bf': f + ':bold', 'svg.fonttype': 'none',
        'pdf.fonttype': 42, 'ps.fonttype': 42, 'axes.unicode_minus': False,
    })


def page_layout(st):
    """출력 그림 크기와 축 위치 (inch): (W, H, 왼쪽 여백, 아래 여백, 축 폭, 축 높이)"""
    lon0, lon1, lat0, lat1 = st['extent']
    proj = Projection(st['projection'], (lat0 + lat1) / 2)
    px0, py0 = proj.fwd(lon0, lat0)
    px1, py1 = proj.fwd(lon1, lat1)
    ratio = float(py1 - py0) * proj.aspect / float(px1 - px0)
    fs = st['font_size']
    ticks = st['show_ticks']
    W = st['width_cm'] * CM
    ml = (0.42 + fs * 0.022) if ticks else 0.04
    mr = (0.06 + fs * 0.022) if ticks else 0.04
    mb = (0.12 + fs * 0.028) if ticks else 0.04
    mt = (0.03 + fs * 0.012) if ticks else 0.04
    aw = W - ml - mr
    ah = aw * ratio
    return W, ah + mb + mt, ml, mb, aw, ah


def render(fig, md, records, styles, st, fit_figure=False, clip_margin=0.08,
           highlight=None):
    """fig에 분포 지도를 그린다. 반환: (ax, proj, artists{scatter: [record index]})"""
    apply_rc(st)
    fig.clear()
    ext = list(st['extent'])
    lon0, lon1, lat0, lat1 = ext
    proj = Projection(st['projection'], (lat0 + lat1) / 2)
    px0, py0 = proj.fwd(lon0, lat0)
    px1, py1 = proj.fwd(lon1, lat1)
    px0, py0, px1, py1 = float(px0), float(py0), float(px1), float(py1)
    fs = st['font_size']
    show_ticks = st['show_ticks']

    # 축 배치
    adjustable = 'box'
    if fit_figure == 'page':
        # 화면 미리보기: 출력 종이(W×H inch)를 그림 가운데에 같은 배치로 그린다 (dpi로 축소/확대)
        W, H, ml, mb, aw, ah = page_layout(st)
        FW, FH = fig.get_size_inches()
        ox, oy = (FW - W) / 2, (FH - H) / 2
        fig.patch.set_facecolor('#d4d4d4')
        fig.patches.append(Rectangle((ox / FW, oy / FH), W / FW, H / FH, transform=fig.transFigure,
                                     facecolor='white', edgecolor='#9a9a9a', lw=0.6, zorder=-10))
        ax = fig.add_axes([(ox + ml) / FW, (oy + mb) / FH, aw / FW, ah / FH])
        adjustable = 'box'
        ax.set_anchor('C')
    elif fit_figure:
        W, H, ml, mb, aw, ah = page_layout(st)
        fig.patch.set_facecolor('white')
        fig.set_size_inches(W, H)
        ax = fig.add_axes([ml / W, mb / H, aw / W, ah / H])
    else:
        fig.patch.set_facecolor('white')
        ax = fig.add_axes([0.07, 0.06, 0.9, 0.9])
        ax.set_anchor('C')
    ax.set_aspect(proj.aspect, adjustable=adjustable)
    ax.set_xlim(px0, px1)
    ax.set_ylim(py0, py1)
    ax.set_facecolor(st['sea_color'])
    for sp in ax.spines.values():
        sp.set_linewidth(st['frame_lw'])
        sp.set_zorder(20)

    mx = max((lon1 - lon0) * clip_margin, 0.3)
    my = max((lat1 - lat0) * clip_margin, 0.3)
    box = (lon0 - mx, lon1 + mx, max(lat0 - my, -85), min(lat1 + my, 85))
    lc = st['line_color']

    L, used_level, want_level = md.pick(st, ext)
    fig._ptr_level = (used_level, want_level)
    hl = set(parse_codes(st.get('highlight_codes'))) if st.get('highlight_korea') else set()
    if st.get('highlight_korea') and not hl:
        hl = {'KOR'}

    # 육지
    normal, korea = [], []
    for code, c in L.countries.items():
        ps = _clip_polys(c['polys'], box)
        if code in hl:
            korea += ps
        else:
            normal += ps
    for polys, color in ((normal, st['land_color']), (korea, st['korea_color'])):
        path = _poly_path(polys, proj)
        if path is not None:
            ax.add_patch(PathPatch(path, facecolor=color, edgecolor='none', lw=0, zorder=1))
    if st['show_lakes']:
        path = _poly_path(_clip_polys(L.lakes, box), proj)
        if path is not None:
            ax.add_patch(PathPatch(path, facecolor=st['sea_color'], edgecolor=lc,
                                   lw=st['coast_lw'] * 0.8, zorder=2))

    # 경계선
    adm = st['adm1']
    if adm in _LEGACY_ADM1:
        codes = parse_codes(_LEGACY_ADM1[adm])
    elif adm == '선택한 나라':
        codes = parse_codes(st.get('adm1_codes'))
    elif adm == '모든 국가':
        codes = sorted(md.adm1_codes())
    else:
        codes = []
    al = []
    for c in codes:
        al += _clip_lines(md.adm1_lines(c), box)
    if al:
        ax.add_collection(LineCollection([proj.pts(a) for a in al], colors=st['adm1_color'],
                                         linewidths=st['adm1_lw'], zorder=3, capstyle='round'))
    if st['show_borders']:
        bl = _clip_lines(L.borders, box)
        if bl:
            ax.add_collection(LineCollection([proj.pts(a) for a in bl], colors=lc,
                                             linewidths=st['border_lw'],
                                             linestyles=(0, (4, 1.5)) if st['border_dash'] else 'solid',
                                             zorder=4))
    cl = _clip_lines(L.coast, box)
    if cl:
        ax.add_collection(LineCollection([proj.pts(a) for a in cl], colors=lc,
                                         linewidths=st['coast_lw'], zorder=5, joinstyle='round'))

    # 눈금
    step = st['tick_step'] or nice_step(max(lon1 - lon0, lat1 - lat0))
    dec = 0 if float(step).is_integer() else (1 if (step * 10).is_integer() else 2)
    xt = _ticks(lon0, lon1, step)
    yt = _ticks(lat0, lat1, step)
    ax.xaxis.set_major_locator(FixedLocator([float(proj.fwd(v, 0)[0]) for v in xt]))
    ax.yaxis.set_major_locator(FixedLocator([float(proj.fwd(0, v)[1]) for v in yt]))
    if show_ticks:
        ax.set_xticklabels([fmt_deg(v, 'lon', dec) for v in xt], fontsize=fs)
        ax.set_yticklabels([fmt_deg(v, 'lat', dec) for v in yt], fontsize=fs)
        ax.tick_params(direction='out', length=2.5, width=st['frame_lw'] * 0.8, pad=1.5)
    else:
        ax.set_xticklabels([])
        ax.set_yticklabels([])
        ax.tick_params(length=0)
    if st['show_grid']:
        ax.grid(True, color='#9a9a9a', lw=0.3, ls=(0, (2, 2)), zorder=6)
        ax.set_axisbelow(False)

    # 점
    artists = {}
    handles = []
    seen_handles = set()
    by_count = st.get('size_by_count')
    alpha = float(st.get('point_alpha', 1.0))
    order = sorted(styles.items(), key=lambda kv: kv[1].get('order', 0))
    plan = []  # (z, sp, s, groups)
    for z, (sp, s) in enumerate(order):
        if not s.get('visible', True):
            continue
        idx = [i for i, r in enumerate(records) if r.species == sp and r.lat is not None and r.include]
        if st.get('cluster') and idx:
            groups = cluster_points([(i, records[i].lat, records[i].lon) for i in idx],
                                    float(st.get('cluster_km', 2.5)))
        elif st['dedupe']:
            bykey = {}
            for i in idx:  # 같은 종·같은 좌표는 하나로 (개체 수는 합산)
                bykey.setdefault((round(records[i].lat, 4), round(records[i].lon, 4)), []).append(i)
            groups = list(bykey.values())
        else:
            groups = [[i] for i in idx]
        plan.append((z, sp, s, groups))

    gcount = lambda g: sum(max(int(getattr(records[i], 'count', 1) or 1), 1) for i in g)
    all_counts = [gcount(g) for _, _, _, groups in plan for g in groups]
    legend_vals = count_legend_values(st, max(all_counts) if all_counts else 1) if by_count else []
    cmax = max(all_counts + legend_vals + [1])
    dmax = float(st.get('count_max_size', 28.0))
    dmin = float(st.get('count_min_size', 3.0))
    scale_mode = count_scale_mode(st, all_counts)
    bubble_d = bubble_size_func(scale_mode, cmax, dmin, dmax)
    fig._ptr_count_scale = scale_mode if by_count else None
    stats = {'sites': sum(len(gr) for *_, gr in plan), 'n': sum(all_counts)}

    # 범례 손잡이 + 그릴 점 목록
    items = []
    for z, sp, s, groups in plan:
        face = 'none' if s.get('hollow') else s['fill']
        h = Line2D([], [], ls='none', marker=s['marker'], markersize=s['size'],
                   markerfacecolor=face, markeredgecolor=s['edge'], alpha=alpha,
                   markeredgewidth=s.get('edge_lw', 0.6))
        if not groups:
            continue  # 지도에 그릴 기록이 없는 종(모두 제외·좌표 오류)은 범례에도 넣지 않는다
        text, fst = legend_entry(sp, s)
        hk = (text, s['marker'], face, s['edge'], s['size'])
        if hk not in seen_handles:  # 같은 이름·같은 기호는 범례에 한 번만 (예: 속 이름만 표시할 때)
            seen_handles.add(hk)
            handles.append((h, text, fst))
        for g in groups:
            c = gcount(g)
            items.append({'kind': 'pt', 'sp': sp, 's': s, 'z': z, 'group': g, 'cnt': c,
                          'lon': float(np.mean([records[i].lon for i in g])),
                          'lat': float(np.mean([records[i].lat for i in g])),
                          'd': bubble_d(c) if by_count else float(s['size'])})
    if st.get('pie') and len({it['sp'] for it in items}) > 1:
        items = _make_pies(items, float(st.get('pie_km', 1.0)), bubble_d if by_count else None,
                           float(st.get('pie_scale', 1.3)))
    if st.get('big_below', True):
        # 큰 점을 먼저(아래에) 그려서 작은 점이 가려지지 않게 — 종이 달라도 적용
        items.sort(key=lambda it: (-round(it['d'], 3), it['z']))
    else:
        # 범례 순서대로, 같은 종 안에서는 큰 점 먼저. 여러 종 원(파이)은 맨 위
        items.sort(key=lambda it: (it['kind'] == 'pie', it['z'], -it['d']))

    k = 0
    n = len(items)
    i = 0
    while i < n:
        it = items[i]
        zz = 10 + min(k, 90000) * 1e-4
        if it['kind'] == 'pt':
            j = i
            while j < n and items[j]['kind'] == 'pt' and items[j]['sp'] == it['sp']:
                j += 1
            chunk = items[i:j]
            s = it['s']
            face = 'none' if s.get('hollow') else s['fill']
            x, y = proj.fwd([c['lon'] for c in chunk], [c['lat'] for c in chunk])
            sc = ax.scatter(x, y, s=[c['d'] ** 2 for c in chunk], marker=s['marker'], facecolors=face,
                            edgecolors=s['edge'], linewidths=s.get('edge_lw', 0.6), alpha=alpha,
                            zorder=zz, clip_on=True, picker=True)
            sc.set_pickradius(4)
            artists[sc] = [c['group'] for c in chunk]
            i = j
        else:
            x, y = proj.fwd(it['lon'], it['lat'])
            start = 90.0
            for s, frac in it['slices']:
                a1 = start
                a0 = start - frac * 360.0
                face = '#ffffff' if s.get('hollow') else s['fill']
                sc = ax.scatter([float(x)], [float(y)], s=[it['d'] ** 2], marker=_wedge_marker(a0, a1),
                                facecolors=face, edgecolors=s['edge'], linewidths=s.get('edge_lw', 0.6),
                                alpha=alpha, zorder=zz, clip_on=True, picker=True)
                sc.set_pickradius(4)
                artists[sc] = [it['group']]
                start = a0
            i += 1
        k += 1

    if highlight is not None:
        r = records[highlight]
        if r.lat is not None:
            x, y = proj.fwd(r.lon, r.lat)
            ax.plot([x], [y], marker='o', ms=16, mfc='none', mec='#ff2a6d', mew=2, zorder=30)

    # 범례
    loc = LEGEND_LOC.get(st['legend_pos'])
    leg = None
    if loc and handles:
        leg = ax.legend([h for h, _, _ in handles], [l for _, l, _ in handles], loc=loc,
                        fontsize=st['legend_size'], frameon=st['legend_frame'], framealpha=1,
                        edgecolor='#000000', fancybox=False, handletextpad=0.3,
                        borderpad=0.4, labelspacing=0.35, borderaxespad=0.6)
        leg.get_frame().set_linewidth(0.5)
        leg.set_zorder(25)
        for t, (_, _, fst) in zip(leg.get_texts(), handles):
            t.set_fontstyle(fst)

    # 개체 수 크기 범례
    cloc = LEGEND_LOC.get(st.get('count_legend_pos', '왼쪽 위'))
    if by_count and cloc and legend_vals:
        visible = [p for p in plan if p[3]] or plan
        if len(visible) == 1:
            ss = visible[0][2]
            cf = 'none' if ss.get('hollow') else ss['fill']
            ce, clw, cm = ss['edge'], ss.get('edge_lw', 0.6), ss['marker']
        else:
            cf, ce, clw, cm = '#9a9a9a', '#000000', 0.6, 'o'
        unit = str(st.get('count_unit', '') or '').strip()
        single = unit[:-1] if unit.endswith('s') and len(unit) > 1 else unit
        ch = [Line2D([], [], ls='none', marker=cm, markersize=bubble_d(v), markerfacecolor=cf,
                     markeredgecolor=ce, markeredgewidth=clw, alpha=alpha) for v in legend_vals]
        cl = [f'{v} {single if v == 1 else unit}'.strip() for v in legend_vals]
        fsz = st['legend_size']
        big = bubble_d(max(legend_vals))
        title = str(st.get('count_legend_title', '') or '')
        title = (title.replace('{sites}', str(stats['sites'])).replace('{n}', str(stats['n']))
                 .replace('{km}', f"{float(st.get('cluster_km', 0)):g}"))
        place = dict(loc=cloc, borderaxespad=0.6)
        if leg is not None:
            ax.add_artist(leg)
            if cloc == loc:
                place = _stack_below(fig, ax, leg, cloc)
        leg2 = ax.legend(ch, cl, fontsize=fsz, frameon=st['legend_frame'], framealpha=1,
                         edgecolor='#000000', fancybox=False, title=title or None,
                         title_fontsize=fsz, alignment='left',
                         handlelength=max(1.0, big / fsz), handleheight=max(0.7, big / fsz * 0.85),
                         handletextpad=0.6, borderpad=0.6, labelspacing=0.5, **place)
        leg2.get_frame().set_linewidth(0.5)
        leg2.set_zorder(25)

    halo = (st.get('halo_color', '#ffffff'), float(st.get('halo_lw', 2.0))) if st.get('scale_halo') else None
    if st['show_scale'] and (lon1 - lon0) <= 150:  # 세계 규모에서는 축척 막대가 의미 없음
        _scale_bar(ax, proj, ext, fs, lc, st['scale_pos'], halo)
    if st['show_north']:
        _north(ax, fs, lc, st['scale_pos'], halo)
    return ax, proj, artists


def haversine_km(lat1, lon1, lat2, lon2):
    p1, p2 = np.radians(lat1), np.radians(lat2)
    dp = p2 - p1
    dl = np.radians(lon2 - lon1)
    a = np.sin(dp / 2) ** 2 + np.cos(p1) * np.cos(p2) * np.sin(dl / 2) ** 2
    return 6371.0088 * 2 * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def cluster_points(pts, km):
    """같은 종의 점들을 반경 km 안에서 묶는다.
    pts: [(record index, lat, lon)] -> [[record index, ...], ...]
    이웃이 가장 많은 점을 중심으로, 중심에서 km 이내인 점들을 한 묶음으로 만들고 반복한다.
    (묶음 안의 모든 점은 중심점에서 km 이내)"""
    if km <= 0 or len(pts) < 2:
        return [[p[0]] for p in pts]
    ids = np.array([p[0] for p in pts])
    la = np.array([p[1] for p in pts], float)
    lo = np.array([p[2] for p in pts], float)
    near = haversine_km(la[:, None], lo[:, None], la[None, :], lo[None, :]) <= km
    left = np.ones(len(pts), bool)
    groups = []
    while left.any():
        cnt = (near & left[None, :]).sum(axis=1)
        cnt[~left] = -1
        c = int(np.argmax(cnt))
        members = np.flatnonzero(near[c] & left)
        groups.append([int(ids[m]) for m in members])
        left[members] = False
    return groups


def _wedge_marker(a0, a1):
    """원 조각 모양 기호 (각도: 도, x축에서 반시계). 크기가 원과 같도록 (1, 0) 점을 함께 넣는다."""
    from matplotlib.path import Path
    if a1 - a0 >= 359.999:
        th = np.radians(np.linspace(0, 360, 73))
        verts = list(zip(np.cos(th), np.sin(th)))
        codes = [Path.MOVETO] + [Path.LINETO] * (len(verts) - 2) + [Path.CLOSEPOLY]
    else:
        nseg = max(2, int(abs(a1 - a0) / 5) + 1)
        th = np.radians(np.linspace(a0, a1, nseg))
        verts = [(0.0, 0.0)] + list(zip(np.cos(th), np.sin(th))) + [(0.0, 0.0)]
        codes = [Path.MOVETO] + [Path.LINETO] * (len(verts) - 2) + [Path.CLOSEPOLY]
    verts += [(1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0)]   # 크기 기준점 (그려지지 않음)
    codes += [Path.MOVETO] * 4
    return Path(verts, codes)


def _make_pies(items, km, size_fn, scale):
    """반경 km 안에 여러 종의 점이 있으면 원 하나(종별 조각)로 합친다.
    size_fn이 있으면(점 크기 = 개체 수) 원 크기는 합친 개체 수, 조각은 개체 수 비율.
    없으면 원 크기는 가장 큰 기호 × scale, 조각은 종마다 같은 크기."""
    if not items:
        return items
    pts = [(n, it['lat'], it['lon']) for n, it in enumerate(items)]
    if km > 0:
        clusters = cluster_points(pts, km)
    else:
        by = {}
        for n, la, lo in pts:
            by.setdefault((round(la, 5), round(lo, 5)), []).append(n)
        clusters = list(by.values())
    out = []
    for cl in clusters:
        members = [items[n] for n in cl]
        sps = {}
        for it in members:
            sps.setdefault(it['sp'], []).append(it)
        if len(sps) < 2:
            out += members
            continue
        order = sorted(sps.items(), key=lambda kv: kv[1][0]['z'])
        cnts = [sum(it['cnt'] for it in its) for _, its in order]
        total = sum(cnts)
        if size_fn is not None:
            fracs = [c / total for c in cnts]
            d = size_fn(total)
        else:
            fracs = [1.0 / len(order)] * len(order)
            d = max(float(its[0]['s']['size']) for _, its in order) * scale
        group = [r for it in members for r in it['group']]
        out.append({'kind': 'pie', 'z': min(it['z'] for it in members), 'd': d, 'cnt': total,
                    'lon': float(np.mean([it['lon'] for it in members])),
                    'lat': float(np.mean([it['lat'] for it in members])),
                    'group': group, 'slices': [(its[0]['s'], f) for (_, its), f in zip(order, fracs)]})
    return out


def _stack_below(fig, ax, leg, loc):
    """같은 모서리에 범례가 두 개면, 두 번째 범례를 첫 범례 바로 안쪽(위쪽 모서리면 아래, 아래쪽이면 위)에 붙인다."""
    renderer = None
    get = getattr(fig.canvas, 'get_renderer', None)
    if get is not None:
        try:
            renderer = get()
        except Exception:  # noqa: BLE001
            renderer = None
    if renderer is None:
        from matplotlib.backends.backend_agg import FigureCanvasAgg
        FigureCanvasAgg(fig)
        renderer = fig.canvas.get_renderer()
    bb = leg.get_window_extent(renderer).transformed(ax.transAxes.inverted())
    gap = 0.012
    x = bb.x1 if 'right' in loc else bb.x0
    y = bb.y0 - gap if 'upper' in loc else bb.y1 + gap
    return dict(loc=loc, bbox_to_anchor=(x, y), bbox_transform=ax.transAxes, borderaxespad=0)


def _halo(halo):
    """외곽선(테두리) 효과. halo = (색, 두께pt) 또는 None"""
    if not halo:
        return None
    return [patheffects.withStroke(linewidth=halo[1], foreground=halo[0])]


def _scale_bar(ax, proj, ext, fs, lc, pos, halo=None):
    lon0, lon1, lat0, lat1 = ext
    right = '오른쪽' in pos
    top = '위' in pos
    fy = 0.9 if top else 0.06
    lat_bar = lat0 + (lat1 - lat0) * fy
    km_per_deg = 111.32 * math.cos(math.radians(lat_bar))
    width_km = (lon1 - lon0) * km_per_deg
    km = _nice_km(width_km * 0.22)
    dlon = km / km_per_deg
    x0 = lon0 + (lon1 - lon0) * 0.05 if not right else lon1 - (lon1 - lon0) * 0.05 - dlon
    xa, ya = proj.fwd(x0, lat_bar)
    xb, _ = proj.fwd(x0 + dlon, lat_bar)
    xa, xb, ya = float(xa), float(xb), float(ya)
    ylim = ax.get_ylim()
    th = (ylim[1] - ylim[0]) * 0.008
    if halo:  # 막대 전체를 감싸는 외곽선 (두 칸 사이에 틈이 생기지 않도록 한 장으로)
        ax.add_patch(Rectangle((xa, ya - th), xb - xa, th * 2, fc=halo[0], ec=halo[0],
                               lw=0.5 + halo[1], joinstyle='round', zorder=21.9))
    ax.add_patch(Rectangle((xa, ya - th), (xb - xa) / 2, th * 2, fc=lc, ec=lc, lw=0.5, zorder=22))
    ax.add_patch(Rectangle((xa + (xb - xa) / 2, ya - th), (xb - xa) / 2, th * 2, fc='white',
                           ec=lc, lw=0.5, zorder=22))
    lbl = f'{km:g} km'
    ax.annotate(lbl, ((xa + xb) / 2, ya + th), xytext=(0, 2.5 + (halo[1] / 2 if halo else 0)),
                textcoords='offset points', ha='center', va='bottom', fontsize=fs, zorder=22, color=lc,
                path_effects=_halo(halo))


def _north(ax, fs, lc, scale_pos, halo=None):
    # 축척 막대와 반대쪽 위 모서리
    x = 0.06 if '오른쪽' in scale_pos else 0.94
    ax.annotate('', xy=(x, 0.95), xytext=(x, 0.86), xycoords='axes fraction',
                arrowprops=dict(arrowstyle='-|>,head_width=0.25,head_length=0.5', lw=0.8,
                                color=lc, path_effects=_halo(halo)), zorder=22)
    ax.text(x, 0.84, 'N', transform=ax.transAxes, ha='center', va='top', fontsize=fs,
            fontweight='bold', color=lc, zorder=22, path_effects=_halo(halo))
