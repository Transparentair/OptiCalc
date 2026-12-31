"""Exercise each supported combination through visible controls of the packaged UI."""
from copy import deepcopy
from math import isclose

import pytest
from PySide6.QtCore import QEvent, QObject, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QWidget

from core.catalog import REG, calculate
from core.units import show
from services.storage import DEFAULT
from ui.flow import FlowEditor, FlowWindow, AUTO, TASKS


def test_startup_shows_only_main_window(app, tmp_path):
    # A widget shown before it has a parent can disappear before startup finishes.
    shown = []

    class WindowTracker(QObject):
        def eventFilter(self, obj, event):
            if event.type() == QEvent.Show and isinstance(obj, QWidget) and obj.isWindow():
                shown.append(obj)
            return False

    tracker = WindowTracker()
    app.installEventFilter(tracker)
    try:
        window = FlowWindow(tmp_path, False)
        window.show()
        app.processEvents()
    finally:
        app.removeEventFilter(tracker)
    window.close()
    assert shown == [window]


def type_value(e, k, s):
    f = e.fields[k]
    assert f.isVisible() and not f.isReadOnly(), (e.key,k,e.mode)
    f.setFocus()
    f.selectAll()
    QTest.keyClicks(f, s)


def choose(e, i):
    if e.is_spec:
        pair = e.mod.modes[i]
        e.power_buttons[pair[-2]].click()
        e.irreg_buttons[pair[-1]].click()
        assert e.mode == i
        return
    if e.is_wf:
        return
    if e.key == "trig" and i == 1:
        # Legacy mode=1 (rad) is merged into mode=0 in UI; test via restore compatibility.
        e.activate(1)
        return
    if e.key == "steepness":
        pair = e.mod.modes[i]
        if "r" in pair:
            e.rad_btn.click()
        elif "D" in pair:
            e.diam_btn.click()
    task = next(j for j, (_, modes) in enumerate(e.tasks) if i in modes)
    assert e.task_buttons[task].isVisible()
    e.task_buttons[task].click()
    if e.pending:
        assert e.options[i].isVisible()
        e.options[i].click()
    assert e.mode == i


@pytest.mark.parametrize("key", REG)
def test_visible_modes(key, app):
    m = REG[key]
    ed = FlowEditor(key, deepcopy(DEFAULT))
    ed.resize(600, 660)
    ed.show()
    app.processEvents()
    assert not ed.choice.isVisible() and not ed.goal.isVisible() and not ed.model.isVisible()
    if key in TASKS:
        covered = sorted(i for _, indices in ed.tasks for i in indices)
        expected_idx = [i for i in range(len(m.modes)) if not (key == "trig" and i == 1)]
        assert covered == expected_idx
    for model in range(len(m.models) or 1):
        expected = calculate(key,m.seed,model)
        for i,pair in enumerate(m.modes):
            ed.reset()
            if key in AUTO:
                ed.clear()
            if m.models:
                ed.model_buttons[model].click()
                assert ed.model.currentIndex() == model
            if not ed.allowed(pair):
                assert key == "triangle"
                assert not ed.candidates(set(pair))
                continue
            if key == "trig" and i == 1:
                continue
            if key in TASKS or ed.is_spec or ed.is_wf:
                choose(ed, i)
            for k in reversed(pair):
                unit = ed.units[k].currentText()
                value = show(expected[k],unit,15)
                if unit == "DMS":
                    value = "30:0:0"
                type_value(ed,k,value)
            assert ed.mode == i and ed.valid, (key,i,ed.mode,ed.feedback.text())
            assert ed.main not in pair and ed.copy_main.isEnabled()
            for k in m.labels:
                assert ed.data[k] == pytest.approx(expected[k],rel=1e-7,abs=1e-9), (key,i,k)
            ed.commit()
            snap = ed.cfg["last"][key]
            ed.clear()
            assert not ed.copy_main.isEnabled()
            ed.restore(snap)
            assert ed.valid and ed.mode == i
    ed.close()


def test_sag_swap(app):
    e=FlowEditor("sag",deepcopy(DEFAULT))
    e.show()
    type_value(e,"D","100")
    assert e.fields["r"].isReadOnly()
    type_value(e,"z","10")
    assert e.main=="R" and e.data["R"]==130
    e.actions["R"].click()
    assert e.pending and set(e.options)=={"D","z"}
    e.options["z"].click()
    assert e.values=={"D":100}
    type_value(e,"R","100")
    assert isclose(e.data["z"],13.39745962,rel_tol=1e-8)
    e.undo.click()
    assert e.data["R"]==130
    e.locks["D"].click()
    e.actions["R"].click()
    assert e.values=={"D":100}
    type_value(e,"R","-")
    assert not e.valid
    QTest.keyClicks(e.fields["R"],"100")
    assert e.valid and e.data["z"]<0
    e.close()


