"""기록 데이터 구조와 엑셀/CSV/붙여넣기 불러오기."""
import csv
import io
import json
import re
from dataclasses import dataclass, asdict

from coords import parse_pair, parse_single, CoordError, to_dms
from i18n import tr


@dataclass
class Record:
    species: str = ''
    raw: str = ''          # 원래 좌표 표기 (또는 라벨)
    locality: str = ''
    lat: float = None
    lon: float = None
    status: str = ''       # 오류/경고 메시지
    include: bool = True
    raw_lat: str = ''      # 위도·경도가 따로 들어온 경우
    raw_lon: str = ''
    family: str = ''       # 과
    genus: str = ''        # 속
    epithet: str = ''      # 종 (종소명, sp. 1 등)
    author: str = ''       # 명명자
    count: int = 1         # 개체 수
    label: str = ''        # 라벨 문장 (좌표가 없으면 여기서 좌표를 읽음)

    def set_names(self, family='', genus='', epithet='', author=''):
        self.family, self.genus, self.epithet, self.author = (
            family.strip(), genus.strip(), epithet.strip(), author.strip())
        self.species = name_key(self.genus, self.epithet)
        return self

    def fill_names_from_species(self):
        """예전 프로젝트처럼 속·종 칸이 비어 있으면 종 이름에서 나눠 채운다."""
        if not (self.genus or self.epithet) and self.species and self.species not in (NO_NAME, '(종명 없음)'):
            g, e, a = split_name(self.species)
            self.set_names(self.family, g, e, self.author or a)
        return self

    def reparse(self):
        self.status = ''
        try:
            # 위도·경도 → 좌표 칸 → 라벨 순으로 값이 있는 것을 쓴다
            if self.raw_lat.strip() or self.raw_lon.strip():
                self.lat = parse_single(_num_or_str(self.raw_lat), 'lat')
                self.lon = parse_single(_num_or_str(self.raw_lon), 'lon')
            else:
                self.lat, self.lon, w = parse_pair(self.raw.strip() or self.label)
                self.status = w
        except CoordError as e:
            self.lat = self.lon = None
            self.status = tr('오류: {e}', e=e)
        return self

    @property
    def is_error(self):
        return self.status.startswith(('오류', 'Error'))

    @property
    def coord_text(self):
        if self.raw_lat.strip() or self.raw_lon.strip():
            return f'{self.raw_lat} / {self.raw_lon}'
        return self.raw or self.label

    def dd(self):
        return '' if self.lat is None else f'{self.lat:.5f}, {self.lon:.5f}'

    def dms(self):
        return '' if self.lat is None else f'{to_dms(self.lat, "lat")} {to_dms(self.lon, "lon")}'


NO_NAME = '(unnamed)'
_OPEN_WORDS = {'sp.', 'sp', 'spp.', 'spp', 'cf.', 'cf', 'aff.', 'aff', 'nr.', 'ssp.', 'subsp.', 'var.',
               'f.', 'n.', 'nov.', 'gr.', 'group', 'complex', 'sensu', 's.l.', 's.str.'}


def name_key(genus, epithet):
    return f'{genus} {epithet}'.strip() or NO_NAME


def split_name(full):
    """학명 문자열 -> (속, 종, 명명자)
    'Exemplotrichis primus Auctor, 2026' -> ('Exemplotrichis', 'primus', 'Auctor, 2026')
    'Imaginidium (Fictella) sp. A'       -> ('Imaginidium', '(Fictella) sp. A', '')"""
    toks = str(full).split()
    if not toks:
        return '', '', ''
    genus = toks[0]
    ep = []
    i = 1
    prev_open = False
    while i < len(toks):
        t = toks[i]
        core = t.strip('(),;')
        low = t.lower()
        is_subgenus = (i == 1 and t.startswith('(') and t.endswith(')') and core[:1].isupper()
                       and core.isalpha())
        if is_subgenus or low in _OPEN_WORDS or prev_open or (core and (core[:1].islower() or core.isdigit())):
            if any(ch.isdigit() for ch in core) and len(core) == 4 and not prev_open and ep:
                break  # 연도 → 명명자 부분
            ep.append(t)
            prev_open = low in _OPEN_WORDS
            i += 1
            continue
        break
    return genus, ' '.join(ep), ' '.join(toks[i:])


