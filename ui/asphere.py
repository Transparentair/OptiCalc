"""Embedded prescription and sag table workspace."""

import csv
import io
import math
import re
import numpy as np
import pyqtgraph as pg
from PySide6.QtCore import Qt, QAbstractTableModel, QSignalBlocker, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QStackedWidget,
    QSizePolicy,
    QFileDialog,
    QGridLayout,
    QHBoxLayout,
    QLineEdit,
    QTableView,
    QVBoxLayout,
    QWidget,
    QHeaderView,
    QMessageBox,
)
from PySide6.QtWidgets import QPushButton
from core.asphere import Surface, fit, MODES, WEIGHTS
from ui.asphere_export import RADIAL_AXIS
from ui.editor import button, label, scroll
from ui.tokens import palette
from ui.typography import mono_font
from visualization.views import InteractiveViewBox
from services.clipboard import copy_text

HEAD = (
    "Y-Coord",
    "Sag",
    "拟合球矢高",
    "Deviation",
    "Remove",
    "Slope",
    "拟合球斜率",
    "Slope Delta",
    "基础球面",
    "基础偏离",
    "拟合球含偏移",
    "拟合残差",
)
DAILY = (0, 1, 8, 9, 10, 11)
KEYS = ["A" + str(i) for i in range(2, 17, 2)]


def fmt(v, precision=10):
    return f"{v:.{precision}g}" if math.isfinite(v) else "—"


class Rows(QAbstractTableModel):
    def __init__(self, data, full):
        super().__init__()
        self.values = data.copy()
        self.cols = range(12) if full else DAILY
        self.names = []
        for i in self.cols:
            unit = "" if i in (5, 6, 7) else " mm"
            if not full and i in (9, 11):
                self.values[:, i] *= 1000
                unit = " µm"
            self.names.append(HEAD[i] + unit)

    def rowCount(self, *args):
        return len(self.values)

    def columnCount(self, *args):
        return len(self.cols)

    def headerData(self, i, orientation, role):
        if role == Qt.DisplayRole:
            return self.names[i] if orientation == Qt.Horizontal else str(i + 1)
        if role == Qt.TextAlignmentRole and orientation == Qt.Horizontal:
            return Qt.AlignRight | Qt.AlignVCenter

    def data(self, index, role):
        if role == Qt.TextAlignmentRole:
            return Qt.AlignRight | Qt.AlignVCenter
        if role in (Qt.DisplayRole, Qt.ToolTipRole):
            return fmt(
                self.values[index.row(), self.cols[index.column()]],
                10 if role == Qt.DisplayRole else 17,
            )


def combo(items):
    w = QComboBox()
    w.addItems(items)
    return w


