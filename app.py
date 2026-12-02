"""P-Tr · Points to Range — 좌표 기반 종 분포 지도 작성 프로그램 (동아시아)

실행: python app.py
"""
import html
import io
import json
import os
import sys

import matplotlib
matplotlib.use('QtAgg')
# 그림 저장용 백엔드는 matplotlib가 저장할 때 동적으로 불러와서 PyInstaller가 exe에 넣지 않는다.
# 여기서 직접 import해 두어야 exe에서도 SVG·PDF·EPS 저장이 된다.
import matplotlib.backends.backend_agg  # noqa: E402,F401  PNG·TIFF·JPEG
import matplotlib.backends.backend_svg  # noqa: E402,F401  SVG
import matplotlib.backends.backend_pdf  # noqa: E402,F401  PDF
import matplotlib.backends.backend_ps  # noqa: E402,F401  EPS
from matplotlib.figure import Figure
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg, NavigationToolbar2QT
from matplotlib import font_manager

from PySide6.QtCore import Qt, QTimer, QUrl, QItemSelectionModel, QSettings
from PySide6.QtGui import QAction, QActionGroup, QBrush, QColor, QCursor, QDesktopServices, QIcon, QKeySequence, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView, QApplication, QButtonGroup, QCheckBox, QColorDialog, QComboBox, QDialog,
    QDialogButtonBox, QDoubleSpinBox, QFileDialog, QFormLayout, QGridLayout, QGroupBox, QHBoxLayout,
    QHeaderView, QInputDialog, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox, QPlainTextEdit, QPushButton,
    QRadioButton, QScrollArea, QSizePolicy, QSpinBox, QSplitter, QTableWidget, QTableWidgetItem, QTabWidget, QTextBrowser,
    QVBoxLayout, QWidget,
)

import mapdraw
from mapdraw import MapData, PRESETS, MARKERS, MARKER_NAME, BW_SET, PALETTE
import records as R
from coords import to_dms
from texts import HELP_TEXT, HELP_TEXT_EN, html_template
import i18n
from i18n import tr
from datadialog import DataDialog, CountryDialog

APP_NAME = 'P-Tr'
APP_FULL_NAME = 'Points to Range'
PROJECT_EXT = '.ptr'

# ▼▼▼▼▼▼▼▼▼▼▼▼▼▼▼▼▼▼▼▼▼▼▼▼▼▼▼▼▼▼▼▼▼▼▼▼
# 오른쪽 아래에 표시할 제작자 정보 (빈칸이면 표시 안 함)
CREATOR_NAME = 'Taeyoung Jang'          # 이름 / 소속
CREATOR_EMAIL = 'ptiliids@gmail.com'    # 이메일 (빈칸이면 생략)
APP_VERSION = '1.1.0 (2.XII.2026)'
# ▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲▲

# 우하단 버전을 누르면 열리는 패치노트 (새 버전은 맨 위에 추가)
PATCH_NOTES = [
    ('1.1.0', '2.XII.2026', [
        '아속·아종 칸 추가: 입력 양식·표·기록 수정·열 지정·범례 이름 구성(아속·아종 표시 선택). 학명을 한 칸에 '
        '붙여넣어도 속·아속·종·아종·명명자로 나눔. 1.0 양식·프로젝트도 그대로 열림',
        '이름순 정렬에서 sp.·cf.·aff. 등 미동정 이름은 따로 아래쪽에 정렬',
        '큰 점을 아래로: 종이 달라도 큰 점을 먼저 그려 작은 점이 가려지지 않게 (범례 순서와 따로)',
        '다른 종도 한 원으로 묶기: 반경 안의 여러 종을 종별 색 조각으로 나눈 원 하나로 표시',
        '지도 우클릭 메뉴: 그 위치에 기록 추가(선택한 종 이름 미리 채우기 가능), 좌표 복사(DD·DMS·엑셀 두 칸)',
        'CSV로 내보내기 (입력 양식 형식, 다시 불러오기 가능)',
        '종 기호 일괄 편집: 종 목록에서 여러 종을 골라 기호·크기·색·테두리·이탤릭·표시를 한 번에 바꿈 (바꾼 항목만 적용). 위/아래 이동도 묶어서',
        '내보내기 탭 정리: 그림 형식별 버튼(SVG·PDF·EPS·PNG·TIFF·JPEG)과 데이터 내보내기 버튼을 3개씩 배치. 래스터 저장 시 예상 픽셀 크기 표시',
        '버그픽스: 언어 메뉴에서 두 언어가 함께 체크되던 문제',
    ]),
    ('1.0.0', '1.XII.2026', [
        '1.0.0 릴리즈',
    ]),
]


def patch_notes_html():
    out = [f"<h3 style='margin:4px 0 10px'>{APP_NAME} · {APP_FULL_NAME}</h3>"]
    for ver, date, items in PATCH_NOTES:
        out.append(f"<p style='margin:12px 0 4px'><b>v{ver}</b> "
                   f"<span style='color:#888'>({date})</span></p><ul style='margin-top:0'>")
        out += [f'<li>{tr(it)}</li>' for it in items]
        out.append('</ul>')
    return ''.join(out)
ITALIC_MODES = ['자동(학명만)', '전체', '정체']
DATA_COLS = [  # (키, 제목, 폭)
    ('family', '과', 80), ('genus', '속', 100), ('subgenus', '아속', 80), ('epithet', '종', 100),
    ('subspecies', '아종', 80), ('author', '명명자', 120),
    ('count', '개체 수', 76),
    ('raw', '좌표(원문)', 160), ('dd', '위도, 경도 (DD)', 135), ('loc', '채집지', 160), ('st', '상태', 80),
]


def natural_key(text):
    import re
    return [(0, int(t), '') if t.isdigit() else (1, 0, t.lower()) for t in re.split(r'(\d+)', text or '')]
AUTO_PRESET = '자동 (데이터 범위)'
HINT = 'color:#666'


# ──────────────────────────────────────────────────────────────
# 작은 위젯들
class Toolbar(NavigationToolbar2QT):
    """확대·이동하면 그 화면이 바로 지도 범위가 되도록 (출력 비율도 같이 바뀜).
    처음 범위·뒤로·앞으로는 지도 범위 기록을 따라간다."""
    toolitems = [t for t in NavigationToolbar2QT.toolitems
                 if t[0] in ('Home', 'Back', 'Forward', None, 'Pan', 'Zoom')]

    def __init__(self, canvas, parent, coordinates=False, owner=None):
        self.owner = owner
        super().__init__(canvas, parent, coordinates=coordinates)
        tips = {'home': tr('처음 범위로'), 'back': tr('이전 범위'), 'forward': tr('다음 범위'),
                'pan': tr('이동 (끌기) — 놓으면 그 범위로 다시 그림'),
                'zoom': tr('확대 (사각형으로 끌기, 오른쪽 버튼 = 축소) — 놓으면 그 범위로 다시 그림')}
        for k, t in tips.items():
            if k in self._actions:
                self._actions[k].setToolTip(t)

    def release_zoom(self, event):
        super().release_zoom(event)
        if self.owner:
            self.owner.nav_view_changed()

    def release_pan(self, event):
        super().release_pan(event)
        if self.owner:
            self.owner.nav_view_changed()

    def home(self, *args):
        if self.owner:
            self.owner.nav_home()

    def back(self, *args):
        if self.owner:
            self.owner.nav_back()

    def forward(self, *args):
        if self.owner:
            self.owner.nav_forward()

    def set_history_buttons(self):
        o = self.owner
        if o is None or not hasattr(o, 'ext_hist') or 'back' not in self._actions:
            return super().set_history_buttons()
        self._actions['back'].setEnabled(o.ext_pos > 0)
        self._actions['forward'].setEnabled(o.ext_pos < len(o.ext_hist) - 1)


class MapCanvas(FigureCanvasQTAgg):
    """창 크기가 바뀌면 출력 배율 맞춤을 다시 계산하도록 알려 주는 캔버스."""

    def __init__(self, fig, on_resize=None):
        super().__init__(fig)
        self.on_resize = on_resize

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self.on_resize:
            self.on_resize()


class ColorButton(QPushButton):
    """색 견본 버튼. 클릭하면 색 선택 창."""

    def __init__(self, color='#000000', on_change=None, parent=None):
        super().__init__(parent)
        self.on_change = on_change
        self.setFixedSize(46, 24)
        self.setCursor(Qt.PointingHandCursor)
        self.clicked.connect(self.choose)
        self.set_color(color, notify=False)

    def set_mixed(self):
        """여러 종을 골랐는데 색이 서로 다를 때: 줄무늬 견본."""
        self.setStyleSheet('QPushButton{background:qlineargradient(x1:0,y1:0,x2:1,y2:1,stop:0 #ffffff,'
                           'stop:0.45 #ffffff,stop:0.46 #9a9a9a,stop:0.54 #9a9a9a,stop:0.55 #ffffff,stop:1 #ffffff);'
                           'border:1px dashed #777; border-radius:6px}')
        self.setToolTip(tr('선택한 종마다 색이 다릅니다. 고르면 모두 같은 색이 됩니다.'))

    def set_color(self, c, notify=True):
        self.color = c
        self.setToolTip('')
        self.setStyleSheet(f'QPushButton{{background:{c}; border:1px solid #9a9a9a; border-radius:6px}}'
                           f'QPushButton:hover{{border:1px solid #444}}')
        if notify and self.on_change:
            self.on_change(c)

    def choose(self):
        c = QColorDialog.getColor(QColor(self.color), self.window(), tr('색 선택'))
        if c.isValid():
            self.set_color(c.name())


class Swatch(QPushButton):
    """빠른 색: 왼쪽 클릭 = 채움, 오른쪽 클릭 = 테두리"""

    def __init__(self, color, on_left, on_right):
        super().__init__()
        self.color, self.on_left, self.on_right = color, on_left, on_right
        self.setFixedSize(20, 20)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tr('클릭: 채움색 · 오른쪽 클릭: 테두리색'))
        self.setStyleSheet(f'QPushButton{{background:{color}; border:1px solid #888; border-radius:10px}}'
                           f'QPushButton:hover{{border:2px solid #333}}')

    def mousePressEvent(self, e):
        if e.button() == Qt.RightButton:
            self.on_right(self.color)
        else:
            self.on_left(self.color)


# ── 마우스 휠로 값이 바뀌지 않는 입력 칸 ──
# 설정 화면을 스크롤하다가 칸 위에서 휠을 굴려도 값이 바뀌지 않고 화면만 스크롤된다.
# 값은 클릭해서 목록을 열거나, 화살표를 누르거나, 직접 입력해서 바꾼다.
class ComboBox(QComboBox):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.setFocusPolicy(Qt.StrongFocus)

    def wheelEvent(self, e):
        e.ignore()  # 부모(스크롤 영역)로 넘긴다


class DoubleSpinBox(QDoubleSpinBox):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.setFocusPolicy(Qt.StrongFocus)

    def wheelEvent(self, e):
        e.ignore()


class SpinBox(QSpinBox):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.setFocusPolicy(Qt.StrongFocus)

    def wheelEvent(self, e):
        e.ignore()


def add_values(cb, values):
    """콤보박스: 화면에는 번역된 이름, 내부 값(data)은 원래 값."""
    for v in values:
        if isinstance(v, tuple):
            cb.addItem(tr(v[0]), v[1])
        else:
            cb.addItem(tr(v), v)


def cb_value(cb):
    d = cb.currentData()
    return d if d is not None else cb.currentText()


def cb_set(cb, v):
    i = cb.findData(v)
    if i >= 0:
        cb.setCurrentIndex(i)
    else:
        cb.setCurrentText(v)


def dspin(lo, hi, step, dec=2, width=80):
    s = DoubleSpinBox()
    s.setRange(lo, hi)
    s.setSingleStep(step)
    s.setDecimals(dec)
    s.setMinimumWidth(width)
    s.setKeyboardTracking(False)
    return s


def hint(text):
    lab = QLabel(text)
    lab.setStyleSheet(HINT)
    lab.setWordWrap(True)
    return lab


def ask_save_path(parent, title, filters, default_ext):
    path, flt = QFileDialog.getSaveFileName(parent, title, '', filters)
    if not path:
        return None
    if not os.path.splitext(path)[1]:
        import re
        m = re.search(r'\*(\.\w+)', flt or '')
        path += m.group(1) if m else default_ext
    return path


# ──────────────────────────────────────────────────────────────
# 마지막으로 쓴 지도 설정 (다음 실행 때 기본값으로)
def _settings_store():
    return QSettings('ptiliids', 'P-Tr')


LAST_KEY = 'last_settings_v1'   # 0.9(동아시아판)와 따로 기억


def load_last_settings():
    """저장된 마지막 설정 중 현재 버전에 있는 키·같은 종류의 값만 돌려준다."""
    if os.environ.get('PTR_FRESH'):  # 테스트용: 저장된 설정 무시
        return {}
    try:
        store = _settings_store()
        raw = store.value(LAST_KEY, '') or store.value('last_settings', '') or '{}'   # 처음엔 0.9 설정을 이어받음
        saved = json.loads(raw)
    except Exception:  # noqa: BLE001
        return {}
    out = {}
    for k, v in saved.items():
        d = mapdraw.DEFAULT_SETTINGS.get(k, KeyError)
        if d is KeyError:
            continue
        if isinstance(d, bool):
            ok = isinstance(v, bool)
        elif isinstance(d, (int, float)):
            ok = isinstance(v, (int, float)) and not isinstance(v, bool)
        elif isinstance(d, list):
            ok = isinstance(v, list) and len(v) == len(d) and all(isinstance(x, (int, float)) for x in v)
        else:
            ok = isinstance(v, type(d))
        if ok:
            out[k] = v
    return out


def save_last_settings(st):
    if os.environ.get('PTR_FRESH'):
        return
    try:
        _settings_store().setValue(LAST_KEY, json.dumps(st, ensure_ascii=False))
    except Exception:  # noqa: BLE001
        pass


USER_PRESET_PREFIX = 'user:'


def load_user_presets():
    """사용자가 저장한 지도 범위 [(이름, [경도최소, 경도최대, 위도최소, 위도최대]), …]"""
    try:
        items = json.loads(_settings_store().value('user_presets', '') or '[]')
    except Exception:  # noqa: BLE001
        return []
    out = []
    for it in items if isinstance(items, list) else []:
        try:
            name, ext = str(it[0]), [float(x) for x in it[1]]
        except Exception:  # noqa: BLE001
            continue
        if name and len(ext) == 4:
            out.append((name, ext))
    return out


def save_user_presets(items):
    _settings_store().setValue('user_presets', json.dumps([[n, e] for n, e in items], ensure_ascii=False))


def clear_last_settings():
    if os.environ.get('PTR_FRESH'):
        return
    _settings_store().remove(LAST_KEY)


