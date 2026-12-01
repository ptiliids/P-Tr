"""좌표 문자열 파싱 (DMS / DM / DD, 표본 라벨 문장 속 좌표 추출 포함)."""
import re
import math

from i18n import tr

_NUM = r'\d{1,3}(?:\.\d+)?'
_MNUM = r'\d{1,2}(?:\.\d+)?'
_DEG = r'(?:°|º|˚|∘|deg|도)'
_MIN = r"(?:'|′|’|‘|`|´|min|분)"
_SEC = r'(?:"|″|”|“|\'\'|′′|’’|sec|초)'

# 도 기호가 있는 좌표 (DMS / DM / D°)
_DEG_RE = re.compile(
    r'(?<![A-Za-z])(?P<h1>[NSEW])?\s*'
    r'(?<![\d.])(?P<sign>[-−–]?)(?P<d>' + _NUM + r')\s*' + _DEG + r'\s*'
    r'(?:(?P<m>' + _MNUM + r')\s*(?:' + _MIN + r"(?!')" + r'|(?=\s*[NSEW](?![A-Za-z])))\s*)?'
    r'(?:(?P<s>' + _MNUM + r')\s*(?:' + _SEC + r'|(?=\s*[NSEW](?![A-Za-z])))\s*)?'
    r'(?P<h2>[NSEW](?![A-Za-z\d]))?'
)
# 도 기호 없이 반구 문자가 붙은 십진 좌표 (35.8162N / N35.8162)
_DEC_RE = re.compile(
    r'(?<![A-Za-z\d.])(?P<h1>[NSEW])?\s*(?P<v>\d{1,3}\.\d+)\s*(?P<h2>[NSEW](?![A-Za-z\d]))?'
)
_PLAIN_OK = re.compile(r'^[\s\d.,;:/+\-−–°º˚\'"′″NSEW]*$')


def _normalize(s):
    s = str(s).strip()
    for a, b in (('북위', 'N'), ('남위', 'S'), ('동경', 'E'), ('서경', 'W'),
                 ('Ｎ', 'N'), ('Ｅ', 'E'), ('，', ','), ('　', ' ')):
        s = s.replace(a, b)
    return s


class CoordError(ValueError):
    pass


def _dms(d, m=None, s=None):
    d = float(d)
    m = float(m) if m not in (None, '') else 0.0
    s = float(s) if s not in (None, '') else 0.0
    if m >= 60 or s >= 60:
        raise CoordError(tr('분/초 값이 60 이상입니다'))
    return d + m / 60 + s / 3600


def _hemi(match):
    h = match.group('h1') or match.group('h2')
    return h


def _apply(val, hemi, neg=False):
    if hemi in ('S', 'W') or neg:
        val = -val
    return val


def _assign(items):
    """items: [(value, hemisphere or None)] -> (lat, lon, warning)"""
    lat = lon = None
    warn = ''
    lettered = [(v, h) for v, h in items if h]
    if len(lettered) >= 2:
        for v, h in lettered:
            if h in 'NS' and lat is None:
                lat = v
            elif h in 'EW' and lon is None:
                lon = v
    if lat is None or lon is None:
        if len(items) < 2:
            raise CoordError(tr('위도·경도 두 값을 찾지 못했습니다'))
        lat, lon = items[0][0], items[1][0]
        if abs(lat) > 90 and abs(lon) <= 90:
            lat, lon = lon, lat
            warn = tr('위도·경도 순서를 바꿔 읽음')
    _check(lat, lon)
    return lat, lon, warn


def _check(lat, lon):
    if not (-90 <= lat <= 90):
        raise CoordError(tr('위도 범위 오류 ({v})', v=lat))
    if not (-180 <= lon <= 180):
        raise CoordError(tr('경도 범위 오류 ({v})', v=lon))