class AspherePage(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.owner = parent
        self.colors = palette(parent.cfg["dark"])
        self.fields = {}
        self.store = parent.store
        self.pending = None
        self.record_timer = QTimer(self, singleShot=True, interval=950)
        self.record_timer.timeout.connect(self.commit)
        self.timer = QTimer(self, singleShot=True, interval=380)
        self.timer.timeout.connect(lambda: self.calculate(record=True))
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        self.setMinimumSize(825, 575)
        panel = QWidget(objectName="aspherePane")
        left = QVBoxLayout(panel)
        left.setContentsMargins(10, 8, 12, 8)
        left.setSpacing(6)
        area = scroll(panel)
        self.inputs = area
        area.setFixedWidth(260)
        root.addWidget(area)
        left.addWidget(label("面型参数", "head"))
        self.import_btn = button("导入 Zemax…", self.import_zemax, "primary")
        self.import_btn.setToolTip("识别单面预览导入（可另存单面 ZIP），或识别多面批量导出")
        left.addWidget(self.import_btn)
        self.from_sphere_btn = button("从球面带入 R/D", self.import_from_sphere, "inlineAction")
        self.from_sphere_btn.setToolTip("显式带入「球面 · 正反算」当前有效的 R 与 D")
        left.addWidget(self.from_sphere_btn)
        self.from_sphere_btn.hide()
        left.addWidget(label("圆锥基底 + A₂r² + … + A₁₆r¹⁶", "sub"))
        grid = QGridLayout()
        left.addLayout(grid)

        def field(key, title, value, placeholder=""):
            edit = QLineEdit(value)
            edit.setPlaceholderText(placeholder)
            edit.setAccessibleName(title)
            edit.setAlignment(Qt.AlignRight)
            edit.setToolTip(value)
            edit.textChanged.connect(edit.setToolTip)
            edit.textChanged.connect(self.invalidate)
            self.fields[key] = edit
            row = grid.rowCount()
            grid.addWidget(label(title), row, 0)
            grid.addWidget(edit, row, 1)

        field("R", "R  / mm", "100", "∞ 为平面")
        field("D", "直径 D  / mm", "50")
        field("K", "圆锥常数 K", "-1")
        expand = button("偶次系数  A2–A16  ▸", lambda: None)
        expand.setCheckable(True)
        left.addWidget(expand)
        terms = QWidget()
        grid = QGridLayout(terms)
        grid.setContentsMargins(0, 0, 0, 0)
        left.addWidget(terms)
        terms.hide()
        self.expand = expand
        expand.toggled.connect(terms.setVisible)
        expand.toggled.connect(lambda _on: self._sync_collapse_labels())
        for key in KEYS:
            field(key, key, "", "0")
        grid.addWidget(
            button("粘贴系数   A2 → A16", self.paste), grid.rowCount(), 0, 1, 2
        )
        left.addWidget(label("拟合设置", "head"))
        self.mode = combo(MODES)
        self.side = combo(["空气侧  −Z  ·  空气到玻璃", "空气侧  +Z  ·  玻璃到空气"])
        self.weights = combo(WEIGHTS)
        self.weights.setToolTip(
            "Zemax 对照采用径向等权 RMS 拟合，斜率和去除深度按半径加权。环带最小体积仅约束所选环带。"
        )
        self.side.hide()
        for w in (self.mode, self.side, self.weights):
            left.addWidget(w)
            w.currentIndexChanged.connect(self.invalidate)
        self.range_expand = button("环带 0–25 mm · 自动 100 段  ▸", lambda: None)
        self.range_expand.setCheckable(True)
        left.addWidget(self.range_expand)
        range_box = QWidget()
        grid = QGridLayout(range_box)
        grid.setContentsMargins(0, 0, 0, 0)
        left.addWidget(range_box)
        range_box.hide()
        self.range_expand.toggled.connect(range_box.setVisible)
        self.range_expand.toggled.connect(lambda _on: self._sync_collapse_labels())
        field("a", "内半径", "0")
        field("b", "外半径", "", "D / 2")
        field("step", "表格步长", "", "自动 100 段")
        row = QHBoxLayout()
        left.addLayout(row)
        row.addWidget(button("重新计算", self.calculate))
        row.addWidget(button("保存处方", self.save_named, "primary"))
        left.addWidget(button("查看处方历史", self.history))
        left.addStretch()
        main = QWidget()
        root.addWidget(main, 1)
        right = QVBoxLayout(main)
        right.setContentsMargins(10, 4, 4, 4)
        right.setSpacing(6)
        self.status = label("", "fieldError")
        self.status.setWordWrap(True)
        right.addWidget(self.status)
        self.output = QWidget()
        right.addWidget(self.output, 1)
        out = QVBoxLayout(self.output)
        out.setContentsMargins(0, 0, 0, 0)
        out.setSpacing(6)
        cards_wrap = QWidget(objectName="summaryRule")
        cards = QHBoxLayout(cards_wrap)
        cards.setContentsMargins(2, 6, 2, 6)
        cards.setSpacing(16)
        out.addWidget(cards_wrap)
        self.readings = []
        self.reading_copies = []
        for idx, text in enumerate(("外缘矢高  / mm", "最佳拟合球面半径  / mm", "顶点偏移  / µm")):
            slot = QWidget()
            layout = QVBoxLayout(slot)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(1)
            head_r = QHBoxLayout()
            head_r.setContentsMargins(0, 0, 0, 0)
            head_r.addWidget(label(text, "caption"), 1)
            cp = button("复制", lambda i=idx: self._copy_reading(i), "copy")
            cp.setToolTip("复制全精度数值")
            self.reading_copies.append(cp)
            head_r.addWidget(cp)
            layout.addLayout(head_r)
            value = label("", "reading")
            value.setTextInteractionFlags(Qt.TextSelectableByMouse)
            layout.addWidget(value)
            self.readings.append(value)
            cards.addWidget(slot, 1)
        summary = QWidget()
        out.addWidget(summary)
        g = QGridLayout(summary)
        g.setContentsMargins(2, 2, 2, 2)
        g.setVerticalSpacing(3)
        self.metrics = []
        for j, title in enumerate(
            ["偏离 / µm", "外缘", "最大绝对值", "位置 / mm", "PV", "RMS"]
        ):
            g.addWidget(label(title, "caption"), 0, j)
        for i, title in enumerate(["基础球面", "拟合残差"], 1):
            g.addWidget(label(title, "head"), i, 0)
            line = [label("") for _ in range(5)]
            self.metrics.append(line)
            for j, w in enumerate(line, 1):
                g.addWidget(w, i, j)
        self.extra = label("", "sub")
        self.extra.setWordWrap(True)
        out.addWidget(self.extra)
        bar = QHBoxLayout()
        out.addLayout(bar)
        self.pages = QStackedWidget()
        self.pages.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)
        self.switches = []
        for index, text in enumerate(("曲线", "矢高表", "侧视图")):
            action = button(text, lambda index=index: self.switch(index))
            bar.addWidget(action)
            self.switches.append(action)
        self.view = combo(
            [
                "矢高与拟合球偏离",
                "偏离对比  / µm",
                "拟合残差  / µm",
                "矢高  / mm",
                "斜率  dz/dr",
                "去除深度  / µm",
            ]
        )
        self.view.currentIndexChanged.connect(self.draw)
        bar.addWidget(self.view)
        bar.addStretch()
        self.lookup_label = label("查点 +Y / mm")
        bar.addWidget(self.lookup_label)
        self.query = QLineEdit()
        self.query.setFont(mono_font(13))
        self.query.setAlignment(Qt.AlignRight)
        self.query.setFixedWidth(98)
        self.query.setPlaceholderText("距光轴")
        self.query.setToolTip("从光轴沿 +Y 方向量取的距离，单位 mm")
        self.query.textChanged.connect(self.lookup)
        bar.addWidget(self.query)
        from PySide6.QtWidgets import QDoubleSpinBox

        self.factor_label = label("轴向倍率")
        bar.addWidget(self.factor_label)
        self.factor = QDoubleSpinBox()
        self.factor.setFont(mono_font(13))
        self.factor.setAlignment(Qt.AlignRight)
        self.factor.setFixedWidth(116)
        self.factor.setRange(0, 100000)
        self.factor.setSpecialValueText("自动")
        self.factor.setSuffix(" ×")
        self.factor.setToolTip(
            "输入倍率，设为 0 恢复自动。右图支持拖动平移、滚轮缩放、双击复位。"
        )
        bar.addWidget(self.factor)
        self.auto_zoom = button("自动", self._reset_section_view)
        bar.addWidget(self.auto_zoom)
        self.reset_plot_btn = button("复位", self.reset_plot_view)
        self.reset_plot_btn.setToolTip("复位曲线缩放与平移（左键拖动平移 · 右键框选放大 · 滚轮缩放 · 双击复位）")
        bar.addWidget(self.reset_plot_btn)
        self.export_btn = button("导出双图", self.export_chart)
        bar.addWidget(self.export_btn)
        out.addWidget(self.pages, 1)
        charts = QWidget(objectName="card")
        self.pages.addWidget(charts)
        graphs = QVBoxLayout(charts)
        graphs.setSpacing(2)
        self._plot_cache = {}
        self.plot = pg.PlotWidget(viewBox=InteractiveViewBox())
        self.residual = pg.PlotWidget(viewBox=InteractiveViewBox())
        self.captions = []
        for graph in (self.plot, self.residual):
            title = label("", "caption")
            self.captions.append(title)
            graphs.addWidget(title)
            graphs.addWidget(graph, 1)
            graph.setMinimumHeight(98)
            graph.showGrid(x=True, y=True, alpha=0.16)
            graph.setClipToView(True)
            graph.setDownsampling(auto=True, mode="peak")
            graph.getAxis("left").setWidth(67)
            graph.getAxis("left").enableAutoSIPrefix(False)
            graph.getViewBox().resetRequested.connect(self.reset_plot_view)
            graph.scene().sigMouseClicked.connect(
                lambda event, g=graph: self.pick(event, g)
            )
        self.plot.addLegend(
            offset=(8, -8),
            labelTextColor=self.colors["ink"],
            brush=self.colors["surface"],
        )
        self.residual.setXLink(self.plot)
        self.residual.setLabel("bottom", RADIAL_AXIS)
        sheet = QWidget()
        self.pages.addWidget(sheet)
        from ui.asphere_layout import SectionView

        self.section = SectionView(self)
        self.factor.valueChanged.connect(self.section.magnify)
        self.pages.addWidget(self.section)
        sheet_layout = QVBoxLayout(sheet)
        sheet_layout.setContentsMargins(0, 0, 0, 0)
        self.switch(0)
        point_row = QHBoxLayout()
        point_row.setContentsMargins(0, 0, 0, 0)
        self.point = label("", "sub")
        self.point.setWordWrap(True)
        point_row.addWidget(self.point, 1)
        self.probe_hint = (
            "移动鼠标查点、单击固定；右图可拖动平移、滚轮缩放、双击复位。"
        )
        self.probe_text = label(self.probe_hint, "sub")
        self.probe_text.setWordWrap(True)
        self.probe_text.hide()
        point_row.addWidget(self.probe_text, 1)
        self.copy_point_btn = button("复制查点", self._copy_point, "copy")
        point_row.addWidget(self.copy_point_btn)
        out.addLayout(point_row)
        self.section.inspected.connect(self._on_section_inspected)
        tools = QHBoxLayout()
        sheet_layout.addLayout(tools)
        self.layout_mode = combo(["偏离简表", "共顶点矢高表", "Zemax 实表对照"])
        self.layout_mode.currentIndexChanged.connect(self.table_update)
        tools.addWidget(self.layout_mode)
        tools.addStretch()
        tools.addWidget(button("复制选中行", lambda: self.export("row")))
        tools.addWidget(button("复制整表", lambda: self.export("all")))
        tools.addWidget(button("导出 CSV", lambda: self.export("csv"), "primary"))
        self.table = QTableView()
        self.table.setFont(mono_font(13))
        self.table.setShowGrid(False)
        self.table.setSelectionBehavior(QTableView.SelectRows)
        self.table.setSelectionMode(QTableView.SingleSelection)
        self.table.setAlternatingRowColors(False)
        self.refresh_theme()
        self.table.verticalHeader().hide()
        self.table.verticalHeader().setDefaultSectionSize(28)
        sheet_layout.addWidget(self.table, 4)
        self.note = label("", "sub")
        self.note.setWordWrap(True)
        sheet_layout.addWidget(self.note)
        for b in self.findChildren(QPushButton):
            b.setAutoDefault(False)
        last = self.store.cfg["last"].get("asphere")
        if not self.restore(last):
            self.calculate()

    def switch(self, index):
        self.pages.setCurrentIndex(index)
        self.view.setVisible(index == 0)
        # Keep unified +Y lookup visible across all 3 views (curve, table, section).
        self.query.setVisible(True)
        self.lookup_label.setVisible(True)
        for widget in (self.factor, self.factor_label, self.auto_zoom):
            widget.setVisible(index == 2)
        if hasattr(self, "reset_plot_btn"):
            self.reset_plot_btn.setVisible(index == 0)
        if hasattr(self, "probe_text"):
            # Show a single clean readout line per view (avoid dual stacked hints in section view).
            self.point.setVisible(index != 2)
            self.probe_text.setVisible(index == 2)
        self.export_btn.setVisible(index != 1)
        self.export_btn.setText("导出侧视图" if index == 2 else "导出双图")
        for i, w in enumerate(self.switches):
            w.setObjectName("active" if i == index else "tab")
            w.style().unpolish(w)
            w.style().polish(w)

    def _reset_section_view(self):
        self.factor.setValue(0)
        if hasattr(self, "section"):
            self.section.reset_view()

    def _on_section_inspected(self, s: str):
        self.probe_text.setText(s or self.probe_hint)
        if s and self.section.probe is not None and self.pages.currentIndex() == 2:
            y, _ = self.section.probe
            txt = fmt(y, 6)
            with QSignalBlocker(self.query):
                self.query.setText(txt)
                self.query.setCursorPosition(0)
                self.query.setToolTip(fmt(y, 12))
            self.lookup(sync_section=False)

    def _copy_reading(self, idx: int):
        if idx >= len(self.readings):
            return
        text = self.readings[idx].toolTip() or self.readings[idx].text()
        if text and copy_text(text):
            self._flash_btn(self.reading_copies[idx], "已复制 ✓")

    def _copy_point(self):
        text = (
            self.probe_text.text()
            if self.pages.currentIndex() == 2 and hasattr(self, "probe_text")
            else self.point.text()
        )
        if text and copy_text(text):
            self._flash_btn(self.copy_point_btn, "已复制 ✓")

    def _flash_btn(self, btn: QPushButton, label_text: str):
        orig = btn.text()
        btn.setText(label_text)
        btn.setProperty("copied", True)
        btn.setObjectName("copied")
        btn.style().unpolish(btn)
        btn.style().polish(btn)
        QTimer.singleShot(
            1000,
            lambda b=btn, o=orig: (
                b.setText(o),
                b.setObjectName("copy"),
                b.style().unpolish(b),
                b.style().polish(b),
            ),
        )

    def _sync_collapse_labels(self):
        if hasattr(self, "expand"):
            nz = sum(
                1
                for k in KEYS
                if self.fields[k].text().strip() not in ("", "0", "0.0")
            )
            arrow = "▾" if self.expand.isChecked() else "▸"
            suffix = f" ({nz} 项非零)" if nz else " (全0)"
            self.expand.setText(f"偶次系数  A2–A16{suffix}  {arrow}")
        if hasattr(self, "range_expand"):
            a_txt = self.fields["a"].text().strip() or "0"
            b_txt = self.fields["b"].text().strip()
            if not b_txt:
                try:
                    b_txt = f"{float(self.fields['D'].text()) / 2:g}"
                except ValueError:
                    b_txt = "D/2"
            step_txt = self.fields["step"].text().strip()
            step_desc = f"步长 {step_txt} mm" if step_txt else "自动 100 段"
            arrow = "▾" if self.range_expand.isChecked() else "▸"
            self.range_expand.setText(f"环带 {a_txt}–{b_txt} mm · {step_desc}  {arrow}")

    def sync_sphere_bridge(self):
        ed = self.owner.editors.get("sag") if hasattr(self.owner, "editors") else None
        ok = (
            ed is not None
            and ed.valid
            and math.isfinite(ed.data.get("R", math.nan))
            and ed.data.get("R", 0) != 0
            and ed.data.get("D", 0) > 0
        )
        self.from_sphere_btn.setVisible(ok)
        if ok:
            self.from_sphere_btn.setText(
                f"从球面带入 R={ed.data['R']:g} · D={ed.data['D']:g}"
            )

    def import_from_sphere(self):
        ed = self.owner.editors.get("sag") if hasattr(self.owner, "editors") else None
        if not ed or not ed.valid:
            return
        self.fields["R"].setText(repr(ed.data["R"]))
        self.fields["D"].setText(repr(ed.data["D"]))
        self.fields["a"].setText("0")
        self.fields["b"].setText("")
        self.calculate(record=True)

    def refresh_theme(self):
        self.colors = t = palette(self.owner.cfg["dark"])
        self.section.dark = self.owner.cfg["dark"]
        self.section.update()
        for graph in (self.plot, self.residual):
            graph.setBackground(t["surface"])
            for axis in ("bottom", "left"):
                graph.getAxis(axis).setTextPen(t["ink_muted"])
                graph.getAxis(axis).setPen(t["border_strong"])
        legend = self.plot.plotItem.legend
        legend.setBrush(t["surface"])
        legend.setLabelTextColor(t["ink"])
        solid = t["primary_hover"] if self.owner.cfg["dark"] else t["primary"]
        self.table.setStyleSheet(
            f"QTableView {{background:{t['surface']};border:1px solid {t['border']};border-radius:4px;"
            f"gridline-color:{t['border']};selection-background-color:{solid};selection-color:#FFFFFF}}"
            f"QTableView::item {{padding:3px 10px;border-bottom:1px solid {t['border']}}}"
            f"QHeaderView {{background:{t['surface_alt']};border:none}}"
            f"QHeaderView::section {{background:{t['surface_alt']};color:{t['ink_muted']};font-weight:600;"
            f"border:none;border-bottom:1px solid {t['border']};border-right:1px solid {t['border']};padding:6px 10px}}"
            f"QHeaderView::section:last {{border-right:none}}"
        )
        if hasattr(self, "curves"):
            self.draw()

    def snapshot(self):
        return dict(
            key="asphere",
            fields={k: w.text().strip() for k, w in self.fields.items()},
            mode=self.mode.currentIndex(),
            side=self.side.currentIndex(),
            weights=self.weights.currentIndex(),
            criterion=self.mode.currentText(),
            weighting=self.weights.currentText(),
            air=self.side.currentText(),
        )

    def restore(self, state):
        if not isinstance(state, dict) or state.get("key") != "asphere":
            return False
        values = state.get("fields")
        if not isinstance(values, dict) or not all(
            isinstance(values.get(k), str) for k in self.fields
        ):
            return False
        options = {"mode": self.mode, "side": self.side, "weights": self.weights}
        if any(
            type(state.get(k)) is not int or not 0 <= state[k] < w.count()
            for k, w in options.items()
        ):
            return False
        self.flush()
        prev = self.snapshot()
        prev_expand = self.expand.isChecked()

        def apply(snap, expanded):
            for k, w in self.fields.items():
                with QSignalBlocker(w):
                    w.setText(snap["fields"][k])
                    w.setToolTip(snap["fields"][k])
            for k, w in options.items():
                with QSignalBlocker(w):
                    w.setCurrentIndex(snap[k])
            self.side.setVisible(self.mode.currentIndex() == 2)
            self.expand.setChecked(expanded)

        apply(state, any(values[k] for k in KEYS))
        with QSignalBlocker(self.query):
            self.query.clear()
        if not self.calculate(record=False):
            apply(prev, prev_expand)
            self.calculate(record=False)
            return False
        self.store.cfg["last"]["asphere"] = self.snapshot()
        self.owner.autosave.start()
        return True

    def commit(self):
        self.record_timer.stop()
        if self.pending is not None:
            self.store.add("非球面矢高", self.pending)
            self.pending = None

    def flush(self):
        if self.timer.isActive():
            self.calculate()
        self.commit()

    def save_named(self):
        from PySide6.QtWidgets import QInputDialog

        if not self.calculate():
            return
        self.record_timer.stop()
        name, ok = QInputDialog.getText(
            self, "保存处方", "处方名称（可留空，在历史记录中搜索）"
        )
        if ok:
            self.record_timer.stop()
            self.pending = None
            state = self.snapshot()
            self.store.cfg["last"]["asphere"] = state
            self.store.add(
                "非球面矢高" + (" · " + name.strip() if name.strip() else ""),
                dict(state, name=name.strip()) if name.strip() else state,
            )
            self.store.save()
            self.owner._notify("处方已保存到历史记录")
        elif self.pending:
            self.record_timer.start()

    def history(self):
        self.owner._go("历史记录")
        self.owner.query.setText("非球面矢高")

    def invalidate(self, *args):
        self.side.setVisible(self.mode.currentIndex() == 2)
        self.output.setEnabled(False)
        self.status.setText("参数已变更，正在更新…")
        self.status.show()
        self.timer.start()

    def import_zemax(self):
        """Unified entry: single surface preview (Import or Export ZIP); multi-surface choose Import or Batch ZIP."""
        from core.zemax_paste import prescription, surface_choices
        from ui.asphere_batch import run_batch
        from PySide6.QtWidgets import QDialog, QDialogButtonBox, QListWidget

        try:
            choices = surface_choices(QApplication.clipboard().text())
        except (ValueError, ArithmeticError) as exc:
            QMessageBox.warning(
                self,
                "未导入处方",
                f"{exc}\n\n请复制毫米制偶次非球面的编辑器表头和数据行、半径至 A16 标准列或 ZMX 面块。可一次复制多个面。",
            )
            return

        if len(choices) == 1:
            title, candidate = choices[0]
            try:
                source, s = prescription(candidate)
                if title:
                    source = title
            except (ValueError, ArithmeticError) as exc:
                QMessageBox.warning(self, "未导入处方", str(exc))
                return

            def raw(x):
                return "∞" if math.isinf(x) else repr(x)

            values = {"R": raw(s.R), "D": raw(s.D), "K": raw(s.K)}
            values.update({k: raw(x) if x else "" for k, x in zip(KEYS, s.coeff)})
            preview = "\n".join(f"{key}   {v or '0'}" for key, v in values.items())
            box = QMessageBox(self)
            box.setWindowTitle("核对偶次非球面处方")
            box.setText(
                f"{source}  ·  mm  ·  D 为直径\n{preview}\n\n未列出的偶次项按零处理。替换当前处方并重置为全口径和自动步长？"
            )
            btn_import = box.addButton("导入到当前分析", QMessageBox.AcceptRole)
            btn_zip = box.addButton("导出此面 ZIP…", QMessageBox.ActionRole)
            box.addButton("取消", QMessageBox.RejectRole)
            box.exec()
            clicked = box.clickedButton()
            if clicked is btn_import:
                self._apply_prescription(values)
            elif clicked is btn_zip:
                run_batch(self, notify_only=True, preselected=[(title or "面 1", candidate)])
            return

        # Multi-surface unified selector dialog
        dlg = QDialog(self)
        dlg.setWindowTitle("导入 Zemax 偶次非球面（多面）")
        dlg.resize(520, 380)
        lay = QVBoxLayout(dlg)
        lay.addWidget(label(f"识别到 {len(choices)} 个偶次非球面候选（mm）：", "head"))
        lst = QListWidget()
        for i, (title, _) in enumerate(choices):
            lst.addItem(f"{i + 1}  ·  {title}")
        lst.setCurrentRow(0)
        lay.addWidget(lst, 1)
        row = QHBoxLayout()
        btn_single = QPushButton("导入选中单面")
        btn_single.setObjectName("primary")
        action = {"mode": "cancel"}

        def do_single():
            action["mode"] = "single"
            dlg.accept()

        def do_batch():
            action["mode"] = "batch"
            dlg.accept()

        btn_single.clicked.connect(do_single)
        btn_batch = button("批量导出 ZIP…", do_batch)
        btn_cancel = button("取消", dlg.reject)
        row.addStretch()
        row.addWidget(btn_cancel)
        row.addWidget(btn_batch)
        row.addWidget(btn_single)
        lay.addLayout(row)
        dlg.exec()
        idx = lst.currentRow()
        dlg.deleteLater()
        if action["mode"] == "batch":
            run_batch(self, notify_only=True, preselected=choices)
        elif action["mode"] == "single" and 0 <= idx < len(choices):
            title, candidate = choices[idx]
            try:
                source, s = prescription(candidate)
                if title:
                    source = title
            except (ValueError, ArithmeticError) as exc:
                QMessageBox.warning(self, "未导入处方", str(exc))
                return

            def raw(x):
                return "∞" if math.isinf(x) else repr(x)

            values = {"R": raw(s.R), "D": raw(s.D), "K": raw(s.K)}
            values.update({k: raw(x) if x else "" for k, x in zip(KEYS, s.coeff)})
            self._apply_prescription(values)

    def _apply_prescription(self, values: dict):
        self.flush()
        for k, v in dict(values, a="0", b="", step="").items():
            self.fields[k].setText(v)
        self.query.clear()
        self.expand.setChecked(any(values.get(k) for k in KEYS))
        self.calculate(record=True)

    def paste_zemax(self):
        from core.zemax_paste import prescription, surface_choices
        from PySide6.QtWidgets import QInputDialog

        try:
            choices = surface_choices(QApplication.clipboard().text())
            index = 0
            if len(choices) > 1:
                items = [f"{i + 1}  ·  {title}" for i, (title, _) in enumerate(choices)]
                choice, ok = QInputDialog.getItem(
                    self, "选择偶次非球面", "选择要导入的面（mm）", items, 0, False
                )
                if not ok:
                    return
                index = items.index(choice)
            title, candidate = choices[index]
            source, s = prescription(candidate)
            if title:
                source = title
        except (ValueError, ArithmeticError) as exc:
            QMessageBox.warning(
                self,
                "未导入处方",
                f"{exc}\n\n请复制毫米制偶次非球面的编辑器表头和数据行、半径至 A16 标准列或 ZMX 面块。可一次复制多个面。",
            )
            return

        def raw(x):
            return "∞" if math.isinf(x) else repr(x)

        values = {"R": raw(s.R), "D": raw(s.D), "K": raw(s.K)}
        values.update({k: raw(x) if x else "" for k, x in zip(KEYS, s.coeff)})
        preview = "\n".join(f"{key}   {v or '0'}" for key, v in values.items())
        if (
            QMessageBox.question(
                self,
                "核对偶次非球面处方",
                f"{source}  ·  mm  ·  D 为直径\n{preview}\n\n未列出的偶次项按零处理。替换当前处方并重置为全口径和自动步长？",
                QMessageBox.Yes | QMessageBox.No,
                QMessageBox.No,
            )
            != QMessageBox.Yes
        ):
            return
        self.flush()
        for k, v in dict(values, a="0", b="", step="").items():
            self.fields[k].setText(v)
        self.query.clear()
        self.expand.setChecked(True)
        self.calculate(record=True)

    def export_chart(self):
        from ui.asphere_export import double_chart

        layout = self.pages.currentIndex() == 2
        path, _ = QFileDialog.getSaveFileName(
            self,
            self.export_btn.text(),
            "非球面与最佳拟合球面侧视图.png"
            if layout
            else "非球面矢高与最佳拟合球面偏离.png",
            "PNG (*.png)",
        )
        if path:
            if not path.lower().endswith(".png"):
                path += ".png"
            try:
                image = (
                    self.section.image()
                    if layout
                    else double_chart(
                        self.result, self.mode.currentText(), self.weights.currentText()
                    )
                )
            except (ValueError, ArithmeticError, OSError) as exc:
                QMessageBox.warning(self, "导出失败", str(exc))
                return
            if not image.save(path, "PNG"):
                QMessageBox.warning(self, "导出失败", "请检查文件路径和写入权限。")
            else:
                self.owner._notify("侧视图已导出" if layout else "双图已导出")

    def paste(self):
        try:
            raw = QApplication.clipboard().text().strip().replace("−", "-")
            if not raw:
                raise ValueError
            words = re.split(r"[\s,，;；]+", raw)
            values = [float(x.replace("D", "E").replace("d", "e")) for x in words]
            if len(values) > 8 or not all(map(math.isfinite, values)):
                raise ValueError
        except ValueError:
            QMessageBox.warning(
                self,
                "系数格式",
                "请按 A2 到 A16 顺序提供 1 至 8 个数字，缺项用 0 占位。",
            )
            return
        preview = "\n".join(f"{k}    {v}" for k, v in zip(KEYS, words + ["0"] * 8))
        if QMessageBox.question(self, "替换全部偶次系数", preview) == QMessageBox.Yes:
            for key, v in zip(KEYS, words + [""] * 8):
                self.fields[key].setText(v)

    def calculate(self, record=None):
        # Allow room for the sign and exponent of full-precision prescriptions.
        width = max(
            w.fontMetrics().horizontalAdvance(w.text()) for w in self.fields.values()
        )
        self.inputs.setFixedWidth(max(260, min(365, width + 165)))
        edited = self.timer.isActive() if record is None else record
        self.timer.stop()
        try:
            with np.errstate(over="raise", invalid="raise", divide="raise"):
                self.compute()
        except (ArithmeticError, ValueError, RuntimeError) as exc:
            self.status.setText(
                str(exc)
                if isinstance(exc, ValueError)
                else "计算超出数值范围，请检查处方与口径。"
            )
            self.status.show()
            self.output.hide()
            return False
        self.output.setEnabled(True)
        self.output.show()
        if edited:
            self.pending = self.snapshot()
            self.store.cfg["last"]["asphere"] = self.pending
            self.owner.autosave.start()
            self.record_timer.start()
        return True

    def compute(self):
        def number(key, default=None):
            s = self.fields[key].text().strip().replace("−", "-")
            if not s and default is not None:
                return default
            if key == "R" and s.lower() in (
                "∞",
                "+∞",
                "-∞",
                "inf",
                "+inf",
                "-inf",
                "infinity",
                "+infinity",
                "-infinity",
            ):
                return math.inf
            try:
                n = float(s.replace("D", "E").replace("d", "e"))
                if math.isfinite(n):
                    return n
            except ValueError:
                pass
            raise ValueError(f"请检查 {key} 的数值。")

        s = Surface(
            number("R"), number("D"), number("K"), tuple(number(k, 0.0) for k in KEYS)
        )
        a, b = number("a"), number("b", s.D / 2)
        step = number("step", (b - a) / 100)
        if not 0 <= a < b <= s.D / 2:
            raise ValueError("须满足 0 ≤ 内半径 < 外半径 ≤ D/2。")
        if step <= 0 or (b - a) / step > 100000:
            raise ValueError("步长须为正，最多支持 100000 段。")
        r = a + np.arange(math.ceil((b - a) / step)) * step
        r = np.unique(np.r_[a, r[r < b - 2e-15 * abs(b)], b])
        f = fit(
            s,
            a,
            b,
            self.mode.currentIndex(),
            2 * self.side.currentIndex() - 1,
            self.weights.currentIndex() == 0
            or (self.weights.currentIndex() == 2 and self.mode.currentIndex() == 2),
        )
        self.result = f
        self.section.set_fit(f)
        self.data = f.rows(r)
        self.curves = f.rows(np.linspace(a, b, 2001))
        stats, slopes, depth = f.summary(reference=self.weights.currentIndex() == 2)
        notes = []
        if stats[0] is None:
            notes.append("基础球面超出定义域，越界点与全区统计留空。")
        if s.coeff[0]:
            notes.append("A2 非零，基础球面仍采用处方 R。")
        if a > 0 and f.mode == 2:
            notes.append(
                "最小体积仅约束所选环带，中心区域可能穿透。与 Zemax 环带结果可能不同。"
            )
        if not math.isfinite(slopes[0]):
            notes.append("垂直切线处斜率不可用。")
        self.status.setText(" ".join(notes))
        self.status.setVisible(bool(notes))
        for widget, value in zip(
            self.readings, (self.data[-1, 1], f.radius, f.h * 1000)
        ):
            widget.setText(fmt(value, 10) if math.isfinite(value) else "∞")
            widget.setToolTip(fmt(value, 17) if math.isfinite(value) else "∞")
        for line, values in zip(self.metrics, stats):
            for w, v in zip(line, values or [np.nan] * 5):
                w.setText(fmt(v, 7))
                w.setToolTip(fmt(v, 16))
        extra = f"+Y 范围 {a:g} – {b:g} mm    ·    斜率差   最大绝对值 {fmt(slopes[0], 7)}    RMS {fmt(slopes[1], 7)}    ·    {self.weights.currentText()}"
        if f.mode == 2:
            extra += f"\n去除深度   最大 {fmt(stats[1][1])} µm    RMS {fmt(depth)} µm    ·    体积 {fmt(f.volume)} mm³"
        self.extra.setText(extra)
        self.view.model().item(5).setEnabled(f.mode == 2)
        if f.mode != 2 and self.view.currentIndex() == 5:
            self.view.setCurrentIndex(0)
        self._sync_collapse_labels()
        self.table_update()
        self.draw()

    def reset_plot_view(self):
        if not hasattr(self, "result"):
            return
        self.plot.setXRange(self.result.a, self.result.b, padding=0.015)
        self.plot.enableAutoRange(axis="y")
        self.residual.enableAutoRange(axis="y")

    def draw(self, *args):
        self.plot.clear()
        self.residual.clear()
        i = self.view.currentIndex()
        dual = i == 0
        self.captions[0].setText(
            "非球面矢高   / mm" if dual else self.view.currentText()
        )
        self.captions[1].setText("相对最佳拟合球面的偏离   / µm    ·    含顶点偏移")
        self.captions[1].setVisible(dual)
        self.residual.setVisible(dual)
        self.plot.showAxis("bottom", not dual)
        if not dual:
            self.plot.setLabel("bottom", RADIAL_AXIS)
        cols = ((1, 11), (9, 11), (11,), (1, 8, 10), (5, 6, 7), (4,))[i]
        if i in (0, 1, 2, 4):
            (self.residual if dual else self.plot).addLine(
                y=0, pen=pg.mkPen(self.colors["ink_subtle"], style=Qt.DashLine)
            )
        if len(self._plot_cache) > 32:
            self._plot_cache.clear()
        for col, color in zip(cols, ("primary", "accent", "warn")):
            graph = self.residual if dual and col == 11 else self.plot
            ckey = (id(self.result), col)
            cached = self._plot_cache.get(ckey)
            if cached is None:
                y = self.curves[:, col] * (1000 if col in (4, 9, 11) else 1)
                cached = (self.curves[:, 0], np.where(np.isfinite(y), y, np.nan))
                self._plot_cache[ckey] = cached
            x_arr, y_arr = cached
            graph.plot(
                x_arr,
                y_arr,
                name=HEAD[col] if len(cols) > 1 and not dual else None,
                pen=pg.mkPen(self.colors[color], width=2),
                antialias=True,
            )
        self.markers = []
        for graph in (self.plot, self.residual):
            marker = pg.InfiniteLine(angle=90, pen=self.colors["ink_muted"])
            graph.addItem(marker, ignoreBounds=True)
            self.markers.append(marker)
            graph.enableAutoRange(axis="y")
        self.marker = self.markers[0]
        self.reset_plot_view()
        self.lookup()

    def table_update(self, *args):
        full = self.layout_mode.currentIndex() != 0
        reference = self.layout_mode.currentIndex() == 2
        self.model = Rows(
            self.result.reference_rows(self.data[:, 0]) if reference else self.data,
            full,
        )
        old_sel = self.table.selectionModel()
        self.table.setModel(self.model)
        if old_sel is not None:
            old_sel.deleteLater()
        header = self.table.horizontalHeader()
        if full:
            header.setSectionResizeMode(QHeaderView.Interactive)
            header.setStretchLastSection(True)
            header.setDefaultSectionSize(
                max(
                    145,
                    self.table.fontMetrics().horizontalAdvance("-1.234567890e-123") + 16,
                )
            )
        else:
            header.setSectionResizeMode(QHeaderView.Stretch)
            header.setStretchLastSection(False)
            header.setMinimumSectionSize(110)
        self.table.selectionModel().currentRowChanged.connect(self.select)
        self.note.setText(
            f"{len(self.data)} 点    ·    "
            + (
                (
                    "实表列约定：带偏移 RMS 的 拟合球矢高 = S − h，Deviation = Sag − 拟合球矢高。拟合权重请另选「Zemax 对照」。"
                    if reference
                    else "Deviation = Sag − 拟合球矢高（不含偏移）    Slope Delta 取绝对值。Remove 仅用于最小体积。"
                )
                if full
                else "偏离 = 非球面 − 参考球面。基础球面使用处方 R，拟合残差含顶点偏移。点击曲线查点。"
            )
        )
        if hasattr(self, "marker"):
            self.lookup()

    def select(self, current, previous):
        if current.isValid() and not getattr(self, "syncing", False):
            raw_r = self.data[current.row(), 0]
            txt = fmt(raw_r, 7)
            self.query.setText(txt)
            self.query.setCursorPosition(0)
            self.query.setToolTip(fmt(raw_r, 12))

    def pick(self, event, graph):
        if event.double():
            return
        view = graph.getViewBox()
        if event.button() == Qt.LeftButton and view.sceneBoundingRect().contains(
            event.scenePos()
        ):
            raw_x = view.mapSceneToView(event.scenePos()).x()
            txt = fmt(raw_x, 6)
            self.query.setText(txt)
            self.query.setCursorPosition(0)
            self.query.setToolTip(fmt(raw_x, 12))

    def lookup(self, *args, sync_section: bool = True):
        f = self.result
        try:
            raw = self.query.text().strip().replace("−", "-")
            x = float(raw) if raw else f.b
            if not f.a <= abs(x) <= f.b:
                raise ValueError
        except ValueError:
            self.point.setText("查点半径须在拟合区间内。")
            for marker in self.markers:
                marker.hide()
            self.table.clearSelection()
            return
        self.query.setToolTip(self.query.text() or "从光轴沿 +Y 方向量取的距离，单位 mm")
        ax = abs(x)
        for marker in self.markers:
            marker.show()
            marker.setValue(ax)
        if sync_section and hasattr(self, "section") and raw and self.pages.currentIndex() == 2:
            self.section.set_probe_y(x)
        row = f.rows([ax])[0]
        self.point.setText(
            f"+Y {fmt(ax)} mm     矢高 {fmt(row[1])} mm     基础偏离 {fmt(row[9] * 1000)} µm     拟合残差 {fmt(row[11] * 1000)} µm"
        )
        if (
            sync_section
            and hasattr(self, "probe_text")
            and raw
            and self.pages.currentIndex() == 2
            and self.section.probe is not None
        ):
            self.probe_text.setText(
                f"Y {fmt(x, 8)} mm    非球面 {fmt(row[1], 9)} mm    拟合球 {fmt(row[10], 9)} mm    偏离 {fmt(row[11] * 1000, 9)} µm    已固定"
            )
        self.syncing = True
        idx = int(np.argmin(abs(self.data[:, 0] - ax)))
        if abs(self.data[idx, 0] - ax) <= 1e-6 * max(1, abs(ax)):
            self.table.selectRow(idx)
        else:
            self.table.clearSelection()
        self.syncing = False

    def export(self, action):
        f = self.result
        s = f.surface
        stream = io.StringIO(newline="")
        writer = csv.writer(
            stream, delimiter="," if action == "csv" else "\t", lineterminator="\n"
        )
        indices = range(len(self.data))
        if action == "row":
            indices = [i.row() for i in self.table.selectionModel().selectedRows()]
            if not indices:
                self.note.setText("请先选中表格中的一行。")
                return
        else:
            writer.writerow(
                ["R mm", s.R, "D mm", s.D, "K", s.K, "r min mm", f.a, "r max mm", f.b]
            )
            writer.writerow(KEYS)
            writer.writerow(s.coeff)
            writer.writerow(
                [
                    MODES[f.mode],
                    "最佳拟合球面半径 mm",
                    f.radius,
                    "h mm",
                    f.h,
                    self.weights.currentText(),
                ]
            )
            if f.mode == 2:
                writer.writerow([self.side.currentText(), "去除体积 mm³", f.volume])
            if self.layout_mode.currentIndex() == 0:
                writer.writerow(
                    ["基础偏离 = Sag − 基础球面", "拟合残差 = Sag − S − h"]
                )
            else:
                writer.writerow(
                    [
                        "基础偏离 = Sag − 基础球面",
                        "拟合残差 = Sag − S − h",
                        "拟合球矢高 = S − h（Zemax 带偏移 RMS）"
                        if self.layout_mode.currentIndex() == 2 and f.mode == 0
                        else "拟合球矢高 = S（共顶点）",
                        "Deviation = Sag − 拟合球矢高",
                        "Slope Delta = |Slope − 拟合球斜率|",
                    ]
                )
            writer.writerow(self.model.names)
        for i in indices:
            writer.writerow(
                [
                    repr(float(v)) if math.isfinite(v) else ""
                    for v in self.model.values[i, list(self.model.cols)]
                ]
            )
        if action == "csv":
            path, _ = QFileDialog.getSaveFileName(
                self, "导出矢高表", "非球面矢高.csv", "CSV (*.csv)"
            )
            if not path:
                return
            try:
                with open(path, "w", encoding="utf-8-sig", newline="") as file:
                    file.write(stream.getvalue())
            except OSError as exc:
                QMessageBox.warning(self, "导出失败", str(exc))
                return
            self.note.setText("已导出  " + path)
        elif copy_text(stream.getvalue().rstrip("\n")):
            self.note.setText(f"已复制 {len(indices)} 行数据")
