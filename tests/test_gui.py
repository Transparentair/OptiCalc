from pathlib import Path
from PySide6.QtTest import QTest
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication
from ui.main_window import Window
from core.catalog import REG
from services.hotkey import Hotkey
import pytest, math, sys


def typein(e, k, s):
    field = e.fields[k]
    field.setFocus()
    field.selectAll()
    QTest.keyClicks(field, s)


def test_curve_keyboard(win):
    win.open_module("curve")
    e = win.page
    typein(e, "R", "-")
    assert not e.valid and e.fields["C"].text() == ""
    QTest.keyClicks(e.fields["R"], "2e")
    assert not e.valid and e.fields["R"].text() == "-2e"
    QTest.keyClicks(e.fields["R"], "2")
    assert e.fields["C"].text() == "-0.005"
    typein(e, "C", "0")
    assert e.fields["R"].text() == "∞"
    typein(e, "R", "0")
    assert not e.valid and not e.all.isEnabled()
    typein(e, "R", "inf")
    assert e.valid and e.data["C"] == 0


def test_precision(win):
    win.open_module("length")
    e = win.page
    typein(e, "mm", "100/3")
    assert e.data["inch"] == 100 / 3
    assert e.fields["inch"].text() == "1.312336"
    win.open_module("sag")
    e = win.page
    typein(e, "R", "1000/3")
    initial = e.data.copy()
    for i in range(100):
        for u in ("m", "cm", "μm", "mm"):
            e.units["R"].setCurrentText(u)
    assert e.data == initial
    e._copy("R", 1)
    assert QApplication.clipboard().text().endswith(" mm")
    e._group()
    assert "矢高" in QApplication.clipboard().text()


def test_history(win):
    win.open_module("sag")
    e = win.page
    e.units["R"].setCurrentText("cm")
    typein(e, "R", "-20")
    QTest.keyClick(e.fields["R"], Qt.Key_Return)
    e.commit()
    assert len(win.store.search()) == 1
    e.reset()
    win._go("历史记录")
    win.query.setText("球面")
    win._restore()
    assert e.data["R"] == -200 and e.units["R"].currentText() == "cm"
    assert e.data["z"] < 0
    win._go("历史记录")
    win._delete()
    assert not win.store.search()


def test_float_and_nav(win, app):
    for name in win.nav:
        win._go(name)
    win.open_module("sag")
    win._favorite()
    win._go("常用收藏")
    win.toggle()
    app.processEvents()
    assert win.mini.isVisible() and win.page.isVisible()
    win.mini._fold()
    assert not win.page.isVisible()
    win.mini._fold()
    win.open_module("aperture")
    typein(win.page, "N", "10")
    assert win.page.data["P"] == 200
    win.toggle()
    app.processEvents()
    assert win.page.data["N"] == 10 and win.page.isVisible()


def test_angle_and_trig(win):
    win.open_module("angle")
    typein(win.page, "°", "pi/4")
    assert win.page.fields["DMS"].text() == "45°00′0″"
    win.open_module("trig")
    e = win.page
    typein(e, "A", "90")
    assert e.fields["tan"].text() == "无定义"
    typein(e, "sin", "0.5")
    assert e.data["solutions"] == pytest.approx([30, 150])
    typein(e, "x", "-1")
    typein(e, "y", "1")
    assert e.data["A"] == 135
    typein(e, "x", "0")
    typein(e, "y", "0")
    assert not e.valid


def test_locks(win):
    win.open_module("sag")
    e = win.page
    e.locks["D"].setChecked(True)
    typein(e, "z", "10")
    assert e.data["R"] == pytest.approx(130)
    assert e.data["D"] == 100
    e.clear()
    typein(e, "D", "100")
    typein(e, "z", "10")
    assert e.valid
    typein(e, "z", "55")
    assert not e.valid and not e.fields["R"].text()


def test_camera(win):
    win.open_module("camera")
    e = win.page
    typein(e, "fx", "200")
    assert e.data["px"] == 0.0025
    typein(e, "H", "10")
    assert e.data["f"] == pytest.approx(1.6 / math.tan(math.pi / 36))
    e.reset()
    e.model.setCurrentIndex(1)
    typein(e, "L", "4")
    assert e.data["cw"] == pytest.approx(6.4)


def test_settings(win, app):
    win.open_module("sag")
    win._pref("dark", True)
    win._pref("style", "固定小数")
    win._pref("digits", 3)
    assert win.page.fields["z"].text() == "13.397"
    win._plot()
    app.processEvents()
    assert not win.grab().isNull()


def test_reopen(tmp_path, app):
    a = Window(tmp_path, False)
    assert a.key == "surface_spec"
    typein(a.page, "R", "1000/3")
    a.close()
    b = Window(tmp_path, False)
    assert b.key == "surface_spec"
    assert b.page.data["R"] == 1000 / 3
    b.close()


@pytest.mark.skipif(sys.platform != "win32", reason="Windows API")
def test_key_conflict(app):
    a = Hotkey(lambda: None)
    b = Hotkey(lambda: None)
    try:
        allowed = a.bind("Ctrl+Alt+Shift+F9")
        if not allowed and a.error == 5:
            pytest.skip("RegisterHotKey denied by Windows, error 5")
        assert allowed
        assert not b.bind("Ctrl+Alt+Shift+F9")
    finally:
        a.release()
        b.release()


def test_paste_tab(win, app):
    win.open_module("curve")
    e = win.page
    a = e.fields["R"]
    a.setFocus()
    a.selectAll()
    app.clipboard().setText("100/3")
    QTest.keyClick(a, Qt.Key_V, Qt.ControlModifier)
    assert e.data["C"] == pytest.approx(0.03)
    QTest.keyClick(a, Qt.Key_Tab)
    app.processEvents()
    assert e.data["R"] == 100 / 3
    assert e.fields["R"].text() == "33.333333"
    QTest.keyClick(a, Qt.Key_Backtab)
    assert e.data["R"] == 100 / 3


def test_debounce(win):
    e = win.page
    typein(e, "R", "200")
    assert e.valid and e.data["R"] == 200 and e.timer.isActive()
    assert win.store.search() == []
    for _ in range(60):
        QTest.qWait(50)
        if win.store.search():
            break
    assert len(win.store.search()) == 1
    assert win.store.search()[0][3]["values"]["R"] == 200


def test_local_key(win, app):
    win.activateWindow()
    app.processEvents()
    QTest.keyClick(win, Qt.Key_M, Qt.ControlModifier | Qt.ShiftModifier)
    app.processEvents()
    assert win.floating
    QTest.keyClick(win.mini, Qt.Key_M, Qt.ControlModifier | Qt.ShiftModifier)
    app.processEvents()
    assert not win.floating