def parse_count(v):
    """개체 수 칸 -> 정수. '12', '12 exs.', '3♂2♀', '3 ♂♂, 2 ♀♀' 등. 비어 있으면 1."""
    if v is None or str(v).strip() == '':
        return 1
    if isinstance(v, (int, float)):
        try:
            return max(int(round(float(v))), 1)
        except ValueError:
            return 1
    nums = [int(x) for x in re.findall(r'\d+', str(v))]
    if not nums:
        return 1
    if re.search(r'[♂♀]|males?|females?|수컷|암컷', str(v), re.I):
        return max(sum(nums), 1)
    return max(nums[0], 1)


def count_from_label(label):
    """라벨 맨 앞의 표본 수: '2♂♂1♀ (1♂1♀ dried, …), Korea: …' -> 3, '12 exs., Korea: …' -> 12. 없으면 1."""
    head = re.split(r'[(,;]', str(label or ''), maxsplit=1)[0]
    if re.search(r'\d', head) and re.search(r'[♂♀]|\bexs?\.?|specimens?|개체', head, re.I):
        return parse_count(head)
    return 1


# ---------- 표준 입력 양식 ----------
TEMPLATE_COLS = ['Family', 'Genus', 'Species', 'Author', 'No. of specimens', 'label', 'Locality',
                 'Latitude', 'Longitude']
TEMPLATE_KEYS = ['family', 'genus', 'species', 'author', 'count', 'label', 'locality', 'lat', 'lon']
TEMPLATE_HELP = [
    ('Family', '과', 'Fictiidae'),
    ('Genus', '속', 'Exemplotrichis'),
    ('Species', '종 (종소명, sp. 1 등). 학명 전체를 써도 됨', 'primus'),
    ('Author', '명명자 (연도 포함)', 'Auctor, 2026'),
    ('No. of specimens', '개체 수. 12 / 12 exs. / 3♂2♀ 모두 가능. 비우면 라벨 맨 앞(예: 2♂♂1♀)에서 읽고, 없으면 1',
     '3♂2♀'),
    ('label', '표본 라벨 문장. 위도·경도가 비어 있으면 여기 있는 좌표를 읽음',
     '1♀ (dried), Korea: … , 36°30\'00.0"N 127°48\'00.0"E, 300 m, …'),
    ('Locality', '채집지. 비우면 라벨에서 나라 이름(Korea:)부터 좌표 앞까지를 씀', 'Example Valley'),
    ('Latitude', '위도. 십진수(36.5) 또는 도분초(36°30\'00.0"N)', '36.5'),
    ('Longitude', '경도. 십진수 또는 도분초', '127.8'),
]


def template_mapping(headers):
    """열 제목이 표준 양식과 같으면 mapping, 아니면 None."""
    norm = {_norm(h): h for h in headers}
    if all(_norm(c) in norm for c in TEMPLATE_COLS):
        return {k: norm[_norm(c)] for k, c in zip(TEMPLATE_KEYS, TEMPLATE_COLS)}
    return None


def write_template(path, records=None):
    """표준 양식 엑셀 저장. records가 있으면 내용을 채운다 (P-Tr 프로젝트 → 엑셀)."""
    import openpyxl
    from openpyxl.styles import Alignment, Font, PatternFill
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'records'
    ws.append(TEMPLATE_COLS)
    head_font = Font(bold=True)
    head_fill = PatternFill('solid', fgColor='E8EEF5')
    for c in ws[1]:
        c.font = head_font
        c.fill = head_fill
        c.alignment = Alignment(vertical='center')
    for col, wd in zip('ABCDEFGHI', (13, 14, 14, 22, 10, 60, 24, 13, 13)):
        ws.column_dimensions[col].width = wd
    ws.freeze_panes = 'A2'
    for r in records or []:
        lat = lon = None
        if r.raw_lat.strip() or r.raw_lon.strip():
            lat, lon = _num_or_str(r.raw_lat), _num_or_str(r.raw_lon)
        elif r.raw.strip() and r.lat is not None:
            lat, lon = round(r.lat, 6), round(r.lon, 6)
        elif r.raw.strip():
            lat = r.raw  # 읽지 못한 좌표 원문은 위도 칸에 그대로 남김
        ws.append([r.family or None, r.genus or None, r.epithet or None, r.author or None, r.count,
                   r.label or None, r.locality or None, lat, lon])
    h = wb.create_sheet(tr('작성 방법'))
    h.append([tr('열'), tr('내용'), tr('예시')])
    for c in h[1]:
        c.font = head_font
        c.fill = head_fill
    for col, desc, ex in TEMPLATE_HELP:
        h.append([col, tr(desc), ex])
    h.append([])
    h.append(['', tr('· 첫 행의 열 제목은 바꾸지 마세요. 이 양식 그대로면 P-Tr가 열 지정 없이 바로 불러옵니다.')])
    h.append(['', tr('· 좌표는 행마다 위도·경도 → 라벨 순으로 값이 있는 칸을 씁니다.')])
    h.column_dimensions['A'].width = 18
    h.column_dimensions['B'].width = 80
    h.column_dimensions['C'].width = 40
    wb.save(path)


