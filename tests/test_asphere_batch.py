import csv
import io
from zipfile import ZipFile
import pytest
from PySide6.QtCore import Qt, QPoint
from PySide6.QtTest import QTest
from ui.asphere_batch import export_zip
from core.zemax_paste import surface_choices

DATA = "Type\tRadius\tSemi-Diameter\tConic\tPar 1\tPar 2\nEVENASPH\t100\t25\t-1\t0\t0\nEVENASPH\t-90\t20\t0\t0\t1e-8\nEVENASPH\t0\t25\t0\t0\t0"


def test_batch_export(app, tmp_path):
    out = tmp_path / "计算.zip"
    items = surface_choices(DATA)
    assert export_zip(out, items, 0, -1, 2, 3, True) == 2
    with ZipFile(out) as z:
        assert len(z.namelist()) == 7
        assert z.testzip() is None

        def read(name):
            return list(csv.reader(io.StringIO(z.read(name).decode("utf-8-sig"))))

        summary = read("汇总.csv")
        assert len(summary) == 4
        assert len(summary[0]) == len(summary[1]) == len(summary[2])
        assert summary[-1][2].startswith("失败")
        assert read("001-矢高表.csv")[-1][0] == "25.0"
        assert read("002-矢高表.csv")[-1][0] == "20.0"
        assert z.read("001-侧视图.png").startswith(b"\x89PNG")
        assert z.read("002-双图.png").startswith(b"\x89PNG")
    old = out.read_bytes()
    assert export_zip(out, items, 1, 1, 0, progress=lambda n: n < 1) is None
    assert out.read_bytes() == old


def test_manual_zoom_and_probe(win, app):
    win.open_asphere()
    page = win.asphere
    page.switch(2)
    page.factor.setValue(30)
    app.processEvents()
    section = page.section
    section.repaint()
    assert section.factor == 30
    cy, scale = section.geometry_y
    pos = QPoint(88, int(cy - 10 * scale))
    QTest.mouseClick(section, Qt.LeftButton, pos=pos)
    assert section.locked
    y, row = section.probe
    assert y == pytest.approx(10, abs=1 / scale)
    assert row[11] == pytest.approx(row[1] - row[10])
    assert "已固定" in page.probe_text.text()
    section.image()
    assert section.geometry_y == (cy, scale)
    QTest.mouseClick(section, Qt.LeftButton, pos=pos)
    assert not section.locked
    page.auto_zoom.click()
    assert section.factor == 0
    page.fields["a"].setText("5")
    page.calculate()
    section.inspect(QPoint(80, int(cy)))
    assert section.probe is None


def test_batch_selection(win, monkeypatch, tmp_path):
    from PySide6.QtWidgets import (
        QApplication,
        QDialog,
        QTableWidget,
        QDialogButtonBox,
        QFileDialog,
        QMessageBox,
    )
    from ui.asphere_batch import run_batch

    win.open_asphere()
    page = win.asphere
    before = page.snapshot()

    class Clip:
        def text(self):
            return DATA

    monkeypatch.setattr(QApplication, "clipboard", lambda: Clip())
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args[2]))

    def select(dialog):
        listing = dialog.findChild(QTableWidget)
        listing.item(0, 0).setCheckState(Qt.Unchecked)
        listing.item(2, 0).setCheckState(Qt.Unchecked)
        listing.cellWidget(1, 2).setText("3.5")
        listing.cellWidget(1, 3).setText("21")
        dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Ok).click()
        assert len(warnings) == 1 and "半口径" in warnings[0]
        listing.cellWidget(1, 3).setText("18")
        dialog.findChild(QDialogButtonBox).button(QDialogButtonBox.Ok).click()
        return 1

    monkeypatch.setattr(QDialog, "exec", select)
    target = tmp_path / "selected.zip"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(target), ""))
    monkeypatch.setattr(QMessageBox, "information", lambda *a: None)
    run_batch(page)
    assert page.snapshot() == before
    with ZipFile(target) as z:
        assert len(z.namelist()) == 2
        assert "-90.0" in z.read("汇总.csv").decode("utf-8-sig")
        rows = list(
            csv.reader(io.StringIO(z.read("001-矢高表.csv").decode("utf-8-sig")))
        )
        assert rows[1][0] == "3.5" and rows[-1][0] == "18.0"


