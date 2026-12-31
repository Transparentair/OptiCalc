"""每个模块仅持有一份内部值，文本始终是输入或投影，切换单位不回读。"""

from PySide6.QtWidgets import *
from PySide6.QtCore import Qt, QTimer, QSignalBlocker, Signal
from core.catalog import REG, calculate, INFINITE
from core.units import TABLE, show, parse
from core.fabrication import drawing_copy, wave_fraction
import math
from services.clipboard import copy_text
from ui.typography import mono_font


def button(title: str, slot: object, kind: str = "") -> QPushButton:
    """创建带可选样式名的命令按钮。"""
    b = QPushButton(title)
    b.setObjectName(kind)
    b.clicked.connect(lambda checked=False: slot())
    return b


def label(s: str, kind: str = "") -> QLabel:
    """创建纯文本标签。"""
    t = QLabel(s)
    t.setTextFormat(Qt.PlainText)
    t.setObjectName(kind)
    return t


def box(
    parent: QLayout, horizontal: bool = False, kind: str = "", margin: int = 0
) -> QBoxLayout:
    """在父布局中加入命名容器。"""
    w = QWidget()
    w.setObjectName(kind)
    parent.addWidget(w)
    b = (QHBoxLayout if horizontal else QVBoxLayout)(w)
    b.setContentsMargins(*[margin] * 4)
    return b


def scroll(w: QWidget) -> QScrollArea:
    """创建可随视口伸缩的滚动区。"""
    s = QScrollArea()
    s.setWidgetResizable(True)
    s.setWidget(w)
    return s


def _prop(w, k, v):
    if w.property(k) != v:
        w.setProperty(k, v)
        w.style().unpolish(w)
        w.style().polish(w)


