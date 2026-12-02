"""도움말·HTML 템플릿 문자열."""

HELP_TEXT = """P-Tr · Points to Range 사용법

1. 데이터 넣기
 · 표준 입력 양식: [파일 → 빈 입력 양식(엑셀) 저장]으로 양식을 받아 채웁니다.
     Family | Genus | Subgenus | Species | Subspecies | Author | No. of specimens | label | Locality | Latitude | Longitude
   - 좌표는 행마다 Latitude·Longitude → label 순으로 값이 있는 칸을 씁니다.
   - No. of specimens가 비어 있으면 라벨 맨 앞(예: 2♂♂1♀)에서 개체 수를 읽고, 없으면 1입니다.
   - Locality가 비어 있으면 라벨에서 나라 이름(Korea:)부터 좌표 앞까지를 씁니다.
   이 양식 그대로면 [파일 불러오기]·[붙여넣기] 모두 열 지정 없이 바로 들어갑니다.
 · 양식과 다른 표도 불러올 수 있습니다. 이때는 열 지정 창에서 각 열이 어떤 항목인지 고릅니다
   (열 제목이 없으면 내용을 보고 추측).
 · [파일 → 엑셀로 내보내기]: 지금 기록을 같은 입력 양식으로 저장합니다. 엑셀에서 고친 뒤 다시 불러올 수 있습니다.
 · [파일 → CSV로 내보내기]: 같은 열의 CSV(UTF-8)로 저장합니다. 이것도 다시 불러올 수 있습니다.
 · 인식하는 좌표 형식
     35°48'58.4"N 129°20'59.5"E   /   35°48.973'N 129°20.99'E   /   35.8162, 129.3499
     N35.8162 E129.3499   /   35 48 58.4 N 129 20 59.5 E   /   북위 35도 48분 동경 129도 20분
   라벨 문장 전체를 넣어도 그 안의 좌표를 찾아 읽습니다.
 · 이름은 과·속·아속·종·아종·명명자 칸으로 나뉩니다. 학명이 한 칸에 있으면 자동으로 나눠 읽습니다
   (예: Exemplotrichis (Fictella) primus secundus Auctor, 2026 → 속 / 아속 / 종 / 아종 / 명명자).
   아속·아종 칸은 없어도 됩니다(예전 양식 그대로 읽힘). 아종이 다르면 기호도 따로 정합니다.
 · 표의 열 제목을 누르면 그 열 기준으로 정렬되고, 한 번 더 누르면 반대 순서가 됩니다.
 · 빨간 행 = 좌표를 읽지 못함, 노란 행 = 경고(예: 위도·경도 순서를 바꿔 읽음). 더블클릭해서 고칩니다.

2. 검토
 · 오른쪽 지도 화면은 내보내기 탭의 폭(cm)으로 출력했을 때와 같은 배치로, 창 크기에 맞게 축소/확대해 보여 줍니다
   (도구막대 오른쪽에 출력 크기와 화면 배율 표시). 회색 바탕 위의 흰 종이가 출력 범위입니다.
 · 지도 위쪽 도구막대의 돋보기(확대)·손(이동)·집(처음 화면)을 사용합니다.
 · 점을 클릭하면 해당 기록이 표에서 선택되고, 표에서 행을 고르면 지도에 분홍 원으로 표시됩니다.
 · 아래 상태줄 오른쪽에 마우스 위치의 좌표가 나옵니다.
 · 지도를 오른쪽 클릭하면 그 위치에 기록을 추가하거나(표에서 고른 종이 있으면 같은 종으로 미리 채우기) 좌표를 복사(DD · DMS · 엑셀 두 칸)할 수 있습니다.

3. 종 기호
 · 종을 골라 기호·크기·색·범례 이름을 바꿉니다. 목록 순서가 범례 순서입니다.
 · Ctrl·Shift+클릭(또는 Ctrl+A)으로 여러 종을 고르면 한 번에 편집합니다. 바꾼 항목만 고른 종 모두에 적용되고,
   종마다 값이 다른 항목은 빈칸·회색·줄무늬로 보입니다. [▲ 위로]·[▼ 아래로]도 고른 종을 묶어서 옮깁니다.
 · 위쪽 "범례 이름 구성"에서 속·아속·종·아종·명명자 중 범례에 넣을 항목을 고릅니다 (속 이름 줄이기: E. (F.) primus).
   한 종만 이름을 바꾸려면 "범례 이름"에 직접 입력하고, [자동]을 누르면 되돌아갑니다.
 · [이름순 (sp.는 아래로)]으로 범례 순서를 정리할 수 있습니다. sp.·cf.·aff. 등 미동정 이름은 따로 맨 아래에 모입니다.
   데이터 표에서 속·종 열을 눌러 정렬할 때도 같습니다.
 · 이탤릭 "자동(학명만)"은 sp., cf., aff., 숫자, 저자명·연도는 정체로 둡니다.

4. 지도 설정
 · 미리 정한 범위(세계, 동아시아, 유럽, 아메리카 등 큰 지역)나 직접 입력한 경위도 범위를 씁니다.
 · 지도 자료: 1:110m 세계 지도가 들어 있습니다. 좁은 범위를 자세히 그리려면 [파일 → 지도 자료 관리…]에서
   1:50m·1:10m를 인터넷에서 받거나, naturalearthdata.com에서 직접 받은 파일(zip·shp·geojson)로 추가합니다.
   1:10m은 나라 경계의 관점판(예: 대한민국 관점)을 고를 수 있습니다. 한 번 추가하면 이 컴퓨터에 남습니다.
 · [지도 정밀도] 자동: 범위와 출력 폭(축척)에 맞춰 1:110m·1:50m·1:10m 중에서 고릅니다. 알맞은 자료가 없으면
   지도 위에 노란 안내가 나옵니다. 직접 고정할 수도 있습니다.
 · 행정구역 경계·나라 강조: 나라 코드(KOR, JPN 등)를 쓰거나 [선택…]으로 고릅니다.
 · 지도 위 도구: 돋보기로 사각형을 끌면 확대(오른쪽 버튼으로 끌면 축소), 십자 화살표로 끌면 이동, [－ 축소]·[＋ 확대].
   놓는 순간 그 범위가 지도 범위가 되고, 출력 그림의 가로·세로 비율도 그에 맞게 바뀝니다.
   집 모양 = 처음 범위로, ← → = 이전·다음 범위.
 · 자주 쓰는 범위는 [범위 저장…]으로 이름을 붙여 저장하면 미리 정한 범위 목록 아래쪽에 ★로 나옵니다.
   선택한 저장 범위는 [삭제]로 지웁니다. 저장한 범위는 프로그램을 다시 켜도 남아 있습니다.
 · [점 크기 = 개체 수]를 켜면 개체 수에 따라 점 크기가 바뀝니다. 같은 좌표·묶인 기록은 개체 수를 합산하고,
   따로 크기 범례(값·단위·제목)를 붙입니다. 개체 수 칸이 비어 있으면 1로 셉니다.
   크기 스케일: 면적 ∝ 개체 수(정비례) · 제곱근 · 로그(적은 수끼리 차이가 잘 보임) · 자동(분포를 보고 고름).
   개체 수가 아주 많은 지점이 하나 끼어 있으면 로그나 제곱근을 쓰세요. 그림 설명에 쓴 스케일을 밝혀 두는 것이 좋습니다.
 · [같은 종의 가까운 기록을 하나로 묶기]를 켜면 반경(km) 안의 같은 종 기록이 기호 하나로 합쳐집니다.
   묶인 기호를 클릭하면 포함된 기록이 표에서 모두 선택됩니다.
 · [다른 종도 한 원으로 묶기]를 켜면 반경(km) 안의 여러 종이 원 하나로 합쳐지고, 종마다 채우기 색으로 조각이 나뉩니다
   (0 km = 좌표가 같을 때만). 점 크기 = 개체 수를 켜면 원 크기는 합친 개체 수, 조각은 개체 수 비율입니다.
 · [큰 점을 아래로]: 종이 달라도 큰 점을 먼저 그려 작은 점이 가려지지 않게 합니다. 끄면 범례 순서대로 그립니다.

5. 내보내기
 · 폭(cm)을 정하면 높이는 자동. [출력 미리보기]로 실제 배치를 확인한 뒤 저장합니다.
 · 형식마다 버튼이 따로 있습니다. SVG/PDF/EPS는 벡터, PNG/TIFF/JPEG는 지정한 dpi로 저장됩니다.
   해상도 아래에 PNG·TIFF·JPEG로 저장했을 때의 예상 픽셀 크기가 나옵니다 (폭 × dpi).
 · 프로젝트(.ptr)로 저장하면 데이터·기호·설정을 다시 열 수 있습니다.
 · 저장하지 않은 변경이 있으면 제목 앞에 *가 붙고, 닫거나 다른 프로젝트를 열 때 저장할지 묻습니다.
"""


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="__LANG__"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>__TITLE__</title>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>html,body,#map{height:100%;margin:0}
.leaflet-popup-content{font:13px/1.45 system-ui,sans-serif}
.sp{font-style:italic;font-weight:600}
.lg{background:#fff;padding:6px 9px;border-radius:4px;box-shadow:0 1px 4px rgba(0,0,0,.3);font:12px system-ui,sans-serif}
.lg i{display:inline-block;width:10px;height:10px;border-radius:50%;margin-right:6px;border:1px solid #222}
</style></head><body><div id="map"></div>
<script>
const D = __DATA__;
const map = L.map('map');
// 배경 지도: Esri 타일 (OpenStreetMap 공용 서버는 파일로 연 지도의 타일 요청을 막으므로 쓰지 않음)
const esri = (name, max) => L.tileLayer(
  'https://server.arcgisonline.com/ArcGIS/rest/services/' + name + '/MapServer/tile/{z}/{y}/{x}',
  {maxZoom: max, attribution: 'Tiles &copy; Esri'});
const street = esri('World_Street_Map', 19).addTo(map);
const topo = esri('World_Topo_Map', 19);
const sat = esri('World_Imagery', 19);
const groups = {}, overlay = {};
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
D.species.forEach(s => { groups[s.name] = L.featureGroup().addTo(map);
  overlay[`<span style="color:${s.color}">●</span> <i>${esc(s.label)}</i>`] = groups[s.name]; });
const col = Object.fromEntries(D.species.map(s => [s.name, s.color]));
const lab = Object.fromEntries(D.species.map(s => [s.name, s.label]));
const all = [];
D.points.forEach(p => {
  const m = L.circleMarker([p.lat, p.lon], {radius: 7, color: '#111', weight: 1, fillColor: col[p.sp] || '#333', fillOpacity: .9});
  m.bindPopup(`<div class="sp">${esc(lab[p.sp] || p.sp)}</div>${esc(p.loc)}${p.n > 1 ? ' · ' + p.n + '__NUNIT__' : ''}<br>${esc(p.dms)}<br>${p.lat.toFixed(5)}, ${p.lon.toFixed(5)}<br><span style="color:#777">__RAW__: ${esc(p.raw)}</span>`);
  m.addTo(groups[p.sp] || map); all.push([p.lat, p.lon]);
});
map.fitBounds(all, {padding: [40, 40], maxZoom: 10});
L.control.layers({'__STREET__': street, '__TOPO__': topo, '__SAT__': sat}, overlay, {collapsed: false}).addTo(map);
L.control.scale({imperial: false}).addTo(map);
</script></body></html>
"""


def html_template():
    from i18n import LANG
    en = LANG == 'en'
    t = HTML_TEMPLATE
    for k, ko, eng in (('__LANG__', 'ko', 'en'), ('__TITLE__', '분포 지도', 'Distribution map'),
                       ('__NUNIT__', '개체', ' specimens'), ('__RAW__', '원문', 'Original'),
                       ('__SAT__', '위성 (Esri)', 'Satellite (Esri)'), ('__TOPO__', '지형 (Esri)', 'Topographic (Esri)'),
                       ('__STREET__', '일반 지도 (Esri)', 'Street map (Esri)')):
        t = t.replace(k, eng if en else ko)
    return t


HELP_TEXT_EN = """P-Tr · Points to Range — How to use

1. Entering data
 · Standard input template: get it from [File → Save blank input template (Excel)] and fill it in.
     Family | Genus | Subgenus | Species | Subspecies | Author | No. of specimens | label | Locality | Latitude | Longitude
   - Coordinates are taken row by row from Latitude/Longitude, or from the label if those are empty.
   - If No. of specimens is empty, the count is read from the start of the label (e.g. 2♂♂1♀); otherwise 1.
   - If Locality is empty, the part of the label from the country name (Korea:) up to the coordinates is used.
   Files in this template load directly with [Open file] or [Paste], without assigning columns.
 · Other tables can be loaded too: assign what each column contains in the column assignment window
   (if there is no header row, the program guesses from the contents).
 · [File → Export to Excel]: saves the current records in the same input template. Edit in Excel and load again.
 · [File → Export to CSV]: the same columns as a CSV (UTF-8). It can also be loaded again.
 · Recognised coordinate formats
     35°48'58.4"N 129°20'59.5"E   /   35°48.973'N 129°20.99'E   /   35.8162, 129.3499
     N35.8162 E129.3499   /   35 48 58.4 N 129 20 59.5 E
   Coordinates are also found inside a whole label text.
 · Names are kept in Family / Genus / Subgenus / Species / Subspecies / Author columns. A full scientific name in
   one cell is split automatically (e.g. Exemplotrichis (Fictella) primus secundus Auctor, 2026 → genus / subgenus /
   species / subspecies / author). Subgenus and Subspecies columns are optional (older templates still load).
   Different subspecies get their own symbols.
 · Click a column header to sort by that column; click again to reverse the order.
 · Red row = coordinates could not be read, yellow row = warning (e.g. latitude/longitude swapped).
   Double-click a row to edit it.

2. Checking
 · The map on the right shows the figure exactly as it will be exported at the width (cm) set in the Export tab,
   scaled to fit the window (output size and screen scale are shown at the right of the toolbar).
   The white sheet on the grey background is the output area.
 · Use the toolbar above the map: magnifier (zoom), hand (pan), house (initial view).
 · Clicking a point selects its record in the table; selecting a row marks the point with a pink circle.
 · The coordinates under the mouse are shown at the bottom right.
 · Right-click the map to add a record at that spot (pre-filled with the species selected in the table, if any) or to copy its coordinates (DD, DMS, two Excel cells).

3. Species symbols
 · Select a species to change its symbol, size, colours and legend name. The list order is the legend order.
 · Select several species with Ctrl/Shift+click (or Ctrl+A) to edit them together. Only the items you change are
   applied to all of them; items that differ between species are shown blank, grey or striped.
   [▲ Up] / [▼ Down] move the whole selection.
 · "Legend name parts" at the top: choose genus / subgenus / species / subspecies / author for the legend
   (abbreviate genus: E. (F.) primus).
   To rename a single species, type its "Legend name"; [Auto] restores the automatic name.
 · [Sort by name (sp. last)] reorders the legend; sp., cf., aff. and other unidentified names form a separate
   block at the bottom. Sorting the data table by the genus or species column works the same way.
 · Italic "Auto (scientific names)" keeps sp., cf., aff., numbers, authors and years upright.

4. Map settings
 · Use a preset extent (World, East Asia, Europe, the Americas, … — large regions) or enter longitude/latitude limits.
 · Map data: a 1:110m world map is built in. To draw smaller areas in detail, open [File → Map data…] and
   download 1:50m and 1:10m, or add files you downloaded from naturalearthdata.com (zip, shp, geojson).
   For 1:10m you can choose a point-of-view edition of country borders. Added data stays on this computer.
 · [Map detail] Auto: 1:110m, 1:50m or 1:10m is chosen from the extent and output width (scale). A yellow notice
   appears when suitable data is missing. You can also fix the level.
 · Admin-1 boundaries and highlighted countries: type country codes (KOR, JPN, …) or use [Choose…].
 · Map tools: drag a rectangle with the magnifier to zoom in (right button: zoom out), drag with the cross arrows
   to pan, or use [－ Zoom out] / [＋ Zoom in]. The new view becomes the map extent at once, and the exported
   figure takes its width-to-height ratio. Home = first extent, ← → = previous/next extent.
 · [Save extent…] stores the current extent under a name; it appears with ★ at the bottom of the preset list.
   [Delete] removes the selected saved extent. Saved extents are kept after restart.
 · [Point size = number of specimens]: point size follows the number of specimens. Records at the same
   coordinates or merged records are summed, and a separate size legend (values, unit, title) is added.
   An empty specimen count counts as 1.
   Size scale: area ∝ specimens (proportional) · square root · log (small counts stay distinguishable) ·
   auto (chosen from the data). Use log or square root when one site has far more specimens than the rest,
   and state the scale in the figure caption.
 · [Merge nearby records of the same species]: records of one species within the radius (km) become one symbol.
   Clicking a merged symbol selects all its records in the table.
 · [Combine different species into one circle]: species within the radius (km) become one circle divided into
   slices in each species' fill colour (0 km = identical coordinates only). With point size = specimens, the
   circle size follows the combined count and the slices the share of specimens.
 · [Larger points below]: larger points are drawn first, across species, so smaller ones stay visible.
   When off, points are drawn in legend order.

5. Export
 · Set the width (cm); the height follows automatically. Check with [Output preview] and then save.
 · Each format has its own button. SVG/PDF/EPS are vector; PNG/TIFF/JPEG are saved at the chosen dpi.
   The expected pixel size for PNG, TIFF and JPEG is shown under the resolution (width × dpi).
 · Save a project (.ptr) to keep data, symbols and settings together.
 · Unsaved changes are marked with * in the title; you are asked to save when closing or opening another project.
"""
