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
from core.catalog import REG, search_matches
from core.units import show
from ui.context import ContextBridge
from ui.typography import mono_font


class QuickJumpDialog(QDialog):
    """Lightweight Ctrl+K module & alias launcher."""

    def __init__(self, owner):
        super().__init__(owner)
        self.owner = owner
        self.setWindowTitle("快速跳转")
        self.setModal(True)
        self.resize(440, 360)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)
        self.input = QLineEdit()
        self.input.setPlaceholderText("输入模块名、别名、标准号或术语（如 Nyquist、样板、BFS）")
        self.input.setClearButtonEnabled(True)
        lay.addWidget(self.input)
        self.listing = QListWidget()
        lay.addWidget(self.listing, 1)
        self.keys: list[str] = []
        self.input.textChanged.connect(self._filter)
        self.input.returnPressed.connect(self._accept)
        self.listing.itemActivated.connect(self._accept)
        self.listing.itemClicked.connect(self._accept)
        self._filter("")
        self.input.setFocus()

    def _filter(self, text: str):
        self.listing.clear()
        self.keys = search_matches(text)
        for k in self.keys:
            if k == "asphere":
                self.listing.addItem("偶次非球面矢高    ·    镜片几何 / 矢高")
            else:
                m = REG[k]
                self.listing.addItem(f"{m.title}    ·    {m.category}")
        if self.keys:
            self.listing.setCurrentRow(0)

    def _accept(self, *_):
        idx = self.listing.currentRow()
        if idx < 0 and self.keys:
            idx = 0
        if 0 <= idx < len(self.keys):
            k = self.keys[idx]
            self.accept()
            if k == "asphere":
                self.owner.open_asphere()
            else:
                self.owner.open_module(k)
        else:
            self.reject()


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
        self.asphere_active = False
        self.bridge = ContextBridge()
        self._drawer = None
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
        self.jump_btn = button("快速跳转  Ctrl+K", self.open_quick_jump, "jumpBtn")
        self.jump_btn.setToolTip("按名称、别名、标准号或术语快速跳转 (Ctrl+K)")
        bar.addWidget(self.jump_btn)
        self.notice = label("", "error")
        bar.addWidget(self.notice)
        self.notice.hide()
        self.float_button = button("悬浮", self.toggle)
        self.float_button.setToolTip("切换悬浮计算器 (Ctrl+Shift+M)")
        bar.addWidget(self.float_button)
        self.rightbtn = button("收起图解", self._right)
        bar.addWidget(self.rightbtn)
        main.addWidget(self.stack, 1)
        bench = QWidget()
        self.stack.addWidget(bench)
        work = QHBoxLayout(bench)
        work.setContentsMargins(0, 0, 0, 0)
        work.setSpacing(12)
        middle = box(work)
        heading = box(middle, True)
        self.title = label("", "title")
        heading.addWidget(self.title, 1)
        self.fav = button("收藏", self._favorite)
        heading.addWidget(self.fav)
        self.tabs = box(middle, True)
        self.sag_segment_bar = QWidget()
        seg_lay = QHBoxLayout(self.sag_segment_bar)
        seg_lay.setContentsMargins(0, 2, 0, 4)
        seg_lay.setSpacing(6)
        self.seg_sphere = button("球面 · 正反算", lambda: self.open_module("sag"), "segBtn")
        self.seg_sphere.setCheckable(True)
        self.seg_asphere = button("偶次非球面 · 拟合/表/图", self.open_asphere, "segBtn")
        self.seg_asphere.setCheckable(True)
        seg_lay.addWidget(self.seg_sphere)
        seg_lay.addWidget(self.seg_asphere)
        seg_lay.addStretch()
        middle.addWidget(self.sag_segment_bar)
        self.sag_segment_bar.hide()
        self.holder = QStackedWidget()
        middle.addWidget(self.holder, 1)
        self.side = QWidget(objectName="sidePane")
        right = QVBoxLayout(self.side)
        right.setContentsMargins(14, 2, 4, 4)
        right.setSpacing(10)
        fig_box = box(right, False, "", 0)
        fig_box.setSpacing(6)
        cap = box(fig_box, True)
        cap.addWidget(label("实时图解", "head"), 1)
        self.plot_reset_btn = button("复位", lambda: self.chart.reset_view(), "copy")
        self.plot_reset_btn.setToolTip("复位曲线缩放与平移（也可双击曲线）")
        self.plot_reset_btn.hide()
        cap.addWidget(self.plot_reset_btn)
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
        d1 = QFrame()
        d1.setObjectName("divider")
        right.addWidget(d1)
        formula_box = box(right, False, "", 0)
        formula_box.setSpacing(6)
        formula_box.addWidget(label("计算公式", "head"))
        formula_inner = box(formula_box, False, "formulaCard", 10)
        self.formula = label("")
        self.formula.setFont(mono_font(14))
        self.formula.setWordWrap(True)
        self.formula.setTextInteractionFlags(Qt.TextSelectableByMouse)
        formula_inner.addWidget(self.formula)
        d2 = QFrame()
        d2.setObjectName("divider")
        right.addWidget(d2)
        note_box = box(right, False, "", 0)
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
        self.homebox.setSizeConstraint(QLayout.SetMinimumSize)
        self.home_query = QLineEdit()
        self.home_query.setPlaceholderText("搜索工具、公式或别名...")
        self.home_query.setClearButtonEnabled(True)
        self.home_query.textChanged.connect(lambda: self._render_home(self.home_mode))
        self.home_mode = "首页"
        self.home_list = QWidget(objectName="scrollBody")
        self.home_list_box = QVBoxLayout(self.home_list)
        self.home_list_box.setContentsMargins(0, 0, 0, 0)
        self.home_list_box.setSpacing(0)
        self.home_list_box.setSizeConstraint(QLayout.SetMinimumSize)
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
        self.jump_shortcut = QShortcut(QKeySequence("Ctrl+K"), self)
        self.jump_shortcut.activated.connect(self.open_quick_jump)

    def open_quick_jump(self):
        dlg = QuickJumpDialog(self)
        dlg.exec()
        dlg.deleteLater()

    def _theme(self):
        css = theme(self.cfg["dark"])
        self.setStyleSheet(css)
        self.mini.setStyleSheet(css)
        if hasattr(self, "asphere"):
            self.asphere.refresh_theme()
        self._changed()

    def _changed(self):
        self.autosave.start()
        if not hasattr(self, "page"):
            return
        if hasattr(self, "bridge") and hasattr(self, "key"):
            self.bridge.record(self.key, self.page.data, self.page.valid)
        self.sketch.key = self.key
        self.sketch.dark = self.cfg["dark"]
        self.sketch.model = max(0, self.page.model.currentIndex())
        self.sketch.data = self.page.data if self.page.valid else {}
        self.sketch.update()
        if self.fig.currentIndex():
            self.chart.render_values(self.key, self.sketch.data, self.cfg["dark"])
        if self._drawer is not None and self._drawer.isVisible():
            self._sync_drawer()

    def _sync_drawer(self):
        if self._drawer is None:
            return
        self._drawer_sketch.key = self.key
        self._drawer_sketch.dark = self.cfg["dark"]
        self._drawer_sketch.model = max(0, self.page.model.currentIndex())
        self._drawer_sketch.data = self.page.data if self.page.valid else {}
        self._drawer_sketch.update()
        self._drawer_formula.setText(self.formula.text())
        self._drawer_note.setText(self.note.text())
        self._drawer.setWindowTitle(f"图解与公式  ·  {self.title.text()}")

    def _open_drawer(self):
        if self._drawer is None:
            dlg = QDialog(self)
            dlg.resize(460, 560)
            lay = QVBoxLayout(dlg)
            lay.setContentsMargins(14, 14, 14, 14)
            lay.setSpacing(10)
            self._drawer_sketch = Sketch()
            lay.addWidget(self._drawer_sketch, 2)
            lay.addWidget(label("计算公式", "head"))
            fwrap = QWidget(objectName="formulaCard")
            flay = QVBoxLayout(fwrap)
            flay.setContentsMargins(10, 8, 10, 8)
            self._drawer_formula = label("")
            self._drawer_formula.setFont(mono_font(13))
            self._drawer_formula.setWordWrap(True)
            self._drawer_formula.setTextInteractionFlags(Qt.TextSelectableByMouse)
            flay.addWidget(self._drawer_formula)
            lay.addWidget(fwrap)
            lay.addWidget(label("参数与适用条件", "head"))
            self._drawer_note = label("", "sub")
            self._drawer_note.setWordWrap(True)
            lay.addWidget(self._drawer_note)
            self._drawer = dlg
        self._sync_drawer()
        self._drawer.show()
        self._drawer.raise_()
        self._drawer.activateWindow()

    def _plot(self):
        self.fig.setCurrentIndex(1 - self.fig.currentIndex())
        is_plot = self.fig.currentIndex() == 1
        self.plotbtn.setText("几何示意" if is_plot else "函数曲线")
        self.plot_reset_btn.setVisible(is_plot)
        self._changed()

    def _right(self):
        if self.asphere_active:
            page = self.asphere
            show_inputs = page.inputs.isHidden()
            page.inputs.setVisible(show_inputs)
            page.setMinimumWidth(825 if show_inputs else 555)
            self._fit()
            return
        if self.width() < 1020:
            self._open_drawer()
            return
        self.cfg["fold"] = not self.cfg.get("fold", False)
        self._fit()

    def _fit(self):
        embedded = getattr(self, "asphere_active", False)
        on_bench = self.stack.currentIndex() == 0
        narrow = self.width() < 1020
        visible = not embedded and not self.cfg.get("fold", False) and not narrow
        self.sidearea.setVisible(visible)
        if embedded:
            self.rightbtn.setVisible(on_bench)
            self.rightbtn.setText("展开处方" if self.asphere.inputs.isHidden() else "收起处方")
            return
        self.rightbtn.setVisible(on_bench)
        if narrow:
            self.rightbtn.setText("图解/公式")
        else:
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

    def open_module(self, k: str, *, asphere=False) -> None:
        """按注册键打开模块并保留其计算状态。"""
        if self.floating:
            self.holder.addWidget(self.page)
            self.page.hide()
        self.asphere_active = asphere
        self.fav.setVisible(True)
        self.float_button.setVisible(not asphere)
        self.key = self.cfg["current"] = k
        if k == "sag":
            self.cfg["sag_submode"] = "asphere" if asphere else "sphere"
        self.page = self.editors[k]
        self.stack.setCurrentIndex(0)
        self.holder.setCurrentWidget(self.asphere_area if asphere else self.page)
        if self.floating:
            self.mini.body.addWidget(self.page)
            self.page.setVisible(not self.mini.collapsed)
        self.mini.pick.setCurrentIndex(list(REG).index(k))
        m = REG[k]
        self.title.setText("偶次非球面矢高" if asphere else m.title)
        self._mark(m.category)
        self._star()
        _empty(self.tabs)
        peers = [n for n, v in REG.items() if v.category == m.category]
        for n in peers:
            tab_label = {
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
            }.get(n, REG[n].title)
            is_active = n == k and (not asphere or n == "sag")
            tab = button(
                tab_label,
                (self._open_sag_remembered if n == "sag" else (lambda n=n: self.open_module(n))),
                "primary" if is_active else "",
            )
            tab.setToolTip("偶次非球面矢高" if (n == "sag" and asphere) else REG[n].title)
            self.tabs.addWidget(tab)
        self.tabs.addStretch()
        self.tabs.parentWidget().setVisible(len(peers) > 1)
        show_sag_seg = k == "sag"
        self.sag_segment_bar.setVisible(show_sag_seg)
        if show_sag_seg:
            self.seg_sphere.setChecked(not asphere)
            self.seg_asphere.setChecked(asphere)
        self.formula.setText(m.formula)
        self.note.setText(m.note)
        self.fig.setCurrentIndex(0)
        self.plotbtn.setText("函数曲线")
        self.plot_reset_btn.hide()
        self.plotbtn.setVisible(
            k in ("curve", "sag", "angle", "trig", "steepness", "diffraction")
        )
        if not asphere and hasattr(self.page, "refresh_context"):
            self.page.refresh_context(self.bridge)
        if asphere and hasattr(self, "asphere") and hasattr(self.asphere, "sync_sphere_bridge"):
            self.asphere.sync_sphere_bridge()
        self._fit()
        self._changed()

    def _open_sag_remembered(self):
        if self.cfg.get("sag_submode", "sphere") == "asphere":
            self.open_asphere()
        else:
            self.open_module("sag")

    def open_asphere(self):
        from ui.asphere import AspherePage
        if not hasattr(self, "asphere"):
            self.asphere = AspherePage(self)
            self.asphere_area = scroll(self.asphere)
            self.holder.addWidget(self.asphere_area)
        self.asphere.refresh_theme()
        self.open_module("sag", asphere=True)
        self.asphere.show()

    def _fav_key(self) -> str:
        return "asphere" if getattr(self, "asphere_active", False) else self.key

    def _star(self):
        self.fav.setText(
            "★  已收藏" if self._fav_key() in self.cfg["favorites"] else "☆  收藏"
        )

    def _favorite(self):
        fk = self._fav_key()
        f = self.cfg["favorites"]
        if fk in f:
            f.remove(fk)
        else:
            f.append(fk)
        self._star()
        self.autosave.start()

    def _go(self, name):
        keys = [k for k, v in REG.items() if v.category == name]
        if keys:
            target = self.key if self.key in keys else keys[0]
            if target == "sag" and self.cfg.get("sag_submode", "sphere") == "asphere":
                self.open_asphere()
            else:
                self.open_module(target)
            return
        self.float_button.show()
        self._mark(name)
        self.rightbtn.hide()
        if name == "设置":
            self.stack.setCurrentWidget(self.settings)
        elif name == "历史记录":
            if hasattr(self,"asphere"):
                self.asphere.flush()
            if self.page.timer.isActive():
                self.page.commit()
            self._results()
            self.stack.setCurrentWidget(self.history)
        else:
            self.home_mode = name
            self.stack.setCurrentWidget(self.homearea)
            if not hasattr(self, "home_head"):
                self.home_head = label(name, "title")
                head_row = box(self.homebox, True)
                head_row.addWidget(self.home_head, 1)
                self.home_query.setMaximumWidth(280)
                head_row.addWidget(self.home_query)
                self.home_list.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Minimum)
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
        if name == "首页":
            kw = self.home_query.text().strip()
            if kw:
                seq = search_matches(kw, order + ["asphere"])
            else:
                seq = list(order)
        else:
            kw = ""
            seq = [k for k in order if k in self.cfg["favorites"]]
            if "asphere" in self.cfg["favorites"]:
                seq.append("asphere")
        if not seq:
            empty_card = box(self.home_list_box, False, "", 12)
            empty_card.addWidget(
                label(
                    "未找到匹配的工具。" if kw else "暂无收藏。在计算页点击“收藏”后，模块将显示在此处。",
                    "sub",
                )
            )
            return

        def add_rows(items, allow_move=False, cat_items=None):
            for k in items:
                is_asphere = k == "asphere"
                row_w = QWidget(objectName="homeRow")
                row_w.setFixedHeight(60)
                lay = QHBoxLayout(row_w)
                lay.setContentsMargins(4, 8, 4, 8)
                lay.setSpacing(12)
                meta = QVBoxLayout()
                meta.setContentsMargins(0, 0, 0, 0)
                meta.setSpacing(2)
                ttl = label("偶次非球面矢高" if is_asphere else REG[k].title, "head")
                fml = label(
                    "z = Q(c,K,r) + Σ A₂ₙ r²ⁿ    ·    BFS 拟合"
                    if is_asphere
                    else REG[k].formula.splitlines()[0],
                    "sub",
                )
                meta.addWidget(ttl)
                meta.addWidget(fml)
                lay.addLayout(meta, 1)
                if k in self.cfg["favorites"]:
                    lay.addWidget(label("已收藏", "caption"))
                if allow_move and not is_asphere and cat_items is not None:
                    cpos = cat_items.index(k)
                    reg_pos = order.index(k)
                    up_b = button("↑", lambda i=reg_pos, j=order.index(cat_items[cpos - 1]) if cpos > 0 else reg_pos: self._move(i, j))
                    up_b.setEnabled(cpos > 0)
                    up_b.setFixedWidth(28)
                    down_b = button("↓", lambda i=reg_pos, j=order.index(cat_items[cpos + 1]) if cpos + 1 < len(cat_items) else reg_pos: self._move(i, j))
                    down_b.setEnabled(cpos + 1 < len(cat_items))
                    down_b.setFixedWidth(28)
                    lay.addWidget(up_b)
                    lay.addWidget(down_b)
                lay.addWidget(
                    button(
                        "打开",
                        self.open_asphere
                        if is_asphere
                        else (lambda k=k: self.open_module(k)),
                        "primary" if k == "surface_spec" else "",
                    )
                )
                self.home_list_box.addWidget(row_w)

        if name == "首页" and not kw:
            cats = []
            for k in REG:
                if REG[k].category not in cats:
                    cats.append(REG[k].category)
            for cat in cats:
                hd = label(cat, "group")
                hd.setFixedHeight(28)
                self.home_list_box.addWidget(hd)
                line = QFrame()
                line.setObjectName("divider")
                self.home_list_box.addWidget(line)
                reg_cat = [k for k in seq if REG[k].category == cat]
                cat_items = list(reg_cat)
                if cat == "镜片几何":
                    pos = cat_items.index("sag") + 1 if "sag" in cat_items else 0
                    cat_items.insert(pos, "asphere")
                add_rows(cat_items, allow_move=True, cat_items=reg_cat)
                gap = QWidget()
                gap.setFixedHeight(10)
                self.home_list_box.addWidget(gap)
        else:
            add_rows(seq, allow_move=False)
        self.home_list_box.activate()
        self.home_list.setMinimumHeight(max(60, self.home_list_box.sizeHint().height()))
        self.home_list.updateGeometry()
        self.homebox.activate()
        self.home.updateGeometry()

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
            if row[3].get("key") in REG or row[3].get("key")=="asphere"
        ]
        for i, t, n, s in self.records:
            if s["key"]=="asphere":
                fields=s.get("fields",{})
                vals="    ".join(f"{k}={fields.get(k)}" for k in ("R","D","K","a","b") if fields.get(k))
                self.items.addItem(f"{t}     {n}    {s.get('criterion','')}    {s.get('weighting','')}\n{vals}")
                continue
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
        if s["key"]=="asphere":
            self.open_asphere()
            if not self.asphere.restore(s):
                self._notify("无法恢复此处方，请检查记录。")
            return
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
        if self.asphere_active and self.stack.currentIndex()==0:
            self._notify("非球面分析保留在主窗口")
            return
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
        if hasattr(self,"asphere"):
            self.asphere.flush()
            self.asphere.close()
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
