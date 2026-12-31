"""OptiCalc / Bench edition. Reuse the original solver, history and input parser."""
import re
from PySide6.QtCore import Qt, QPoint
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap, QIcon, QFont
from PySide6.QtWidgets import (
    QComboBox, QFrame, QLabel, QScrollArea, QPushButton, QMenu, QSizePolicy,
    QVBoxLayout, QWidget,
)
from .editor import Editor, box, button, label
from .main_window import Window
from .tokens import palette
from .typography import Reading, ui_font, mono_font
from core.catalog import REG


DIRECT = {"angle", "length", "curve"}
PRIORITY = {
    "surface_spec": "dR N dn dh pv rms rmsW lower upper",
    "dof": "totalDOF s sensorDist sNear sFar dofImg ext H dofImgHalf frontDOF backDOF N W m",
    "curve": "R C", "angle": "° DMS rad", "length": "mm μm nm",
    "trig": "A sin cos tan", "triangle": "h A b k a B",
    "sag": "z R D", "fabrication": "ET CT minT clearT K mass",
    "aperture": "f P W N", "camera": "cw ch gx gy H V",
    "steepness": "Rmin Cmax zmax theta u", "lens_power": "f R1 R2 phi q",
    "airgap": "hSpacer t0 gEdge gMin", "doublet": "f f1 f2 d BFL",
    "achromat": "f f1 f2 phi1 phi2", "diffraction": "mtf fc fNyq W Q",
    "plate": "d n dz dy opl", "wavefront": "hPV N wTrans wRefl rmsTrans rmsRefl",
}


def ordered_outputs(key, pair):
    rank = PRIORITY[key].split()
    known = set(pair)
    if key == "sag" and "z" in pair:
        rank.insert(0, "R" if known & {"D", "r"} else "D")
    if key == "camera" and "f" not in known:
        rank.insert(0, "f")
    if key == "camera" and "px" not in known:
        rank.insert(0, "px")
    if key == "camera" and "py" not in known:
        rank.insert(0, "py")
    if key == "steepness" and not known & {"r", "D"}:
        rank.insert(0, "D")
    if key == "lens_power" and "q" in known:
        rank = ["R1", "R2"] + rank
    if key == "diffraction":
        rank = ["W", "p", "wrms"] + rank
    if key == "dof" and "N" not in known:
        rank.insert(0, "N")
    elif key == "dof" and "s" not in known:
        rank.insert(0, "s")
    return [k for k in dict.fromkeys(rank + list(REG[key].labels)) if k not in known]


