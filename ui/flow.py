"""Task-oriented inputs with orthogonal tolerance controls, direct wavefront conversion,
inline inverse targets, and explicit ContextBridge transfer banner."""


from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from core.catalog import INFINITE
from core.fabrication import drawing_copy, drawing_indication
from core.units import parse, show
from services.clipboard import copy_text
from ui.bench import BenchEditor, BenchWindow
from ui.editor import button, label, scroll

AUTO = {"sag", "triangle", "aperture", "doublet", "achromat", "plate"}
WF_COND = ("wlTest", "wlUse", "n", "kpr")
WF_EQUIV = ("N", "hPV", "opdTrans", "opdRefl", "wTrans", "wRefl")
SPEC_POWER = (("N", "光圈 N"), ("dR", "±ΔR"), ("dh", "SAG (A)"))
SPEC_IRREG = (("dn", "ΔN"), ("pv", "PV"), ("rmsW", "RMS (λ)"), ("rms", "RMS (nm)"))

# Each task maps to one or more catalog modes. surface_spec uses orthogonal bars
# and wavefront uses direct 6-way editing; trig merges redundant A/rad selector.
TASKS = {
    "dof": [
        ("算景深与焦深", (0,)),
        ("算最近对焦距离", (1,)),
        ("按焦深反算 F#", (2,)),
        ("按超焦距反算 F#", (3,)),
    ],
    "trig": [("角度", (0,)), ("反三角函数", (2, 3, 4)), ("坐标", (5,))],
    "fabrication": [("已知中心厚度", (0,)), ("已知边缘厚度", (1,))],
    "airgap": [("已知轴上间隔", (0,)), ("已知边缘间隙", (1,)), ("已知隔圈高度", (2,))],
    "lens_power": [("计算焦距", (0,)), ("按弯曲因子设计", (1, 2)), ("固定单面", (3, 4))],
    "diffraction": [
        ("计算衍射指标", (0,)),
        ("反算工作 F 数", tuple(range(1, 7))),
        ("反算波前 RMS", (7,)),
        ("反算像元尺寸", (8,)),
    ],
    "camera": [
        ("计算覆盖范围", (0,)),
        ("反算焦距", tuple(range(1, 16))),
        ("反算像元尺寸", (16, 17, 18, 19)),
    ],
    "steepness": [
        ("计算曲率边界", (0, 1, 2, 3, 6, 7, 8, 9)),
        ("计算陡度", (4, 5, 10, 11)),
        ("计算最大口径", tuple(range(12, 20))),
    ],
}

# Inline "设为目标" shortcut mapping (field -> mode index).
INLINE_TARGETS: dict[str, dict[str, int]] = {
    "camera": {
        "H": 1, "V": 2, "T": 3, "H2": 4, "V2": 5, "T2": 6,
        "ix": 7, "iy": 8, "ax": 9, "ay": 10,
        "cw": 11, "ch": 12, "gx": 13, "gy": 14, "N": 15,
    },
    "diffraction": {
        "NA": 1, "rAiry": 2, "dAiry": 3, "fc": 4, "Q": 5, "dof": 6,
    },
}