def test_per_surface_settings(tmp_path):
    from ui.asphere_batch import compute_one

    options = surface_choices(DATA)
    items = [(*options[0], 3.0, 18.0, 1), (*options[1], 2.0, None, -1)]
    out = tmp_path / "rings.zip"
    assert export_zip(out, items, 2, -1, 0, step=4) == 2
    with ZipFile(out) as z:
        summary = list(
            csv.DictReader(io.StringIO(z.read("汇总.csv").decode("utf-8-sig")))
        )
        assert [s["空气侧"] for s in summary] == ["+Z", "−Z"]
        assert [float(s["外半径 mm"]) for s in summary] == [18, 20]
        for i, (name, text, a, b, side) in enumerate(items):
            f, _, rows = compute_one(text, 2, side, 0, 4, a, b)
            assert f.side == side and f.a == a and f.b == (b or 20)
            assert rows[0, 0] == a and rows[-1, 0] == f.b
            assert float(summary[i]["去除体积 mm³"]) == pytest.approx(f.volume)


def test_batch_rejects_empty_and_invalid_only_and_unchecks_bad_rows(win, monkeypatch):
    from PySide6.QtWidgets import QApplication, QDialog, QTableWidget, QMessageBox
    from ui.asphere_batch import run_batch

    win.open_asphere()
    page = win.asphere
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *args: warnings.append(args[2]))
    dialog_opened = []

    class Clip:
        def __init__(self, text):
            self._text = text

        def text(self):
            return self._text

    # Empty clipboard
    monkeypatch.setattr(QApplication, "clipboard", lambda: Clip("   "))
    monkeypatch.setattr(QDialog, "exec", lambda d: (dialog_opened.append(True), 0)[1])
    run_batch(page)
    assert not dialog_opened and warnings

    # Non-prescription plain text
    warnings.clear()
    monkeypatch.setattr(QApplication, "clipboard", lambda: Clip("hello world"))
    run_batch(page)
    assert not dialog_opened and warnings

    # Mixed valid and invalid rows: invalid row must be unchecked by default
    checks = []

    def inspect_dialog(dialog):
        listing = dialog.findChild(QTableWidget)
        checks.extend(
            listing.item(i, 0).checkState() == Qt.Checked
            for i in range(listing.rowCount())
        )
        return 0

    monkeypatch.setattr(QApplication, "clipboard", lambda: Clip(DATA))
    monkeypatch.setattr(QDialog, "exec", inspect_dialog)
    run_batch(page)
    assert checks == [True, True, False]


def test_section_right_zero_line_clipped(app):
    from PySide6.QtGui import QImage, QPainter, QColor
    from core.asphere import Surface, fit
    from ui.asphere_layout import SectionView
    from ui.tokens import palette

    view = SectionView(None)
    try:
        # High positive sag so mid > 0 and X(0) shifts left of w/2 at 30x zoom
        view.set_fit(fit(Surface(100, 50, -1), mode=0))
        view.magnify(30.0)
        img = QImage(900, 400, QImage.Format_RGB32)
        p = QPainter(img)
        try:
            view.render_section(p, 900, 400, False, True)
        finally:
            p.end()
        # With w=900, mid~1.5625, scale~2.95, 30x zoom places right X(0) near x~537 or left of 450
        # Verify the border_strong vertical dotted line does NOT appear in left panel where it's outside Z=0 of left panel.
        border_color = QColor(palette(False)["border_strong"]).rgb()
        f = view.fit
        low = min(0.0, view.data[:, [1, 10]].min())
        high = max(0.0, view.data[:, [1, 10]].max())
        mid = (low + high) / 2
        span = high - low
        scale = min((400 - 105) / (2 * f.b), (450 - 78) / span)
        right_x0 = int(round(675 + (0 - mid) * scale * 30.0))
        assert right_x0 < 450
        left_x0 = int(round(225 + (0 - mid) * scale))
        assert abs(right_x0 - left_x0) > 10
        assert 5 < right_x0 < 445
        # Scan a vertical strip along right_x0 inside the left panel (above optical axis)
        hits = sum(img.pixel(right_x0, y) == border_color for y in range(60, 120))
        assert hits == 0
    finally:
        view.deleteLater()