def glyph(code, color):
    pix = QPixmap(40, 40)
    pix.fill(Qt.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(color), 2.4, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    if code == -1:
        p.drawPolyline([QPoint(9, 21), QPoint(17, 29), QPoint(31, 12)])
    elif code:
        font = QFont("Segoe MDL2 Assets")
        font.setPixelSize(31)
        p.setFont(font)
        p.drawText(pix.rect(), Qt.AlignCenter, chr(code))
    else:
        p.drawRoundedRect(14, 14, 19, 21, 3, 3)
        p.drawPolyline([QPoint(10, 26), QPoint(6, 26), QPoint(6, 6), QPoint(24, 6), QPoint(24, 10)])
    p.end()
    pix.setDevicePixelRatio(2)
    return QIcon(pix)

class BenchEditor(Editor):
    def __init__(self, key, cfg):
        super().__init__(key, cfg)
        self.direct = key in DIRECT
        self.order = None
        self.mains = [ordered_outputs(key, pair)[0] for pair in self.mod.modes]
        root = self.layout()
        top = root.itemAt(0).widget().layout()
        self.goal = QComboBox()
        for k in dict.fromkeys(self.mains):
            self.goal.addItem("求 " + self._name(k), k)
        self.goal.activated.connect(self.pick_goal)
        top.insertWidget(0, self.goal)
        self.goal.setVisible(not self.direct and self.goal.count() > 1)
        self.free = button("自由编辑", self.sync_rows)
        self.free.setCheckable(True)
        top.addWidget(self.free)
        self.free.setVisible(not self.direct)
        if key == "camera":
            self.model.setItemText(1, "有限共轭")
            self.model.setToolTip("有限共轭使用薄透镜模型")
        self.choice.setMinimumContentsLength(4)
        self.choice.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        self.choice.setMinimumWidth(80)
        for i, pair in enumerate(self.mod.modes):
            if key == "camera":
                caption = self._name(pair[-1]).replace("有效焦距 f", "焦距 f")
            elif key in ("diffraction", "wavefront"):
                caption = self._name(pair[-1])
                if key == "diffraction" and "p" not in pair:
                    caption = "工作 F# + Q"
            elif key in ("fabrication", "airgap"):
                varying = set().union(*self.mod.modes) - set.intersection(*map(set, self.mod.modes))
                caption = " + ".join(self._name(k) for k in pair if k in varying)
            else:
                caption = self.choice.itemText(i)
            self.choice.setItemText(i, caption)
            self.choice.setItemData(i, " + ".join(map(self._name, pair)), Qt.ToolTipRole)
        readout = box(root, True, "readout", 13)
        root.insertWidget(1, readout.parentWidget())
        self.caption = label("", "caption")
        self.value = Reading()
        self.value.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.value.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        self.value.setMinimumWidth(130)
        readout.addWidget(self.caption)
        readout.addWidget(self.value, 1)
        self.copy_main = button("复制", self._copy_primary, "copy")
        readout.addWidget(self.copy_main)
        menu = QMenu(self)
        for i, text in enumerate(("仅数值", "数值和单位", "科学计数")):
            menu.addAction(text, lambda checked=False, i=i: self._copy(self.main, i))
        self.format_btn = button("格式", lambda: None, "copy")
        self.format_btn.setMenu(menu)
        readout.addWidget(self.format_btn)
        self.feedback = label("", "error")
        self.feedback.setWordWrap(True)
        root.insertWidget(2, self.feedback)
        self.feedback.hide()
        self.caption.setMinimumWidth(90)
        readout.setSpacing(9)
        self.scroller = self.findChild(QScrollArea)
        form = self.form
        page = form.parentWidget()
        page.setObjectName("scrollBody")
        while form.count():
            item = form.takeAt(0)
            if item.widget():
                item.widget().hide()
        form.setContentsMargins(0, 2, 0, 2)
        form.setSpacing(8)
        self.in_card = QWidget(objectName="card")
        self.in_layout = QVBoxLayout(self.in_card)
        self.in_layout.setContentsMargins(8, 7, 8, 7)
        self.in_layout.setSpacing(6)
        self.out_card = QWidget(objectName="card")
        self.out_layout = QVBoxLayout(self.out_card)
        self.out_layout.setContentsMargins(8, 7, 8, 7)
        self.out_layout.setSpacing(6)
        self.in_head = label("", "group")
        self.out_head = label("", "group")
        self.more = button("展开其余参数", self.sync_rows)
        self.more.setCheckable(True)
        self.changed.connect(self.sync_rows)
        self.sync_rows()

    def pick_goal(self, index):
        goal = self.goal.itemData(index)
        old = set(self.mod.modes[self.mode])
        locked = {k for k, b in self.locks.items() if b.isChecked()}
        options = [i for i, pair in enumerate(self.mod.modes)
                   if self.mains[i] == goal and locked.issubset(pair) and self.allowed(pair)]
        if options:
            self._select(max(options, key=lambda i: len(old.intersection(self.mod.modes[i]))))
        else:
            self.goal.setCurrentIndex(self.goal.findData(self.main))
            self.warn("当前锁定项或计算模型不支持此目标。请调整锁定项或计算模型。")

    def allowed(self, pair):
        return not (self.key == "triangle" and self.model.currentIndex() == 1
                    and not set(pair).intersection("Abk"))

    def warn(self, msg):
        self.feedback.setText(msg)
        self.feedback.show()

    def _select(self, i):
        self.timer.stop()
        super()._select(i)
        self.timer.stop()
        if hasattr(self, "feedback") and self.mode != i:
            self.warn("当前组合与锁定项冲突。请先解除相应锁定。")

    def _fail(self, k, msg, active):
        super()._fail(k, msg, active)
        if hasattr(self, "feedback"):
            self.warn(self._name(k) + "  /  " + msg)

    def _copy_primary(self):
        self._copy_feedback(self.copy_main, self._copy(self.main))

    def _flash_copied(self, btn, text="已复制 ✓"):
        super()._flash_copied(btn, text)
        if not btn.property("_orig_text") and hasattr(self, "_check_icon"):
            btn.setIcon(self._check_icon)

    def _format(self, k, copy=False, sci=False):
        result = super()._format(k, copy, sci)
        if not copy and self.units[k].currentText() == "DMS":
            result = re.sub(r"′(\d)(?=[.″])", r"′0\1", result)
            return re.sub(r"([°′])(?=\d)", r"\1 ", result)
        if not copy and self.data.get(k) and result.strip("-0.") == "":
            return super()._format(k, False, True)
        return result

    def sync_rows(self):
        pair = self.mod.modes[self.mode]
        self.main = self.mains[self.mode]
        self.goal.setCurrentIndex(self.goal.findData(self.main))
        self.choice.setToolTip(self.choice.itemData(self.mode, Qt.ToolTipRole))
        free = self.direct or self.free.isChecked()
        self.caption.setText(self._name(self.main))
        text = "待输入" if len(self.values) < len(pair) else "无法计算"
        if self.valid:
            self.feedback.hide()
            unit = self.units[self.main].currentText()
            text = self._format(self.main) + (" " + unit if unit not in ("", "DMS") else "")
        self.value.setText(text)
        self.value.setToolTip(text)
        self.copy_main.setEnabled(self.valid and self.data.get(self.main) is not None)
        self.format_btn.setEnabled(self.copy_main.isEnabled())
        for i, opt in enumerate(self.mod.modes):
            self.choice.model().item(i).setEnabled(self.allowed(opt))
        for k, f in self.fields.items():
            u = self.units[k]
            output = k not in pair and not free
            if u.property("output") != output:
                u.setProperty("output", output)
                u.style().unpolish(u)
                u.style().polish(u)
            locked = k in self.locks and self.locks[k].isChecked()
            f.setReadOnly(locked or k not in (self.editable if free else pair))
            if k in self.locks:
                self.locks[k].setVisible(k in pair)
            if not free and k not in pair:
                f.setToolTip("只读结果，可更改显示单位")
        state = (self.mode if not free else -1, self.more.isChecked())
        if self.order == state:
            return
        self.order = state
        form = self.form
        for lay in (form, self.in_layout, self.out_layout):
            while lay.count():
                item = lay.takeAt(0)
                if item.widget() and item.widget() not in self.errors.values():
                    item.widget().hide()
        self.goal.setEnabled(not free)
        self.in_head.setText("输入参数" if not free else "参数换算")
        self.out_head.setText("计算结果")

        def add(lay, w):
            lay.addWidget(w)
            w.show()

        def field(lay, k):
            add(lay, self.rows[k])
            lay.addWidget(self.errors[k])

        add(self.in_layout, self.in_head)
        for k in (self.fields if free else pair):
            field(self.in_layout, k)
        add(form, self.in_card)
        if not free:
            add(self.out_layout, self.out_head)
            outputs = ordered_outputs(self.key, pair)
            limit = 7 if self.key == "surface_spec" else 5
            for k in outputs[:limit]:
                field(self.out_layout, k)
            if len(outputs) > limit:
                self.more.setText("收起明细" if self.more.isChecked() else f"展开明细，共 {len(outputs)-limit} 项")
                add(self.out_layout, self.more)
                if self.more.isChecked():
                    for k in outputs[limit:]:
                        field(self.out_layout, k)
            self.out_layout.addWidget(self.sol)
            add(form, self.out_card)
        else:
            self.in_layout.addWidget(self.sol)
            self.out_card.hide()
        self.sol.setVisible(bool(self.data.get("solutions")))
        form.addStretch()
        if not self.more.isChecked():
            self.scroller.verticalScrollBar().setValue(0)


class BenchWindow(Window):
    editor_class = BenchEditor

    def __init__(self, path, system_key=True):
        super().__init__(path, system_key)
        self.setWindowTitle("OptiCalc   /   光学计算器")
        rail = self.centralWidget().layout().itemAt(0).widget()
        rail.setFixedWidth(186)
        left = rail.widget()
        left.setObjectName("rail")
        left.findChild(QLabel, "sub").hide()
        left_lay = left.layout()
        left_lay.setSpacing(2)
        left_lay.setContentsMargins(10, 12, 10, 10)
        for name, b in self.nav.items():
            b.setText(name)
            b.setIcon(QIcon())
        for anchor in ("镜片公差", "历史记录"):
            idx = left_lay.indexOf(self.nav[anchor])
            if idx > 0:
                sep = QFrame()
                sep.setObjectName("divider")
                left_lay.insertWidget(idx, sep)
        self.side.setObjectName("sidePane")
        self.path.setObjectName("sub")
        self.formula.setFont(mono_font(14))
        self.centralWidget().layout().setContentsMargins(0, 0, 12, 0)
        self.centralWidget().layout().setSpacing(12)
        self.tabs.setSpacing(2)
        self.open_module(self.key)
        self._theme()

    def open_module(self, k, *, asphere=False):
        super().open_module(k, asphere=asphere)
        for tab in self.tabs.parentWidget().findChildren(QPushButton):
            is_cur = (tab.toolTip() == self.title.text()) or (
                asphere and tab.text() == "矢高"
            )
            tab.setObjectName("active" if is_cur else "tab")
            tab.style().unpolish(tab)
            tab.style().polish(tab)

    def _mark(self, name):
        super()._mark(name)
        self.path.setText("" if self.title.text() == name else "  " + name)

    def _theme(self):
        from .bench_style import sheet
        tok = palette(self.cfg["dark"])
        css = sheet(self.cfg["dark"])
        # Anti-AI-Slop: no decorative icons beside every nav label; keep only functional copy/check icons.
        for b in self.nav.values():
            b.setIcon(QIcon())
        copy_icon = glyph(0, tok["primary"])
        check_icon = glyph(-1, tok["success"])
        for ed in self.editors.values():
            ed._check_icon = check_icon
            for k, b in ed.copies.items():
                b.setText("")
                b.setIcon(copy_icon)
                b.setFixedWidth(34)
                b.setAccessibleName("复制" + ed._name(k))
        self.setStyleSheet(css)
        self.mini.setStyleSheet(css)
        if hasattr(self, "asphere"):
            self.asphere.refresh_theme()
        self._changed()