def test_task_cancel_and_lock(app):
    e=FlowEditor("camera",deepcopy(DEFAULT))
    e.show()
    e.task_buttons[1].click()
    assert len(e.options)==15
    e.cancel()
    assert e.mode==0 and not e.pending
    e.locks["f"].click()
    e.task_buttons[1].click()
    e.options[1].click()
    assert e.mode==0 and e.feedback.isVisible()
    e.locks["f"].click()
    choose(e, 1)
    assert e.main=="f"
    e.undo.click()
    assert e.mode==0 and e.valid
    e.close()


def test_window_flow(tmp_path,app):
    w=FlowWindow(tmp_path,False)
    w.show()
    for k in REG:
        w.open_module(k)
        e=w.page
        assert not e.choice.isVisible()
        e.reset()
        assert e.valid and w.sketch.data
        e.commit()
    w.resize(730,440)
    w.toggle()
    for k in REG:
        w.open_module(k)
        assert w.page.value.isVisible() and not w.page.choice.isVisible()
    w.toggle()
    w.close()

def test_pending_controls_and_geometry(app):
    for k in TASKS:
        ed=FlowEditor(k,deepcopy(DEFAULT))
        from ui.bench_style import sheet
        ed.setStyleSheet(sheet(False))
        ed.resize(460,400)
        ed.show()
        for i, (_, modes) in enumerate(ed.tasks):
            ed.task_buttons[i].click()
            app.processEvents()
            if ed.pending:
                assert not ed.all.isEnabled() and not ed.copy_main.isEnabled()
                buttons = list(ed.options.values())
                assert all(b.height() >= 30 for b in buttons)
                assert all(
                    not b.geometry().intersects(c.geometry())
                    for j, b in enumerate(buttons)
                    for c in buttons[:j]
                )
                QTest.keyClick(ed, Qt.Key_Escape)
                if ed.pending:
                    ed.cancel()
                assert ed.valid and ed.all.isEnabled()
        ed.close()


def test_direction_conflict_and_draft(app):
    e=FlowEditor("triangle",deepcopy(DEFAULT))
    e.show()
    type_value(e,"a","3")
    type_value(e,"h","5")
    e.model_buttons[1].click()
    assert e.model.currentIndex()==0 and e.feedback.isVisible()
    e.clear()
    type_value(e,"b","-")
    e.locks["b"].click()
    assert e.fields["b"].isReadOnly()
    e.locks["b"].click()
    assert not e.fields["b"].isReadOnly()
    e.clear()
    e.model_buttons[1].click()
    type_value(e,"a","4")
    type_value(e,"b","-3")
    assert e.data["A"]==pytest.approx(-36.86989765)
    e.close()


def test_cursor_preserved_in_auto_mode(app):
    e = FlowEditor("sag", deepcopy(DEFAULT))
    e.show()
    f = e.fields["D"]
    type_value(e, "D", "100")
    f.setCursorPosition(1)
    QTest.keyClicks(f, "2")
    assert f.text() == "1200"
    assert f.cursorPosition() == 2
    e.close()


def test_triangle_model_switch_and_backup(app):
    e = FlowEditor("triangle", deepcopy(DEFAULT))
    e.show()
    e.model_buttons[1].click()
    assert e.model.currentIndex() == 1
    assert not e.feedback.isVisible()
    assert not any(err.isVisible() for err in e.errors.values())
    assert not e.undo.isVisible()
    e.model_buttons[0].click()
    type_value(e, "a", "3")
    e.model_buttons[1].click()
    assert e.model.currentIndex() == 1
    assert not e.feedback.isVisible()
    assert not any(err.isVisible() for err in e.errors.values())
    assert e.undo.isVisible()
    e.undo.click()
    assert e.model.currentIndex() == 0
    assert e.values == {"a": 3}
    assert not e.feedback.isVisible()
    assert not any(err.isVisible() for err in e.errors.values())
    type_value(e, "b", "4")
    e.actions["h"].click()
    e.options["b"].click()
    type_value(e, "h", "5")
    assert e.backup is not None and e.undo.isVisible()
    prior_backup = e.backup
    e.model_buttons[1].click()
    assert e.model.currentIndex() == 0
    assert e.feedback.isVisible()
    assert e.backup == prior_backup
    assert e.undo.isVisible()
    e.close()


def test_promote_caption_with_partial(app):
    e = FlowEditor("sag", deepcopy(DEFAULT))
    e.show()
    type_value(e, "D", "100")
    type_value(e, "z", "-")
    e.actions["R"].click()
    assert e.pending and set(e.options) == {"D", "z"}
    assert e.options["D"].text() == "保留 矢高 z"
    assert e.options["z"].text() == "保留 通光直径 D"
    e.close()


def test_single_module_breadcrumb(tmp_path, app):
    w = FlowWindow(tmp_path, False)
    w.show()
    assert w.key == "surface_spec"
    assert w.path.text().strip() == "镜片公差"
    w.open_module("camera")
    assert w.path.text().strip() == "成像与衍射"
    w.open_module("sag")
    assert w.path.text().strip() == "镜片几何"
    w.open_module("length")
    assert w.path.text().strip() == "基础换算"
    w.close()

