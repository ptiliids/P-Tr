"""지도 자료 관리 창(Natural Earth 1:50m·1:10m 받기/불러오기/삭제)과 나라 고르기 창."""

import os
import time

from PySide6.QtCore import Qt, QThread, Signal, QTimer, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog, QGridLayout, QGroupBox, QHBoxLayout, QLabel,
    QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QProgressBar, QPushButton, QVBoxLayout,
)

import nedata
from i18n import tr

APPROX_MB = {'50m': '≈ 6 MB', '10m': '≈ 20–50 MB'}


class Worker(QThread):
    progress = Signal(str, float)
    finished_with = Signal(object, str)   # 결과, 오류 메시지('' = 성공, 'cancelled')

    def __init__(self, fn, *args):
        super().__init__()
        self.fn, self.args = fn, args
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        try:
            res = self.fn(*self.args, progress=lambda m, f: self.progress.emit(m, f),
                          **({'cancelled': lambda: self._cancel} if self.fn is nedata.install_level else {}))
            self.finished_with.emit(res, '')
        except nedata.Cancelled:
            self.finished_with.emit(None, 'cancelled')
        except Exception as e:  # noqa: BLE001
            self.finished_with.emit(None, str(e))


def _status_text(meta):
    if not meta:
        return tr('없음')
    pov = meta.get('pov') or ''
    pv = tr('기본 경계') if not pov else tr('{c} 관점', c=nedata.POV_NAMES.get(pov, pov))
    size = meta.get('size')
    s = tr('설치됨') + f' · {pv}'
    if size:
        s += f' · {size / 1e6:.1f} MB'
    if meta.get('built'):
        s += f" · {meta['built']}"
    return s


