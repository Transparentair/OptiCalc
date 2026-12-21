import json
from pathlib import Path
from PySide6.QtCore import Qt, QTimer, QPoint
from PySide6.QtGui import QIcon, QKeySequence, QFont, QPainter, QShortcut
from PySide6.QtWidgets import *
from ui.editor import Editor, box, button, label, scroll
from ui.theme import theme
from services.storage import Store
from services.hotkey import Hotkey
from visualization.views import Sketch, Plot
from core.catalog import REG
from core.units import show
from ui.typography import mono_font


class BrandMark(QWidget):
    """按当前屏幕的缩放比例绘制程序图标。"""

    def __init__(self):
        super().__init__()
        self.setFixedSize(28, 28)
        self.icon = QIcon(str(Path(__file__).resolve().parent.parent / "optical.ico"))

    def paintEvent(self, event):
        with QPainter(self) as painter:
            self.icon.paint(painter, self.rect())


class Mini(QDialog):
    def __init__(self, owner):
        super().__init__(None, Qt.Window | Qt.WindowStaysOnTopHint)
        self.owner = owner
        self.setWindowTitle("OptiCalc  ·  悬浮计算器")
        self.setObjectName("base")
        self.body = QVBoxLayout(self)
        bar = box(self.body, True)
        self.pick = QComboBox()
        self.pick.addItems([m.title for m in REG.values()])
        self.pick.activated.connect(lambda i: owner.open_module(list(REG)[i]))
        bar.addWidget(self.pick, 1)
        self.fold = button("收起", self._fold)
        bar.addWidget(self.fold)
        bar.addWidget(button("主窗口", owner.toggle))
        line = box(self.body, True)
        line.addWidget(label("透明度", "sub"))
        self.alpha = QSlider(Qt.Horizontal)
        self.alpha.setRange(45, 100)
        self.alpha.valueChanged.connect(lambda x: self.setWindowOpacity(x / 100))
        self.alpha.setValue(owner.cfg["opacity"])
        line.addWidget(self.alpha)
        self.pin = QCheckBox("置顶")
        self.pin.setChecked(True)
        self.pin.toggled.connect(self._pin)
        line.addWidget(self.pin)
        self.resize(510, 560)
        self.collapsed = False

    def _pin(self, on):
        self.setWindowFlag(Qt.WindowStaysOnTopHint, on)
        self.show()

    def _fold(self):
        self.collapsed = not self.collapsed
        if self.collapsed:
            self.oldsize = self.size()
        self.owner.page.setVisible(not self.collapsed)
        self.fold.setText("展开" if self.collapsed else "收起")
        if self.collapsed:
            self.resize(self.width(), 100)
        else:
            self.resize(self.oldsize)

    def closeEvent(self, event: object) -> None:
        """关闭悬浮模式时返回主窗口。"""
        event.ignore()
        self.owner.toggle()


