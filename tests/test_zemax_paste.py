import math
import pytest
from core.zemax_paste import prescription
from core.zemax_paste import surface_choices
from PySide6.QtWidgets import QApplication, QMessageBox, QFileDialog
from PySide6.QtGui import QImage

ROW = "Radius\tClear Semi-Diameter\tConic\t2nd Order Term\t4th Order Term\n1200\t100\t-1\t0\t-2.5E-11"

HEADER = (
    "\\#\tType\tComment\tRadius\tThickness\tMaterial\tCoating\tSemi-Diameter"
    "\tChip Zone\tMech Semi-Dia\tConic\tTCE"
    + "".join(f"\tPar {i}" for i in range(1, 9))
)
MIRROR = "2\tEVENASPH\t\t-1200\t-600\tMIRROR\t\t150\t0\t155\t-3.9E+042\t7\t0\t6E-9\t-8E-12\t5E-16\t-1E-20\t0\t0\t0"


@pytest.mark.parametrize(
    "tail,extra",
    [("\t\\", ""), ("\\", ""), ("\t", ""), ("", "\t"), ("", ""), ("\t\\", "\t\\")],
)
def test_editor_tce_and_empty_columns(tail, extra):
    _, s = prescription(HEADER + tail + "\r\n" + MIRROR + extra + " ")
    assert (s.R, s.D, s.K) == (-1200, 300, -3.9e42)
    assert s.coeff == (0, 6e-9, -8e-12, 5e-16, -1e-20, 0, 0, 0)
    assert prescription(MIRROR)[1] == s


def test_do_not_discard_true_mismatch():
    for row in (MIRROR + "\t99", MIRROR.rsplit("\t", 1)[0]):
        with pytest.raises(ValueError, match="表头有"):
            prescription(HEADER + "\t\\\n" + row)


def test_header():
    _, s = prescription(ROW)
    assert (s.R, s.K, s.D, s.coeff[1]) == (1200, -1, 200, -2.5e-11)
    _, s = prescription("半径\t净半口径\t圆锥系数\t4阶系数\n-100\t10\t0\t1D-6")
    assert s.R == -100 and s.D == 20 and s.coeff[1] == 1e-6


def test_single():
    _, s = prescription(
        "Even Asphere\tcomment\t-120\t2\tBK7\t\t12\t0\t13\t-1\t0\t1e-7\t0\t0\t0\t0\t0\t1e-26"
    )
    assert (s.R, s.K, s.D, s.coeff[1], s.coeff[7]) == (-120, -1, 24, 1e-7, 1e-26)


def test_block():
    _, s = prescription("SURF 2\n TYPE EVENASPH\n CURV 0\n PARM 2 -1E-9\n DIAM 5 1 0\n")
    assert s.D == 10 and math.isinf(s.R) and s.coeff[1] == -1e-9


@pytest.mark.parametrize(
    "data",
    [
        "",
        ROW + "\n12\t3",
        ROW.replace("4th", "18th"),
        "R=20\nD=10\nK=0\nA3=1",
        "TYPE EVENASPH\nUNIT IN\nCURV 0\nPARM 1 0\nDIAM 1",
        "R=30\nK=0\nA4=1",
        "D=4\nR=30\nK=0\nA4=1\nA4=2",
    ],
)
def test_invalid(data):
    with pytest.raises(ValueError):
        prescription(data)


def test_paste_export(win, monkeypatch, tmp_path):
    win.open_asphere()
    d = win.asphere

    class Clip:
        def text(self):
            return ROW

    monkeypatch.setattr(QApplication, "clipboard", lambda: Clip())
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.No)
    before = d.snapshot()
    d.paste_zemax()
    assert before == d.snapshot()
    monkeypatch.setattr(QMessageBox, "question", lambda *a: QMessageBox.Yes)
    d.paste_zemax()
    assert d.result.surface.D == 200 and d.result.surface.coeff[1] == -2.5e-11
    target = tmp_path / "双图.png"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(target), ""))
    d.view.setCurrentIndex(2)
    d.switch(1)
    d.export_chart()
    image = QImage(str(target))
    assert (image.width(), image.height()) == (2200, 1500)
    assert d.view.currentIndex() == 2 and d.pages.currentIndex() == 1


