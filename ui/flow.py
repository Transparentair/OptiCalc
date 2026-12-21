"""Task-oriented inputs. The catalog remains the authority for valid parameter sets."""


from PySide6.QtCore import Qt, QSignalBlocker
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import QGridLayout, QWidget, QPushButton

from core.catalog import INFINITE
from core.fabrication import drawing_indication
from core.units import parse
from services.clipboard import copy_text
from ui.bench import BenchEditor, BenchWindow
from ui.editor import button, label, scroll

AUTO = {"sag", "triangle", "aperture", "doublet", "achromat", "plate"}
# Each task maps to one or more catalog modes. A second step is only required
# when the task has multiple possible measurement sources.
TASKS = {
    "surface_spec": [
        ("国标 N + ΔN", (0,)),
        ("公差 ±ΔR + PV", (5,)),
        ("按 RMS (λ/X)", (2, 6, 10)),
        ("SAG / 混合", (9, 1, 3, 4, 7, 8, 11)),
    ],
    "dof": [
        ("算景深与焦深", (0,)),
        ("算最近对焦距离", (1,)),
        ("按焦深反算 F#", (2,)),
        ("按超焦距反算 F#", (3,)),
    ],
    "trig": [("角度", (0, 1)), ("反三角函数", (2, 3, 4)), ("坐标", (5,))],
    "fabrication": [("已知中心厚度", (0,)), ("已知边缘厚度", (1,))],
    "airgap": [("已知轴上间隔", (0,)), ("已知边缘间隙", (1,)), ("已知隔圈高度", (2,))],
    "wavefront": [("光圈或面形", (0, 1)), ("光程差", (2, 3)), ("波前", (4, 5))],
    "lens_power": [("计算焦距", (0,)), ("按弯曲因子设计", (1, 2)), ("固定单面", (3, 4))],
    "diffraction": [("计算衍射指标", (0,)), ("反算工作 F 数", tuple(range(1, 7))),
                    ("反算波前 RMS", (7,)), ("反算像元尺寸", (8,))],
    "camera": [("计算覆盖范围", (0,)), ("反算焦距", tuple(range(1, 16))),
               ("反算像元尺寸", (16, 17, 18, 19))],
    "steepness": [("计算曲率边界", (0, 1, 2, 3, 6, 7, 8, 9)),
                  ("计算陡度", (4, 5, 10, 11)), ("计算最大口径", tuple(range(12, 20)))],
}


