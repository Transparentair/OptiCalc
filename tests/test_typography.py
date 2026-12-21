"""Typography regression checks for a real Windows Qt font backend."""
import re
import pytest
from PySide6.QtGui import QGuiApplication
from PySide6.QtGui import QTextLayout
from PySide6.QtWidgets import QLabel, QPushButton, QLineEdit
from core.catalog import REG
from ui.flow import FlowWindow
from ui.main_window import BrandMark
from ui.typography import faces, ui_font


@pytest.fixture(autouse=True)
def require_native_fonts(app):
    # The offscreen platform on Windows has no system font database and can
    # crash in QGlyphRun.rawFont(). Run these checks on native Qt instead.
    if QGuiApplication.platformName() == "offscreen":
        pytest.skip("Requires a native Qt platform with system fonts")
    previous = app.font()
    app.setFont(ui_font())
    yield
    app.setFont(previous)


def glyph_families(font, text):
    layout = QTextLayout(text, font)
    layout.beginLayout()
    layout.createLine()
    layout.endLayout()
    return {run.rawFont().familyName() for run in layout.glyphRuns()}


def test_type_and_geometry(app, tmp_path):
    app.setFont(ui_font())
    w = FlowWindow(tmp_path, False)
    problems = set()
    mark = w.findChild(BrandMark)
    brand = w.findChild(QLabel, "brand")
    assert not mark.icon.isNull()
    for dark in (False, True):
        w._pref("dark", dark)
        for width in (730, 1020, 1280):
            w.resize(width, 760)
            w.grab()
            assert mark.isVisibleTo(w) and brand.isVisibleTo(w)
            assert mark.parentWidget() == brand.parentWidget()
            assert mark.geometry().right() < brand.geometry().left()
            assert abs(mark.geometry().center().y() - brand.geometry().center().y()) <= 1
            for k in REG:
                w.open_module(k)
                w.grab()
                ed = w.page
                for item in w.findChildren(QLabel):
                    if not item.isVisibleTo(w) or item.wordWrap():
                        continue
                    if item is ed.value:
                        continue
                    if item.width() + 2 < item.sizeHint().width():
                        problems.add((k, width, item.text()[:20], item.sizeHint().width()-item.width()))
                for b in w.findChildren(QPushButton):
                    if b.isVisibleTo(w) and b.text() and b.width()+2 < b.fontMetrics().horizontalAdvance(b.text().strip()):
                        problems.add((k,width,b.text(),b.width()))
                if width == 1020:
                    for item in ed.findChildren(QLabel)+ed.findChildren(QPushButton)+ed.findChildren(QLineEdit):
                        if not item.isVisibleTo(w):
                            continue
                        sample = item.placeholderText() if isinstance(item,QLineEdit) else item.text()
                        han = "".join(re.findall("[一-鿿]",sample))
                        if han:
                            assert "SimSun" not in glyph_families(item.font(),han), (k,han)
                assert ed.scroller.horizontalScrollBar().maximum() == 0, (k,width)
    w.close()
    assert not problems, sorted(problems)


def test_readout_spacing(app,tmp_path):
    w=FlowWindow(tmp_path,False)
    w.open_module("curve")
    w.grab()
    assert "mm ⁻¹" in w.page.value.text()
    assert w.page._text("C",1).endswith(" mm⁻¹")
    w.open_module("angle")
    w.page._edit("°","30")
    w.grab()
    assert "30° 00′ 00″" in w.page.value.text()
    assert w.page._text("DMS",0)=="30°00′0″"
    w.open_module("triangle")
    w.grab()
    assert faces()[0] in glyph_families(w.page.value.font(),"待输入")
    w.close()