def _num_or_str(v):
    s = str(v).strip()
    try:
        return float(s)
    except ValueError:
        return s


# ---------- 열 자동 인식 ----------
KEYS = {
    'family': ['family', '과', '과명', 'fam.'],
    'genus': ['genus', '속', '속명', 'gen.'],
    'epithet': ['epithet', 'species epithet', 'specific epithet', 'specificepithet', '종소명', '소명'],
    'author': ['author', 'authors', 'authority', 'scientificnameauthorship', 'author year', '명명자',
               '저자', '기재자'],
    'count': ['count', 'counts', 'individualcount', 'individual count', 'specimens', 'no. of specimens',
              'number of specimens', 'n specimens', 'abundance', 'individuals', 'exs', 'exs.', 'ex.',
              '개체수', '개체 수', '개체', '수량', '마리수', '마리'],
    'species': ['species', 'taxon', 'taxa', 'scientific name', 'scientificname', 'name', '종', '종명',
                '학명', '분류군', 'sp', 'sp.'],
    'lat': ['lat', 'latitude', 'decimallatitude', 'y', '위도', 'lat.', 'n'],
    'lon': ['lon', 'lng', 'long', 'longitude', 'decimallongitude', 'x', '경도', 'long.', 'e'],
    'coord': ['coord', 'coords', 'coordinate', 'coordinates', 'gps', '좌표', 'latlon', 'lat/lon',
              'lat, lon', 'position', '위경도'],
    'label': ['label', 'labels', 'label data', '라벨', '라벨 정보', '채집 정보', '채집정보'],
    'locality': ['locality', 'locality name', 'site', 'location', 'place', '채집지', '장소', '지명',
                 '주소', '채집 장소', 'address'],
}


def _norm(h):
    return re.sub(r'\s+', ' ', str(h).strip().lower())


def detect_columns(headers):
    found = {k: '' for k in KEYS}
    hs = [_norm(h) for h in headers]
    used = set()
    # 1) 정확히 일치
    for key, names in KEYS.items():
        for h, orig in zip(hs, headers):
            if h in names and orig not in used:
                found[key] = orig
                used.add(orig)
                break
    # 2) 부분 일치 (구체적인 항목 먼저)
    for key in ('count', 'epithet', 'author', 'family', 'genus', 'lat', 'lon', 'coord', 'label', 'locality', 'species'):
        if found[key]:
            continue
        for h, orig in zip(hs, headers):
            if orig in used:
                continue
            if any(n in h for n in KEYS[key] if len(n) >= 3 or (len(n) >= 2 and not n.isascii())):
                found[key] = orig
                used.add(orig)
                break
    return found


def read_table(path):
    """엑셀/CSV -> (headers, rows[list of dict])"""
    low = path.lower()
    if low.endswith(('.xlsx', '.xlsm', '.xls')):
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        wb.close()
    else:
        raw = open(path, 'rb').read()
        for enc in ('utf-8-sig', 'cp949', 'utf-16', 'latin-1'):
            try:
                text = raw.decode(enc)
                break
            except UnicodeDecodeError:
                continue
        rows = _split_text(text)
    return _rows_to_dicts(rows)