class Window(QMainWindow):
    editor_class = Editor

    def __init__(self, path: Path, system_key: bool = True):
        super().__init__()
        self.store = Store(path)
        self.cfg = c = self.store.cfg
        self.setWindowTitle("OptiCalc    ·    光学工程计算工具箱")
        area = self.screen().availableGeometry()
        self.resize(min(1200, area.width() - 20), min(780, area.height() - 48))
        self.setMinimumSize(730, 440)
        self.key = c.get("current", "surface_spec")
        if self.key not in REG:
            self.key = "surface_spec"
        self.floating = False
        self.nav = {}
        self.hot = Hotkey(self.toggle)
        self.autosave = QTimer(self, singleShot=True, interval=650)
        self.autosave.timeout.connect(self.store.save)
        base = QWidget(objectName="base")
        self.setCentralWidget(base)
        outer = QHBoxLayout(base)
        outer.setContentsMargins(10, 10, 12, 10)
        left = QWidget(objectName="panel")
        nav = QVBoxLayout(left)
        nav.setSpacing(3)
        brand = box(nav, True)
        brand.setContentsMargins(6, 0, 0, 0)
        brand.setSpacing(8)
        brand.addWidget(BrandMark())
        brand.addWidget(label("OptiCalc", "brand"), 1)
        try:
            ver = (Path(__file__).resolve().parent.parent / "VERSION").read_text("utf8").strip()
        except OSError:
            ver = ""
        nav.addWidget(label(f"   光学工程工具箱   /   {ver}" if ver else "   光学工程工具箱", "sub"))
        nav.addSpacing(15)
        self.stack = QStackedWidget()
        for name in [
            "首页",
            "常用收藏",
            "镜片公差",
            "镜片几何",
            "几何光学",
            "成像与衍射",
            "基础换算",
            "历史记录",
            "设置",
        ]:
            if name == "历史记录":
                nav.addStretch()
            b = button("  " + name, lambda name=name: self._go(name), "nav")
            b.setCheckable(True)
            self.nav[name] = b
            nav.addWidget(b)
        rail = scroll(left)
        rail.setFixedWidth(173)
        outer.addWidget(rail)
        main = box(outer)
        outer.setStretch(1, 1)
        bar = box(main, True)
        self.path = label("", "sub")
        bar.addWidget(self.path, 1)
        self.notice = label("", "error")
        bar.addWidget(self.notice)
        self.notice.hide()
        bar.addWidget(button("悬浮计算器", self.toggle))
        self.rightbtn = button("收起图解", self._right)
        bar.addWidget(self.rightbtn)
        main.addWidget(self.stack, 1)
        bench = QWidget()
        self.stack.addWidget(bench)
        work = QHBoxLayout(bench)
        work.setContentsMargins(0, 0, 0, 0)
        middle = box(work)
        heading = box(middle, True)
        self.title = label("", "title")
        heading.addWidget(self.title, 1)
        self.fav = button("收藏", self._favorite)
        heading.addWidget(self.fav)
        self.tabs = box(middle, True)
        self.holder = QStackedWidget()
        middle.addWidget(self.holder, 1)
        self.side = QWidget(objectName="scrollBody")
        right = QVBoxLayout(self.side)
        right.setContentsMargins(6, 2, 2, 4)
        right.setSpacing(10)
        fig_box = box(right, False, "card", 12)
        fig_box.setSpacing(6)
        cap = box(fig_box, True)
        cap.addWidget(label("实时图解", "head"), 1)
        self.plotbtn = button("函数曲线", self._plot)
        cap.addWidget(self.plotbtn)
        self.fig = QStackedWidget()
        self.sketch = Sketch()
        self.chart = Plot()
        self.fig.addWidget(self.sketch)
        self.fig.addWidget(self.chart)
        fig_box.addWidget(self.fig, 3)
        fig_note = label("示意图未按比例绘制。长度单位 mm，角度单位 °。", "sub")
        fig_note.setWordWrap(True)
        fig_box.addWidget(fig_note)
        formula_box = box(right, False, "card", 12)
        formula_box.setSpacing(6)
        formula_box.addWidget(label("计算公式", "head"))
        formula_inner = box(formula_box, False, "formulaCard", 10)
        self.formula = label("")
        self.formula.setFont(mono_font(14))
        self.formula.setWordWrap(True)
        self.formula.setTextInteractionFlags(Qt.TextSelectableByMouse)
        formula_inner.addWidget(self.formula)
        note_box = box(right, False, "card", 12)
        note_box.setSpacing(6)
        note_box.addWidget(label("参数与适用条件", "head"))
        self.note = label("", "sub")
        self.note.setWordWrap(True)
        note_box.addWidget(self.note)
        right.addStretch(1)
        self.sidearea = scroll(self.side)
        self.sidearea.setMinimumWidth(300)
        self.side.setMinimumHeight(530)
        work.addWidget(self.sidearea)
        work.setStretch(0, 56)
        work.setStretch(1, 44)
        self.editors = {}
        for k in REG:
            ed = self.editor_class(k, c)
            self.holder.addWidget(ed)
            ed.changed.connect(self._changed)
            ed.committed.connect(lambda s: self.store.add(REG[s["key"]].title, s))
            self.editors[k] = ed
        self.mini = Mini(self)
        self._settings()
        self._history()
        self.home = QWidget(objectName="scrollBody")
        self.homebox = QVBoxLayout(self.home)
        self.homebox.setContentsMargins(4, 2, 6, 8)
        self.homebox.setSpacing(10)
        self.home_query = QLineEdit()
        self.home_query.setPlaceholderText("搜索工具名称、分类或公式...")
        self.home_query.setClearButtonEnabled(True)
        self.home_query.textChanged.connect(lambda: self._render_home(self.home_mode))
        self.home_mode = "首页"
        self.home_list = QWidget(objectName="scrollBody")
        self.home_list_box = QVBoxLayout(self.home_list)
        self.home_list_box.setContentsMargins(0, 0, 0, 0)
        self.home_list_box.setSpacing(10)
        self.homearea = scroll(self.home)
        self.stack.addWidget(self.homearea)
        self._theme()
        self.open_module(self.key)
        if system_key:
            QApplication.instance().installNativeEventFilter(self.hot)
            if not self.hot.bind(c["hotkey"]):
                self._key_error()
        self.shortcut = QShortcut(QKeySequence("Ctrl+Shift+M"), self)
        self.mini_shortcut = QShortcut(QKeySequence("Ctrl+Shift+M"), self.mini)
        self.mini_shortcut.activated.connect(self.toggle)
        self.shortcut.activated.connect(self.toggle)

    def _theme(self):
        css = theme(self.cfg["dark"])
        self.setStyleSheet(css)
        self.mini.setStyleSheet(css)
        self._changed()

    def _changed(self):
        self.autosave.start()
        if not hasattr(self, "page"):
            return
        self.sketch.key = self.key
        self.sketch.dark = self.cfg["dark"]
        self.sketch.model = max(0, self.page.model.currentIndex())
        self.sketch.data = self.page.data if self.page.valid else {}
        self.sketch.update()
        if self.fig.currentIndex():
            self.chart.render_values(self.key, self.sketch.data, self.cfg["dark"])

    def _plot(self):
        self.fig.setCurrentIndex(1 - self.fig.currentIndex())
        self.plotbtn.setText("几何示意" if self.fig.currentIndex() else "函数曲线")
        self._changed()

    def _right(self):
        self.cfg["fold"] = not self.cfg.get("fold", False)
        self._fit()

    def _fit(self):
        visible = not self.cfg.get("fold", False) and self.width() >= 1020
        self.sidearea.setVisible(visible)
        self.rightbtn.setVisible(
            self.width() >= 1020 and self.stack.currentIndex() == 0
        )
        self.rightbtn.setText("收起图解" if visible else "展开图解")

    def resizeEvent(self, event: object) -> None:
        """窄屏自动收起右栏。"""
        super().resizeEvent(event)
        if hasattr(self, "sidearea"):
            self._fit()

    def _mark(self, name):
        self.path.setText("工作区    /    " + name)
        for n, b in self.nav.items():
            b.setChecked(n == name)

    def open_module(self, k: str) -> None:
        """按注册键打开模块并保留其计算状态。"""
        if self.floating:
            self.holder.addWidget(self.page)
            self.page.hide()
        self.key = self.cfg["current"] = k
        self.page = self.editors[k]
        self.stack.setCurrentIndex(0)
        self.holder.setCurrentWidget(self.page)
        if self.floating:
            self.mini.body.addWidget(self.page)
            self.page.setVisible(not self.mini.collapsed)
        self.mini.pick.setCurrentIndex(list(REG).index(k))
        m = REG[k]
        self.title.setText(m.title)
        self._mark(m.category)
        self._star()
        _empty(self.tabs)
        peers = [n for n, v in REG.items() if v.category == m.category]
        for n in peers:
            tab = button(
                {
                    "surface_spec": "面形公差",
                    "wavefront": "波前换算",
                    "sag": "矢高",
                    "fabrication": "加工",
                    "steepness": "陡度",
                    "airgap": "隔圈",
                    "curve": "曲率",
                    "aperture": "F 数",
                    "lens_power": "单片",
                    "doublet": "双组",
                    "achromat": "消色差",
                    "plate": "平板",
                    "camera": "探测器与视场",
                    "dof": "景深与对焦",
                    "diffraction": "衍射与采样",
                    "length": "长度",
                    "angle": "角度",
                    "trig": "三角函数",
                    "triangle": "直角三角形",
                }.get(n, REG[n].title),
                lambda n=n: self.open_module(n),
                "primary" if n == k else "",
            )
            tab.setToolTip(REG[n].title)
            self.tabs.addWidget(tab)
        self.tabs.addStretch()
        self.tabs.parentWidget().setVisible(len(peers) > 1)
        self.formula.setText(m.formula)
        self.note.setText(m.note)
        self.fig.setCurrentIndex(0)
        self.plotbtn.setText("函数曲线")
        self.plotbtn.setVisible(
            k in ("curve", "sag", "angle", "trig", "steepness", "diffraction")
        )
        self._fit()
        self._changed()

    def _star(self):
        self.fav.setText(
            "★  已收藏" if self.key in self.cfg["favorites"] else "☆  收藏"
        )

    def _favorite(self):
        f = self.cfg["favorites"]
        if self.key in f:
            f.remove(self.key)
        else:
            f.append(self.key)
        self._star()
        self.autosave.start()

    def _go(self, name):
        keys = [k for k, v in REG.items() if v.category == name]
        if keys:
            self.open_module(self.key if self.key in keys else keys[0])
            return
        self._mark(name)
        self.rightbtn.hide()
        if name == "设置":
            self.stack.setCurrentWidget(self.settings)
        elif name == "历史记录":
            if self.page.timer.isActive():
                self.page.commit()
            self._results()
            self.stack.setCurrentWidget(self.history)
        else:
            self.home_mode = name
            self.stack.setCurrentWidget(self.homearea)
            if self.homebox.indexOf(self.home_query) < 0:
                self.home_head = label(name, "title")
                head_row = box(self.homebox, True)
                head_row.addWidget(self.home_head, 1)
                self.home_query.setMaximumWidth(280)
                head_row.addWidget(self.home_query)
                self.homebox.addWidget(self.home_list)
                self.homebox.addStretch()
            self.home_head.setText(name)
            self.home_query.setVisible(name == "首页")
            self._render_home(name)

    def _render_home(self, name):
        _empty(self.home_list_box)
        order = self.cfg["order"] = [
            k for k in dict.fromkeys(self.cfg["order"] + list(REG)) if k in REG
        ]
        seq = (
            order
            if name == "首页"
            else [k for k in order if k in self.cfg["favorites"]]
        )
        kw = self.home_query.text().strip().lower() if name == "首页" else ""
        if kw:
            seq = [
                k for k in seq
                if kw in REG[k].title.lower()
                or kw in REG[k].category.lower()
                or kw in REG[k].formula.lower()
            ]
        if not seq:
            empty_card = box(self.home_list_box, False, "card", 16)
            empty_card.addWidget(
                label(
                    "未找到匹配的工具。" if kw else "暂无收藏。在计算页点击“收藏”后，模块将显示在此处。",
                    "sub",
                )
            )
            return

        def add_grid(items, allow_move=False):
            wrap = QWidget(objectName="scrollBody")
            grid = QGridLayout(wrap)
            grid.setContentsMargins(0, 0, 0, 0)
            grid.setSpacing(10)
            grid.setColumnStretch(0, 1)
            grid.setColumnStretch(1, 1)
            for idx, k in enumerate(items):
                pos = order.index(k)
                card = QWidget(objectName="homeCard")
                lay = QVBoxLayout(card)
                lay.setContentsMargins(12, 10, 12, 10)
                lay.setSpacing(6)
                top_row = box(lay, True)
                ttl = label(REG[k].title, "head")
                ttl.setWordWrap(True)
                top_row.addWidget(ttl, 1)
                if k in self.cfg["favorites"]:
                    top_row.addWidget(label("★", "sub"))
                fml = label(REG[k].formula.splitlines()[0], "sub")
                fml.setWordWrap(True)
                lay.addWidget(fml)
                lay.addStretch()
                act = box(lay, True)
                if allow_move:
                    for delta, s in [(-1, "↑"), (1, "↓")]:
                        b = button(s, lambda i=pos, j=pos + delta: self._move(i, j))
                        b.setEnabled(0 <= pos + delta < len(order))
                        b.setFixedWidth(30)
                        act.addWidget(b)
                act.addStretch()
                act.addWidget(
                    button(
                        "打开",
                        lambda k=k: self.open_module(k),
                        "primary" if k == "surface_spec" else "",
                    )
                )
                grid.addWidget(card, idx // 2, idx % 2)
            self.home_list_box.addWidget(wrap)

        if name == "首页" and not kw:
            cats = []
            for k in seq:
                if REG[k].category not in cats:
                    cats.append(REG[k].category)
            for cat in cats:
                self.home_list_box.addWidget(label(cat, "group"))
                add_grid([k for k in seq if REG[k].category == cat], allow_move=True)
        else:
            add_grid(seq, allow_move=False)

    def _move(self, i, j):
        v = self.cfg["order"]
        v[i], v[j] = v[j], v[i]
        self._go("首页")

    def _history(self):
        self.history = QWidget()
        self.stack.addWidget(self.history)
        root = QVBoxLayout(self.history)
        root.addWidget(label("历史记录", "title"))
        self.query = QLineEdit()
        self.query.setPlaceholderText("按模块、日期、内部数值或单位搜索")
        self.query.textChanged.connect(self._results)
        root.addWidget(self.query)
        self.items = QListWidget()
        self.items.itemDoubleClicked.connect(self._restore)
        root.addWidget(self.items)
        row = box(root, True)
        row.addWidget(button("恢复参数", self._restore, "primary"))
        row.addWidget(button("删除选中", self._delete))
        row.addStretch()
        row.addWidget(button("清空历史", lambda: self._delete(True)))

    def _results(self):
        self.items.clear()
        self.records = [
            row for row in self.store.search(self.query.text())
            if row[3].get("key") in REG
        ]
        for i, t, n, s in self.records:
            m = REG[s["key"]]
            vals = []
            for k, x in s["values"].items():
                u = s["units"][k]
                vals.append(
                    k
                    + "="
                    + ("∞" if x == "∞" else show(x, u))
                    + (u if u != "DMS" else "")
                )
            self.items.addItem(
                t
                + "     "
                + n
                + "    "
                + (m.models[s["model"]] if m.models else "")
                + "\n"
                + "    ".join(vals)
            )
        if self.records:
            self.items.setCurrentRow(0)

    def _restore(self, *_):
        j = self.items.currentRow()
        if j < 0:
            return
        s = self.records[j][3]
        self.open_module(s["key"])
        self.page.restore(s)

    def _delete(self, all_rows=False):
        j = self.items.currentRow()
        if all_rows:
            if (
                QMessageBox.question(
                    self,
                    "清空历史",
                    "此操作将永久删除全部计算记录，无法恢复。",
                    QMessageBox.Yes | QMessageBox.No,
                    QMessageBox.No,
                )
                != QMessageBox.Yes
            ):
                return
        elif j < 0:
            return
        self.store.delete(None if all_rows else self.records[j][0])
        self._results()

    def _settings(self):
        panel = QWidget(objectName="panel")
        self.settings = scroll(panel)
        self.stack.addWidget(self.settings)
        root = QVBoxLayout(panel)
        root.setContentsMargins(24, 24, 24, 24)
        root.addWidget(label("设置", "title"))
        form = QFormLayout()
        form.setVerticalSpacing(15)
        root.addLayout(form)
        for k, title in [
            ("dark", "深色主题"),
            ("style", "数字显示"),
            ("digits", "显示位数"),
            ("copy", "复制有效位数"),
            ("trim", "省略小数末尾的零"),
        ]:
            if k in ("dark", "trim"):
                w = QCheckBox()
                w.setChecked(self.cfg[k])
                sig = w.toggled
            elif k == "style":
                w = QComboBox()
                w.addItems(["自动", "固定小数", "科学计数"])
                w.setCurrentText(self.cfg[k])
                sig = w.currentTextChanged
            else:
                w = QSpinBox()
                w.setRange(
                    0 if k == "digits" and self.cfg["style"] == "固定小数" else 3, 15
                )
                w.setValue(self.cfg[k])
                if k == "digits":
                    self.precision = w
                sig = w.valueChanged
            sig.connect(lambda x, k=k: self._pref(k, x))
            form.addRow(title, w)
        self.keys = QKeySequenceEdit(QKeySequence(self.cfg["hotkey"]))
        self.keys.setMaximumSequenceLength(1)
        form.addRow("悬浮窗全局快捷键", self.keys)
        form.addRow("修饰键 + 字母 / 数字 / F 键", button("应用快捷键", self._bind))
        root.addWidget(
            label(
                "右键单击复制按钮可选择格式。表达式支持 pi、sqrt、四则运算和乘方。",
                "sub",
            )
        )
        root.addStretch()

    def _pref(self, k, v):
        self.cfg[k] = v
        if k == "style":
            self.precision.setMinimum(0 if v == "固定小数" else 3)
        if k == "dark":
            self._theme()
        for ed in self.editors.values():
            if ed.valid:
                ed.refresh()
        self.autosave.start()

    def _notify(self, msg: str) -> None:
        self.notice.setText(msg)
        self.notice.setVisible(bool(msg))

    def _bind(self):
        seq = self.keys.keySequence().toString(QKeySequence.PortableText)
        if seq == "Ctrl+Shift+M":
            self._notify("该快捷键已用于切换主窗口和悬浮窗")
            return
        if (self.hot.ident and seq == self.cfg["hotkey"]) or self.hot.bind(seq):
            self.cfg["hotkey"] = seq
            self._notify("")
            self.keys.setToolTip("已应用")
            self.store.save()
        else:
            self._key_error()

    def _key_error(self):
        self._notify(
            {
                5: "全局快捷键不可用。窗口内可用 Ctrl+Shift+M。",
                1409: "快捷键已被占用。请在设置中更改。",
            }.get(self.hot.error, "快捷键注册失败。请检查按键组合。")
        )

    def toggle(self) -> None:
        """同一个编辑器在桌面与悬浮窗口之间移动。"""
        if not self.floating:
            self.open_module(self.key)
            self.floating = True
            self.mini.body.addWidget(self.page)
            self.page.show()
            if "pos" in self.cfg:
                pt = QPoint(*self.cfg["pos"])
                if QApplication.screenAt(pt):
                    self.mini.move(pt)
            self.mini.show()
            self.hide()
            self.mini.activateWindow()
        else:
            if self.mini.collapsed:
                self.mini._fold()
            self.cfg["pos"] = [self.mini.x(), self.mini.y()]
            self.cfg["opacity"] = self.mini.alpha.value()
            self.floating = False
            self.holder.addWidget(self.page)
            self.holder.setCurrentWidget(self.page)
            self.page.show()
            self.showNormal() if self.isMinimized() else self.show()
            self.mini.hide()
            self.activateWindow()
            self.autosave.start()

    def closeEvent(self, event: object) -> None:
        """结束前提交有效记录并释放数据库与系统快捷键。"""
        self.hot.release()
        QApplication.instance().removeNativeEventFilter(self.hot)
        self.autosave.stop()
        for ed in self.editors.values():
            if ed.timer.isActive():
                ed.commit()
            if ed.valid:
                ed._save()
        self.store.save()
        self.store.db.close()
        self.mini.hide()
        event.accept()


def _empty(layout):
    while layout.count():
        w = layout.takeAt(0).widget()
        if w:
            w.hide()
            w.setParent(None)
            w.deleteLater()