class DataDialog(QDialog):
    def __init__(self, parent=None, app_name='P-Tr'):
        super().__init__(parent)
        self.app_name = app_name
        self.setWindowTitle(tr('지도 자료 관리'))
        self.setMinimumWidth(780)
        self.changed = False
        self.worker = None
        lay = QVBoxLayout(self)
        intro = QLabel(tr('1:110m 세계 지도는 늘 들어 있습니다. 좁은 범위를 자세히 그리려면 1:50m·1:10m 자료를 추가하세요 '
                          '(처음 한 번만, 인터넷 필요). 추가한 자료는 이 컴퓨터에 저장되고, 지도 범위와 출력 크기에 맞춰 '
                          '자동으로 골라 씁니다.'))
        intro.setWordWrap(True)
        lay.addWidget(intro)

        g = QGroupBox(tr('Natural Earth 지도 자료'))
        gl = QGridLayout(g)
        gl.addWidget(QLabel('<b>1:110m</b>'), 0, 0)
        gl.addWidget(QLabel(tr('내장 · 세계 · 기본 경계')), 0, 1, 1, 4)
        self.rows = {}
        for r, lv in enumerate(('50m', '10m'), start=1):
            gl.addWidget(QLabel(f'<b>1:{lv}</b>'), r, 0)
            st = QLabel()
            st.setWordWrap(True)
            st.setMinimumWidth(260)
            gl.addWidget(st, r, 1)
            pov = None
            if lv == '10m':
                pov = QComboBox()
                for code, name in nedata.POVS:
                    pov.addItem(tr('기본 경계 (사실상)') if not code else f'{code.upper()} — {name}', code)
                pov.setToolTip(tr('나라 경계를 어느 나라의 관점으로 그릴지 (분쟁 지역 표시가 달라짐). '
                                  'Natural Earth는 1:10m에만 관점판을 제공합니다.'))
                gl.addWidget(pov, r, 2)
            b_get = QPushButton(tr('인터넷에서 받기'))
            b_get.clicked.connect(lambda _=False, lv=lv: self.download(lv))
            b_del = QPushButton(tr('삭제'))
            b_del.clicked.connect(lambda _=False, lv=lv: self.remove(lv))
            gl.addWidget(b_get, r, 3)
            gl.addWidget(b_del, r, 4)
            self.rows[lv] = (st, pov, b_get, b_del)
        gl.setColumnStretch(1, 1)
        lay.addWidget(g)

        g = QGroupBox(tr('직접 받은 파일로 추가'))
        gl = QVBoxLayout(g)
        t = QLabel(tr('인터넷 연결이 막혀 있으면 naturalearthdata.com에서 해상도(10m·50m)별로 아래 파일을 받아 '
                      '선택하세요 (zip 그대로, 또는 .shp·.geojson). 필수: Admin 0 – Countries(또는 관점판), '
                      'Coastline. 선택: Lakes, Admin 1 – States, provinces (boundary lines).'))
        t.setWordWrap(True)
        gl.addWidget(t)
        row = QHBoxLayout()
        b = QPushButton(tr('파일 선택…'))
        b.clicked.connect(self.import_files)
        row.addWidget(b)
        b = QPushButton(tr('폴더 선택…'))
        b.clicked.connect(self.import_folder)
        row.addWidget(b)
        b = QPushButton(tr('Natural Earth 사이트 열기'))
        b.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(nedata.NE_PAGE)))
        row.addWidget(b)
        row.addStretch(1)
        gl.addLayout(row)
        lay.addWidget(g)

        self.prog = QProgressBar()
        self.prog.setRange(0, 1000)
        self.prog.setVisible(False)
        self.msg = QLabel('')
        self.msg.setWordWrap(True)
        self.msg.setStyleSheet('color:#555')
        row = QHBoxLayout()
        row.addWidget(self.prog, 1)
        self.b_cancel = QPushButton(tr('취소'))
        self.b_cancel.setVisible(False)
        self.b_cancel.clicked.connect(self.cancel)
        row.addWidget(self.b_cancel)
        lay.addLayout(row)
        lay.addWidget(self.msg)

        row = QHBoxLayout()
        self.folder_lab = QLabel(tr('저장 폴더: {path}', path=nedata.data_dir()))
        self.folder_lab.setStyleSheet('color:#777')
        self.folder_lab.setTextInteractionFlags(Qt.TextSelectableByMouse)
        row.addWidget(self.folder_lab, 1)
        b = QPushButton(tr('폴더 열기'))
        b.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(nedata.data_dir())))
        row.addWidget(b)
        lay.addLayout(row)
        src = QLabel(tr('지도 출처: Natural Earth (퍼블릭 도메인) — naturalearthdata.com'))
        src.setStyleSheet('color:#777')
        lay.addWidget(src)
        bb = QDialogButtonBox(QDialogButtonBox.Close)
        bb.button(QDialogButtonBox.Close).setText(tr('닫기'))
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)
        self._last_msg, self._last_t = '', 0.0
        self.tick = QTimer(self)
        self.tick.setInterval(1000)
        self.tick.timeout.connect(self._on_tick)
        self.refresh()

    # ----------
    def _on_tick(self):
        """진행 표시가 멈춰 있으면 기다린 시간을 보여 줌 (서버 응답 대기 중임을 알 수 있게)"""
        if self.worker is None:
            return
        n = int(time.time() - self._last_t)
        if n >= 2:
            self.msg.setText(f'{self._last_msg}   ' + tr('(응답 기다리는 중 {n}초)', n=n))

    def refresh(self):
        inst = nedata.installed()
        busy = self.worker is not None
        for lv, (st, pov, b_get, b_del) in self.rows.items():
            m = inst.get(lv)
            st.setText(_status_text(m) if m else tr('없음') + f'  ({tr("받을 크기")} {APPROX_MB[lv]})')
            b_get.setText(tr('다시 받기') if m else tr('인터넷에서 받기'))
            b_get.setEnabled(not busy)
            b_del.setEnabled(bool(m) and not busy)
            if pov is not None:
                pov.setEnabled(not busy)
                if m and not busy:
                    i = pov.findData(m.get('pov') or '')
                    if i >= 0:
                        pov.setCurrentIndex(i)

    def _start(self, fn, *args, done=None):
        self.worker = Worker(fn, *args)
        self.worker.progress.connect(self._on_progress)
        self.worker.finished_with.connect(lambda res, err: self._finished(res, err, done))
        self.prog.setValue(0)
        self.prog.setVisible(True)
        self.b_cancel.setVisible(fn is nedata.install_level)
        self.refresh()
        self._last_msg, self._last_t = self.msg.text(), time.time()
        self.tick.start()
        self.worker.start()

    def _on_progress(self, msg, f):
        self.prog.setValue(int(max(0.0, min(1.0, f)) * 1000))
        self.msg.setText(msg)
        self._last_msg, self._last_t = msg, time.time()

    def _finished(self, res, err, done):
        self.worker.wait()
        self.worker = None
        self.tick.stop()
        self.prog.setVisible(False)
        self.b_cancel.setVisible(False)
        if err == 'cancelled':
            self.msg.setText(tr('취소했습니다.'))
        elif err:
            self.msg.setText('')
            QMessageBox.warning(self, self.app_name, tr('지도 자료를 만들지 못했습니다.\n{e}', e=err[:1500]) + '\n\n'
                                + tr('자세한 기록: {path}', path=os.path.join(nedata.data_dir(), 'download.log')))
        else:
            self.changed = True
            if done:
                done(res)
        self.refresh()

    def cancel(self):
        if self.worker:
            self.worker.cancel()

    def download(self, lv):
        pov = ''
        if lv == '10m':
            pov = self.rows['10m'][1].currentData() or ''
        self.msg.setText(tr('받는 중…'))
        self._start(nedata.install_level, lv, pov,
                    done=lambda res: self.msg.setText(tr('1:{lv} 지도 자료를 추가했습니다.', lv=lv)))

    def remove(self, lv):
        if QMessageBox.question(self, self.app_name, tr('1:{lv} 지도 자료를 지울까요?\n(필요하면 다시 받을 수 있습니다)', lv=lv)) \
                != QMessageBox.Yes:
            return
        nedata.remove_level(lv)
        self.changed = True
        self.msg.setText(tr('1:{lv} 지도 자료를 지웠습니다.', lv=lv))
        self.refresh()

    def _import(self, paths):
        if not paths:
            return

        def done(res):
            ok, skipped = res
            lines = []
            if ok:
                lines.append(tr('추가함: {items}', items=', '.join(
                    f'1:{lv}' + (f' ({p.upper()})' if p else '') for lv, p in ok)))
            for lv, miss in skipped:
                lines.append(tr('1:{lv} — 필수 파일이 없어 건너뜀: {files}', lv=lv, files=', '.join(
                    {'countries': 'Admin 0 – Countries', 'coast': 'Coastline'}[m] for m in miss)))
            if not ok and not skipped:
                lines.append(tr('Natural Earth 파일을 찾지 못했습니다. 파일 이름(ne_10m_coastline 등)을 바꾸지 마세요.'))
            self.msg.setText('\n'.join(lines))
        self.msg.setText(tr('만드는 중…'))
        self._start(nedata.import_files, paths, done=done)

    def import_files(self):
        paths, _ = QFileDialog.getOpenFileNames(self, tr('Natural Earth 파일 선택'), '',
                                                tr('Natural Earth (*.zip *.shp *.geojson *.json)'))
        self._import(paths)

    def import_folder(self):
        d = QFileDialog.getExistingDirectory(self, tr('Natural Earth 파일이 있는 폴더'))
        if d:
            self._import([d])

    def reject(self):
        if self.worker:
            if QMessageBox.question(self, self.app_name, tr('작업 중입니다. 취소하고 닫을까요?')) != QMessageBox.Yes:
                return
            self.worker.cancel()
            self.worker.wait(15000)
        super().reject()