# ──────────────────────────────────────────────────────────────
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.resize(1460, 900)
        self.md = MapData()
        self.records = []
        self.styles = {}
        self.st = dict(mapdraw.DEFAULT_SETTINGS)
        self.st.update(load_last_settings())
        mapdraw.normalize_settings(self.st)
        self.user_presets = load_user_presets()
        self._check_preset_exists()
        fonts = set(font_manager.get_font_names())
        self.fonts = sorted(fonts)
        if self.st['font'] not in fonts:
            self.st['font'] = next((f for f in ('Arial', 'Helvetica', 'Liberation Sans', 'DejaVu Sans')
                                    if f in fonts), 'DejaVu Sans')
        self.project_path = None
        self.dirty = False
        self._last_ext = None
        self.ax = None
        self.proj = None
        self.artists = {}
        self._hl = None
        self._sel_species = None
        self._sel_list = []
        self._loading = False
        self.binds = {}
        self.ext_hist, self.ext_pos, self._nav_applying = [], -1, False

        self.redraw_timer = QTimer(self)
        self.redraw_timer.setSingleShot(True)
        self.redraw_timer.setInterval(250)
        self.redraw_timer.timeout.connect(self.redraw)

        self._build_menu()
        self._build_ui()
        self.dirty = False
        self.update_title()
        QTimer.singleShot(50, self.redraw)

    # ================= UI =================
    def _build_menu(self):
        mb = self.menuBar()
        f = mb.addMenu(tr('파일'))

        def act(menu, text, fn, key=None):
            a = QAction(text, self)
            a.triggered.connect(fn)
            if key:
                a.setShortcut(QKeySequence(key))
            menu.addAction(a)
            return a

        act(f, tr('데이터 불러오기 (엑셀/CSV)…'), self.load_file, 'Ctrl+O')
        act(f, tr('붙여넣기로 입력…'), self.paste_dialog)
        act(f, tr('빈 입력 양식(엑셀) 저장…'), self.save_blank_template)
        act(f, tr('엑셀로 내보내기 (입력 양식 형식)…'), self.export_excel, 'Ctrl+E')
        act(f, tr('CSV로 내보내기 (입력 양식 형식)…'), self.export_template_csv)
        f.addSeparator()
        act(f, tr('프로젝트 열기…'), self.open_project)
        act(f, tr('프로젝트 저장'), self.save_project, 'Ctrl+S')
        act(f, tr('프로젝트 다른 이름으로 저장…'), lambda: self.save_project(True))
        f.addSeparator()
        act(f, tr('지도 자료 관리…'), self.manage_map_data)
        act(f, tr('설정을 기본값으로 되돌리기'), self.reset_settings)
        f.addSeparator()
        act(f, tr('종료'), self.close)
        h = mb.addMenu(tr('도움말'))
        act(h, tr('사용법'), self.show_help)
        lm = h.addMenu('언어 / Language')
        grp = QActionGroup(self)   # 하나만 선택되도록
        grp.setExclusive(True)
        for code, name in (('ko', '한국어'), ('en', 'English')):
            a = QAction(name, self)
            a.setCheckable(True)
            a.setChecked(i18n.LANG == code)
            a.triggered.connect(lambda _=False, c=code: self.change_language(c))
            grp.addAction(a)
            lm.addAction(a)
        act(h, tr('패치노트'), self.show_patch_notes)
        act(h, tr('정보'), lambda: QMessageBox.information(
            self, APP_NAME, f'{APP_NAME} · {APP_FULL_NAME}\nv{APP_VERSION}\n' +
            tr('제작: {name} ({email})\n코드 작성: Claude Opus 5.5 (Anthropic)와 함께\n\n지도 자료: {src}',
               name=CREATOR_NAME, email=CREATOR_EMAIL,
               src=self.map_sources())))

    def _build_ui(self):
        split = QSplitter(Qt.Horizontal)
        self.setCentralWidget(split)

        self.tabs = QTabWidget()
        self.tabs.setMinimumWidth(470)
        self.tabs.addTab(self._build_data_tab(), tr('데이터'))
        self.tabs.addTab(self._build_species_tab(), tr('종 기호'))
        self.tabs.addTab(self._build_map_tab(), tr('지도 설정'))
        self.tabs.addTab(self._build_out_tab(), tr('내보내기'))
        split.addWidget(self.tabs)

        right = QWidget()
        rl = QVBoxLayout(right)
        rl.setContentsMargins(4, 0, 0, 0)
        self.fig = Figure(figsize=(8, 7), dpi=100)
        self.canvas = MapCanvas(self.fig, on_resize=lambda: self.redraw_timer.start())
        self.toolbar = Toolbar(self.canvas, right, coordinates=False, owner=self)
        self.toolbar.addSeparator()
        a = self.toolbar.addAction(tr('－ 축소'), lambda: self.zoom_by(1.6))
        a.setToolTip(tr('지도 범위를 넓게 (축소)'))
        a = self.toolbar.addAction(tr('＋ 확대'), lambda: self.zoom_by(1 / 1.6))
        a.setToolTip(tr('지도 범위를 좁게 (확대)'))
        spacer = QWidget()
        spacer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.toolbar.addWidget(spacer)
        self.page_lab = QLabel('')
        self.page_lab.setStyleSheet('color:#555')
        self.page_lab.setToolTip(tr('화면은 실제 출력(내보내기 탭의 폭)과 같은 배치로 축소/확대해 보여 줍니다'))
        self.toolbar.addWidget(self.page_lab)
        rl.addWidget(self.toolbar)
        self.notice = QWidget()
        nl = QHBoxLayout(self.notice)
        nl.setContentsMargins(8, 3, 8, 3)
        self.notice.setStyleSheet('background:#fff4d6; border-radius:6px;')
        self.notice_lab = QLabel('')
        self.notice_lab.setWordWrap(True)
        nl.addWidget(self.notice_lab, 1)
        b = QPushButton(tr('지도 자료 관리…'))
        b.clicked.connect(self.manage_map_data)
        nl.addWidget(b)
        b = QPushButton('✕')
        b.setFixedWidth(28)
        b.setToolTip(tr('이번 실행 동안 숨기기'))
        b.clicked.connect(self.hide_notice)
        nl.addWidget(b)
        self.notice.setVisible(False)
        self._notice_hidden = False
        rl.addWidget(self.notice)
        rl.addWidget(self.canvas, 1)
        split.addWidget(right)
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 1)
        split.setSizes([560, 900])

        sb = self.statusBar()
        self.status_lab = QLabel(tr('엑셀/CSV를 불러오거나 붙여넣기로 좌표를 입력하세요.'))
        self.coord_lab = QLabel('')
        self.coord_lab.setMinimumWidth(330)
        sb.addWidget(self.status_lab, 1)
        sb.addPermanentWidget(self.coord_lab)
        if CREATOR_NAME or CREATOR_EMAIL:
            info = (f"<a href='patchnotes' style='color:#666'>v{APP_VERSION}</a>"
                    + tr('  ·  제작: {name}', name=html.escape(CREATOR_NAME)))
            if CREATOR_EMAIL:
                e = html.escape(CREATOR_EMAIL)
                info += f"  ·  <a href='mailto:{e}'>{e}</a>"
            credit = QLabel(info)
            credit.setTextFormat(Qt.RichText)
            credit.setOpenExternalLinks(False)
            credit.linkActivated.connect(self.on_credit_link)
            credit.setToolTip(tr('버전을 누르면 패치노트가 열립니다'))
            credit.setStyleSheet('color:#666; padding-right:6px')
            sb.addPermanentWidget(credit)
        self.canvas.mpl_connect('pick_event', self.on_pick)
        self.canvas.mpl_connect('motion_notify_event', self.on_motion)
        self.canvas.mpl_connect('button_press_event', self.on_map_press)
        self.canvas.mpl_connect('button_release_event', self.on_map_release)
        self._rpress = None

    def on_credit_link(self, href):
        if href == 'patchnotes':
            self.show_patch_notes()
        else:
            QDesktopServices.openUrl(QUrl(href))

    def show_patch_notes(self):
        dlg = QDialog(self)
        dlg.setWindowTitle(tr('{app} 패치노트', app=APP_NAME))
        dlg.resize(480, 520)
        tb = QTextBrowser(dlg)
        tb.setHtml(patch_notes_html())
        btns = QDialogButtonBox(QDialogButtonBox.Close)
        btns.button(QDialogButtonBox.Close).setText(tr('닫기'))
        btns.rejected.connect(dlg.reject)
        lay = QVBoxLayout(dlg)
        lay.addWidget(tb)
        lay.addWidget(btns)
        dlg.exec()

    def set_status(self, t):
        self.status_lab.setText(t)

    # ---------- 데이터 탭 ----------
    def _build_data_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        bar = QHBoxLayout()
        for txt, fn in (('파일 불러오기', self.load_file), ('붙여넣기', self.paste_dialog),
                        ('행 추가', self.add_row), ('선택 삭제', self.delete_rows),
                        ('포함/제외', self.toggle_include), ('모두 지우기', self.clear_all)):
            b = QPushButton(tr(txt))
            b.clicked.connect(fn)
            bar.addWidget(b)
        lay.addLayout(bar)
        t = QTableWidget(0, len(DATA_COLS))
        t.setHorizontalHeaderLabels([tr(c[1]) for c in DATA_COLS])
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setSelectionMode(QAbstractItemView.ExtendedSelection)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.verticalHeader().setDefaultSectionSize(24)
        hh = t.horizontalHeader()
        hh.setStretchLastSection(True)
        hh.setSectionsClickable(True)
        hh.setSortIndicatorShown(False)
        hh.sectionClicked.connect(self.sort_records)
        for i, (_, _, wd) in enumerate(DATA_COLS):
            t.setColumnWidth(i, wd)
        t.setWordWrap(False)
        self._sort = (None, True)
        t.cellDoubleClicked.connect(lambda r, c: self.edit_row())
        t.itemSelectionChanged.connect(self.on_table_select)
        self.table = t
        lay.addWidget(t, 1)
        self.summary = QLabel('')
        lay.addWidget(self.summary)
        lay.addWidget(hint(tr('입력 양식: 파일 → 빈 입력 양식(엑셀) 저장 · 지금 기록을 양식으로: 파일 → 엑셀로 내보내기')))
        lay.addWidget(hint(tr('열 제목 클릭: 정렬(다시 누르면 반대로) · 더블클릭: 수정 · 지도 위 점 클릭: 해당 행 선택 · '
                           '빨강: 좌표 오류, 노랑: 경고 · Delete 키: 삭제')))
        return w

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Delete and self.table.hasFocus():
            self.delete_rows()
        else:
            super().keyPressEvent(e)

    def refresh_table(self):
        t = self.table
        t.blockSignals(True)
        t.setRowCount(len(self.records))
        for i, r in enumerate(self.records):
            st = r.status or (tr('제외') if not r.include else 'OK')
            if not r.include and r.status:
                st = tr('제외') + ' · ' + st
            bg = None
            if r.is_error:
                bg = QColor('#ffd6d6')
            elif r.status:
                bg = QColor('#fff3c4')
            vals = {'family': r.family, 'genus': r.genus, 'subgenus': r.subgenus, 'epithet': r.epithet,
                    'subspecies': r.subspecies, 'author': r.author, 'count': str(r.count), 'raw': r.coord_text, 'dd': r.dd(), 'loc': r.locality, 'st': st}
            for c, (key, _, _) in enumerate(DATA_COLS):
                v = vals[key]
                it = QTableWidgetItem(v)
                if bg is not None:
                    it.setBackground(QBrush(bg))
                if not r.include:
                    it.setForeground(QBrush(QColor('#999999')))
                elif key in ('genus', 'subgenus', 'epithet', 'subspecies'):
                    f = it.font()
                    f.setItalic(True)
                    it.setFont(f)
                if key in ('raw', 'loc', 'author'):
                    it.setToolTip(v)
                if key == 'count':
                    it.setTextAlignment(Qt.AlignRight | Qt.AlignVCenter)
                t.setItem(i, c, it)
        t.blockSignals(False)
        for c, (key, _, _) in enumerate(DATA_COLS):   # 아속·아종은 값이 있을 때만 보이기
            if key in ('subgenus', 'subspecies'):
                t.setColumnHidden(c, not any(getattr(r, key) for r in self.records))
        n_err = sum(1 for r in self.records if r.lat is None)
        n_sp = len({r.species for r in self.records})
        self.summary.setText(tr('기록 {n}건 · 종 {sp} · 좌표 오류 {err}건 · 제외 {ex}건', n=len(self.records),
                                sp=n_sp, err=n_err, ex=sum(1 for r in self.records if not r.include)))

    def sort_records(self, col):
        key = DATA_COLS[col][0]
        prev, asc = self._sort
        asc = not asc if prev == key else True
        self._sort = (key, asc)
        name_cols = ('family', 'genus', 'subgenus', 'epithet', 'subspecies')

        def names(r):
            return (natural_key(r.family), natural_key(r.genus), natural_key(r.epithet), natural_key(r.subspecies))

        def k(r):
            """(묶음, 정렬 키) — 묶음 0: 일반, 1: 미동정(sp. 등, 이름순일 때), 2: 빈 칸. 내림차순도 묶음 순서는 그대로"""
            if key == 'dd':
                return (0 if r.lat is not None else 2, (r.lat or 0, r.lon or 0))
            if key == 'count':
                return (0, (r.count,) + names(r))
            if key == 'st':
                return (0, (not r.is_error, not r.status, r.include is False, r.status))
            base = {'family': r.family, 'genus': r.genus, 'subgenus': r.subgenus, 'epithet': r.epithet,
                    'subspecies': r.subspecies, 'author': r.author, 'raw': r.coord_text, 'loc': r.locality}[key]
            if base == '' and key not in ('genus', 'epithet'):
                grp = 2
            elif key in name_cols and R.is_open_name(r.epithet):
                return (1, names(r)[1:])   # sp. · cf. · aff. 등은 따로 아래쪽에 (속·종 순)
            else:
                grp = 0
            # 같은 값이면 과·속·종·아종 순으로
            return (grp, (natural_key(base),) + names(r))
        out = []
        for grp in (0, 1, 2):
            part = sorted((r for r in self.records if k(r)[0] == grp), key=lambda r: k(r)[1], reverse=not asc)
            out += part
        self.records = out
        hh = self.table.horizontalHeader()
        hh.setSortIndicatorShown(True)
        hh.setSortIndicator(col, Qt.AscendingOrder if asc else Qt.DescendingOrder)
        self.table.clearSelection()
        self.data_changed()
        self.set_status(tr('"{col}" 기준 오름차순 정렬' if asc else '"{col}" 기준 내림차순 정렬',
                           col=tr(DATA_COLS[col][1])))

    def selected_rows(self):
        return sorted({i.row() for i in self.table.selectionModel().selectedRows()})

    def select_rows(self, rows):
        sm = self.table.selectionModel()
        self.table.blockSignals(True)
        sm.clearSelection()
        for r in rows:
            sm.select(self.table.model().index(r, 0),
                      QItemSelectionModel.Select | QItemSelectionModel.Rows)
        self.table.blockSignals(False)
        if rows:
            self.table.scrollToItem(self.table.item(rows[0], 0))
        self.on_table_select()

    def data_changed(self):
        self.sync_styles()
        self.refresh_table()
        self.refresh_species()
        self.schedule_redraw()

    # ---------- 종 탭 ----------
    def _build_species_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        top = QHBoxLayout()
        t = QTableWidget(0, 4)
        t.setHorizontalHeaderLabels([tr('기호'), tr('종 (범례 이름)'), tr('점'), tr('표시')])
        t.setSelectionBehavior(QAbstractItemView.SelectRows)
        t.setSelectionMode(QAbstractItemView.ExtendedSelection)   # Ctrl·Shift로 여러 종
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        t.verticalHeader().setVisible(False)
        t.verticalHeader().setDefaultSectionSize(26)
        hh = t.horizontalHeader()
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        for c, wd in ((0, 50), (2, 45), (3, 50)):
            t.setColumnWidth(c, wd)
        t.itemSelectionChanged.connect(self.on_sp_select)
        self.sp_table = t
        lab = QGroupBox(tr('범례 이름 구성 (모든 종)'))
        ll = QHBoxLayout(lab)
        for key, txt in (('label_genus', '속'), ('label_subgenus', '아속'), ('label_epithet', '종'),
                         ('label_subspecies', '아종'), ('label_author', '명명자'),
                         ('label_abbrev', '속 이름 줄이기 (A.)')):
            ll.addWidget(self.bind(key, QCheckBox(tr(txt))))
        ll.addStretch(1)
        lay.addWidget(lab)
        top.addWidget(t, 1)
        bb = QVBoxLayout()
        for txt, fn in (('▲ 위로', lambda: self.move_species(-1)), ('▼ 아래로', lambda: self.move_species(1)),
                        ('이름순 (sp.는 아래로)', self.sort_species), (None, None), ('흑백 기호 세트', lambda: self.apply_set('bw')),
                        ('컬러 기호 세트', lambda: self.apply_set('color')), ('모두 같은 크기', self.same_size)):
            if txt is None:
                bb.addSpacing(10)
                continue
            b = QPushButton(tr(txt))
            b.clicked.connect(fn)
            bb.addWidget(b)
        bb.addStretch(1)
        top.addLayout(bb)
        lay.addLayout(top, 1)

        g = QGroupBox(tr('선택한 종의 기호'))
        form = QGridLayout(g)
        form.setHorizontalSpacing(8)
        self.e_label = QLineEdit()
        self.e_italic = ComboBox()
        add_values(self.e_italic, ITALIC_MODES)
        self.e_marker = ComboBox()
        add_values(self.e_marker, MARKERS)
        self.e_size = dspin(1, 20, 0.5, 1)
        self.e_fill = ColorButton('#000000', lambda c: self.style_changed('fill'))
        self.e_hollow = QCheckBox(tr('속 빈 기호(투명)'))
        self.e_edge = ColorButton('#000000', lambda c: self.style_changed('edge'))
        self.e_edge_lw = dspin(0, 3, 0.1, 1)
        self.e_visible = QCheckBox(tr('지도에 표시'))
        self.e_label.setPlaceholderText(tr('비워 두면 위의 "범례 이름 구성"을 따릅니다'))
        self.e_label_auto = QPushButton(tr('자동'))
        self.e_label_auto.setToolTip(tr('직접 고친 이름을 지우고 속·종·명명자 조합으로 되돌리기'))
        self.e_label_auto.clicked.connect(self.reset_label)
        form.addWidget(QLabel(tr('범례 이름')), 0, 0)
        form.addWidget(self.e_label, 0, 1, 1, 2)
        form.addWidget(self.e_label_auto, 0, 3)
        form.addWidget(QLabel(tr('이탤릭')), 1, 0)
        form.addWidget(self.e_italic, 1, 1)
        form.addWidget(QLabel(tr('기호')), 2, 0)
        form.addWidget(self.e_marker, 2, 1)
        form.addWidget(QLabel(tr('크기(pt)')), 2, 2, Qt.AlignRight)
        form.addWidget(self.e_size, 2, 3)
        form.addWidget(QLabel(tr('채움색')), 3, 0)
        row = QHBoxLayout()
        row.addWidget(self.e_fill)
        row.addSpacing(8)
        row.addWidget(self.e_hollow)
        row.addStretch(1)
        form.addLayout(row, 3, 1, 1, 3)
        form.addWidget(QLabel(tr('테두리색')), 4, 0)
        form.addWidget(self.e_edge, 4, 1)
        form.addWidget(QLabel(tr('테두리(pt)')), 4, 2, Qt.AlignRight)
        form.addWidget(self.e_edge_lw, 4, 3)
        form.addWidget(self.e_visible, 5, 1, 1, 3)
        pal = QHBoxLayout()
        pal.addWidget(QLabel(tr('빠른 색')))
        for c in PALETTE:
            pal.addWidget(Swatch(c, lambda c: self.set_color('fill', c), lambda c: self.set_color('edge', c)))
        pal.addStretch(1)
        form.addLayout(pal, 6, 0, 1, 4)
        form.setColumnStretch(1, 1)
        self.e_label.textEdited.connect(lambda *_: self.style_changed('label'))
        self.e_italic.currentIndexChanged.connect(lambda *_: self.style_changed('italic'))
        self.e_marker.currentIndexChanged.connect(lambda *_: self.style_changed('marker'))
        self.e_size.valueChanged.connect(lambda *_: self.style_changed('size'))
        self.e_hollow.stateChanged.connect(lambda *_: self.style_changed('hollow'))
        self.e_edge_lw.valueChanged.connect(lambda *_: self.style_changed('edge_lw'))
        self.e_visible.stateChanged.connect(lambda *_: self.style_changed('visible'))
        for cbx in (self.e_hollow, self.e_visible):     # '섞임' 표시에서 누르면 켜짐/꺼짐 두 상태로만
            cbx.clicked.connect(lambda *_, b=cbx: b.setTristate(False))
        g.setEnabled(False)
        self.sp_editor = g
        self.sp_editor_title = tr('선택한 종의 기호')
        lay.addWidget(g)
        lay.addWidget(hint(tr('목록 순서 = 범례 순서. 아래쪽 종이 지도에서 위에 그려집니다. '
                           '빠른 색: 클릭 = 채움, 오른쪽 클릭 = 테두리')))
        lay.addWidget(hint(tr('Ctrl·Shift+클릭(또는 Ctrl+A)으로 여러 종을 고르면 바꾼 항목만 고른 종 모두에 적용됩니다. '
                           '종마다 값이 다른 항목은 빈칸·회색·줄무늬로 보입니다.')))
        return w

    def sync_styles(self):
        present = list(dict.fromkeys(r.species for r in self.records))
        for sp in list(self.styles):
            if sp not in present:
                del self.styles[sp]
        n = len(self.styles)
        for sp in present:
            if sp not in self.styles:
                mk, filled = BW_SET[n % len(BW_SET)]
                self.styles[sp] = dict(marker=mk, fill='#000000' if filled else '#ffffff', edge='#000000',
                                       size=5.0, edge_lw=0.6, hollow=False, label='', custom_label=False,
                                       italic=ITALIC_MODES[0], visible=True, order=n)
                n += 1
        for i, (sp, s) in enumerate(sorted(self.styles.items(), key=lambda kv: kv[1]['order'])):
            s['order'] = i
        self.apply_label_parts()

    def species_names(self):
        """종 키 -> {family, genus, subgenus, epithet, subspecies, author}. 빈 칸은 처음 나오는 값으로 채움."""
        out = {}
        for r in self.records:
            d = out.setdefault(r.species, dict.fromkeys(
                ('family', 'genus', 'subgenus', 'epithet', 'subspecies', 'author'), ''))
            for f in d:
                if not d[f]:
                    d[f] = getattr(r, f) or ''
        return out

    def apply_label_parts(self):
        """범례 이름 구성(속·아속·종·아종·명명자) 설정을 각 종 스타일의 sci/author_label에 반영."""
        names = self.species_names()
        st = self.st
        empty = dict.fromkeys(('family', 'genus', 'subgenus', 'epithet', 'subspecies', 'author'), '')
        for sp, s in self.styles.items():
            n = names.get(sp, empty)
            g, sg, ep = n['genus'], n['subgenus'], n['epithet']
            abbrev = st.get('label_abbrev') and g and st.get('label_epithet') and ep
            parts = []
            if st.get('label_genus', True) and g:
                parts.append(g[0] + '.' if abbrev else g)
            if st.get('label_subgenus') and sg:
                parts.append(f'({sg[0]}.)' if abbrev else f'({sg})')
            if st.get('label_epithet', True) and ep:
                parts.append(ep)
            if st.get('label_subspecies', True) and n['subspecies'] and st.get('label_epithet', True):
                parts.append(n['subspecies'])
            s['sci'] = ' '.join(parts)
            s['author_label'] = n['author'] if st.get('label_author') else ''
            if not s['sci'] and not s['author_label']:
                s['sci'] = sp

    @staticmethod
    def display_label(sp, s):
        if s.get('custom_label'):
            return s.get('label') or sp
        return f"{s.get('sci', sp)} {s.get('author_label', '')}".strip() or sp

    def sort_species(self):
        """이름순(과·속·종·아종). sp.·cf.·aff. 등 미동정 이름은 따로 맨 아래에 같은 순서로."""
        names = self.species_names()
        empty = dict.fromkeys(('family', 'genus', 'subgenus', 'epithet', 'subspecies', 'author'), '')

        def k(sp):
            n = names.get(sp, empty)
            return (R.is_open_name(n['epithet']), n['family'] == '', natural_key(n['family']), n['genus'] == '',
                    natural_key(n['genus']), natural_key(n['epithet']), natural_key(n['subspecies']))
        order = sorted(self.styles, key=k)
        for i, sp in enumerate(order):
            self.styles[sp]['order'] = i
        self.refresh_species()
        self.schedule_redraw()

    def reset_label(self):
        sel = [sp for sp in self.selected_species() if sp in self.styles]
        if sel:
            for sp in sel:
                self.styles[sp]['custom_label'] = False
                self.styles[sp]['label'] = ''
            self.on_sp_select()
            self.refresh_species()
            self.schedule_redraw()

    def species_order(self):
        return [k for k, _ in sorted(self.styles.items(), key=lambda kv: kv[1]['order'])]

    def refresh_species(self):
        sel = self._sel_species
        sel_all = [sp for sp in (self._sel_list or ([sel] if sel else []))]
        cnt = {}
        for r in self.records:
            if r.lat is not None and r.include:
                cnt[r.species] = cnt.get(r.species, 0) + 1
        t = self.sp_table
        t.blockSignals(True)
        order = self.species_order()
        t.setRowCount(len(order))
        for i, sp in enumerate(order):
            s = self.styles[sp]
            sym = MARKER_NAME.get(s['marker'], s['marker']).split()[0]
            if s.get('hollow') or s['fill'].lower() in ('#ffffff', 'white'):
                sym = {'●': '○', '■': '□', '▲': '△', '▼': '▽', '◆': '◇', '★': '☆'}.get(sym, sym)
            name = self.display_label(sp, s) + (' ✎' if s.get('custom_label') else '')
            vals = (sym, name, str(cnt.get(sp, 0)), tr('예') if s.get('visible', True) else tr('아니오'))
            for c, v in enumerate(vals):
                it = QTableWidgetItem(v)
                it.setData(Qt.UserRole, sp)
                if c != 1:
                    it.setTextAlignment(Qt.AlignCenter)
                if c == 0 and not (s.get('hollow') or s['fill'].lower() in ('#ffffff', 'white')):
                    it.setForeground(QBrush(QColor(s['fill'])))
                t.setItem(i, c, it)
        sel_all = [sp for sp in sel_all if sp in order]
        if sel_all:
            sm = t.selectionModel()
            sm.clearSelection()
            sm.setCurrentIndex(t.model().index(order.index(sel_all[0]), 1), QItemSelectionModel.NoUpdate)
            for sp in sel_all:
                sm.select(t.model().index(order.index(sp), 0),
                          QItemSelectionModel.Select | QItemSelectionModel.Rows)
        t.blockSignals(False)
        self._sel_list = sel_all
        if sel not in order:
            self._sel_species = sel_all[0] if sel_all else None
            if not sel_all:
                self.sp_editor.setEnabled(False)

    def selected_species(self):
        """종 표에서 고른 종들 (목록 순서)."""
        t = self.sp_table
        rows = sorted({i.row() for i in t.selectionModel().selectedRows()})
        out = []
        for r in rows:
            it = t.item(r, 0)
            if it is not None and it.data(Qt.UserRole) in self.styles:
                out.append(it.data(Qt.UserRole))
        return out

    def on_sp_select(self):
        sel = self.selected_species()
        if not sel:
            self._sel_list = []
            self._sel_species = None
            self.sp_editor.setEnabled(False)
            return
        self._sel_list = sel
        self._sel_species = sel[0]
        ss = [self.styles[sp] for sp in sel]
        s = ss[0]
        multi = len(sel) > 1

        def same(key, default=None):
            v = ss[0].get(key, default)
            return all(x.get(key, default) == v for x in ss[1:])
        self._loading = True
        # 범례 이름은 한 종씩만 고친다
        self.e_label.setEnabled(not multi)
        if multi:
            self.e_label.setText('')
            self.e_label.setPlaceholderText(tr('여러 종 선택 — 범례 이름은 한 종씩 고칩니다 ([자동]은 모두 되돌림)'))
        else:
            self.e_label.setText(s.get('label', '') if s.get('custom_label') else '')
            self.e_label.setPlaceholderText(self.display_label(sel[0], dict(s, custom_label=False)))
        for cb, key, default in ((self.e_italic, 'italic', ITALIC_MODES[0]), (self.e_marker, 'marker', 'o')):
            if same(key, default):
                cb_set(cb, s.get(key, default))
            else:
                cb.setCurrentIndex(-1)
        for sb, key, default in ((self.e_size, 'size', 5.0), (self.e_edge_lw, 'edge_lw', 0.6)):
            sb.setValue(s.get(key, default))
            sb.setStyleSheet('' if same(key, default) else 'color:#9a9a9a; font-style:italic')
        for cbx, key, default in ((self.e_hollow, 'hollow', False), (self.e_visible, 'visible', True)):
            if same(key, default):
                cbx.setTristate(False)
                cbx.setChecked(bool(s.get(key, default)))
            else:
                cbx.setTristate(True)
                cbx.setCheckState(Qt.PartiallyChecked)
        for btn, key in ((self.e_fill, 'fill'), (self.e_edge, 'edge')):
            if same(key):
                btn.set_color(s[key], notify=False)
            else:
                btn.color = s[key]
                btn.set_mixed()
        self.sp_editor.setTitle(tr('선택한 종의 기호 — {n}종 (바꾼 항목만 모두에 적용)', n=len(sel)) if multi
                                else self.sp_editor_title)
        self._loading = False
        self.sp_editor.setEnabled(True)

    def style_changed(self, *fields):
        """편집칸에서 바뀐 항목(fields)만 고른 종 모두에 적용. fields가 없으면 모든 항목(한 종일 때)."""
        if self._loading:
            return
        sel = [sp for sp in (self._sel_list or ([self._sel_species] if self._sel_species else [])) if sp in self.styles]
        if not sel:
            return
        if not fields:
            fields = ('italic', 'marker', 'size', 'hollow', 'edge_lw', 'visible', 'fill', 'edge') + \
                     (('label',) if len(sel) == 1 else ())
        vals = {}
        for f in fields:
            if f == 'label':
                if len(sel) > 1:
                    continue
                lab = self.e_label.text()
                vals.update(label=lab, custom_label=bool(lab.strip()))
            elif f in ('italic', 'marker'):
                cb = self.e_italic if f == 'italic' else self.e_marker
                if cb.currentIndex() < 0:
                    continue
                vals[f] = cb_value(cb) or ('o' if f == 'marker' else ITALIC_MODES[0])
            elif f in ('size', 'edge_lw'):
                sb = self.e_size if f == 'size' else self.e_edge_lw
                sb.setStyleSheet('')
                vals[f] = sb.value()
            elif f in ('hollow', 'visible'):
                cbx = self.e_hollow if f == 'hollow' else self.e_visible
                if cbx.checkState() == Qt.PartiallyChecked:
                    continue
                vals[f] = cbx.isChecked()
            elif f in ('fill', 'edge'):
                vals[f] = (self.e_fill if f == 'fill' else self.e_edge).color
        if not vals:
            return
        for sp in sel:
            self.styles[sp].update(vals)
        self.refresh_species()
        self.schedule_redraw()

    def set_color(self, which, c):
        if not self._sel_species:
            return
        if which == 'fill':
            self._loading = True
            self.e_hollow.setTristate(False)
            self.e_hollow.setChecked(False)
            self.e_fill.set_color(c, notify=False)
            self._loading = False
            self.style_changed('hollow', 'fill')
        else:
            self.e_edge.set_color(c)

    def move_species(self, d):
        sel = [sp for sp in (self._sel_list or ([self._sel_species] if self._sel_species else [])) if sp in self.styles]
        if not sel:
            return
        order = self.species_order()
        picked = set(sel)
        idx = range(len(order)) if d < 0 else range(len(order) - 1, -1, -1)
        moved = False
        for i in idx:
            j = i + d
            if order[i] in picked and 0 <= j < len(order) and order[j] not in picked:
                order[i], order[j] = order[j], order[i]
                moved = True
        if not moved:
            return
        for k, name in enumerate(order):
            self.styles[name]['order'] = k
        self.refresh_species()
        self.schedule_redraw()

    def apply_set(self, kind):
        for sp, s in self.styles.items():
            i = s['order']
            if kind == 'bw':
                mk, filled = BW_SET[i % len(BW_SET)]
                s.update(marker=mk, fill='#000000' if filled else '#ffffff', edge='#000000', hollow=False)
            else:
                mk, col = mapdraw.color_set_style(i)
                s.update(marker=mk, fill=col, edge='#000000', hollow=False)
        self.refresh_species()
        if self._sel_species:
            self.on_sp_select()
        self.schedule_redraw()

    def same_size(self):
        v = self.e_size.value()
        for s in self.styles.values():
            s['size'] = v
        self.schedule_redraw()

    # ---------- 지도 설정 탭 ----------
    def bind(self, key, widget):
        """설정 키와 위젯을 연결 (값 변경 → st 갱신 → 다시 그리기)."""
        if isinstance(widget, QCheckBox):
            get, put, sig = widget.isChecked, widget.setChecked, widget.toggled
        elif isinstance(widget, QDoubleSpinBox):
            get, put, sig = widget.value, widget.setValue, widget.valueChanged
        elif isinstance(widget, QComboBox):
            if widget.isEditable():
                get, put, sig = widget.currentText, widget.setCurrentText, widget.currentTextChanged
            else:
                get, put, sig = (lambda: cb_value(widget)), (lambda v: cb_set(widget, v)), widget.currentIndexChanged
        elif isinstance(widget, QLineEdit):
            get, put, sig = widget.text, widget.setText, widget.textChanged
        elif isinstance(widget, ColorButton):
            get, put = (lambda: widget.color), (lambda v: widget.set_color(v, notify=False))
            widget.on_change = lambda c: self.setting_changed(key, c)
            sig = None
        else:
            raise TypeError(widget)
        put(self.st[key])
        if sig is not None:
            sig.connect(lambda *_: self.setting_changed(key, get()))
        self.binds[key] = (widget, put)
        return widget

    def _build_map_tab(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QScrollArea.NoFrame)
        w = QWidget()
        lay = QVBoxLayout(w)
        scroll.setWidget(w)

        # 범위
        g = QGroupBox(tr('지도 범위'))
        gl = QGridLayout(g)
        self.preset_cb = ComboBox()
        self.preset_cb.setMaxVisibleItems(25)
        self.fill_preset_cb()
        gl.addWidget(QLabel(tr('미리 정한 범위')), 0, 0)
        prow = QHBoxLayout()
        prow.addWidget(self.bind('preset', self.preset_cb), 1)
        self.b_preset_save = QPushButton(tr('범위 저장…'))
        self.b_preset_save.setToolTip(tr('지금 지도 범위를 이름을 붙여 저장합니다. 저장한 범위는 목록 아래쪽에 나오고, '
                                         '다음에 프로그램을 켜도 남아 있습니다.'))
        self.b_preset_save.clicked.connect(self.save_user_preset)
        self.b_preset_del = QPushButton(tr('삭제'))
        self.b_preset_del.setToolTip(tr('선택한 저장 범위를 목록에서 지웁니다 (기본 범위는 지울 수 없음).'))
        self.b_preset_del.clicked.connect(self.delete_user_preset)
        prow.addWidget(self.b_preset_save)
        prow.addWidget(self.b_preset_del)
        gl.addLayout(prow, 0, 1, 1, 3)
        self.preset_cb.currentIndexChanged.connect(lambda *_: self._update_preset_buttons())
        self._update_preset_buttons()
        self.ext_edits = []
        for i, t in enumerate(('경도 최소', '경도 최대', '위도 최소', '위도 최대')):
            e = QLineEdit(str(self.st['extent'][i]))
            e.setMaximumWidth(110)
            e.returnPressed.connect(self.apply_extent_entries)
            self.ext_edits.append(e)
            gl.addWidget(QLabel(tr(t)), 1 + i // 2, (i % 2) * 2)
            gl.addWidget(e, 1 + i // 2, (i % 2) * 2 + 1)
        row = QHBoxLayout()
        b1 = QPushButton(tr('입력한 범위 적용'))
        b1.clicked.connect(self.apply_extent_entries)
        row.addWidget(b1)
        h = QLabel(tr('지도에서 확대·이동·축소하면 그 범위가 바로 적용됩니다'))
        h.setStyleSheet(HINT)
        h.setWordWrap(True)
        row.addWidget(h, 1)
        gl.addLayout(row, 3, 0, 1, 4)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr('투영')))
        self.r_pc = QRadioButton(tr('경위도 (등장방형)'))
        self.r_merc = QRadioButton(tr('메르카토르'))
        self.proj_group = QButtonGroup(self)
        self.proj_group.addButton(self.r_pc)
        self.proj_group.addButton(self.r_merc)
        (self.r_merc if self.st['projection'] == 'merc' else self.r_pc).setChecked(True)
        self.r_pc.toggled.connect(lambda on: self.setting_changed('projection', 'pc' if on else 'merc'))
        row.addWidget(self.r_pc)
        row.addWidget(self.r_merc)
        row.addStretch(1)
        gl.addLayout(row, 4, 0, 1, 4)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr('지도 정밀도')))
        cb = ComboBox()
        add_values(cb, mapdraw.DETAIL_LEVELS)
        cb.setToolTip(tr('자동: 지도 범위와 출력 폭(축척)에 맞춰 1:110m(세계)·1:50m·1:10m(자세함) 중에서 고릅니다.\n'
                         '1:50m·1:10m는 [지도 자료 관리…]에서 추가해야 쓸 수 있습니다.'))
        row.addWidget(self.bind('detail', cb))
        self.detail_lab = QLabel('')
        self.detail_lab.setStyleSheet('color:#555')
        row.addWidget(self.detail_lab)
        row.addStretch(1)
        b = QPushButton(tr('지도 자료 관리…'))
        b.clicked.connect(self.manage_map_data)
        row.addWidget(b)
        gl.addLayout(row, 5, 0, 1, 4)
        lay.addWidget(g)

        # 지도 요소
        g = QGroupBox(tr('지도 요소'))
        gl = QGridLayout(g)
        gl.addWidget(QLabel(tr('육지색')), 0, 0)
        gl.addWidget(self.bind('land_color', ColorButton()), 0, 1)
        gl.addWidget(QLabel(tr('바다색')), 1, 0)
        gl.addWidget(self.bind('sea_color', ColorButton()), 1, 1)
        gl.addWidget(QLabel(tr('선 색')), 2, 0)
        gl.addWidget(self.bind('line_color', ColorButton()), 2, 1)
        gl.addWidget(QLabel(tr('해안선(pt)')), 2, 2, Qt.AlignRight)
        gl.addWidget(self.bind('coast_lw', dspin(0.1, 3, 0.05)), 2, 3)
        gl.addWidget(self.bind('show_borders', QCheckBox(tr('국경'))), 3, 0)
        gl.addWidget(self.bind('border_dash', QCheckBox(tr('점선'))), 3, 1)
        gl.addWidget(QLabel(tr('국경(pt)')), 3, 2, Qt.AlignRight)
        gl.addWidget(self.bind('border_lw', dspin(0.1, 3, 0.05)), 3, 3)
        cb = ComboBox()
        add_values(cb, mapdraw.ADM1_OPTIONS)
        gl.addWidget(QLabel(tr('행정구역 경계')), 4, 0)
        gl.addWidget(self.bind('adm1', cb), 4, 1)
        gl.addWidget(QLabel(tr('두께(pt)')), 4, 2, Qt.AlignRight)
        gl.addWidget(self.bind('adm1_lw', dspin(0.05, 2, 0.05)), 4, 3)
        row = QHBoxLayout()
        self.adm1_codes_ed = self.bind('adm1_codes', QLineEdit())
        self.adm1_codes_ed.setPlaceholderText(tr('나라 코드 (예: KOR, PRK, JPN)'))
        row.addWidget(self.adm1_codes_ed, 1)
        b = QPushButton(tr('선택…'))
        b.clicked.connect(lambda: self.pick_countries('adm1_codes', tr('행정구역 경계를 그릴 나라')))
        row.addWidget(b)
        gl.addWidget(QLabel(tr('  └ 나라')), 5, 0)
        gl.addLayout(row, 5, 1, 1, 3)
        gl.addWidget(QLabel(tr('행정경계 색')), 6, 0)
        gl.addWidget(self.bind('adm1_color', ColorButton()), 6, 1)
        gl.addWidget(self.bind('show_lakes', QCheckBox(tr('큰 호수'))), 7, 0, 1, 2)
        gl.addWidget(self.bind('highlight_korea', QCheckBox(tr('나라 강조 (다른 색)'))), 8, 0, 1, 1)
        gl.addWidget(self.bind('korea_color', ColorButton()), 8, 1)
        row = QHBoxLayout()
        self.hl_codes_ed = self.bind('highlight_codes', QLineEdit())
        self.hl_codes_ed.setPlaceholderText(tr('나라 코드 (예: KOR)'))
        row.addWidget(self.hl_codes_ed, 1)
        b = QPushButton(tr('선택…'))
        b.clicked.connect(lambda: self.pick_countries('highlight_codes', tr('다른 색으로 칠할 나라')))
        row.addWidget(b)
        gl.addLayout(row, 8, 2, 1, 2)
        gl.setColumnStretch(4, 1)
        lay.addWidget(g)

        # 눈금
        g = QGroupBox(tr('눈금 · 격자 · 테두리'))
        gl = QGridLayout(g)
        gl.addWidget(self.bind('show_ticks', QCheckBox(tr('경위도 눈금'))), 0, 0)
        gl.addWidget(self.bind('show_grid', QCheckBox(tr('격자선'))), 0, 1)
        gl.addWidget(QLabel(tr('눈금 간격(°, 0=자동)')), 1, 0)
        gl.addWidget(self.bind('tick_step', dspin(0, 30, 0.5)), 1, 1)
        gl.addWidget(QLabel(tr('지도 테두리(pt)')), 2, 0)
        gl.addWidget(self.bind('frame_lw', dspin(0, 3, 0.1)), 2, 1)
        gl.setColumnStretch(2, 1)
        lay.addWidget(g)

        # 축척·방위·범례
        corners = ['왼쪽 아래', '오른쪽 아래', '왼쪽 위', '오른쪽 위']
        g = QGroupBox(tr('축척 · 방위 · 범례'))
        gl = QGridLayout(g)
        cb = ComboBox()
        add_values(cb, corners)
        gl.addWidget(self.bind('show_scale', QCheckBox(tr('축척 막대'))), 0, 0)
        gl.addWidget(self.bind('scale_pos', cb), 0, 1)
        gl.addWidget(self.bind('show_north', QCheckBox(tr('방위 (N)'))), 1, 0)
        row = QHBoxLayout()
        row.addWidget(self.bind('scale_halo', QCheckBox(tr('축척·방위 외곽선'))))
        row.addWidget(self.bind('halo_color', ColorButton()))
        row.addWidget(QLabel(tr('두께(pt)')))
        row.addWidget(self.bind('halo_lw', dspin(0.5, 6, 0.5, 1)))
        row.addStretch(1)
        gl.addLayout(row, 1, 1, 1, 3)
        cb = ComboBox()
        add_values(cb, corners + ['없음'])
        gl.addWidget(QLabel(tr('범례 위치')), 2, 0)
        gl.addWidget(self.bind('legend_pos', cb), 2, 1)
        gl.addWidget(self.bind('legend_frame', QCheckBox(tr('범례 테두리'))), 3, 0)
        gl.addWidget(QLabel(tr('범례 글자(pt)')), 3, 2, Qt.AlignRight)
        gl.addWidget(self.bind('legend_size', dspin(4, 20, 0.5, 1)), 3, 3)
        gl.addWidget(self.bind('dedupe', QCheckBox(tr('같은 종·같은 좌표는 하나로 합치기 (개체 수 합산)'))), 4, 0, 1, 4)
        row = QHBoxLayout()
        row.addWidget(self.bind('cluster', QCheckBox(tr('같은 종의 가까운 기록을 하나로 묶기 — 반경'))))
        row.addWidget(self.bind('cluster_km', dspin(0.1, 100, 0.5, 1)))
        row.addWidget(QLabel('km'))
        row.addStretch(1)
        gl.addLayout(row, 5, 0, 1, 4)
        gl.addWidget(hint(tr('묶인 기호는 기록들의 평균 위치에 하나만 그리고, 개체 수는 합산합니다 '
                          '(표·CSV·HTML의 원 기록은 그대로).')), 6, 0, 1, 4)
        row = QHBoxLayout()
        row.addWidget(self.bind('pie', QCheckBox(tr('다른 종도 한 원으로 묶기 (종별 색 조각) — 반경'))))
        row.addWidget(self.bind('pie_km', dspin(0, 100, 0.5, 1)))
        row.addWidget(QLabel('km'))
        row.addStretch(1)
        gl.addLayout(row, 7, 0, 1, 4)
        row = QHBoxLayout()
        row.addWidget(QLabel(tr('  └ 원 크기 (가장 큰 기호 ×)')))
        row.addWidget(self.bind('pie_scale', dspin(0.5, 4, 0.1, 1)))
        row.addStretch(1)
        gl.addLayout(row, 8, 0, 1, 4)
        gl.addWidget(hint(tr('반경 안에 여러 종이 있으면 원 하나로 그리고 종마다 채우기 색으로 조각을 나눕니다 '
                          '(0 km = 좌표가 같을 때만). 점 크기 = 개체 수를 켜면 원 크기는 합친 개체 수, '
                          '조각은 개체 수 비율입니다. 컬러 기호 세트와 함께 쓰세요.')), 9, 0, 1, 4)
        gl.setColumnStretch(1, 1)
        lay.addWidget(g)

        # 개체 수 → 점 크기
        g = QGroupBox(tr('점 크기 = 개체 수'))
        gl = QGridLayout(g)
        gl.addWidget(self.bind('size_by_count', QCheckBox(tr('개체 수에 따라 점 크기 바꾸기'))),
                     0, 0, 1, 4)
        cb = ComboBox()
        add_values(cb, mapdraw.COUNT_SCALES)
        cb.setToolTip(tr('면적 ∝ 개체 수: 점 면적이 개체 수에 정비례 (큰 값 하나가 있으면 작은 값들은 비슷해짐)\n'
                         '제곱근·로그: 개체 수 1 = 가장 작은 점, 최댓값 = 가장 큰 점, 그 사이를 √n·log n 비율로 나눔\n'
                         '자동: 최댓값이 중앙값의 30배 이상이면 로그, 6배 이상이면 제곱근, 그 밖에는 면적 비례'))
        srow = QHBoxLayout()
        srow.addWidget(self.bind('count_scale', cb), 1)
        self.count_scale_lab = QLabel('')
        self.count_scale_lab.setStyleSheet('color:#555')
        srow.addWidget(self.count_scale_lab)
        gl.addWidget(QLabel(tr('크기 스케일')), 1, 0)
        gl.addLayout(srow, 1, 1, 1, 3)
        gl.addWidget(QLabel(tr('가장 큰 점(pt)')), 2, 0)
        gl.addWidget(self.bind('count_max_size', dspin(5, 80, 1, 1)), 2, 1)
        gl.addWidget(QLabel(tr('가장 작은 점(pt)')), 2, 2, Qt.AlignRight)
        gl.addWidget(self.bind('count_min_size', dspin(0.5, 20, 0.5, 1)), 2, 3)
        gl.addWidget(QLabel(tr('점 불투명도')), 3, 0)
        gl.addWidget(self.bind('point_alpha', dspin(0.1, 1, 0.05)), 3, 1)
        b = self.bind('big_below', QCheckBox(tr('큰 점을 아래로')))
        b.setToolTip(tr('종이 달라도 큰 점을 먼저(아래에) 그려 작은 점이 가려지지 않게 합니다. '
                        '끄면 범례 순서대로 그립니다.'))
        gl.addWidget(b, 3, 2, 1, 2)
        cb = ComboBox()
        add_values(cb, corners + ['없음'])
        gl.addWidget(QLabel(tr('크기 범례 위치')), 4, 0)
        gl.addWidget(self.bind('count_legend_pos', cb), 4, 1)
        e = QLineEdit()
        e.setPlaceholderText(tr('자동 (예: 1, 10, 50, 150, 300)'))
        gl.addWidget(QLabel(tr('범례 값')), 5, 0)
        gl.addWidget(self.bind('count_legend_values', e), 5, 1, 1, 3)
        e = QLineEdit()
        e.setPlaceholderText(tr('예: specimens (1일 때는 specimen)'))
        gl.addWidget(QLabel(tr('단위')), 6, 0)
        gl.addWidget(self.bind('count_unit', e), 6, 1, 1, 3)
        e = QLineEdit()
        e.setPlaceholderText(tr('예: Collection sites (n = {n}; merged within {km} km)'))
        gl.addWidget(QLabel(tr('범례 제목')), 7, 0)
        gl.addWidget(self.bind('count_legend_title', e), 7, 1, 1, 3)
        gl.addWidget(hint(tr('제목에 {n} = 전체 개체 수, {sites} = 지도에 그린 점 수, {km} = 묶기 반경. '
                          '점 불투명도는 개체 수와 상관없이 모든 점에 적용됩니다.')), 8, 0, 1, 4)
        gl.setColumnStretch(1, 1)
        gl.setColumnStretch(3, 1)
        lay.addWidget(g)

        # 글꼴
        g = QGroupBox(tr('글꼴'))
        gl = QGridLayout(g)
        cb = ComboBox()
        cb.addItems(self.fonts)
        cb.setEditable(True)
        gl.addWidget(QLabel(tr('글꼴')), 0, 0)
        gl.addWidget(self.bind('font', cb), 0, 1)
        gl.addWidget(QLabel(tr('눈금·축척 글자(pt)')), 1, 0)
        gl.addWidget(self.bind('font_size', dspin(4, 20, 0.5, 1)), 1, 1)
        gl.addWidget(hint(tr('※ 범례에 한글을 쓰려면 한글 글꼴(맑은 고딕 등)을 고르세요.')), 2, 0, 1, 2)
        gl.setColumnStretch(1, 1)
        lay.addWidget(g)
        lay.addStretch(1)
        return scroll

    def setting_changed(self, key, val):
        if self._loading:
            return
        if key == 'size_inch':
            cm = self.width_cm()  # 바꾸기 전 단위 기준 실제 폭
            self.st[key] = val
            self.apply_size_unit(cm)
            self.st['width_cm'] = cm
        self.st[key] = val
        if key.startswith('label_'):
            self.apply_label_parts()
            self.refresh_species()
            if self._sel_species:
                self.on_sp_select()
        if key in ('preset', 'projection') and not self._nav_applying:
            self.nav_forget()
        if key == 'preset' and self.preset_extent(val):
            self.st['extent'] = list(self.preset_extent(val))
            for e, x in zip(self.ext_edits, self.st['extent']):
                e.setText(str(x))
        self.schedule_redraw()

    def apply_extent_entries(self):
        try:
            e = [float(x.text()) for x in self.ext_edits]
        except ValueError:
            QMessageBox.warning(self, APP_NAME, tr('범위 값은 숫자(십진 도)로 입력하세요.'))
            return
        if not (e[0] < e[1] and e[2] < e[3] and -180 <= e[0] and e[1] <= 180 and -85 <= e[2] and e[3] <= 85):
            QMessageBox.warning(self, APP_NAME, tr('범위가 올바르지 않습니다. (최소 < 최대)'))
            return
        self.st['extent'] = e
        self._set_preset('직접 입력')

    # ---------- 저장한 지도 범위 ----------
    def preset_extent(self, val):
        if isinstance(val, str) and val.startswith(USER_PRESET_PREFIX):
            name = val[len(USER_PRESET_PREFIX):]
            return next((e for n, e in self.user_presets if n == name), None)
        return PRESETS.get(val)

    def _check_preset_exists(self):
        """이 컴퓨터에 없는 저장 범위(다른 PC의 프로젝트 등)는 '직접 입력'으로 (범위 값은 그대로)."""
        p = self.st.get('preset')
        if isinstance(p, str) and p.startswith(USER_PRESET_PREFIX) and not self.preset_extent(p):
            self.st['preset'] = '직접 입력'
        elif p not in PRESETS and not (isinstance(p, str) and p.startswith(USER_PRESET_PREFIX)):
            self.st['preset'] = '직접 입력'   # 예전 판의 범위 이름 (남한·한반도 등) — 범위 값은 그대로

    def fill_preset_cb(self):
        cb = self.preset_cb
        cb.blockSignals(True)
        cb.clear()
        add_values(cb, list(PRESETS))
        if self.user_presets:
            cb.insertSeparator(cb.count())
            for n, _ in self.user_presets:
                cb.addItem(f'★ {n}', USER_PRESET_PREFIX + n)
            cb.insertSeparator(cb.count())
        add_values(cb, ['직접 입력'])
        cb_set(cb, self.st['preset'])
        cb.blockSignals(False)

    def _update_preset_buttons(self):
        if hasattr(self, 'b_preset_del'):
            v = cb_value(self.preset_cb)
            self.b_preset_del.setEnabled(isinstance(v, str) and v.startswith(USER_PRESET_PREFIX))

    def save_user_preset(self):
        ext = [round(float(x), 3) for x in self.current_extent()]
        cur = cb_value(self.preset_cb)
        default = cur[len(USER_PRESET_PREFIX):] if isinstance(cur, str) and cur.startswith(USER_PRESET_PREFIX) else ''
        name, ok = QInputDialog.getText(
            self, tr('범위 저장'),
            tr('저장할 범위 이름:\n(경도 {a} ~ {b}, 위도 {c} ~ {d})', a=ext[0], b=ext[1], c=ext[2], d=ext[3]),
            QLineEdit.Normal, default)
        name = (name or '').strip()
        if not ok or not name:
            return
        if name in PRESETS or tr(name) in [tr(p) for p in PRESETS] or name == '직접 입력':
            QMessageBox.warning(self, APP_NAME, tr('기본 범위와 같은 이름은 쓸 수 없습니다.'))
            return
        names = [n for n, _ in self.user_presets]
        if name in names:
            if QMessageBox.question(self, APP_NAME, tr('"{name}" 범위가 이미 있습니다. 덮어쓸까요?', name=name)) != QMessageBox.Yes:
                return
            self.user_presets[names.index(name)] = (name, ext)
        else:
            self.user_presets.append((name, ext))
        save_user_presets(self.user_presets)
        self.st['extent'] = ext
        self.st['preset'] = USER_PRESET_PREFIX + name
        self.fill_preset_cb()
        self.setting_changed('preset', self.st['preset'])
        self._update_preset_buttons()
        self.set_status(tr('범위 저장됨: {name}', name=name))

    def delete_user_preset(self):
        v = cb_value(self.preset_cb)
        if not (isinstance(v, str) and v.startswith(USER_PRESET_PREFIX)):
            return
        name = v[len(USER_PRESET_PREFIX):]
        if QMessageBox.question(self, APP_NAME, tr('저장한 범위 "{name}"을(를) 목록에서 지울까요?\n(지금 지도 범위는 그대로 둡니다)',
                                                   name=name)) != QMessageBox.Yes:
            return
        self.user_presets = [(n, e) for n, e in self.user_presets if n != name]
        save_user_presets(self.user_presets)
        self.st['preset'] = '직접 입력'
        self.fill_preset_cb()
        self.setting_changed('preset', '직접 입력')
        self._update_preset_buttons()
        self.set_status(tr('범위 삭제됨: {name}', name=name))

    # ---------- 지도 자료 ----------
    def update_level_info(self, used, want):
        self.detail_lab.setText(tr('→ 1:{lv} 사용', lv=used))
        finer = {'110m': 0, '50m': 1, '10m': 2}
        lack = finer[used] < finer[want]
        if lack and not self._notice_hidden:
            self.notice_lab.setText(tr('이 범위·크기에는 1:{want} 지도가 알맞지만, 지금은 1:{used}로 그렸습니다. '
                                       '[지도 자료 관리…]에서 1:{want} 자료를 추가하세요.', want=want, used=used))
        self.notice.setVisible(lack and not self._notice_hidden)

    def hide_notice(self):
        self._notice_hidden = True
        self.notice.setVisible(False)

    def manage_map_data(self):
        dlg = DataDialog(self, APP_NAME)
        dlg.exec()
        if dlg.changed:
            self.md.refresh()
            self._notice_hidden = False
            self._last_ext = None
            self.schedule_redraw()
            self.set_status(tr('지도 자료: {src}', src=self.map_sources()))

    def map_sources(self):
        parts = ['1:110m (' + tr('내장') + ')']
        for lv in ('50m', '10m'):
            m = self.md.installed.get(lv)
            if m:
                pov = m.get('pov')
                parts.append(f'1:{lv}' + (f' ({pov.upper()} POV)' if pov else ''))
        return 'Natural Earth ' + ', '.join(parts)

    def pick_countries(self, key, title):
        cur = mapdraw.parse_codes(self.st.get(key))
        dlg = CountryDialog(self.md.country_list(), cur, title, self)
        if dlg.exec():
            val = ', '.join(dlg.codes())
            wdg, put = self.binds[key]
            put(val)
            self.setting_changed(key, val)
            if key == 'adm1_codes' and val and self.st.get('adm1') != '선택한 나라':
                cb_set(self.binds['adm1'][0], '선택한 나라')
            if key == 'highlight_codes' and val and not self.st.get('highlight_korea'):
                self.binds['highlight_korea'][0].setChecked(True)

    def _set_preset(self, name):
        if cb_value(self.preset_cb) == name:
            self.setting_changed('preset', name)
        else:
            cb_set(self.preset_cb, name)

    # ---------- 확대·이동·축소 = 지도 범위 ----------
    def _nav_state(self):
        return (self.st['preset'], [float(x) for x in self.current_extent()])

    def nav_forget(self):
        """설정에서 범위를 바꾸면 확대 기록을 새로 시작"""
        self.ext_hist, self.ext_pos = [], -1
        self.toolbar.set_history_buttons()

    def _clamp_extent(self, e):
        lon0, lon1, lat0, lat1 = e
        sx = min(max(lon1 - lon0, 0.02), 360.0)
        sy = min(max(lat1 - lat0, 0.02), 170.0)
        cx, cy = (lon0 + lon1) / 2, (lat0 + lat1) / 2
        lon0, lon1 = cx - sx / 2, cx + sx / 2
        if lon0 < -180:
            lon0, lon1 = -180.0, -180.0 + sx
        if lon1 > 180:
            lon0, lon1 = 180.0 - sx, 180.0
        lat0, lat1 = cy - sy / 2, cy + sy / 2
        if lat0 < -85:
            lat0, lat1 = -85.0, -85.0 + sy
        if lat1 > 85:
            lat0, lat1 = 85.0 - sy, 85.0
        nd = 4 if max(sx, sy) < 1 else 3
        return [round(lon0, nd), round(lon1, nd), round(lat0, nd), round(lat1, nd)]

    def nav_set_extent(self, e):
        e = self._clamp_extent(e)
        cur = self.current_extent()
        if all(abs(a - b) < 1e-4 for a, b in zip(e, cur)):
            self.redraw()   # 바뀐 게 없으면 화면만 원래대로
            return
        if not self.ext_hist:
            self.ext_hist, self.ext_pos = [self._nav_state()], 0
        self.ext_hist = self.ext_hist[:self.ext_pos + 1] + [('직접 입력', e)]
        self.ext_pos = len(self.ext_hist) - 1
        self._nav_apply(self.ext_hist[self.ext_pos])

    def _nav_apply(self, state):
        preset, ext = state
        self._nav_applying = True
        try:
            if preset == '직접 입력' or not (preset == AUTO_PRESET or self.preset_extent(preset)):
                self.st['extent'] = list(ext)
                for ed, x in zip(self.ext_edits, ext):
                    ed.setText(str(x))
                preset = '직접 입력'
            self._last_ext = None
            self._set_preset(preset)
        finally:
            self._nav_applying = False
        self.toolbar.set_history_buttons()
        self.redraw_timer.stop()
        self.redraw()

    def nav_view_changed(self):
        if self.ax is None or self.proj is None:
            return
        x0, x1 = self.ax.get_xlim()
        y0, y1 = self.ax.get_ylim()
        lat0, lat1 = float(self.proj.inv_lat(min(y0, y1))), float(self.proj.inv_lat(max(y0, y1)))
        self.nav_set_extent([float(min(x0, x1)), float(max(x0, x1)), lat0, lat1])

    def zoom_by(self, f):
        lon0, lon1, lat0, lat1 = self.current_extent()
        cx, cy = (lon0 + lon1) / 2, (lat0 + lat1) / 2
        hx, hy = (lon1 - lon0) / 2 * f, (lat1 - lat0) / 2 * f
        self.nav_set_extent([cx - hx, cx + hx, cy - hy, cy + hy])

    def nav_home(self):
        if self.ext_hist:
            self.ext_pos = 0
            self._nav_apply(self.ext_hist[0])
        else:
            self.redraw()

    def nav_back(self):
        if self.ext_pos > 0:
            self.ext_pos -= 1
            self._nav_apply(self.ext_hist[self.ext_pos])

    def nav_forward(self):
        if self.ext_pos < len(self.ext_hist) - 1:
            self.ext_pos += 1
            self._nav_apply(self.ext_hist[self.ext_pos])

    def use_view_extent(self):
        if self.ax is None:
            return
        x0, x1 = self.ax.get_xlim()
        y0, y1 = self.ax.get_ylim()
        e = [round(float(x0), 3), round(float(x1), 3), round(float(self.proj.inv_lat(y0)), 3),
             round(float(self.proj.inv_lat(y1)), 3)]
        for ed, x in zip(self.ext_edits, e):
            ed.setText(str(x))
        self.st['extent'] = e
        self._last_ext = None
        self._set_preset('직접 입력')

    # ---------- 내보내기 탭 ----------
    def _build_out_tab(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        g = QGroupBox(tr('그림 크기'))
        gl = QGridLayout(g)
        self.out_width = dspin(3, 60, 0.5, 1)
        self.out_width.valueChanged.connect(lambda *_: self.schedule_redraw())
        self.out_width_lab = QLabel()
        gl.addWidget(self.out_width_lab, 0, 0)
        gl.addWidget(self.out_width, 0, 1)
        row = QHBoxLayout()
        self.width_btns = []
        for _ in range(4):
            b = QPushButton()
            b.setFixedWidth(52)
            b.clicked.connect(lambda _=False, b=b: self.out_width.setValue(b.property('w')))
            row.addWidget(b)
            self.width_btns.append(b)
        row.addStretch(1)
        gl.addLayout(row, 0, 2)
        self.size_inch_cb = self.bind('size_inch', QCheckBox(tr('인치(inch) 단위로 크기 지정·표시')))
        gl.addWidget(self.size_inch_cb, 2, 0, 1, 3)
        self.apply_size_unit(self.st['width_cm'])
        self.out_dpi = ComboBox()
        self.out_dpi.setEditable(True)
        self.out_dpi.addItems(['300', '600', '1200'])
        self.out_dpi.setCurrentText(str(self.st['dpi']))
        self.out_dpi.currentTextChanged.connect(lambda *_: (self.mark_dirty(), self.update_px_label()))
        gl.addWidget(QLabel(tr('해상도(dpi)')), 1, 0)
        gl.addWidget(self.out_dpi, 1, 1)
        self.px_lab = QLabel('')
        self.px_lab.setWordWrap(True)
        self.px_lab.setTextFormat(Qt.RichText)
        gl.addWidget(self.px_lab, 3, 0, 1, 3)
        gl.addWidget(hint(tr('높이는 지도 범위 비율에 맞춰 자동으로 정해집니다. 오른쪽 지도 화면은 이 크기로 '
                          '출력했을 때와 같은 배치(글자·점·선 비율)로 축소/확대해 보여 줍니다.')), 4, 0, 1, 3)
        gl.setColumnStretch(2, 1)
        lay.addWidget(g)

        def btn(txt, fn, tip=''):
            b = QPushButton(tr(txt))
            b.setMinimumHeight(32)
            b.clicked.connect(lambda *_: fn())
            b.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)   # 한 줄의 버튼 폭을 똑같이
            b.setMinimumWidth(60)
            if tip:
                b.setToolTip(tr(tip))
            return b

        g = QGroupBox(tr('그림 저장'))
        gl = QGridLayout(g)
        gl.addWidget(btn('출력 미리보기 (실제 크기 배치)', self.preview_output), 0, 0, 1, 3)
        self.fig_btns = {}
        for i, (fmt, txt, tip) in enumerate((
                ('svg', 'SVG (벡터)…', '글자가 편집 가능한 텍스트로 저장됩니다. 일러스트레이터·잉크스케이프에서 다듬기 좋음'),
                ('pdf', 'PDF (벡터)…', '벡터. 논문 투고·인쇄용'),
                ('eps', 'EPS (벡터)…', '벡터. EPS를 요구하는 학술지용 (투명도는 지원되지 않음)'),
                ('png', 'PNG…', '래스터(무손실). 위의 해상도(dpi)로 저장'),
                ('tif', 'TIFF (LZW)…', '래스터(무손실, LZW 압축). 위의 해상도(dpi)로 저장 — 학술지 Figure 투고용'),
                ('jpg', 'JPEG…', '래스터(손실 압축, 품질 95). 위의 해상도(dpi)로 저장 — 발표·웹용'))):
            b = btn(txt, lambda f=fmt: self.export_figure(f), tip)
            self.fig_btns[fmt] = b
            gl.addWidget(b, 1 + i // 3, i % 3)
        for c in range(3):
            gl.setColumnStretch(c, 1)
        lay.addWidget(g)

        g = QGroupBox(tr('지도·데이터 내보내기'))
        gl = QGridLayout(g)
        gl.addWidget(btn('인터랙티브 HTML 지도 (검토·공유용)…', self.export_html), 0, 0, 1, 3)
        gl.addWidget(btn('엑셀 (입력 양식)…', self.export_excel,
                         '입력 양식과 같은 열로 저장 — 다시 불러오기 가능'), 1, 0)
        gl.addWidget(btn('CSV (입력 양식)…', self.export_template_csv,
                         '입력 양식과 같은 열의 CSV(UTF-8) — 다시 불러오기 가능'), 1, 1)
        gl.addWidget(btn('좌표 변환표 CSV (DD·DMS)…', self.export_csv,
                         '기록별 원래 좌표·십진 좌표·도분초·오류 내용을 정리한 검토용 표'), 1, 2)
        for c in range(3):
            gl.setColumnStretch(c, 1)
        lay.addWidget(g)
        lay.addWidget(hint(tr('· 논문 Figure는 SVG/PDF(벡터)로 저장 후 일러스트레이터 등에서 다듬기를 권장합니다.\n'
                           '· SVG의 글자는 편집 가능한 텍스트로 저장됩니다.\n'
                           '· HTML 지도는 인터넷 연결 시 배경 지도(Esri 일반·지형·위성)를 불러옵니다.\n'
                           '· 지도 자료: Natural Earth 1:110m·1:50m·1:10m (퍼블릭 도메인)')))
        lay.addStretch(1)
        return w

    # ---------- 크기 단위 (cm / inch) ----------
    def width_cm(self):
        v = float(self.out_width.value())
        return v * 2.54 if self.st.get('size_inch') else v

    def apply_size_unit(self, cm=None):
        """폭 입력칸·빠른 버튼을 현재 단위(cm/inch)에 맞춘다. cm: 유지할 실제 폭."""
        if cm is None:
            cm = self.st['width_cm']
        inch = bool(self.st.get('size_inch'))
        self.out_width.blockSignals(True)
        if inch:
            self.out_width.setDecimals(2)
            self.out_width.setRange(1.2, 24)
            self.out_width.setSingleStep(0.25)
            self.out_width.setValue(round(cm / 2.54, 2))
            presets = (3.5, 5.0, 6.5, 7.0)
        else:
            self.out_width.setDecimals(1)
            self.out_width.setRange(3, 60)
            self.out_width.setSingleStep(0.5)
            self.out_width.setValue(round(cm, 1))
            presets = (8.0, 12.0, 16.0, 17.0)
        self.out_width.blockSignals(False)
        self.out_width_lab.setText(tr('폭(inch)') if inch else tr('폭(cm)'))
        for b, v in zip(self.width_btns, presets):
            b.setText(f'{v:g}')
            b.setProperty('w', v)

    def update_px_label(self):
        """내보내기 탭: 지금 크기·dpi로 래스터 저장 시 예상 픽셀 크기."""
        lab = getattr(self, 'px_lab', None)
        if lab is None or not getattr(self, '_page_in', None):
            return
        W, H = self._page_in
        try:
            dpi = float(self.out_dpi.currentText())
        except ValueError:
            lab.setText(tr('해상도(dpi) 값을 확인하세요.'))
            return
        pw, ph = int(W * dpi), int(H * dpi)   # matplotlib과 같은 계산(버림)
        mp = pw * ph / 1e6
        mb = pw * ph * 3 / 1024 ** 2
        warn = ''
        if mp > 150:
            warn = ' <span style="color:#b00020">' + tr('— 매우 큼: 저장이 오래 걸리거나 메모리가 부족할 수 있습니다') + '</span>'
        lab.setText(tr('예상 크기 (PNG·TIFF·JPEG): <b>{w} × {h} px</b> ({mp:.1f} MP, 압축 전 약 {mb:.0f} MB){warn}<br>'
                       '<span style="color:#666">SVG·PDF·EPS는 벡터라 해상도와 관계없이 선명합니다.</span>',
                       w=f'{pw:,}', h=f'{ph:,}', mp=mp, mb=mb, warn=warn))
        for k in ('png', 'tif', 'jpg'):
            b = getattr(self, 'fig_btns', {}).get(k)
            if b is not None:
                b.setStatusTip(f'{pw} × {ph} px')

    def fmt_size(self, w_in, h_in):
        """그림 크기(인치)를 현재 단위 문자열로."""
        if self.st.get('size_inch'):
            return f'{w_in:.2f} × {h_in:.2f} in'
        return f'{w_in * 2.54:.1f} × {h_in * 2.54:.1f} cm'

    def out_settings(self):
        st = dict(self.st)
        st['extent'] = self.current_extent()
        try:
            st['width_cm'] = self.width_cm()
            st['dpi'] = int(float(self.out_dpi.currentText()))
        except ValueError:
            QMessageBox.warning(self, APP_NAME, tr('폭/해상도 값을 확인하세요.'))
            return None
        self.st['width_cm'], self.st['dpi'] = st['width_cm'], st['dpi']
        return st

    def render_output(self, st):
        self.apply_label_parts()
        fig = Figure()
        mapdraw.render(fig, self.md, self.records, self.styles, st, fit_figure=True, clip_margin=0.04)
        return fig

    def preview_output(self):
        st = self.out_settings()
        if not st:
            return
        fig = self.render_output(st)
        w, h = fig.get_size_inches()
        scr = self.screen().availableGeometry()
        dpi = min(scr.width() * 0.8 / w, scr.height() * 0.75 / h, 200)
        ratio = self.devicePixelRatioF()
        buf = io.BytesIO()
        fig.savefig(buf, format='png', dpi=dpi * ratio)
        pm = QPixmap()
        pm.loadFromData(buf.getvalue())
        pm.setDevicePixelRatio(ratio)
        dlg = QDialog(self)
        dlg.setWindowTitle(tr('출력 미리보기 — {size}', size=self.fmt_size(w, h)))
        lay = QVBoxLayout(dlg)
        lab = QLabel()
        lab.setPixmap(pm)
        lab.setStyleSheet('background:#888; padding:8px; border-radius:8px')
        lay.addWidget(lab)
        lay.addWidget(hint(tr('출력 크기 {size} · 화면 표시는 축소/확대된 것입니다.', size=self.fmt_size(w, h))))
        dlg.exec()

    FIG_FILTERS = {'svg': ('SVG (벡터) (*.svg)', '.svg'), 'pdf': ('PDF (벡터) (*.pdf)', '.pdf'),
                   'eps': ('EPS (벡터) (*.eps)', '.eps'), 'png': ('PNG (*.png)', '.png'),
                   'tif': ('TIFF (*.tif *.tiff)', '.tif'), 'jpg': ('JPEG (*.jpg *.jpeg)', '.jpg')}

    def export_figure(self, fmt=None):
        st = self.out_settings()
        if not st:
            return
        if fmt in self.FIG_FILTERS:
            flt, ext0 = self.FIG_FILTERS[fmt]
            path = ask_save_path(self, tr('그림 저장'), tr(flt), ext0)
        else:
            path = ask_save_path(self, tr('그림 저장'),
                                 tr('SVG (벡터) (*.svg);;PDF (벡터) (*.pdf);;EPS (벡터) (*.eps);;PNG (*.png);;'
                                 'TIFF (*.tif *.tiff);;JPEG (*.jpg)'), '.svg')
        if not path:
            return
        ext = os.path.splitext(path)[1].lower()
        fig = self.render_output(st)
        kw = {}
        if ext in ('.tif', '.tiff'):
            kw['pil_kwargs'] = {'compression': 'tiff_lzw'}
        if ext in ('.jpg', '.jpeg'):
            kw['pil_kwargs'] = {'quality': 95}
        try:
            fig.savefig(path, dpi=st['dpi'], **kw)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, APP_NAME, tr('저장 실패:\n{e}', e=e))
            return
        w, h = fig.get_size_inches()
        size = self.fmt_size(w, h)
        if ext in ('.png', '.tif', '.tiff', '.jpg', '.jpeg'):
            size += f' · {int(w * st["dpi"])} × {int(h * st["dpi"])} px'
        self.set_status(tr('저장됨: {path}  ({size})', path=path, size=size))

    def export_csv(self):
        if not self.records:
            return
        path = ask_save_path(self, tr('좌표 변환표 저장'), 'CSV (*.csv)', '.csv')
        if path:
            R.export_points_csv(path, self.records)
            self.set_status(tr('저장됨: {path}', path=path))

    def export_html(self):
        pts = [r for r in self.records if r.lat is not None and r.include
               and self.styles.get(r.species, {}).get('visible', True)]
        if not pts:
            QMessageBox.information(self, APP_NAME, tr('표시할 좌표가 없습니다.'))
            return
        path = ask_save_path(self, tr('HTML 지도 저장'), 'HTML (*.html)', '.html')
        if not path:
            return
        data = {
            'species': [{'name': sp, 'label': self.display_label(sp, self.styles[sp]),
                         'color': self._html_color(self.styles[sp])} for sp in self.species_order()],
            'points': [{'sp': r.species, 'lat': r.lat, 'lon': r.lon, 'loc': r.locality, 'n': r.count,
                        'raw': r.coord_text, 'dms': r.dms()} for r in pts],
        }
        with open(path, 'w', encoding='utf-8') as fp:
            fp.write(html_template().replace('__DATA__', json.dumps(data, ensure_ascii=False)))
        self.set_status(tr('저장됨: {path}', path=path))
        QDesktopServices.openUrl(QUrl.fromLocalFile(path))

    @staticmethod
    def _html_color(s):
        f = s['fill'].lower()
        if s.get('hollow') or f in ('#ffffff', 'white', 'none'):
            return s['edge'] if s['edge'].lower() not in ('#ffffff', 'white') else '#333333'
        return s['fill']

    # ================= 데이터 입력 =================
    def load_file(self):
        path, _ = QFileDialog.getOpenFileName(self, tr('데이터 불러오기'), '',
                                              tr('엑셀/CSV (*.xlsx *.xlsm *.csv *.txt *.tsv);;모든 파일 (*.*)'))
        if not path:
            return
        try:
            headers, rows = R.read_table(path)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, APP_NAME, tr('파일을 읽지 못했습니다.\n{e}', e=e))
            return
        if not rows:
            QMessageBox.warning(self, APP_NAME, tr('데이터 행이 없습니다. 첫 행은 열 제목이어야 합니다.'))
            return
        self.import_table(headers, rows, os.path.basename(path))

    def paste_dialog(self):
        dlg = PasteDialog(self)
        if dlg.exec() == QDialog.Accepted and dlg.rows:
            self.import_table(dlg.headers, dlg.rows, tr('붙여넣기'), guess=dlg.guess)

    def import_table(self, headers, rows, title, guess=None):
        """표준 입력 양식이면 바로 불러오고, 아니면 열 지정 창을 띄운다."""
        mapping = R.template_mapping(headers)
        if mapping is None:
            MappingDialog(self, headers, rows, title, guess=guess).exec()
            return
        replace = True
        if self.records:
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Question)
            box.setWindowTitle(APP_NAME)
            box.setText(tr('{title}: 입력 양식 {n}행을 불러옵니다.\n지금 있는 기록 {m}건은 어떻게 할까요?',
                           title=title, n=len(rows), m=len(self.records)))
            b_add = box.addButton(tr('뒤에 추가'), QMessageBox.AcceptRole)
            b_rep = box.addButton(tr('지우고 바꾸기'), QMessageBox.DestructiveRole)
            box.addButton(tr('취소'), QMessageBox.RejectRole)
            box.setDefaultButton(b_add)
            box.exec()
            if box.clickedButton() not in (b_add, b_rep):
                return
            replace = box.clickedButton() is b_rep
        self.import_rows(rows, mapping, replace)

    def save_blank_template(self):
        path = ask_save_path(self, tr('빈 입력 양식 저장'), tr('엑셀 (*.xlsx)'), '.xlsx')
        if path:
            try:
                R.write_template(path)
            except Exception as e:  # noqa: BLE001
                QMessageBox.critical(self, APP_NAME, tr('저장 실패:\n{e}', e=e))
                return
            self.set_status(tr('입력 양식 저장됨: {path}', path=path))

    def export_excel(self, fmt='xlsx'):
        if not self.records:
            QMessageBox.information(self, APP_NAME, tr('내보낼 기록이 없습니다.'))
            return
        fmt = 'csv' if fmt == 'csv' else 'xlsx'   # QAction.triggered(bool)로 불려도 엑셀
        if fmt == 'csv':
            path = ask_save_path(self, tr('CSV로 내보내기'), 'CSV (*.csv)', '.csv')
        else:
            path = ask_save_path(self, tr('엑셀로 내보내기'), tr('엑셀 (*.xlsx)'), '.xlsx')
        if not path:
            return
        try:
            if fmt == 'csv':
                R.write_template_csv(path, self.records)
            else:
                R.write_template(path, self.records)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, APP_NAME, tr('저장 실패:\n{e}\n(엑셀에서 같은 파일이 열려 있으면 닫고 다시 시도하세요)', e=e))
            return
        if fmt == 'csv':
            self.set_status(tr('CSV로 저장됨: {path} ({n}건)', path=path, n=len(self.records)))
        else:
            self.set_status(tr('엑셀로 저장됨: {path} ({n}건)', path=path, n=len(self.records)))

    def export_template_csv(self):
        self.export_excel('csv')

    def import_rows(self, rows, mapping, replace):
        recs = R.build_records(rows, mapping)
        if replace:
            self.records = recs
            self.styles = {}
        else:
            self.records += recs
        self._last_ext = None
        self.data_changed()
        n_err = sum(1 for r in recs if r.lat is None)
        self.set_status(tr('{n}건 불러옴', n=len(recs)) +
                        (tr(' — 좌표 오류 {n}건(빨간 행)을 확인하세요.', n=n_err) if n_err else ''))

    def add_row(self):
        RecordDialog(self, None).exec()

    def edit_row(self):
        rows = self.selected_rows()
        if rows:
            RecordDialog(self, rows[0]).exec()

    def delete_rows(self):
        rows = self.selected_rows()
        if not rows:
            return
        if QMessageBox.question(self, APP_NAME, tr('선택한 {n}건을 삭제할까요?', n=len(rows))) != QMessageBox.Yes:
            return
        idx = set(rows)
        self.records = [r for i, r in enumerate(self.records) if i not in idx]
        self.data_changed()

    def toggle_include(self):
        rows = self.selected_rows()
        for i in rows:
            self.records[i].include = not self.records[i].include
        self.data_changed()
        self.select_rows(rows)

    def clear_all(self):
        if self.records and QMessageBox.question(self, APP_NAME, tr('모든 기록을 지울까요?')) == QMessageBox.Yes:
            self.records = []
            self.styles = {}
            self.data_changed()

    # ================= 프로젝트 · 저장 확인 =================
    def save_project(self, ask=False):
        path = self.project_path
        if ask or not path:
            path = ask_save_path(self, tr('프로젝트 저장'), tr('{app} 프로젝트', app=APP_NAME) + f' (*{PROJECT_EXT})', PROJECT_EXT)
            if not path:
                return False
        st = dict(self.st)
        st['extent'] = self.current_extent()
        st['width_cm'] = self.width_cm()
        try:
            st['dpi'] = int(float(self.out_dpi.currentText()))
        except ValueError:
            pass
        try:
            R.save_project(path, self.records, self.styles, st)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, APP_NAME, tr('프로젝트를 저장하지 못했습니다.\n{e}', e=e))
            return False
        self.project_path = path
        self.dirty = False
        self.update_title()
        self.set_status(tr('프로젝트 저장됨: {path}', path=path))
        return True

    def open_project(self):
        if not self.confirm_discard('다른 프로젝트를 열기'):
            return
        path, _ = QFileDialog.getOpenFileName(self, tr('프로젝트 열기'), '',
                                              tr('{app} 프로젝트', app=APP_NAME) + f' (*{PROJECT_EXT} *.distmap);;' + tr('모든 파일') + ' (*.*)')
        if not path:
            return
        try:
            recs, styles, st = R.load_project(path)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, APP_NAME, tr('프로젝트를 열지 못했습니다.\n{e}', e=e))
            return
        for sp, sty in styles.items():
            if 'custom_label' not in sty:  # 예전 프로젝트: 이름을 직접 고쳤던 경우만 유지
                sty['custom_label'] = bool(sty.get('label')) and sty.get('label') != sp
        self.records, self.styles = recs, styles
        if st.get('size_by_count') and 'count_scale' not in st:
            st['count_scale'] = '면적 ∝ 개체 수'  # 0.9.3 이전 프로젝트는 예전 모양 그대로
        self.st.update({k: v for k, v in st.items() if k in self.st})
        mapdraw.normalize_settings(self.st)
        self._check_preset_exists()
        self.refresh_setting_widgets()
        self.project_path = path
        self._last_ext = None
        self.data_changed()
        self.dirty = False
        self.update_title()

    def refresh_setting_widgets(self):
        """self.st 값을 설정 위젯에 다시 반영."""
        self._loading = True
        for key, (wdg, put) in self.binds.items():
            put(self.st[key])
        (self.r_merc if self.st['projection'] == 'merc' else self.r_pc).setChecked(True)
        for e, x in zip(self.ext_edits, self.st['extent']):
            e.setText(str(x))
        self.apply_size_unit(self.st['width_cm'])
        self.out_dpi.setCurrentText(str(self.st['dpi']))
        self._loading = False

    def current_settings_for_save(self):
        st = dict(self.st)
        st['width_cm'] = self.width_cm()
        try:
            st['dpi'] = int(float(self.out_dpi.currentText()))
        except ValueError:
            pass
        return st

    def reset_settings(self):
        r = QMessageBox.question(self, APP_NAME, tr('지도·출력 설정을 처음 기본값으로 되돌릴까요?\n(데이터와 종 기호는 그대로 둡니다)'))
        if r != QMessageBox.Yes:
            return
        self.st = dict(mapdraw.DEFAULT_SETTINGS)
        if self.st['font'] not in self.fonts:
            self.st['font'] = next((f for f in ('Arial', 'Helvetica', 'Liberation Sans', 'DejaVu Sans')
                                    if f in self.fonts), 'DejaVu Sans')
        clear_last_settings()
        self.refresh_setting_widgets()
        self.apply_label_parts()
        self.refresh_species()
        self._last_ext = None
        self.schedule_redraw()
        self.set_status(tr('설정을 기본값으로 되돌렸습니다.'))

    def mark_dirty(self):
        if self._loading:
            return
        if not self.dirty:
            self.dirty = True
            self.update_title()

    def update_title(self):
        name = os.path.basename(self.project_path) if self.project_path else tr('제목 없음')
        self.setWindowTitle(f'{"*" if self.dirty else ""}{name} — {APP_NAME} · {APP_FULL_NAME}')

    def confirm_discard(self, action='닫기'):
        """저장하지 않은 변경이 있으면 물어본다. 계속 진행해도 되면 True."""
        if not self.dirty or not (self.records or self.project_path):
            return True
        name = os.path.basename(self.project_path) if self.project_path else tr('현재 작업')
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Warning)
        box.setWindowTitle(APP_NAME)
        box.setText(tr('{name}에 저장하지 않은 변경 사항이 있습니다.\n{action} 전에 저장할까요?', name=name,
                       action=tr(action)))
        b_save = box.addButton(tr('저장'), QMessageBox.AcceptRole)
        b_no = box.addButton(tr('저장 안 함'), QMessageBox.DestructiveRole)
        box.addButton(tr('취소'), QMessageBox.RejectRole)
        box.setDefaultButton(b_save)
        box.exec()
        clicked = box.clickedButton()
        if clicked is b_save:
            return bool(self.save_project())
        return clicked is b_no

    def closeEvent(self, e):
        if self.confirm_discard('닫기'):
            self.redraw_timer.stop()
            save_last_settings(self.current_settings_for_save())
            e.accept()
        else:
            e.ignore()

    # ================= 지도 그리기 =================
    def current_extent(self):
        if self.st['preset'] == AUTO_PRESET:
            pts = [r for r in self.records if r.lat is not None and r.include
                   and self.styles.get(r.species, {}).get('visible', True)]
            return list(mapdraw.auto_extent([r.lon for r in pts], [r.lat for r in pts]))
        return list(self.st['extent'])

    def schedule_redraw(self):
        self.mark_dirty()
        self.redraw_timer.start()

    def redraw(self):
        self.apply_label_parts()
        st = dict(self.st)
        ext = self.current_extent()
        st['extent'] = ext
        st['width_cm'] = self.width_cm()
        key = (tuple(ext), st['projection'])
        # 화면을 출력과 같은 배치로: 출력 종이(W×H)가 캔버스에 꼭 맞도록 dpi를 정한다
        W, H = mapdraw.page_layout(st)[:2]
        cw, ch = self.canvas.width(), self.canvas.height()
        if cw > 50 and ch > 50:
            d = min(cw / W, ch / H) * 0.96
            ratio = getattr(self.canvas, 'device_pixel_ratio', 1) or 1
            self.fig._original_dpi = d
            self.fig.set_dpi(d * ratio)
            self.fig.set_size_inches(cw / d, ch / d, forward=False)
            pct = d / max(self.canvas.logicalDpiX(), 1) * 100
            self.page_lab.setText(tr('출력 {size} · 화면 {p:.0f}%  ', size=self.fmt_size(W, H), p=pct))
        self._page_in = (W, H)
        self.update_px_label()
        keep = None
        if self.ax is not None and self._last_ext == key:
            keep = (self.ax.get_xlim(), self.ax.get_ylim())
        try:
            self.ax, self.proj, self.artists = mapdraw.render(self.fig, self.md, self.records, self.styles, st,
                                                              fit_figure='page', clip_margin=0.6)
            used = getattr(self.fig, '_ptr_count_scale', None)
            self.count_scale_lab.setText(tr('→ {mode} 적용', mode=tr(used))
                                         if used and self.st.get('count_scale') == '자동' else '')
            self.update_level_info(*getattr(self.fig, '_ptr_level', ('110m', '110m')))
        except Exception as e:  # noqa: BLE001
            self.set_status(tr('그리기 오류: {e}', e=e))
            raise
        self.toolbar.update()
        self.toolbar.push_current()  # 전체 범위를 '처음 화면'으로
        self.toolbar.set_history_buttons()
        if keep:
            self.ax.set_xlim(*keep[0])
            self.ax.set_ylim(*keep[1])
            self.toolbar.push_current()
        self._last_ext = key
        self._hl = None
        if self.selected_rows():
            self.on_table_select()
        else:
            self.canvas.draw_idle()

    def on_pick(self, event):
        groups = self.artists.get(event.artist)
        if not groups or not len(event.ind):
            return
        group = groups[event.ind[0]]
        self.select_rows(group)
        if len(group) > 1:
            locs = ' / '.join(dict.fromkeys(self.records[i].locality for i in group if self.records[i].locality))
            n = sum(self.records[i].count for i in group)
            sps = ', '.join(dict.fromkeys(self.records[i].species for i in group))
            self.set_status(tr('{sp} | {g}건 묶음 · {n}개체 | {locs}', sp=sps, g=len(group), n=n, locs=locs))

    def on_table_select(self):
        rows = self.selected_rows()
        if not rows or self.ax is None:
            return
        rs = [self.records[i] for i in rows if i < len(self.records)]
        if self._hl is not None:
            try:
                self._hl.remove()
            except ValueError:
                pass
            self._hl = None
        pts = [x for x in rs if x.lat is not None]
        if pts:
            x, y = self.proj.fwd([p.lon for p in pts], [p.lat for p in pts])
            self._hl, = self.ax.plot(x, y, ls='none', marker='o', ms=18 if len(pts) == 1 else 12,
                                     mfc='none', mec='#ff2a6d', mew=2.0, zorder=40, clip_on=True)
        if len(rs) == 1:
            r = rs[0]
            self.set_status(tr('{sp} | {n}개체 | {dms} | {loc}', sp=r.species, n=r.count, dms=r.dms(), loc=r.locality) if r.lat is not None
                            else f'{r.species} | {r.status}')
        self.canvas.draw_idle()

    def event_lonlat(self, event):
        """지도 위 마우스 위치 → (위도, 경도). 지도 밖이면 None."""
        if event.inaxes is None or self.proj is None or event.xdata is None or event.ydata is None:
            return None
        lon = float(event.xdata)
        lat = float(self.proj.inv_lat(event.ydata))
        if not (-90 <= lat <= 90):
            return None
        lon = (lon + 180) % 360 - 180 if not (-180 <= lon <= 180) else lon
        return lat, lon

    def on_map_press(self, event):
        self._rpress = (event.x, event.y) if event.button == 3 else None

    def on_map_release(self, event):
        # 오른쪽 버튼을 끌지 않고 눌렀다 뗐을 때만 메뉴 (확대 도구의 오른쪽 끌기 = 축소는 그대로)
        if event.button != 3 or self._rpress is None:
            return
        x0, y0 = self._rpress
        self._rpress = None
        if abs(event.x - x0) > 4 or abs(event.y - y0) > 4:
            return
        ll = self.event_lonlat(event)
        if ll is None:
            return
        self.show_map_menu(*ll)

    def show_map_menu(self, lat, lon, pos=None):
        dd = f'{lat:.5f}, {lon:.5f}'
        dms = f'{to_dms(lat, "lat")} {to_dms(lon, "lon")}'
        m = QMenu(self)
        m.addAction(tr('이 위치에 새 기록 추가…'), lambda: self.add_record_at(lat, lon, None))
        rows = [i for i in self.selected_rows() if i < len(self.records)]
        if rows:
            ref = self.records[rows[0]]
            if ref.species:
                m.addAction(tr('이 위치에 같은 종 기록 추가 ({sp})…', sp=ref.species),
                            lambda: self.add_record_at(lat, lon, ref))
        m.addSeparator()
        m.addAction(tr('좌표 복사 (DD): {c}', c=dd), lambda: self.copy_text(dd))
        m.addAction(tr('좌표 복사 (DMS): {c}', c=dms), lambda: self.copy_text(dms))
        m.addAction(tr('좌표 복사 (위도⇥경도, 엑셀 두 칸)'),
                    lambda: self.copy_text(f'{lat:.5f}\t{lon:.5f}'))
        self._map_menu = m          # 테스트용
        m.popup(pos or QCursor.pos())

    def copy_text(self, text):
        QApplication.clipboard().setText(text)
        self.set_status(tr('복사됨: {t}', t=text.replace('\t', '  ')))

    def add_record_at(self, lat, lon, ref=None):
        """지도에서 고른 위치로 기록 추가 창을 연다 (ref가 있으면 그 종 이름을 미리 채움)."""
        t = R.Record(raw_lat=f'{lat:.5f}', raw_lon=f'{lon:.5f}')
        if ref is not None:
            t.set_names(ref.family, ref.genus, ref.epithet, ref.author, ref.subgenus, ref.subspecies)
        dlg = RecordDialog(self, None, template=t)
        self._rec_dlg = dlg         # 테스트용
        return dlg.exec()

    def on_motion(self, event):
        if event.inaxes is None or self.proj is None:
            self.coord_lab.setText('')
            return
        lon = event.xdata
        lat = float(self.proj.inv_lat(event.ydata))
        self.coord_lab.setText(f'{to_dms(lat, "lat")} {to_dms(lon, "lon")}   ({lat:.4f}, {lon:.4f})')

    def change_language(self, code):
        i18n.set_language(code)
        if code == i18n.LANG:   # 지금 언어로 되돌림 → 안내 필요 없음
            return
        QMessageBox.information(self, APP_NAME, '프로그램을 다시 시작하면 한국어로 표시됩니다.' if code == 'ko'
                                else 'The program will be shown in English after restart.')

    def show_help(self):
        dlg = QDialog(self)
        dlg.setWindowTitle(tr('사용법'))
        dlg.resize(760, 640)
        lay = QVBoxLayout(dlg)
        tb = QTextBrowser()
        tb.setPlainText(HELP_TEXT_EN if i18n.LANG == 'en' else HELP_TEXT)
        lay.addWidget(tb)
        dlg.exec()