class FlowEditor(BenchEditor):
    def __init__(self, key, cfg):
        first = key not in cfg.get("last", {})
        self.ready = False
        self.automatic = key in AUTO
        self.is_spec = key == "surface_spec"
        self.is_wf = key == "wavefront"
        self.tasks = TASKS.get(key, [])
        self.backup = None
        self.pending = None
        self.partial = {}
        self._bridge = None
        self._offer = None
        self._steep_use_radius = False
        super().__init__(key, cfg)
        root = self.layout()
        toolbar = root.itemAt(0).widget()
        for i in range(toolbar.layout().count()):
            child = toolbar.layout().itemAt(i).widget()
            if child is not None:
                child.hide()
        self.free.setChecked(self.automatic)
        if self.automatic:
            for b in self.findChildren(QPushButton):
                if b.text() == "恢复默认":
                    b.setText("载入示例")
        self.hint = label("", "sub")
        self.hint.setWordWrap(True)
        toolbar.layout().addSpacing(6)
        toolbar.layout().addWidget(self.hint, 1)
        self.undo = button("撤销切换", self.revert, "copy")
        toolbar.layout().addWidget(self.undo)
        self.undo.hide()
        if self.key == "surface_spec":
            self.format_btn.hide()

        # Single-line dismissible ContextBridge banner (never stacked, max 1 globally per page).
        self.context_bar = QWidget(objectName="contextBanner")
        cb_lay = QHBoxLayout(self.context_bar)
        cb_lay.setContentsMargins(8, 4, 6, 4)
        cb_lay.setSpacing(6)
        self.ctx_label = label("", "sub")
        self.ctx_label.setWordWrap(True)
        cb_lay.addWidget(self.ctx_label, 1)
        self.ctx_axis = QComboBox()
        self.ctx_axis.setFixedWidth(96)
        self.ctx_axis.hide()
        cb_lay.addWidget(self.ctx_axis)
        self.ctx_coc = QComboBox()
        self.ctx_coc.setFixedWidth(98)
        self.ctx_coc.hide()
        cb_lay.addWidget(self.ctx_coc)
        self.ctx_apply = button("带入", self._apply_context, "inlineAction")
        cb_lay.addWidget(self.ctx_apply)
        self.ctx_dismiss = button("×", self._dismiss_context, "copy")
        self.ctx_dismiss.setFixedWidth(24)
        self.ctx_dismiss.setToolTip("关闭提示")
        cb_lay.addWidget(self.ctx_dismiss)
        root.insertWidget(0, self.context_bar)
        self.context_bar.hide()

        self.task_buttons = []
        self.options = {}
        self.actions = {}
        self.inline_targets = {}
        self.power_buttons = {}
        self.irreg_buttons = {}

        if self.is_spec:
            self.ortho_bar = QWidget()
            o_lay = QVBoxLayout(self.ortho_bar)
            o_lay.setContentsMargins(0, 0, 0, 2)
            o_lay.setSpacing(4)
            row_p = QHBoxLayout()
            row_p.setSpacing(4)
            lbl_p = label("Power", "caption")
            lbl_p.setFixedWidth(44)
            row_p.addWidget(lbl_p)
            for fk, caption in SPEC_POWER:
                b = button(caption, lambda fk=fk: self._pick_spec(power=fk), "modelBtn")
                b.setCheckable(True)
                self.power_buttons[fk] = b
                row_p.addWidget(b)
            row_p.addStretch()
            o_lay.addLayout(row_p)

            row_i = QHBoxLayout()
            row_i.setSpacing(4)
            lbl_i = label("残余", "caption")
            lbl_i.setFixedWidth(44)
            row_i.addWidget(lbl_i)
            for fk, caption in SPEC_IRREG:
                b = button(caption, lambda fk=fk: self._pick_spec(irreg=fk), "modelBtn")
                b.setCheckable(True)
                self.irreg_buttons[fk] = b
                row_i.addWidget(b)
            row_i.addStretch()
            o_lay.addLayout(row_i)
            root.insertWidget(1, self.ortho_bar)

            # Quiet link to wavefront conversion in the output header row.
            self.to_wf_btn = button("带入波前换算 →", self._jump_wavefront, "inlineAction")
            out_head_row = QHBoxLayout()
            out_head_row.setContentsMargins(0, 0, 0, 0)
            self.out_head_row = QWidget()
            self.out_head_row.setLayout(out_head_row)
            out_head_row.addWidget(self.out_head)
            out_head_row.addStretch()
            out_head_row.addWidget(self.to_wf_btn)

        if self.tasks:
            self.task_bar = QWidget()
            layout = QGridLayout(self.task_bar)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(4)
            root.insertWidget(1, self.task_bar)
            cols = 2 if len(self.tasks) == 4 else len(self.tasks)
            for i, (caption, indices) in enumerate(self.tasks):
                b = button(caption, lambda i=i: self.choose_task(i), "choice")
                b.setCheckable(True)
                self.task_buttons.append(b)
                layout.addWidget(b, i // cols, i % cols)
            if self.key == "steepness":
                ap_row = QHBoxLayout()
                ap_row.setContentsMargins(0, 2, 0, 0)
                ap_row.setSpacing(4)
                ap_row.addWidget(label("口径", "caption"))
                self.diam_btn = button("直径 D", lambda: self._set_steep_basis(False), "modelBtn")
                self.diam_btn.setCheckable(True)
                self.diam_btn.setChecked(True)
                self.rad_btn = button("半口径 r", lambda: self._set_steep_basis(True), "modelBtn")
                self.rad_btn.setCheckable(True)
                ap_row.addWidget(self.diam_btn)
                ap_row.addWidget(self.rad_btn)
                ap_row.addStretch()
                layout.addLayout(ap_row, (len(self.tasks) + cols - 1) // cols, 0, 1, cols)

        if self.mod.models:
            for i, caption in enumerate(self.mod.models):
                b = button(caption.split(" · ")[0], lambda i=i: self.change_model(i), "modelBtn")
                b.setCheckable(True)
                toolbar.layout().insertWidget(i, b)
            self.model_buttons = [
                toolbar.layout().itemAt(i).widget() for i in range(len(self.mod.models))
            ]

        if self.automatic:
            for k in self.fields:
                if k in self.editable:
                    b = button("设为输入", lambda k=k: self.promote(k), "inlineAction")
                    self.rows[k].layout().insertWidget(self.rows[k].layout().count() - 1, b)
                    self.actions[k] = b

        for fk, mode_idx in INLINE_TARGETS.get(self.key, {}).items():
            b = button("设为目标", lambda m=mode_idx: self._inline_target(m), "inlineAction")
            b.setToolTip("直接以此参数作为反算输入，免进二级列表")
            self.rows[fk].layout().insertWidget(self.rows[fk].layout().count() - 1, b)
            self.inline_targets[fk] = b

        for unit in self.units.values():
            unit.setObjectName("unit")

        # Add clean hairline divider between input and output groups on open canvas.
        self.section_rule = QFrame()
        self.section_rule.setObjectName("divider")

        self.panel = QWidget(objectName="panel")
        self.grid = QGridLayout(self.panel)
        self.grid.setContentsMargins(4, 2, 4, 6)
        self.grid.setSpacing(6)
        self.grid.setColumnStretch(0, 1)
        self.grid.setColumnStretch(1, 1)
        self.selector = scroll(self.panel)
        root.insertWidget(root.indexOf(self.scroller), self.selector, 1)
        self.selector.hide()
        self.escape = QShortcut(QKeySequence("Esc"), self)
        self.escape.setContext(Qt.WidgetWithChildrenShortcut)
        self.escape.activated.connect(self.cancel)
        self.ready = True
        self.order = None
        self.sync_rows()
        if first and self.automatic:
            self.clear()
            cfg["last"].pop(key, None)

    def _pick_spec(self, power=None, irreg=None):
        cur = self.mod.modes[self.mode]
        p = power or cur[-2]
        r = irreg or cur[-1]
        for i, pair in enumerate(self.mod.modes):
            if pair[-2] == p and pair[-1] == r:
                self.activate(i)
                return

    def _jump_wavefront(self):
        win = self.window()
        if hasattr(win, "bridge"):
            win.bridge.record(self.key, self.data, self.valid)
        if hasattr(win, "open_module"):
            win.open_module("wavefront")

    def _set_steep_basis(self, use_radius: bool):
        self._steep_use_radius = use_radius
        self.diam_btn.setChecked(not use_radius)
        self.rad_btn.setChecked(use_radius)
        if self.pending is not None:
            for idx, (_, modes) in enumerate(self.tasks):
                if self.task_buttons[idx].isChecked():
                    self.choose_task(idx)
                    break

    def _inline_target(self, mode_idx: int):
        self.activate(mode_idx)

    def refresh_context(self, bridge):
        self._bridge = bridge
        if bridge is None:
            self.context_bar.hide()
            return
        offer = bridge.build_offer(self.key, self.data, self.mod.modes[self.mode])
        self._offer = offer
        if offer is None:
            self.context_bar.hide()
            return
        parts = []
        for fk, e in offer.fields.items():
            u = self.units[fk].currentText() if fk in self.units else ""
            val_txt = show(e.value, u, 6) + (f" {u}" if u and u != "DMS" else "")
            if offer.needs_pixel_axis and fk == "p":
                px, py = offer.needs_pixel_axis
                parts.append(f"像元 {px*1000:g}×{py*1000:g} μm（来自{e.source_title}）")
            else:
                parts.append(f"{self._name(fk).split()[0]}={val_txt}（{e.source_title}）")
        for fk, msg in offer.stale_fields.items():
            parts.append(msg)
        for w in offer.warnings:
            parts.append(w)
        self.ctx_label.setText("  ·  ".join(parts))

        if offer.needs_pixel_axis is not None:
            px, py = offer.needs_pixel_axis
            self.ctx_axis.blockSignals(True)
            self.ctx_axis.clear()
            self.ctx_axis.addItem(f"X={px*1000:g}μm", px)
            self.ctx_axis.addItem(f"Y={py*1000:g}μm", py)
            self.ctx_axis.addItem(f"最小={min(px, py)*1000:g}μm", min(px, py))
            self.ctx_axis.blockSignals(False)
            self.ctx_axis.show()
        else:
            self.ctx_axis.hide()

        if offer.needs_coc_choice is not None:
            p = offer.needs_coc_choice
            self.ctx_coc.blockSignals(True)
            self.ctx_coc.clear()
            self.ctx_coc.addItem("c: 保持", None)
            self.ctx_coc.addItem(f"c: 1×p ({p*1000:g}μm)", p)
            self.ctx_coc.addItem(f"c: 2×p ({2*p*1000:g}μm)", 2 * p)
            self.ctx_coc.blockSignals(False)
            self.ctx_coc.show()
        else:
            self.ctx_coc.hide()

        self.ctx_apply.setEnabled(offer.usable)
        self.context_bar.show()

    def _dismiss_context(self):
        if self._bridge and self._offer:
            self._bridge.dismiss(self._offer)
        self.context_bar.hide()

    def _apply_context(self):
        offer = self._offer
        if not offer or not offer.usable:
            return
        updates = {fk: e.value for fk, e in offer.fields.items()}
        if offer.needs_pixel_axis is not None and "p" in updates:
            updates["p"] = float(self.ctx_axis.currentData())
        if offer.needs_coc_choice is not None:
            coc = self.ctx_coc.currentData()
            if coc is not None:
                updates["c"] = float(coc)

        cur_pair = self.mod.modes[self.mode]
        incompatible = [k for k in updates if k not in cur_pair]
        if incompatible and not self.is_wf and not self.automatic:
            # Find a mode containing the most requested updates without violating locks.
            locked = {k for k, b in self.locks.items() if b.isChecked()}
            target_mode = 0
            compat_only = {k: v for k, v in updates.items() if k in cur_pair}
            if locked.issubset(set(self.mod.modes[target_mode])):
                from PySide6.QtWidgets import QMessageBox

                box = QMessageBox(self)
                box.setWindowTitle("切换模式并带入")
                box.setText(
                    "当前处于反算模式，部分带入参数不在当前已知量中：\n"
                    + "、".join(self._name(k) for k in incompatible)
                )
                btn_switch = box.addButton("切至正算并带入", QMessageBox.AcceptRole)
                btn_compat = box.addButton("仅带入兼容项", QMessageBox.ActionRole)
                box.addButton("取消", QMessageBox.RejectRole)
                box.exec()
                clicked = box.clickedButton()
                if clicked is btn_switch:
                    self.save_direction()
                    self._select(target_mode)
                elif clicked is btn_compat:
                    updates = compat_only
                else:
                    return
            else:
                updates = compat_only

        if self.is_wf and "hPV" in updates:
            self.save_direction()
            self._select(1)  # hPV mode index = 1

        if self.key == "steepness" and "D" in updates and "Rmin" in updates:
            self.save_direction()
            self._select(self.mod.modes.index(("D", "Rmin")))

        if not updates:
            self.context_bar.hide()
            return

        self.timer.stop()
        for fk, val in updates.items():
            if fk in self.locks and self.locks[fk].isChecked():
                continue
            if fk in self.mod.modes[self.mode]:
                self.values[fk] = val
                self.fields[fk].setText(self._format_internal(fk, val))
        self._run(record=True)
        if offer.warnings:
            self.hint.setText(" · ".join(offer.warnings))
        self.context_bar.hide()

    def _format_internal(self, k: str, val: float) -> str:
        u = self.units[k].currentText()
        return show(val, u, self.cfg["digits"], self.cfg["style"], self.cfg["trim"])

    def sync_rows(self):
        super().sync_rows()
        if not self.ready:
            return
        if self.pending is not None:
            self.pause_output()
            return
        pair = self.mod.modes[self.mode]

        if self.is_spec:
            model = max(0, self.model.currentIndex())
            est = bool(set(pair) & {"rms", "rmsW"})
            if model == 0:
                self.caption.setText("国标 RMSi" if est else "国标标注")
            else:
                self.caption.setText("ISO RMSi" if est else "ISO 标注")
            for fk, b in self.power_buttons.items():
                b.setChecked(pair[-2] == fk)
            for fk, b in self.irreg_buttons.items():
                b.setChecked(pair[-1] == fk)
            if self.valid:
                callout = drawing_indication(self.data, model)
                self.value.setText(callout)
                self.value.setToolTip(drawing_copy(self.data, model))
                self.copy_main.setEnabled(True)
                if self.data["D"] / (2 * abs(self.data["R"])) > 0.3:
                    self.warn("陡面提示：半径换算采用近轴近似，请按实际检测几何复核。")
            # Place quiet "带入波前换算 →" button beside output header.
            if self.out_layout.indexOf(self.out_head) >= 0:
                self.out_layout.removeWidget(self.out_head)
                self.out_layout.insertWidget(0, self.out_head_row)
                self.out_head_row.show()
                self.out_head.show()

        elif self.is_wf:
            # Show all 4 conditions + 6 directly editable equivalent error rows + 4 read-only metrics.
            for lay in (self.form, self.in_layout, self.out_layout):
                while lay.count():
                    item = lay.takeAt(0)
                    if item.widget() and item.widget() not in self.errors.values():
                        item.widget().hide()
            self.in_head.setText("光学条件")
            self.in_layout.addWidget(self.in_head)
            self.in_head.show()
            for k in WF_COND:
                self.in_layout.addWidget(self.rows[k])
                self.rows[k].show()
                self.in_layout.addWidget(self.errors[k])
                self.fields[k].setReadOnly(self.locks[k].isChecked())
                self.locks[k].setVisible(True)
            self.out_head.setText("面形与波前互算（编辑任一项直接换算）")
            self.out_layout.addWidget(self.out_head)
            self.out_head.show()
            for k in WF_EQUIV:
                self.out_layout.addWidget(self.rows[k])
                self.rows[k].show()
                self.out_layout.addWidget(self.errors[k])
                locked = self.locks[k].isChecked()
                self.fields[k].setReadOnly(locked)
                self.fields[k].setToolTip("编辑此项直接反算其余等价量" if not locked else "已锁定")
                self.locks[k].setVisible(True)
                self.units[k].setProperty("output", False)
                self.units[k].style().unpolish(self.units[k])
                self.units[k].style().polish(self.units[k])
            for k in ("rmsTrans", "rmsRefl", "sTrans", "sRefl"):
                self.out_layout.addWidget(self.rows[k])
                self.rows[k].show()
                self.out_layout.addWidget(self.errors[k])
                self.fields[k].setReadOnly(True)
            self.form.addWidget(self.in_card)
            self.in_card.show()
            self.form.addWidget(self.out_card)
            self.out_card.show()
            self.form.addStretch()
            self.order = (-99, self.mode, self.more.isChecked())
            self.hint.setText("修改任一误差量直接互算；光学条件 λ₀、λ、n、PV/RMS 保持不变。")

        elif self.key == "dof" and self.mode == 1:
            self.caption.setText("最近物距（前主面）")

        if self.key == "steepness":
            if "r" in pair and not self._steep_use_radius:
                self._steep_use_radius = True
            elif "D" in pair and self._steep_use_radius:
                self._steep_use_radius = False
            self.diam_btn.setChecked(not self._steep_use_radius)
            self.rad_btn.setChecked(self._steep_use_radius)

        self.undo.setVisible(self.backup is not None)
        for i, b in enumerate(getattr(self, "model_buttons", [])):
            b.setChecked(self.model.currentIndex() == i)
        if self.direct:
            self.hint.setText("编辑任一数值，其他参数自动换算。")
            self.in_head.hide()
        if self.tasks:
            for b, (caption, indices) in zip(self.task_buttons, self.tasks):
                checked = self.mode in indices or (
                    self.key == "trig" and caption == "角度" and self.mode == 1
                )
                b.setChecked(checked)
            hint = self.source(self.mode)
            if self.key == "surface_spec" and self.model.currentIndex() == 2:
                hint += " · 尺寸处保留 ±ΔR"
            if self.key == "surface_spec" and self.data.get("rmsInput"):
                hint += " · ΔN、PV 仅估算"
            self.hint.setText(hint)
        elif self.is_spec:
            hint = self.source(self.mode)
            if self.model.currentIndex() == 2:
                hint += " · 尺寸处保留 ±ΔR"
            if self.data.get("rmsInput"):
                hint += " · ΔN、PV 仅估算"
            self.hint.setText(hint)

        # Toggle inline "设为目标" buttons strictly on currently computed output rows.
        for fk, b in self.inline_targets.items():
            b.setVisible(fk not in pair and self.mode != INLINE_TARGETS[self.key][fk])

        # Record validated changes in window ContextBridge so downstream modules stay aware.
        win = self.window()
        if hasattr(win, "bridge") and self.valid:
            win.bridge.record(self.key, self.data, True)

        if not self.automatic:
            return
        known = set(self.values) | set(self.partial)
        missing = len(pair) - len(known)
        self.caption.setText(self._name(self.main) if not missing else "计算结果")
        if self.partial:
            self.hint.setText("输入值不完整。请修正后继续。")
        elif missing:
            self.hint.setText(f"还需输入 {missing} 项独立参数。")
        else:
            self.hint.setText("选择“设为输入”可更改计算方向。")
        if self.key == "sag" and not self.partial and len(known) == 1:
            if "R" in self.values:
                r_val = self.values["R"]
                c_txt = "0" if not r_val or abs(r_val) == float("inf") else show(1 / r_val, "mm⁻¹", 6)
                self.hint.setText(f"曲率 C = {c_txt} mm⁻¹  ·  再填口径或矢高")
            elif "C" in self.values:
                c_val = self.values["C"]
                r_txt = "∞（平面）" if c_val == 0 else show(1 / c_val, "mm", 6) + " mm"
                self.hint.setText(f"半径 R = {r_txt}  ·  再填口径或矢高")
        self.in_head.setText("参数")
        options = self.candidates(known)
        if missing and not self.partial and self.key != "sag":
            available = set().union(*(self.mod.modes[i] for i in options)) - known
            if len(available) == missing:
                self.hint.setText(
                    "待输入  " + "、".join(self._name(k) for k in self.fields if k in available)
                )
        elif self.key == "sag" and not known and not self.partial:
            self.hint.setText("从曲率、口径和矢高三类参数中任选两类，各输入一项。")
        for k, b in self.actions.items():
            f = self.fields[k]
            active = k in known
            possible = any(k in self.mod.modes[i] for i in options)
            locked = self.locks[k].isChecked()
            f.setReadOnly(locked or not possible)
            f.setPlaceholderText("输入数值" if possible else "—")
            self.locks[k].setVisible(active)
            f.setToolTip("输入参数" if possible else "选择“设为输入”可更改计算方向")
            b.setVisible(not possible)
            b.setEnabled(bool(self.replacements(k)))
            b.setToolTip(
                "保留必要参数并更改计算方向" if b.isEnabled() else "请先解除冲突参数的锁定"
            )
            if k in self.partial and f.text() != self.partial[k]:
                f.setText(self.partial[k])
            f.setFocusPolicy(Qt.StrongFocus if possible and not locked else Qt.ClickFocus)
            if f.property("known") != possible:
                f.setProperty("known", possible)
                f.style().unpolish(f)
                f.style().polish(f)
        for k in self.fields.keys() - self.editable:
            self.fields[k].setPlaceholderText("—")

    def candidates(self, keys):
        return [
            i
            for i, pair in enumerate(self.mod.modes)
            if keys.issubset(pair) and self.allowed(pair)
        ]

    def replacements(self, k):
        keys = set(self.values) | set(self.partial)
        return [
            j
            for j in self.fields
            if j in keys
            and not self.locks[j].isChecked()
            and self.candidates((keys - {j}) | {k})
        ]

    def _edit(self, k, s):
        if not self.ready:
            return super()._edit(k, s)
        self.cancel()
        if self.is_wf and k in WF_EQUIV:
            if self.locks[k].isChecked():
                self.refresh()
                return
            locked_other = [j for j in WF_EQUIV if j != k and self.locks[j].isChecked()]
            if locked_other:
                self.warn("已锁定：" + "、".join(self._name(j) for j in locked_other))
                self.refresh()
                return
            target_mode = WF_EQUIV.index(k)
            if self.mode != target_mode:
                self.values = {j: self.data.get(j, self.values.get(j)) for j in WF_COND}
                self.values = {j: v for j, v in self.values.items() if v is not None}
                self.mode = target_mode
                self.choice.setCurrentIndex(target_mode)
            self.values.pop(k, None)
            try:
                self.values[k] = parse(s, self.units[k].currentText(), False)
            except ValueError as exc:
                self._fail(k, str(exc), k)
                return
            self._run(k)
            return
        if not self.automatic:
            return super()._edit(k, s)
        if self.locks[k].isChecked():
            self.refresh()
            return
        self.timer.stop()
        keys = set(self.values) | set(self.partial)
        candidates = self.candidates(keys | {k})
        if not candidates:
            self.refresh()
            self.promote(k)
            return
        self.values.pop(k, None)
        self.partial.pop(k, None)
        self.mode = self.mode if self.mode in candidates else candidates[0]
        self.choice.setCurrentIndex(self.mode)
        if self.fields[k].text() != s:
            self.fields[k].setText(s)
        if s.strip():
            try:
                self.values[k] = parse(s, self.units[k].currentText(), k in INFINITE)
            except ValueError as exc:
                self.partial[k] = s
                self._fail(k, str(exc), k)
                return
        if len(self.values) == len(self.mod.modes[self.mode]):
            self._run(k)
        else:
            self.incomplete(k)

    def incomplete(self, active=None):
        self.timer.stop()
        self.valid = False
        self.data = dict(self.values)
        self.feedback.hide()
        self.refresh(active)

    def save_direction(self):
        self.backup = (
            self.mode,
            self.model.currentIndex(),
            dict(self.values),
            dict(self.partial),
            {k: u.currentText() for k, u in self.units.items()},
            {k for k, b in self.locks.items() if b.isChecked()},
        )

    def revert(self):
        if self.backup is None:
            return
        mode, model, values, partial, units, locks = self.backup
        if self.automatic and (partial or len(values) < len(self.mod.modes[mode])):
            self.cancel()
            self.backup = None
            self.partial = dict(partial)
            self.timer.stop()
            for b in self.locks.values():
                b.setChecked(False)
            self.mode = mode
            self.choice.setCurrentIndex(mode)
            with QSignalBlocker(self.model):
                self.model.setCurrentIndex(model)
            for k, w in self.units.items():
                with QSignalBlocker(w):
                    w.setCurrentText(units.get(k, self.mod.labels[k][1]))
            self.values = dict(values)
            for k in locks:
                self.locks[k].setChecked(True)
            self.incomplete()
            self.sync_rows()
            return
        self.restore(dict(mode=mode, model=model, values=values, units=units, locks=locks))

    def pause_output(self):
        self.value.setText("待选择")
        self.caption.setText("输入条件")
        for b in (self.copy_main, self.format_btn, self.all):
            b.setEnabled(False)

    def cancel(self):
        if self.pending is not None:
            self.pending = None
            self.selector.hide()
            self.scroller.show()
            self.all.setEnabled(self.valid)
            self.sync_rows()
        for i, b in enumerate(self.task_buttons):
            caption, indices = self.tasks[i]
            b.setChecked(
                self.mode in indices
                or (self.key == "trig" and caption == "角度" and self.mode == 1)
            )

    def offer(self, title, choices, callback, columns=2):
        while self.grid.count():
            widget = self.grid.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        self.options = {}
        self.pending = title
        heading = label(title, "group")
        self.grid.addWidget(heading, 0, 0, 1, columns - 1)
        self.grid.addWidget(button("取消", self.cancel), 0, columns - 1)
        self.grid.setAlignment(Qt.AlignTop)
        row, col = 1, 0
        groups = (
            {1: "视场角", 7: "像元角度", 11: "覆盖范围与采样", 15: "F 数"}
            if self.key == "camera" and len(choices) == 15
            else {}
        )
        for key, name in choices:
            if key in groups:
                row += int(col != 0)
                self.grid.addWidget(label(groups[key], "sub"), row, 0, 1, columns)
                row, col = row + 1, 0
            b = button(name, lambda key=key: callback(key), "option")
            b.setToolTip(name)
            self.grid.addWidget(b, row, col)
            col = (col + 1) % columns
            if col == 0:
                row += 1
            self.options[key] = b
        self.scroller.hide()
        self.panel.setMinimumHeight(self.grid.sizeHint().height())
        self.selector.show()
        self.selector.verticalScrollBar().setValue(0)
        self.pause_output()

    def promote(self, k):
        options = self.replacements(k)
        if not options:
            self.warn("当前锁定项不允许更改计算方向。")
            return
        if len(options) == 1:
            self.replace(k, options[0])
            return
        keys = set(self.values) | set(self.partial)
        choices = []
        for drop in options:
            keep = [self._name(j) for j in self.fields if j in keys and j != drop]
            caption = "保留 " + keep[0] if len(keep) == 1 else "替换 " + self._name(drop)
            choices.append((drop, caption))
        self.offer(self._name(k) + " 设为输入", choices, lambda drop: self.replace(k, drop))

    def replace(self, k, drop):
        self.cancel()
        if drop not in self.replacements(k):
            self.warn("参数已更改。请重新选择。")
            return
        self.save_direction()
        self.values.pop(drop, None)
        self.partial.pop(drop, None)
        self.mode = self.candidates(set(self.values) | set(self.partial) | {k})[0]
        self.choice.setCurrentIndex(self.mode)
        self.incomplete()
        self.fields[k].setFocus()
        self.scroller.ensureWidgetVisible(self.fields[k])

    def _copy_primary(self):
        if self.key == "surface_spec" and self.valid:
            text = drawing_copy(self.data, max(0, self.model.currentIndex()))
            self._copy_feedback(self.copy_main, copy_text(text))
            return
        super()._copy_primary()

    def source(self, i):
        pair = self.mod.modes[i]
        if self.key == "surface_spec":
            short = dict(
                N="光圈 N",
                dR="±ΔR",
                dh="Power (A)",
                dn="局部光圈 ΔN",
                pv="PV (IRR)",
                rmsW="RMS (λ)",
                rms="RMS (nm)",
            )
            return f"已知 {short[pair[-2]]} + {short[pair[-1]]}"
        if self.key == "dof":
            return (
                "已知 对焦物距 s",
                "已知 最大调焦行程 Δv",
                "已知 全焦深 2δv",
                "已知 超焦距 H",
            )[i]
        if self.key in ("camera", "wavefront", "fabrication", "airgap"):
            return "已知 " + self._name(pair[-1])
        if self.key == "diffraction":
            return "已知 " + (self._name(pair[-1]) if "p" in pair else "工作 F 数与采样因子")
        if self.key == "steepness":
            short = dict(
                D="直径",
                r="半口径",
                u="陡度比",
                theta="法线角",
                slope="斜率",
                fts="标准镜 F 数",
                Rmin="最小半径",
                Cmax="最大曲率",
            )
            return "已知 " + "、".join(short[k] for k in pair)
        if self.key == "lens_power":
            pair = pair[-2:]
        return "已知 " + "、".join(self._name(k) for k in pair)

    def choose_task(self, index):
        caption, modes = self.tasks[index]
        if self.key == "steepness" and index in (0, 1):
            basis = "r" if self._steep_use_radius else "D"
            modes = tuple(i for i in modes if basis in self.mod.modes[i])
        if len(modes) == 1:
            self.activate(modes[0])
            return
        choices = [(i, self.source(i).removeprefix("已知 ")) for i in modes]
        self.offer("选择输入条件", choices, self.activate)
        self.hint.setText(caption)
        for i, b in enumerate(self.task_buttons):
            b.setChecked(i == index)

    def activate(self, i):
        self.cancel()
        pair = self.mod.modes[i]
        conflict = [
            self._name(k) for k, b in self.locks.items() if b.isChecked() and k not in pair
        ]
        if conflict:
            self.warn("以下参数已锁定：" + "、".join(conflict))
            return
        if self.mode != i:
            self.save_direction()
            old = self.mod.modes[self.mode]
            self._select(i)
            new = next((k for k in pair if k not in old), None)
            if new:
                self.fields[new].setFocus()
                self.fields[new].selectAll()
                self.scroller.ensureWidgetVisible(self.fields[new])
        self.sync_rows()

    def change_model(self, i):
        self.cancel()
        if self.model.currentIndex() == i:
            self.sync_rows()
            return
        if self.key == "triangle" and i and not set(self.mod.modes[self.mode]) & set("Abk"):
            if self.values or self.partial:
                self.sync_rows()
                self.warn("当前参数缺少方向信息。请先输入高度差、倾角或斜率。")
                return
            self.mode = 0
        if self.values or self.partial:
            self.save_direction()
        if self.automatic and len(self.values) < len(self.mod.modes[self.mode]):
            with QSignalBlocker(self.model):
                self.model.setCurrentIndex(i)
            if not self.partial:
                self.incomplete()
        else:
            self.model.setCurrentIndex(i)
        self.sync_rows()

    def clear(self):
        self.cancel()
        self.backup = None
        self.partial.clear()
        super().clear()
        if self.automatic:
            self.incomplete()
        self.sync_rows()

    def restore(self, snapshot):
        if self.ready:
            self.cancel()
        self.backup = None
        self.partial.clear()
        super().restore(snapshot)
        if self.ready:
            self.sync_rows()

    def _lock(self, k):
        super()._lock(k)
        if self.ready and not self.valid:
            self.sync_rows()

    def _quick(self, k, s):
        if k in self.locks and self.locks[k].isChecked():
            self.warn(self._name(k) + " 已锁定。")
            return
        if k not in self.mod.modes[self.mode] and (self.key in TASKS or self.is_spec or self.is_wf):
            candidates = self.candidates({k} | {j for j, b in self.locks.items() if b.isChecked()})
            if not candidates:
                self.warn("预设值与锁定项冲突。")
                return
            old = set(self.mod.modes[self.mode])
            self.activate(max(candidates, key=lambda i: len(old.intersection(self.mod.modes[i]))))
        super()._quick(k, s)


class FlowWindow(BenchWindow):
    editor_class = FlowEditor