def test_multi_block():
    zmx = "SURF 1\n TYPE STANDARD\nSURF 2\n TYPE EVENASPH\n CURV 0.01\n PARM 2 0\n DIAM 10\n"
    items = surface_choices(
        zmx + zmx.replace("SURF 2", "SURF 4").replace("0.01", "-0.01")
    )
    assert [prescription(block)[1].R for _, block in items] == [100, -100]


def test_multi_paste_section(win, monkeypatch, tmp_path):
    from PySide6.QtWidgets import QInputDialog

    win.open_asphere()
    page = win.asphere
    text = "\n".join(
        [
            HEADER,
            MIRROR.replace("EVENASPH", "STANDARD"),
            MIRROR,
            MIRROR.replace("-1200", "-900").replace("2\tEVENASPH", "4\tEVENASPH"),
        ]
    )
    items = surface_choices(text)
    assert len(items) == 2 and "面 4" in items[1][0]

    class Clip:
        def text(self):
            return text

    monkeypatch.setattr(QApplication, "clipboard", lambda: Clip())
    monkeypatch.setattr(QInputDialog, "getItem", lambda *args: ("", False))
    before = page.snapshot()
    page.paste_zemax()
    assert before == page.snapshot()
    monkeypatch.setattr(QInputDialog, "getItem", lambda *args: (args[3][1], True))
    monkeypatch.setattr(QMessageBox, "question", lambda *args: QMessageBox.Yes)
    page.paste_zemax()
    assert page.result.surface.R == -900
    page.switch(2)
    assert page.section.isVisible()
    assert page.section.data[0, 10] == page.result.h
    page.fields["a"].setText("5")
    page.calculate()
    assert page.section.data[0, 0] == 5
    path = tmp_path / "侧视图.png"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *a: (str(path), ""))
    page.export_chart()
    assert QImage(str(path)).width() == 2200


@pytest.mark.parametrize("tail", ["\t", "\t\\", "\t\t"])
def test_headerless_trailing_empty_columns_do_not_shift_coeffs(tail):
    # 16 columns without TCE: R..Conic, A2..A16
    row16 = "100\t10\tBK7\t\t25\t0\t26\t-1\t1e-6\t2e-8\t3e-10\t4e-12\t5e-14\t6e-16\t7e-18\t8e-20"
    _, s = prescription(row16 + tail)
    assert (s.R, s.D, s.K) == (100, 50, -1)
    assert s.coeff == (1e-6, 2e-8, 3e-10, 4e-12, 5e-14, 6e-16, 7e-18, 8e-20)
    # 17 columns with TCE
    row17 = "100\t10\tBK7\t\t25\t0\t26\t-1\t7\t1e-6\t2e-8\t3e-10\t4e-12\t5e-14\t6e-16\t7e-18\t8e-20"
    _, s17 = prescription(row17 + tail)
    assert s17 == s


@pytest.mark.parametrize("semi_header", ["Clear Semi-Dia", "Semi-Dia"])
def test_short_semi_dia_and_bare_numeric_header(semi_header):
    from core.zemax_paste import column

    assert column("2") is None
    text = f"Radius\t{semi_header}\tConic\tPar 2\n-120\t15\t-0.5\t3e-9"
    _, s = prescription(text)
    assert (s.R, s.D, s.K, s.coeff[1]) == (-120, 30, -0.5, 3e-9)
    with pytest.raises(ValueError, match="无法识别列 2"):
        prescription(f"2\t{text.splitlines()[0]}\n1\t{text.splitlines()[1]}")


def test_pure_conic_zmx_block_without_parm():
    _, s = prescription("SURF 2\n TYPE EVENASPH\n CURV 0.01\n CONI -1\n DIAM 25\n")
    assert (s.R, s.D, s.K) == (100, 50, -1)
    assert s.coeff == (0.0,) * 8


def test_surface_choices_empty_raises():
    with pytest.raises(ValueError, match="剪贴板为空"):
        surface_choices("   \n\t  ")
