"""Regression matrix for the shipping editor, separate from proposed layouts."""
import pytest
from PySide6.QtCore import Qt

from core.catalog import REG, calculate
from ui.editor import Editor
from services.storage import DEFAULT
from copy import deepcopy


CASES = [
    (key, model, mode)
    for key, mod in REG.items()
    for model in range(len(mod.models) or 1)
    for mode in range(len(mod.modes))
]


@pytest.mark.parametrize("key,model,index", CASES)
def test_editor_matrix(app, monkeypatch, key, model, index):
    m = REG[key]
    pair = m.modes[index]
    expected = calculate(key, m.seed, model)
    ed = Editor(key, deepcopy(DEFAULT))
    copied = []
    monkeypatch.setattr("ui.editor.copy_text", copied.append)
    ed.restore(dict(mode=index, model=model, units={},
                    values={k: expected[k] for k in pair}))
    assert ed.mode == index and not ed.timer.isActive()
    if key == "triangle" and model and not set(pair) & set("Abk"):
        assert not ed.valid and not ed.all.isEnabled()
        assert any(not error.isHidden() for error in ed.errors.values())
        return
    assert ed.valid
    for k in ed.fields:
        assert ed.data[k] == pytest.approx(expected[k], rel=1e-10)
        assert ed.fields[k].text() and ed.fields[k].property("known") == (k in pair)
        if ed.data[k] is not None:
            ed.copies[k].click()
            assert copied[-1] == ed._text(k, 0)
    ed.all.click()
    assert copied[-1].startswith(m.title + "\n") and "\t" in copied[-1]
    snapshot = ed.cfg["last"][key]
    ed.clear()
    assert not ed.valid and not ed.all.isEnabled()
    assert all(not b.isEnabled() for b in ed.copies.values())
    ed.restore(snapshot)
    assert ed.valid and ed.mode == index
    for k in pair:
        assert ed.data[k] == pytest.approx(expected[k])
    ed.reset()
    assert ed.valid and ed.mode == 0


def test_all_views(win, app):
    win.resize(1200, 740)
    for dark in (False, True):
        win._pref("dark", dark)
        for key, m in REG.items():
            win.open_module(key)
            app.processEvents()
            assert win.page.valid and win.title.text() == m.title
            assert win.sketch.key == key and win.sketch.data == win.page.data
            assert not win.sketch.grab().isNull()
            if key in ("curve", "sag", "angle", "trig", "steepness", "diffraction"):
                win._plot()
                assert win.chart.listDataItems()
                win._plot()
    for width in (1019, 1020, 730, 1366):
        win.resize(width, 600)
        app.processEvents()
        assert win.sidearea.isVisible() == (width >= 1020)
    win._right()
    assert not win.sidearea.isVisible()
    win._right()
    assert win.sidearea.isVisible()


def test_common_actions(win, app):
    win._go("首页")
    first = win.cfg["order"][0]
    win._move(0, 1)
    assert win.cfg["order"][1] == first
    win.open_module(first)
    win.fav.click()
    assert first in win.cfg["favorites"]
    win.fav.click()
    assert first not in win.cfg["favorites"]
    win.toggle()
    win.mini.alpha.setValue(72)
    assert abs(win.mini.windowOpacity() - 0.72) < 0.01
    win.mini.pin.click()
    assert not win.mini.windowFlags() & Qt.WindowStaysOnTopHint
    for key in REG:
        win.open_module(key)
        assert win.page.valid and win.page.isVisible()
    win.toggle()
    win.page.commit()
    assert win.store.search()
    win.store.delete(None)
    assert not win.store.search()