class Editor(QWidget):
    changed = Signal()
    committed = Signal(dict)

    def __init__(self, key: str, cfg: dict):
        super().__init__()
        self.key, self.cfg, self.mod = key, cfg, REG[key]
        m = self.mod
        self.fields, self.errors, self.units, self.locks, self.copies = (
            {},
            {},
            {},
            {},
            {},
        )
        self.mode = 0
        self.data = {}
        self.valid = False
        self.timer = QTimer(self, singleShot=True, interval=950)
        self.timer.timeout.connect(self.commit)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        top = box(root, True)
        top.addWidget(label("已知量", "head"))
        self.choice = QComboBox()
        self.choice.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        self.choice.setMinimumContentsLength(7)
        self.choice.addItems(
            ["中厚 CT → 边厚 ET", "边厚 ET → 中厚 CT"]
            if key == "fabrication"
            else [
                " + ".join(self._name(k) for k in t if key != "camera" or k == t[-1])
                for t in m.modes
            ]
        )
        top.addWidget(self.choice, 1)
        self.model = QComboBox()
        if m.models:
            self.model.addItems(m.models)
            top.addWidget(self.model)
            self.model.currentIndexChanged.connect(lambda: self._select(self.mode))
        self.choice.activated.connect(self._select)
        if m.presets:
            quick = box(root, True)
            for field, title, expr in m.presets:
                b = button(title, lambda k=field, s=expr: self._quick(k, s))
                b.setObjectName("preset")
                quick.addWidget(b)
        page = QWidget(objectName="panel")
        form = QVBoxLayout(page)
        self.form, self.rows = form, {}
        form.setContentsMargins(14, 14, 14, 14)
        form.setSpacing(8)
        form.addWidget(
            label(
                "蓝底表示计算结果。勾选可锁定已知量。右键单击复制按钮可选择格式。"
                if len(m.modes[0]) > 1
                else "修改任一输入值后自动换算",
                "sub",
            )
        )
        self.editable = set().union(*m.modes)
        for k, (name, u) in m.labels.items():
            if key == "fabrication" and k in ("R1", "d1", "angle1", "z1", "rho"):
                form.addWidget(
                    label(
                        {
                            "R1": "01   面形与厚度",
                            "d1": "02   机械定心",
                            "angle1": "03   边缘陡度",
                            "z1": "04   加工余量与径厚比",
                            "rho": "05   体积与质量",
                        }[k],
                        "head",
                    )
                )
            line = box(form, True)
            self.rows[k] = line.parentWidget()
            if len(m.modes[0]) > 1:
                lock = self.locks[k] = QCheckBox()
                lock.setToolTip("锁定当前参数及其数值")
                lock.toggled.connect(lambda _, k=k: self._lock(k))
                line.addWidget(lock)
            t = label(self._name(k))
            t.setMinimumWidth(98)
            line.addWidget(t)
            e = self.fields[k] = QLineEdit()
            e.setFont(mono_font(15))
            e.setAlignment(Qt.AlignRight)
            e.setAccessibleName(t.text())
            e.setMinimumWidth(88)
            e.setMaxLength(256)
            line.addWidget(e, 1)
            e.textEdited.connect(lambda s, k=k: self._edit(k, s))
            e.returnPressed.connect(self.commit)
            e.editingFinished.connect(lambda k=k: self._normalize(k))
            e.setToolTip("修改数值后自动反算" if k in self.editable else "只读结果")
            e.setPlaceholderText("输入坐标" if k in ("x", "y") else "")
            unit = self.units[k] = QComboBox()
            opts = (
                [u]
                if key in ("length", "angle") or u in ("", "px", "lp/mm") or k == "rad"
                else [x for x in TABLE[u] if x != "DMS"]
            )
            unit.addItems(opts)
            unit.setCurrentText(u)
            unit.setFixedWidth(84)
            if len(opts) == 1:
                line.addWidget(label(u or "—"))
                line.itemAt(line.count() - 1).widget().setFixedWidth(78)
            else:
                unit.currentTextChanged.connect(lambda _, k=k: self._unit(k))
                line.addWidget(unit)
            cp = self.copies[k] = button("复制", lambda k=k: self._copy(k))
            cp.setContextMenuPolicy(Qt.CustomContextMenu)
            cp.customContextMenuRequested.connect(lambda pos, k=k: self._menu(k, pos))
            cp.setToolTip("单击复制数值，右键选择复制格式")
            line.addWidget(cp)
            err = self.errors[k] = label("", "fieldError")
            err.setWordWrap(True)
            err.hide()
            form.addWidget(err)
        self.target = label("", "sub")
        self.target.setWordWrap(True)
        self.sol = label("", "head")
        self.sol.setWordWrap(True)
        form.addWidget(self.sol)
        form.addWidget(self.target)
        form.addStretch()
        root.addWidget(scroll(page), 1)
        row = box(root, True)
        row.addWidget(button("清空", self.clear))
        row.addWidget(button("恢复默认", self.reset))
        row.addStretch()
        self.all = button("复制整组", self._group, "primary")
        row.addWidget(self.all)
        previous = cfg.get("last", {}).get(key)
        if previous:
            try:
                self.restore(previous)
            except (KeyError, TypeError, ValueError, IndexError):
                self.reset()
        else:
            self.reset()

    def _name(self, k):
        return self.mod.labels[k][0].replace("_", " ")

    def _lock(self, k):
        self.fields[k].setReadOnly(k not in self.editable or self.locks[k].isChecked())
        if self.valid:
            self._save()
            self.changed.emit()

    def _quick(self, k, s):
        self._edit(k, s)

    def _normalize(self, k):
        if self.valid and k in self.data:
            self.fields[k].setText(self._format(k))

    def _unit(self, k):
        if self.valid:
            self.refresh()
            self._save()
        elif k in self.values:
            self.fields[k].setText(self._format(k))

    def _select(self, i):
        target = self.mod.modes[i]
        if any(b.isChecked() and k not in target for k, b in self.locks.items()):
            self.choice.setCurrentIndex(self.mode)
            self.sol.setText("当前组合与锁定项冲突。请先解除相应锁定。")
            self.sol.show()
            return
        self.mode = i
        self.choice.setCurrentIndex(i)
        self.values = {k: self.data.get(k, self.values.get(k)) for k in target}
        self.values = {k: v for k, v in self.values.items() if v is not None}
        self._run()

    def _edit(self, k, s):
        self.timer.stop()
        modes = self.mod.modes
        old = modes[self.mode]
        locked = {j for j, b in self.locks.items() if b.isChecked()}
        options = [i for i, t in enumerate(modes) if k in t and locked.issubset(t)]
        if k in locked or not options:
            self.refresh()
            self.sol.setText("已知量已锁定。请先解锁。")
            self.sol.show()
            return
        if self.fields[k].text() != s:
            self.fields[k].setText(s)
        if k not in old:
            self.mode = max(options, key=lambda i: len(set(old) & set(modes[i])))
            self.choice.setCurrentIndex(self.mode)
            self.values = {
                j: self.data.get(j, self.values.get(j)) for j in modes[self.mode]
            }
            self.values = {j: x for j, x in self.values.items() if x is not None}
        self.values.pop(k, None)
        try:
            self.values[k] = parse(s, self.units[k].currentText(), k in INFINITE)
        except ValueError as ex:
            self._fail(k, str(ex), k)
            return
        self._run(k)

    def _run(self, active=None, record=True):
        missing = [k for k in self.mod.modes[self.mode] if k not in self.values]
        if missing:
            self._fail(missing[0], "缺少输入值", active)
            return
        try:
            self.data = calculate(
                self.key, self.values, max(0, self.model.currentIndex())
            )
        except (ValueError, ArithmeticError) as ex:
            self._fail(
                active or self.mod.modes[self.mode][-1],
                str(ex) if isinstance(ex, ValueError) else "数值超出计算范围",
                active,
            )
            return
        self.valid = True
        self.refresh(active)
        self._save()
        if record:
            self.timer.start()

    def _fail(self, k, msg, active):
        self.valid = False
        self.timer.stop()
        self.data = dict(self.values)
        self.refresh(active)
        self.errors[k].setText(msg)
        self.errors[k].show()
        _prop(self.fields[k], "bad", True)

    def _format(self, k, copy=False, sci=False):
        u = self.units[k].currentText()
        x = self.data[k]
        if k in ("nx", "ny") and not sci:
            return str(int(x))
        return show(
            x,
            u,
            self.cfg["copy"] if copy else self.cfg["digits"],
            "科学计数" if sci else "自动" if copy else self.cfg["style"],
            self.cfg["trim"],
        )

    def refresh(self, active: str | None = None) -> None:
        """只写显示文本，不从舍入后的文本触发重算。"""
        target = self.mod.modes[self.mode]
        for k, e in self.fields.items():
            self.errors[k].hide()
            _prop(e, "bad", False)
            _prop(e, "known", k in target)
            if k in self.locks:
                self.locks[k].setEnabled(k in target)
                e.setReadOnly(k not in self.editable or self.locks[k].isChecked())
            else:
                e.setReadOnly(k not in self.editable)
            if k != active:
                e.setText(self._format(k) if k in self.data else "")
                e.setToolTip(
                    ("修改数值后自动反算   " if k in self.editable else "只读结果   ")
                    + e.text()
                )
            self.copies[k].setEnabled(self.valid and self.data.get(k) is not None)
        self.all.setEnabled(self.valid)
        if self.key == "fabrication":
            self.target.hide()
        elif self.key == "camera":
            k = target[-1]
            self.target.setText(
                "反算参数  "
                + (
                    "像元尺寸 X"
                    if k in ("w", "fx")
                    else "像元尺寸 Y"
                    if k in ("height", "fy")
                    else "有效焦距 f"
                    if k != "f"
                    else "视场与目标面参数"
                )
            )
        elif len(target) > 1:
            self.target.setText(
                "计算结果    "
                + "   ·   ".join(self._name(k) for k in self.fields if k not in target)
            )
        else:
            self.target.hide()
        sol = self.data.get("solutions", [])
        self.sol.setText(
            "周期内的解 [0°, 360°)    "
            + "   /   ".join(show(a, "°", self.cfg["digits"]) + "°" for a in sol)
        )
        self.sol.setVisible(bool(sol))
        self.changed.emit()

    def clear(self) -> None:
        """清空本页，保留已知量模式。"""
        for b in self.locks.values():
            b.setChecked(False)
        self.values = {}
        self._fail(self.mod.modes[self.mode][0], "待输入", None)

    def reset(self) -> None:
        """恢复出厂参数。"""
        self.restore(dict(mode=0, values=self.mod.seed, units={}, model=0))

    def restore(self, s: dict) -> None:
        """从有效快照恢复全精度参数、模型、单位及锁。"""
        self.timer.stop()
        for b in self.locks.values():
            b.setChecked(False)
        self.mode = s["mode"]
        self.choice.setCurrentIndex(self.mode)
        with QSignalBlocker(self.model):
            self.model.setCurrentIndex(s["model"])
        for k, w in self.units.items():
            with QSignalBlocker(w):
                w.setCurrentText(s["units"].get(k, self.mod.labels[k][1]))
        self.values = {
            k: math.inf if k in INFINITE and x == "∞" else x
            for k, x in s["values"].items()
        }
        for k in s.get("locks", []):
            self.locks[k].setChecked(True)
        self._run(record=False)

    def _save(self):
        clean = lambda d: {
            k: "∞" if k in INFINITE and x is not None and math.isinf(x) else x
            for k, x in d.items()
        }
        self.cfg.setdefault("last", {})[self.key] = dict(
            key=self.key,
            mode=self.mode,
            model=max(0, self.model.currentIndex()),
            values=clean(self.values),
            units={k: b.currentText() for k, b in self.units.items()},
            results=clean(self.data),
            locks=[k for k, b in self.locks.items() if b.isChecked()],
        )

    def commit(self) -> None:
        """确认有效输入并发送历史快照。"""
        self.timer.stop()
        if self.valid:
            self._save()
            self.committed.emit(self.cfg["last"][self.key])

    def _text(self, k, style):
        u = self.units[k].currentText()
        return self._format(k, True, style == 2) + (
            " " + u if style == 1 and u not in ("", "DMS") else ""
        )

    def _copy_feedback(self, btn, ok, text="已复制 ✓"):
        if ok:
            self._flash_copied(btn, text)
        elif btn in getattr(self, "_flash_timers", {}):
            timer = self._flash_timers[btn]
            timer.stop()
            timer.timeout.emit()

    def _flash_copied(self, btn: QPushButton, text: str = "已复制 ✓") -> None:
        """短暂显示复制成功反馈，不阻塞事件循环。"""
        if not hasattr(self, "_flash_timers"):
            self._flash_timers = {}
        if btn in self._flash_timers:
            self._flash_timers[btn].start()
            return
        btn.setProperty("_orig_text", btn.text())
        btn.setProperty("_orig_name", btn.objectName())
        btn.setProperty("_orig_icon", btn.icon())
        orig_text = btn.property("_orig_text")
        orig_name = btn.property("_orig_name")
        orig_icon = btn.property("_orig_icon")
        if orig_text:
            btn.setText(text)
        btn.setProperty("copied", True)
        if orig_name != "primary":
            btn.setObjectName("copied")
        btn.style().unpolish(btn)
        btn.style().polish(btn)
        timer = QTimer(self, singleShot=True, interval=1100)

        def restore():
            btn.setProperty("copied", False)
            btn.setObjectName(orig_name)
            if orig_text:
                btn.setText(orig_text)
            if orig_icon is not None and not orig_icon.isNull():
                btn.setIcon(orig_icon)
            btn.style().unpolish(btn)
            btn.style().polish(btn)
            self._flash_timers.pop(btn, None)
            timer.deleteLater()

        timer.timeout.connect(restore)
        self._flash_timers[btn] = timer
        timer.start()

    def _copy(self, k, style=0):
        ok = copy_text(self._text(k, style))
        if k in self.copies:
            self._copy_feedback(self.copies[k], ok)
        return ok

    def _menu(self, k, pos):
        menu = QMenu(self)
        for i, t in enumerate(["仅数值", "数值和单位", "科学计数"]):
            menu.addAction(t, lambda checked=False, i=i: self._copy(k, i))
        menu.exec(self.copies[k].mapToGlobal(pos))

    def _group(self):
        rows = [self.mod.title] + [
            self._name(k) + "\t" + self._text(k, 1)
            for k in self.fields
            if k in self.data
        ]
        if self.key == "surface_spec" and self.valid:
            model = max(0, self.model.currentIndex())
            rows.append(("国标标注" if model == 0 else "ISO 10110-5") + "\t" + drawing_copy(self.data, model))
            if self.data["rmsInput"]:
                rows.append("ΔN 和残余 PV 由假设的 PV/RMSi 估算，仅供参考")
            elif model == 0:
                rows.append(
                    f"面形技术要求参考\tRMS ≈ {wave_fraction(self.data['rmsW'])} (λ={self.data['wlTest']*1e6:.5g}nm)"
                )
        if self.data.get("solutions"):
            rows.append(self.sol.text())
        self._copy_feedback(self.all, copy_text("\n".join(rows)), "已复制整组 ✓")
