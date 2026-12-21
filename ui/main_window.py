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
        self.key = c.get("current", "sag")
        if self.key not in REG:
            self.key = "sag"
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
            "基础数学",
            "角度转换",
            "三角函数",
            "几何光学",
            "镜片几何",
            "探测器与视场",
            "像质与公差",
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
        self.side = QWidget(objectName="panel")
        right = QVBoxLayout(self.side)
        right.setContentsMargins(16, 15, 16, 12)
        cap = box(right, True)
        cap.addWidget(label("实时图解", "head"), 1)
        self.plotbtn = button("函数曲线", self._plot)
        cap.addWidget(self.plotbtn)
        self.fig = QStackedWidget()
        self.sketch = Sketch()
        self.chart = Plot()
        self.fig.addWidget(self.sketch)
        self.fig.addWidget(self.chart)
        right.addWidget(self.fig, 3)
        right.addWidget(label("示意图未按比例绘制。长度单位 mm，角度单位 °。", "sub"))
        right.addSpacing(12)
        right.addWidget(label("计算公式", "head"))
        self.formula = label("")
        self.formula.setFont(QFont("Consolas", 11))
        self.formula.setWordWrap(True)
        self.formula.setTextInteractionFlags(Qt.TextSelectableByMouse)
        right.addWidget(self.formula)
        right.addSpacing(12)
        right.addWidget(label("参数与适用条件", "head"))
        self.note = label("")
        self.note.setWordWrap(True)
        right.addWidget(self.note)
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
        self.home = QWidget()
        self.homebox = QVBoxLayout(self.home)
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
                    "aperture": "F 数",
                    "lens_power": "单片",
                    "doublet": "双组",
                    "achromat": "消色差",
                    "plate": "平板",
                    "steepness": "陡度",
                    "airgap": "隔圈",
                    "curve": "曲率",
                    "sag": "矢高",
                    "fabrication": "加工",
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
            self.stack.setCurrentWidget(self.homearea)
            _empty(self.homebox)
            self.homebox.addWidget(label(name, "title"))
            order = self.cfg["order"] = [
                k for k in dict.fromkeys(self.cfg["order"] + list(REG)) if k in REG
            ]
            seq = (
                order
                if name == "首页"
                else [k for k in order if k in self.cfg["favorites"]]
            )
            if not seq:
                self.homebox.addWidget(
                    label("暂无收藏。在计算页选择“收藏”后，模块将显示在此处。", "sub")
                )
            for i, k in enumerate(seq):
                row = box(self.homebox, True, "panel", 10)
                t = box(row)
                t.addWidget(label(REG[k].title, "head"))
                t.addWidget(
                    label(
                        REG[k].category + "    /    " + REG[k].formula.splitlines()[0],
                        "sub",
                    )
                )
                row.addStretch()
                if name == "首页":
                    for delta, s in [(-1, "↑"), (1, "↓")]:
                        b = button(s, lambda i=i, j=i + delta: self._move(i, j))
                        b.setEnabled(0 <= i + delta < len(seq))
                        row.addWidget(b)
                row.addWidget(button("打开", lambda k=k: self.open_module(k)))
            self.homebox.addStretch()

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
        self.records = self.store.search(self.query.text())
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

    def _bind(self):
        seq = self.keys.keySequence().toString(QKeySequence.PortableText)
        if seq == "Ctrl+Shift+M":
            self.notice.setText("该快捷键已用于切换主窗口和悬浮窗")
            return
        if (self.hot.ident and seq == self.cfg["hotkey"]) or self.hot.bind(seq):
            self.cfg["hotkey"] = seq
            self.notice.setText("")
            self.keys.setToolTip("已应用")
            self.store.save()
        else:
            self._key_error()

    def _key_error(self):
        self.notice.setText(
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
            w.deleteLater()