# ──────────────────────────────────────────────────────────────
# 대화상자
class MappingDialog(QDialog):
    def __init__(self, app, headers, rows, title, guess=None):
        super().__init__(app)
        self.app, self.rows = app, rows
        self.setWindowTitle(tr('열 지정 — {title}', title=title))
        self.resize(760, 520)
        lay = QVBoxLayout(self)
        lay.addWidget(hint(tr('표준 입력 양식(파일 → 빈 입력 양식 저장)과 열 제목이 다르므로, 각 항목이 들어 있는 열을 고르세요.\n'
                           '· 이름: 과·속·종·명명자가 따로 있으면 각각 지정하세요. 학명이 한 칸에 있으면 "종"만 '
                           '지정해도 속·종·명명자로 나눠 읽습니다.\n'
                           '· 좌표: 위도·경도가 따로 있으면 두 칸을, 한 칸에 함께 있으면 "좌표"를, '
                           '라벨 문장 속에 있으면 "라벨"을 지정하세요. 여러 개를 지정하면 행마다 '
                           '위도·경도 → 좌표 → 라벨 순으로 값이 있는 칸을 씁니다.\n'
                           '· 채집지 칸이 없으면 라벨에서 채집지 부분(예: Korea: … )만 떼어 씁니다.')))
        det = guess if guess is not None else R.detect_columns(headers)
        grid = QGridLayout()
        self.cbs = {}
        for i, (k, t) in enumerate((('family', '과'), ('genus', '속'), ('species', '종 (또는 학명 전체)'),
                                    ('author', '명명자'), ('epithet', '종소명 (따로 있을 때)'),
                                    ('subgenus', '아속'), ('subspecies', '아종'),
                                    ('count', '개체 수'), ('locality', '채집지'), ('label', '라벨 (좌표 포함 문장)'),
                                    ('lat', '위도'), ('lon', '경도'), ('coord', '좌표 (위·경도 한 칸)'))):
            cb = ComboBox()
            cb.addItems([''] + headers)
            cb.setCurrentText(det.get(k, ''))
            grid.addWidget(QLabel(tr(t)), i // 2, (i % 2) * 2)
            grid.addWidget(cb, i // 2, (i % 2) * 2 + 1)
            self.cbs[k] = cb
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        lay.addLayout(grid)
        t = QTableWidget(min(8, len(rows)), len(headers))
        t.setHorizontalHeaderLabels(headers)
        t.setEditTriggers(QAbstractItemView.NoEditTriggers)
        for i, r in enumerate(rows[:8]):
            for j, h in enumerate(headers):
                t.setItem(i, j, QTableWidgetItem(str(r.get(h, ''))))
        t.resizeColumnsToContents()
        for j in range(len(headers)):
            t.setColumnWidth(j, min(t.columnWidth(j), 320))
        lay.addWidget(t, 1)
        row = QHBoxLayout()
        self.replace = QCheckBox(tr('기존 데이터를 지우고 바꾸기'))
        self.replace.setChecked(not app.records)
        row.addWidget(self.replace)
        n = QLabel(tr('{n}행', n=len(rows)))
        n.setStyleSheet(HINT)
        row.addWidget(n)
        row.addStretch(1)
        bb = QDialogButtonBox()
        bb.addButton(tr('불러오기'), QDialogButtonBox.AcceptRole)
        bb.addButton(tr('취소'), QDialogButtonBox.RejectRole)
        bb.accepted.connect(self.ok)
        bb.rejected.connect(self.reject)
        row.addWidget(bb)
        lay.addLayout(row)

    def ok(self):
        m = {k: cb.currentText() for k, cb in self.cbs.items()}
        if not (m['species'] or m['genus'] or m['epithet']):
            if QMessageBox.question(self, APP_NAME, tr('이름(학명·속·종) 열이 지정되지 않았습니다. '
                                                    '모두 한 종으로 처리할까요?')) != QMessageBox.Yes:
                return
        if not ((m['lat'] and m['lon']) or m['coord'] or m['label']):
            QMessageBox.warning(self, APP_NAME, tr('좌표가 들어 있는 열(위도+경도, 좌표, 라벨 중 하나)을 지정하세요.'))
            return
        self.accept()
        self.app.import_rows(self.rows, m, self.replace.isChecked())


class PasteDialog(QDialog):
    def __init__(self, app):
        super().__init__(app)
        self.setWindowTitle(tr('붙여넣기로 입력'))
        self.resize(900, 480)
        self.headers, self.rows, self.guess = [], [], {}
        self._user_header = False
        lay = QVBoxLayout(self)
        lay.addWidget(hint(tr('엑셀에서 복사한 표를 그대로 붙여넣으세요 (열은 탭으로 구분).\n'
                           '· 입력 양식의 열 제목(Family, Genus, Subgenus, Species, Subspecies, Author, No. of specimens, '
                           'label, Locality, Latitude, Longitude)까지 함께 복사하면 열 지정 없이 바로 들어갑니다.\n'
                           '· 그 밖의 표는 다음 화면에서 각 열이 어떤 항목인지 지정합니다.\n'
                           '· 위도·경도 칸이 비어 있는 행은 라벨 문장 속 좌표를 대신 읽습니다.')))
        self.text = QPlainTextEdit()
        self.text.setLineWrapMode(QPlainTextEdit.NoWrap)
        self.text.textChanged.connect(self.on_text)
        lay.addWidget(self.text, 1)
        row = QHBoxLayout()
        self.header = QCheckBox(tr('첫 줄은 열 제목'))
        self.header.setChecked(True)
        self.header.clicked.connect(lambda *_: setattr(self, '_user_header', True))
        row.addWidget(self.header)
        self.info = QLabel('')
        self.info.setStyleSheet(HINT)
        row.addWidget(self.info, 1)
        bb = QDialogButtonBox()
        bb.addButton(tr('다음'), QDialogButtonBox.AcceptRole)
        bb.addButton(tr('취소'), QDialogButtonBox.RejectRole)
        bb.accepted.connect(self.ok)
        bb.rejected.connect(self.reject)
        row.addWidget(bb)
        lay.addLayout(row)
        self.text.setFocus()

    def on_text(self):
        txt = self.text.toPlainText()
        lines = [l for l in txt.splitlines() if l.strip()]
        if not lines:
            self.info.setText('')
            return
        if not self._user_header:
            self.header.setChecked(R.looks_like_header(lines[0].split('\t')))
        ncol = max(len(l.split('\t')) for l in lines)
        n = len(lines) - (1 if self.header.isChecked() else 0)
        self.info.setText(tr('  {n}행 · {c}열', n=n, c=ncol))

    def ok(self):
        txt = self.text.toPlainText()
        if not txt.strip():
            return
        self.headers, self.rows, _, self.guess = R.parse_pasted(txt, self.header.isChecked())
        self.accept()


class RecordDialog(QDialog):
    def __init__(self, app, index, template=None):
        super().__init__(app)
        self.app, self.index = app, index
        r = app.records[index] if index is not None else (template or R.Record())
        self.setWindowTitle(tr('기록 수정') if index is not None else tr('기록 추가'))
        self.setMinimumWidth(560)
        form = QFormLayout()

        def combo(values, cur):
            cb = ComboBox()
            cb.setEditable(True)
            cb.addItems(sorted({v for v in values if v}, key=natural_key))
            cb.setCurrentText(cur)
            return cb
        self.fam = combo((x.family for x in app.records), r.family)
        self.gen = combo((x.genus for x in app.records), r.genus)
        self.sg = combo((x.subgenus for x in app.records), r.subgenus)
        self.ep = combo((x.epithet for x in app.records), r.epithet)
        self.ssp = combo((x.subspecies for x in app.records), r.subspecies)
        self.au = combo((x.author for x in app.records), r.author)
        self.full = QLineEdit()
        self.full.setPlaceholderText(tr('학명 전체를 붙여넣고 Enter → 속·아속·종·아종·명명자로 나눔'))
        self.full.returnPressed.connect(self.split_full)
        self.raw = QLineEdit(r.raw)
        self.lat = QLineEdit(r.raw_lat)
        self.lon = QLineEdit(r.raw_lon)
        self.loc = QLineEdit(r.locality)
        self.inc = QCheckBox(tr('지도에 포함'))
        self.inc.setChecked(r.include)
        form.addRow(tr('과'), self.fam)
        form.addRow(tr('속'), self.gen)
        form.addRow(tr('아속'), self.sg)
        form.addRow(tr('종'), self.ep)
        form.addRow(tr('아종'), self.ssp)
        form.addRow(tr('명명자'), self.au)
        form.addRow(tr('(학명 나누기)'), self.full)
        self.cnt = SpinBox()
        self.cnt.setRange(1, 1000000)
        self.cnt.setValue(max(int(r.count or 1), 1))
        form.addRow(tr('개체 수'), self.cnt)
        self.lab = QLineEdit(r.label)
        self.lab.setPlaceholderText(tr('위도·경도·좌표가 비어 있으면 여기서 좌표를 읽습니다'))
        self.lab.textChanged.connect(self.check)
        form.addRow(tr('라벨'), self.lab)
        form.addRow(tr('좌표 (한 칸)'), self.raw)
        form.addRow(tr('또는 위도'), self.lat)
        form.addRow(tr('경도'), self.lon)
        form.addRow(tr('채집지'), self.loc)
        form.addRow('', self.inc)
        self.msg = QLabel('')
        self.msg.setWordWrap(True)
        for e in (self.raw, self.lat, self.lon):
            e.textChanged.connect(self.check)
        bb = QDialogButtonBox()
        bb.addButton(tr('확인'), QDialogButtonBox.AcceptRole)
        bb.addButton(tr('취소'), QDialogButtonBox.RejectRole)
        bb.accepted.connect(self.ok)
        bb.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(self.msg)
        lay.addWidget(bb)
        self.check()

    def split_full(self):
        n = R.parse_name(self.full.text())
        if n['genus']:
            self.gen.setCurrentText(n['genus'])
            self.sg.setCurrentText(n['subgenus'])
            self.ep.setCurrentText(n['epithet'])
            self.ssp.setCurrentText(n['subspecies'])
            self.au.setCurrentText(n['author'])
            self.full.clear()

    def _make(self):
        r = R.Record(raw=self.raw.text().strip(), raw_lat=self.lat.text().strip(),
                     raw_lon=self.lon.text().strip(), locality=self.loc.text().strip(),
                     include=self.inc.isChecked(), count=self.cnt.value(), label=self.lab.text().strip())
        r.set_names(self.fam.currentText(), self.gen.currentText(), self.ep.currentText(),
                    self.au.currentText(), self.sg.currentText(), self.ssp.currentText())
        return r.reparse()

    def check(self):
        r = self._make()
        if r.lat is None:
            self.msg.setStyleSheet('color:#b00020')
            self.msg.setText(r.status)
        else:
            self.msg.setStyleSheet('color:#1a7f37')
            self.msg.setText(f'→ {r.dms()}  ({r.lat:.5f}, {r.lon:.5f}) {r.status}')

    def ok(self):
        if self.full.text().strip():
            self.split_full()
        r = self._make()
        if self.index is None:
            self.app.records.append(r)
        else:
            self.app.records[self.index] = r
        self.accept()
        self.app.data_changed()


ICON_FILE = 'app.ico'   # 창·작업표시줄 아이콘 (빌드 시 --add-data 로 함께 넣기)


def main():
    if sys.platform == 'win32':
        # python app.py 로 실행해도 작업표시줄에 파이썬 대신 P-Tr 아이콘이 보이도록
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('ptiliids.P-Tr')
        except Exception:  # noqa: BLE001
            pass
    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    i18n.init_language()
    icon = mapdraw.resource_path(ICON_FILE)
    if os.path.exists(icon):          # 아이콘 파일이 없으면 기본 아이콘 그대로
        app.setWindowIcon(QIcon(icon))
    try:
        w = MainWindow()
    except Exception as e:  # noqa: BLE001
        QMessageBox.critical(None, APP_NAME, tr('시작하지 못했습니다.\n{e}', e=e))
        raise
    w.show()
    sys.exit(app.exec())


if __name__ == '__main__':
    main()