class CountryDialog(QDialog):
    """나라 고르기 (체크 목록 + 검색)"""

    def __init__(self, countries, selected, title, parent=None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.resize(420, 560)
        sel = set(selected)
        lay = QVBoxLayout(self)
        self.filter = QLineEdit()
        self.filter.setPlaceholderText(tr('검색 (이름 또는 코드)'))
        self.filter.textChanged.connect(self._filter)
        lay.addWidget(self.filter)
        self.only = QCheckBox(tr('고른 나라만 보기'))
        self.only.toggled.connect(lambda *_: self._filter(self.filter.text()))
        lay.addWidget(self.only)
        self.lst = QListWidget()
        for code, name in countries:
            it = QListWidgetItem(f'{name}  ({code})')
            it.setData(Qt.UserRole, code)
            it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Checked if code in sel else Qt.Unchecked)
            self.lst.addItem(it)
        lay.addWidget(self.lst, 1)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.button(QDialogButtonBox.Ok).setText(tr('확인'))
        bb.button(QDialogButtonBox.Cancel).setText(tr('취소'))
        b = bb.addButton(tr('모두 해제'), QDialogButtonBox.ResetRole)
        b.clicked.connect(lambda: [self.lst.item(i).setCheckState(Qt.Unchecked) for i in range(self.lst.count())])
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _filter(self, text):
        t = text.strip().lower()
        for i in range(self.lst.count()):
            it = self.lst.item(i)
            hide = bool(t) and t not in it.text().lower()
            if self.only.isChecked() and it.checkState() != Qt.Checked:
                hide = True
            it.setHidden(hide)

    def codes(self):
        return [self.lst.item(i).data(Qt.UserRole) for i in range(self.lst.count())
                if self.lst.item(i).checkState() == Qt.Checked]
