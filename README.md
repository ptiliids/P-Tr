# P-Tr · Points to Range — v1.1.0

**P-Tr** is a desktop program for drawing species distribution maps from specimen coordinates.
It is written in Python (PySide6 + matplotlib) and exports publication-ready figures (SVG, PDF, EPS, PNG, TIFF, JPEG).

![Example map made with P-Tr](docs/screenshot.png)

*Example output (fictional taxa and records): point size by number of specimens, larger symbols drawn below,
species at the same site combined into one circle, subgenus and subspecies in the legend, open names (sp., cf.)
listed last. Open `samples/P-Tr_sample_EastAsia.ptr` to reproduce it.*

Like its companion tool [K-Pg](https://github.com/ptiliids/K-Pg) (Cretaceous–Paleogene), the name follows a
geological boundary (P–Tr, Permian–Triassic): find coordinates with K-Pg, draw the range with P-Tr.

## Download and run

- **Windows executables**: see [Releases](../../releases) — `P-Tr_v1.1.0_ko_kr.exe` (Korean) and
  `P-Tr_v1.1.0_en.exe` (English). No installation needed. The language can be switched later in
  *Help → 언어 / Language*.
- **From source** (Windows, macOS, Linux; Python 3.10+):
  ```
  pip install -r requirements.txt
  python app.py
  ```
- **Build the executables yourself** (Windows): run `build_exe.bat` → `dist\`.

## Map data

- A **1:110m world map** is built in, so maps of any region can be drawn right after download.
- For detailed maps, open **File → Map data…** and add **1:50m** and/or **1:10m** data:
  - **Download** (internet, once): from naturalearthdata.com (naciscdn.org); if that fails, from the
    [natural-earth-vector](https://github.com/nvkelso/natural-earth-vector) repository.
  - **From files** (offline): download the files yourself from
    [naturalearthdata.com](https://www.naturalearthdata.com/downloads/) and select them (zip as is, or .shp/.geojson).
    Required: *Admin 0 – Countries* (or a point-of-view edition) and *Coastline*.
    Optional: *Lakes*, *Admin 1 – States, provinces (boundary lines)*.
  - For 1:10m you can choose a **point-of-view edition** of country borders (e.g. South Korea, Japan, China, …).
    This affects how disputed areas are drawn.
- Added data is converted once into a compact cache on this computer
  (Windows: `%APPDATA%\P-Tr\naturalearth`), then used automatically.
- **Map detail = Auto** picks 1:110m, 1:50m or 1:10m from the map extent and the output width (map scale).
  A yellow notice appears if more detailed data would suit the map.
- Country borders are derived from the country polygons (shared edges), so they follow the chosen
  point-of-view edition. Coastlines come from the Natural Earth coastline layer.

## Features

- **Input**: Excel/CSV files or pasted tables. One template for everything:
  `Family | Genus | Subgenus | Species | Subspecies | Author | No. of specimens | label | Locality | Latitude | Longitude`
  (`samples/P-Tr_template.xlsx`; *Subgenus* and *Subspecies* may be left empty, and the older 9-column
  template still works). Other tables can be imported by assigning columns. A full scientific name pasted
  into one cell is split into genus, subgenus, species, subspecies and author.
- **Add records on the map**: right-click the map to add a record at that spot (optionally with the species
  selected in the table) or to copy its coordinates (DD, DMS, or two Excel cells).
- **Coordinates**: DD, DMS and DM in many notations (hemisphere before/after, spaces, colons, Korean
  북위/동경), including coordinates written inside specimen label text. Unreadable rows are marked red.
- **Specimen counts**: read from a column or from the start of a label (e.g. `3♂2♀`, `12 exs.`).
- **Symbols**: 12 marker shapes, fill/edge colours, hollow symbols, black-and-white and colour sets,
  legend order. Several species can be selected and edited together (only the changed items are applied).
  Sorting by name puts open names (*sp.*, *cf.*, *aff.* …) at the bottom.
- **Legend names**: choose genus / subgenus / species / subspecies / author, abbreviate genera (*A. sp.*), automatic italics
  for scientific names only.
- **Point size by number of specimens**: size scale *auto · area ∝ count · square root · log*, with a
  separate size legend (values, unit, title).
- **Merge nearby records** of the same species within a radius (km).
- **Overlapping species**: larger symbols are drawn below smaller ones, and records of different species
  within a radius can be combined into one pie-chart circle (one slice per species, proportional to the
  number of specimens when point size follows counts).
- **Map**: region presets (World, East/Southeast/South/West & Central Asia, Europe, Africa,
  North/Central/South America, Oceania) and your own saved extents; Plate Carrée or Mercator; coastlines,
  country borders, first-level administrative boundaries and highlighting for chosen countries, lakes,
  graticule ticks, scale bar and north arrow (optional outline/halo), legends.
- **WYSIWYG page view**: the screen shows exactly the exported layout; width in cm or inches.
  Zooming or panning on the map sets the extent directly (with zoom-in/out buttons and extent history).
- **Export**: one button per format — SVG (editable text), PDF, EPS, PNG, TIFF (LZW), JPEG — with the
  expected pixel size shown for raster formats; interactive HTML map (Esri basemaps); DD/DMS conversion
  table (CSV); records back to the input template as Excel or CSV.
- **Projects** (`.ptr`): data, symbols and settings in one file. The last-used settings are remembered.

## Related tool — K-Pg (Korea – Point georeferencer)

[K-Pg](https://github.com/ptiliids/K-Pg) finds the coordinates (DMS/DD), elevation and English address of
collecting localities in South Korea via the Kakao Map API, and its output can be loaded directly into P-Tr.
It is Korean-only and runs with each user's own (free) Kakao API key.
**P-Tr itself does not require K-Pg.**

## Files

| File | Contents |
|---|---|
| `app.py` | GUI (PySide6) |
| `mapdraw.py` | Map drawing (clipping, projection, ticks, scale bar, legends, choice of detail level) |
| `nedata.py` | Natural Earth data: reading (GeoJSON, Shapefile, zip), cache building, download |
| `datadialog.py` | *Map data* window and country picker |
| `coords.py` | Coordinate parsing |
| `records.py` | Excel/CSV reading, column detection, project files |
| `i18n.py`, `texts.py` | English translation, help text, HTML map template |
| `data/ne_110m.npz` | Built-in 1:110m world map (made with `tools/build_builtin_110m.py`) |
| `samples/` | Blank input template and example files with fictional records: `P-Tr_sample.xlsx` (coordinate and label formats), `P-Tr_sample_EastAsia.xlsx` / `.ptr` (the map above) |

## Development

P-Tr was designed, tested and directed by Taeyoung Jang. The source code was written with
**Claude Opus 5.5** (Anthropic), an AI model, in conversation with the author: the author set the
requirements and design, reviewed the program at each step and made all decisions; Claude wrote and
tested the code.

## Citation

If P-Tr helps your work, please cite it (see `CITATION.cff`):

> Jang, T. (2026) P-Tr · Points to Range, version 1.1.0 [computer software]. https://github.com/ptiliids/P-Tr

Map data: Natural Earth (public domain). Credit is appreciated, e.g. "Made with Natural Earth."

## License

MIT (see `LICENSE`). Third-party components and data: see `THIRD_PARTY_NOTICES.md`.

---

## 한국어 안내

P-Tr은 표본 좌표로 종 분포 지도를 그리는 데스크톱 프로그램입니다.

- **실행**: [Releases](../../releases)에서 `P-Tr_v1.1.0_ko_kr.exe`(한국어) 또는 `P-Tr_v1.1.0_en.exe`(영어)를 받아 실행.
  소스에서 실행하려면 `pip install -r requirements.txt` 후 `python app.py` (또는 `run.bat`).
- **지도 자료**: 1:110m 세계 지도가 들어 있어 바로 어느 지역이든 그릴 수 있습니다. 좁은 범위를 자세히 그리려면
  **파일 → 지도 자료 관리…**에서 1:50m·1:10m를 인터넷으로 받거나, naturalearthdata.com에서 직접 받은 파일
  (zip·shp·geojson)로 추가합니다. 1:10m은 나라 경계 관점판(대한민국 관점 등)을 고를 수 있습니다.
  **지도 정밀도 = 자동**이면 범위와 출력 폭(축척)에 맞춰 알맞은 자료를 씁니다.
- **입력 양식**: `samples/P-Tr_template.xlsx` (Family · Genus · Subgenus · Species · Subspecies · Author ·
  No. of specimens · label · Locality · Latitude · Longitude). 아속·아종은 비워 둬도 되고, 예전 9열 양식도 그대로
  읽습니다. 학명을 한 칸에 붙여넣어도 속·아속·종·아종·명명자로 나눕니다. 좌표는 DD·DMS·DM, 라벨 문장 속 좌표도 인식합니다.
- **예제**: 위 지도는 가상의 분류군·기록으로 만든 예시입니다. `samples/P-Tr_sample_EastAsia.ptr`를 열면 같은 지도를
  다시 그릴 수 있습니다 (`P-Tr_sample.xlsx`는 여러 좌표·라벨 표기 예시).
- **주요 기능**: 종별 기호·범례(속 이름 줄이기·이탤릭 자동, 여러 종 일괄 편집, 이름순 정렬 시 sp.·cf. 등은 아래로),
  개체 수에 따른 점 크기(자동·면적 비례·제곱근·로그), 반경 내 기록 묶기, 큰 점을 아래로 그리기,
  한 채집지의 여러 종을 종별 색 조각 원 하나로 묶기, 지도 우클릭으로 기록 추가·좌표 복사,
  큰 지역 범위와 범위 저장, 원하는 나라의 행정구역 경계·강조, 축척 막대·방위 외곽선, 화면 = 출력 배치,
  SVG·PDF·EPS·PNG·TIFF·JPEG·HTML 내보내기(래스터 예상 픽셀 크기 표시), 엑셀·CSV로 기록 내보내기.
- **관련 도구 — [K-Pg (Korea – Point georeferencer)](https://github.com/ptiliids/K-Pg)**: 카카오맵 API로 한국의
  채집지 좌표(도분초·DD)·고도·영문 주소를 찾는 프로그램으로, 결과를 P-Tr에 바로 불러올 수 있습니다.
  각자 무료로 발급받은 카카오 API 키로 씁니다. P-Tr은 K-Pg 없이도 사용할 수 있습니다.
- **제작**: Taeyoung Jang이 기능·설계를 정하고 매 단계 직접 써 보며 검토했고, 코드는 Anthropic의 AI 모델
  **Claude Opus 5.5**와 대화하며 작성했습니다.