class FlowEditor(BenchEditor):
    def __init__(self, key, cfg):
        first = key not in cfg.get("last", {})
        self.ready = False
        self.automatic = key in AUTO
        self.tasks = TASKS.get(key, [])
        self.backup = None
        self.pending = None
        self.partial = {}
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
        self.task_buttons = []
        self.options = {}
        self.actions = {}
        if self.tasks:
            self.task_bar = QWidget()
            layout = QGridLayout(self.task_bar)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(4)
            root.insertWidget(0, self.task_bar)
            cols = 2 if len(self.tasks) == 4 else len(self.tasks)
            for i, (caption, indices) in enumerate(self.tasks):
                b = button(caption, lambda i=i: self.choose_task(i), "choice")
                b.setCheckable(True)
                self.task_buttons.append(b)
                layout.addWidget(b, i // cols, i % cols)
        if self.mod.models:
            for i, caption in enumerate(self.mod.models):
                b = button(caption.split(" · ")[0], lambda i=i: self.change_model(i), "modelBtn")
                b.setCheckable(True)
                toolbar.layout().insertWidget(i, b)
            self.model_buttons = [toolbar.layout().itemAt(i).widget()
                                  for i in range(len(self.mod.models))]
        if self.automatic:
            for k in self.fields:
                if k in self.editable:
                    b = button("设为输入", lambda k=k: self.promote(k), "copy")
                    self.rows[k].layout().insertWidget(self.rows[k].layout().count()-1, b)
                    self.actions[k] = b
        for unit in self.units.values():
            unit.setObjectName("unit")
        self.panel = QWidget(objectName="card")
        self.grid = QGridLayout(self.panel)
        self.grid.setContentsMargins(6, 2, 6, 6)
        self.grid.setSpacing(8)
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

    def sync_rows(self):
        super().sync_rows()
        if not self.ready:
            return
        if self.pending is not None:
            self.pause_output()
            return
        pair = self.mod.modes[self.mode]
        if self.key == "surface_spec":
            model = max(0, self.model.currentIndex())
            est = bool(set(pair) & {"rms", "rmsW"})
            if model == 0:
                self.caption.setText("估算国标标注" if est else "国标标注")
            else:
                self.caption.setText("估算 ISO 标注" if est else "ISO 标注")
            if self.valid:
                callout = drawing_indication(self.data, model)
                self.value.setText(callout)
                self.value.setToolTip(callout)
                self.copy_main.setEnabled(True)
        elif self.key == "dof" and self.mode == 1:
            self.caption.setText("最近对焦距离")
        self.undo.setVisible(self.backup is not None)
        for i, b in enumerate(getattr(self, "model_buttons", [])):
            b.setChecked(self.model.currentIndex() == i)
        if self.direct:
            self.hint.setText("编辑任一数值，其他参数自动换算。")
            self.in_head.hide()
        if self.tasks:
            for b, (_, indices) in zip(self.task_buttons, self.tasks):
                b.setChecked(self.mode in indices)
            hint = self.source(self.mode)
            if self.key == "surface_spec" and self.model.currentIndex() == 2:
                hint += " · 尺寸处保留 ±ΔR"
            self.hint.setText(hint)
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
        self.in_head.setText("参数")
        options = self.candidates(known)
        if missing and not self.partial:
            available = set().union(*(self.mod.modes[i] for i in options)) - known
            if len(available) == missing:
                self.hint.setText("待输入  " + "、".join(self._name(k) for k in self.fields if k in available))
            elif self.key == "sag" and not known:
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
            b.setToolTip("保留必要参数并更改计算方向" if b.isEnabled() else "请先解除冲突参数的锁定")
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
        return [i for i, pair in enumerate(self.mod.modes)
                if keys.issubset(pair) and self.allowed(pair)]

    def replacements(self, k):
        keys = set(self.values) | set(self.partial)
        return [j for j in self.fields if j in keys and not self.locks[j].isChecked()
                and self.candidates((keys - {j}) | {k})]

    def _edit(self, k, s):
        if not self.ready:
            return super()._edit(k, s)
        self.cancel()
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
            self.mode, self.model.currentIndex(), dict(self.values), dict(self.partial),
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
            b.setChecked(self.mode in self.tasks[i][1])

    def offer(self, title, choices, callback, columns=2):
        while self.grid.count():
            widget = self.grid.takeAt(0).widget()
            widget.hide()
            widget.deleteLater()
        self.options = {}
        self.pending = title
        heading = label(title, "group")
        self.grid.addWidget(heading, 0, 0, 1, columns-1)
        self.grid.addWidget(button("取消", self.cancel), 0, columns-1)
        self.grid.setAlignment(Qt.AlignTop)
        row, col = 1, 0
        groups = {1: "视场角", 7: "像元角度", 11: "覆盖范围与采样", 15: "光圈"} if self.key == "camera" and len(choices) == 15 else {}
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
            copy_text(drawing_indication(self.data, max(0, self.model.currentIndex())))
            self._flash_copied(self.copy_main)
            return
        super()._copy_primary()

    def source(self, i):
        pair = self.mod.modes[i]
        if self.key == "surface_spec":
            short = dict(
                N="光圈 N",
                dR="±ΔR",
                dh="SAG (A)",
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
            short = dict(D="直径", r="半口径", u="陡度比", theta="边缘角", slope="斜率", fts="标准镜 F 数", Rmin="最小半径", Cmax="最大曲率")
            return "已知 " + "、".join(short[k] for k in pair)
        if self.key == "lens_power":
            pair = pair[-2:]
        return "已知 " + "、".join(self._name(k) for k in pair)

    def choose_task(self, index):
        caption, modes = self.tasks[index]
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
        conflict = [self._name(k) for k, b in self.locks.items() if b.isChecked() and k not in pair]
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
        if self.key in TASKS and k not in self.mod.modes[self.mode]:
            candidates = self.candidates({k} | {j for j,b in self.locks.items() if b.isChecked()})
            if not candidates:
                self.warn("预设值与锁定项冲突。")
                return
            old = set(self.mod.modes[self.mode])
            self.activate(max(candidates, key=lambda i: len(old.intersection(self.mod.modes[i]))))
        super()._quick(k, s)


class FlowWindow(BenchWindow):
    editor_class = FlowEditor