def _split_text(text):
    sample = text[:5000]
    if '\t' in sample:
        delim = '\t'
    else:
        try:
            delim = csv.Sniffer().sniff(sample, delimiters=',;|').delimiter
        except csv.Error:
            delim = ','
    return list(csv.reader(io.StringIO(text), delimiter=delim))


def _rows_to_dicts(rows):
    rows = [r for r in rows if r and any(c not in (None, '') for c in r)]
    if not rows:
        return [], []
    headers = []
    for i, h in enumerate(rows[0]):
        h = '' if h is None else str(h).strip()
        h = h or f'열{i + 1}'
        while h in headers:
            h += '_'
        headers.append(h)
    out = []
    for r in rows[1:]:
        d = {}
        for i, h in enumerate(headers):
            v = r[i] if i < len(r) else ''
            d[h] = '' if v is None else v
        out.append(d)
    return headers, out


def build_records(rows, mapping):
    recs = []
    for row in rows:
        g = lambda k: str(row.get(mapping.get(k) or '', '') or '').strip()
        genus, epithet, author, full = g('genus'), g('epithet'), g('author'), g('species')
        if full:
            sg, se, sa = split_name(full)
            if genus and not full.startswith(genus):
                # 종 칸에 종소명만 들어 있는 경우 (속 칸이 따로 있음)
                epithet = epithet or full
            else:
                genus = genus or sg
                epithet = epithet or se
                author = author or sa
        r = Record().set_names(g('family'), genus, epithet, author)
        r.label = g('label') if mapping.get('label') else ''
        cnt = row.get(mapping['count']) if mapping.get('count') else None
        r.count = parse_count(cnt) if str(cnt or '').strip() else count_from_label(r.label)
        # 좌표: 행마다 위도·경도 → 좌표 칸 → 라벨 순으로, 값이 있는 칸을 쓴다 (reparse)
        lat = _cell(row.get(mapping['lat'])) if mapping.get('lat') else ''
        lon = _cell(row.get(mapping['lon'])) if mapping.get('lon') else ''
        if lat and lon:
            r.raw_lat, r.raw_lon = lat, lon
        elif mapping.get('coord') and g('coord'):
            r.raw = g('coord')
        r.locality = g('locality') or (_strip_coords(r.label) if r.label else '')
        if not (r.raw or r.raw_lat or r.raw_lon or r.label):
            if not (genus or epithet):
                continue  # 빈 행
            r.status = tr('오류: {e}', e=tr('좌표 없음'))
        recs.append(r.reparse() if (r.raw or r.raw_lat or r.raw_lon or r.label) else r)
    return recs


def _cell(v):
    if v is None:
        return ''
    if isinstance(v, float):
        return repr(v)
    return str(v).strip()


def _strip_coords(label):
    """라벨 문장에서 채집지 부분만: '1♀ (dried), Korea: …, 01.I.2026, 36°…' -> 'Korea: …'"""
    m = re.search(r'\d{1,3}\s*[°º˚]', label)
    s = label[:m.start()] if m else label
    c = re.search(r'(?:^|[\s,;])([A-Z][A-Za-z .\-]{1,40}):\s', s)  # 'Korea: ' 같은 나라 이름부터
    if c:
        s = s[c.start(1):]
    s = re.sub(r',?\s*\d{1,2}(?:\s*[-–]\s*\d{1,2})?\.\s*[IVXivx]+\.\s*\d{4}', '', s)  # 날짜 (01.I.2026)
    return s.strip(' ,;')


def looks_like_header(cells):
    """첫 줄이 열 제목처럼 보이는지 (알려진 제목이 있거나, 숫자·좌표가 하나도 없음)."""
    cells = [str(c).strip() for c in cells if str(c).strip()]
    if not cells:
        return False
    norm = {_norm(c) for c in cells}
    if any(n in norm for names in KEYS.values() for n in names if len(n) >= 2 or not n.isascii()):
        return True  # 알려진 열 제목이 정확히 있음
    return not any(re.search(r'\d', c) for c in cells)