def parse_pair(text):
    """위도·경도가 함께 들어있는 문자열(라벨 전체도 가능) -> (lat, lon, warning)."""
    if text is None or (isinstance(text, float) and math.isnan(text)):
        raise CoordError(tr('빈 값'))
    s = _normalize(text)
    if not s:
        raise CoordError(tr('빈 값'))

    # 1) 도 기호가 있는 좌표
    items = []
    for m in _DEG_RE.finditer(s):
        v = _dms(m.group('d'), m.group('m'), m.group('s'))
        items.append((_apply(v, _hemi(m), bool(m.group('sign'))), _hemi(m)))
    if len(items) >= 2:
        return _assign(items)

    # 2) 순수 숫자 문자열 (35.81, 129.35 / 35 48 58.4 N 129 20 59.5 E 등)
    if _PLAIN_OK.match(s):
        toks = re.findall(r'[-−–]?\d+(?:\.\d+)?|[NSEW]', s)
        letters = [t for t in toks if t in 'NSEW']
        groups = []
        if letters:
            prefix = toks[0] in 'NSEW'
            cur = []
            for t in toks:
                if t in 'NSEW':
                    if prefix:
                        if cur:
                            groups.append(cur)
                        cur = [t]
                    else:
                        groups.append(cur + [t])
                        cur = []
                else:
                    cur.append(t)
            if prefix and cur:
                groups.append(cur)
        else:
            nums = toks
            if len(nums) in (2, 4, 6):
                half = len(nums) // 2
                groups = [nums[:half], nums[half:]]
        out = []
        for g in groups:
            h = next((t for t in g if t in 'NSEW'), None)
            nums = [t.replace('−', '-').replace('–', '-') for t in g if t not in 'NSEW']
            if not 1 <= len(nums) <= 3:
                continue
            neg = nums[0].startswith('-')
            v = _dms(nums[0].lstrip('-'), *(nums[1:] + [None] * (2 - len(nums[1:]))))
            out.append((_apply(v, h, neg), h))
        if len(out) >= 2:
            return _assign(out)

    # 3) 반구 문자가 붙은 십진 좌표 (문장 속)
    items = []
    for m in _DEC_RE.finditer(s):
        h = _hemi(m)
        if h:
            items.append((_apply(float(m.group('v')), h), h))
    if len(items) >= 2:
        return _assign(items)

    raise CoordError(tr('좌표 형식을 인식하지 못했습니다'))


def parse_single(value, axis='lat'):
    """위도 또는 경도 한 값 -> float."""
    if value is None:
        raise CoordError(tr('빈 값'))
    if isinstance(value, (int, float)):
        if isinstance(value, float) and math.isnan(value):
            raise CoordError(tr('빈 값'))
        v = float(value)
    else:
        s = _normalize(value)
        if not s:
            raise CoordError(tr('빈 값'))
        m = _DEG_RE.search(s)
        if m and m.group(0).strip():
            v = _apply(_dms(m.group('d'), m.group('m'), m.group('s')), _hemi(m), bool(m.group('sign')))
        else:
            toks = re.findall(r'[-−–]?\d+(?:\.\d+)?|[NSEW]', s)
            h = next((t for t in toks if t in 'NSEW'), None)
            nums = [t.replace('−', '-').replace('–', '-') for t in toks if t not in 'NSEW']
            if not 1 <= len(nums) <= 3:
                raise CoordError(tr('형식 인식 실패: {v}', v=value))
            neg = nums[0].startswith('-')
            v = _apply(_dms(nums[0].lstrip('-'), *(nums[1:] + [None] * (2 - len(nums[1:])))), h, neg)
    lim = 90 if axis == 'lat' else 180
    if not -lim <= v <= lim:
        raise CoordError(tr('위도 범위 오류 ({v})' if axis == 'lat' else '경도 범위 오류 ({v})', v=v))
    return v


def to_dms(v, axis):
    h = ('N' if v >= 0 else 'S') if axis == 'lat' else ('E' if v >= 0 else 'W')
    v = abs(v)
    d = int(v)
    mf = (v - d) * 60
    m = int(mf)
    s = round((mf - m) * 60, 1)
    if s >= 60:
        s -= 60; m += 1
    if m >= 60:
        m -= 60; d += 1
    return f"{d}°{m:02d}'{s:04.1f}\"{h}"