def guess_columns(headers, rows):
    """열 제목이 없을 때 내용으로 열 역할 추측."""
    found = {k: '' for k in KEYS}
    texts = []
    for h in headers:
        vals = [str(r.get(h, '')).strip() for r in rows[:20]]
        vals = [v for v in vals if v]
        if not vals:
            continue
        nums = []
        for v in vals:
            try:
                nums.append(float(v))
            except ValueError:
                nums = None
                break
        if nums:
            if all(-90 <= x <= 90 for x in nums) and any(x != int(x) for x in nums) and not found['lat']:
                found['lat'] = h
            elif all(-180 <= x <= 180 for x in nums) and any(x != int(x) for x in nums) and not found['lon']:
                found['lon'] = h
            elif all(x == int(x) and x > 0 for x in nums) and not found['count']:
                found['count'] = h
            continue
        ok = 0
        for v in vals:
            try:
                parse_pair(v)
                ok += 1
            except CoordError:
                pass
        if ok >= max(1, len(vals) // 2):
            avg = sum(len(v) for v in vals) / len(vals)
            key = 'label' if avg > 45 else 'coord'
            if not found[key]:
                found[key] = h
        else:
            texts.append((h, vals))
    # 글자 열: '속 [종] [명명자]' 순서 추측
    if texts:
        h0, v0 = texts[0]
        single_cap = all(len(v.split()) == 1 and v[:1].isupper() for v in v0)
        if single_cap and len(texts) >= 2 and all(v[:1].islower() or v.lower().startswith(('sp', 'cf', 'aff'))
                                                  for v in texts[1][1]):
            found['genus'], found['species'] = h0, texts[1][0]
            rest = texts[2:]
            if rest and all(re.search(r'\d{4}|[A-Z]', v) for v in rest[0][1]):
                found['author'] = rest[0][0]
                rest = rest[1:]
        else:
            found['species'] = h0
            rest = texts[1:]
        if rest and not found['locality']:
            found['locality'] = rest[0][0]
    return found


def parse_pasted(text, header=None):
    """붙여넣기 텍스트 -> (headers, rows, header_used, guess)
    header: True/False = 첫 줄이 열 제목인지, None = 자동 판단."""
    rows = _split_text(text.strip('\r\n'))
    rows = [r for r in rows if any(str(c).strip() for c in r)]
    if not rows:
        return [], [], False, {}
    if header is None:
        header = looks_like_header(rows[0])
    if header:
        headers, dicts = _rows_to_dicts(rows)
        return headers, dicts, True, detect_columns(headers)
    n = max(len(r) for r in rows)
    headers = [f'열{i + 1}' for i in range(n)]
    headers, dicts = _rows_to_dicts([headers] + rows)
    return headers, dicts, False, guess_columns(headers, dicts)


# ---------- 저장 ----------
def save_project(path, records, styles, settings):
    with open(path, 'w', encoding='utf-8') as fp:
        json.dump({'version': 1, 'records': [asdict(r) for r in records], 'styles': styles,
                   'settings': settings}, fp, ensure_ascii=False, indent=1)


def load_project(path):
    with open(path, encoding='utf-8') as fp:
        d = json.load(fp)
    fields = set(Record.__dataclass_fields__)
    recs = [Record(**{k: v for k, v in r.items() if k in fields}).fill_names_from_species()
            for r in d.get('records', [])]
    for r in recs:  # 상태 문구를 현재 언어로 다시 만든다
        if r.raw or r.raw_lat or r.raw_lon or r.label:
            r.reparse()
    return recs, d.get('styles', {}), d.get('settings', {})


def export_points_csv(path, records):
    with open(path, 'w', encoding='utf-8-sig', newline='') as fp:
        w = csv.writer(fp)
        w.writerow(['family', 'genus', 'species', 'author', 'count', 'locality', 'original_coordinates', 'lat_dd',
                    'lon_dd', 'lat_dms', 'lon_dms', 'status'])
        for r in records:
            w.writerow([r.family, r.genus, r.epithet, r.author, r.count, r.locality, r.coord_text,
                        '' if r.lat is None else f'{r.lat:.6f}',
                        '' if r.lon is None else f'{r.lon:.6f}',
                        '' if r.lat is None else to_dms(r.lat, 'lat'),
                        '' if r.lon is None else to_dms(r.lon, 'lon'), r.status])
