"""球面加工的独立几何基准和输入联动。"""

import math
import pytest
from core.catalog import calculate, REG
from core.fabrication import edge_geometry, centering

from PySide6.QtWidgets import QApplication, QLabel
from PySide6.QtTest import QTest
from ui.main_window import Window


def lens(**kwargs):
    v = dict(R1=50.0, R2=-50.0, D=60.0, CA=48.0, d1=40.0, d2=40.0, CT=25.0, rho=2.5)
    if "ET" in kwargs:
        v.pop("CT")
    return calculate("fabrication", v | kwargs)


def test_biconvex():
    d = lens()
    assert d["ET"] == 5 and d["minT"] == 5
    assert d["angle1"] == pytest.approx(36.86989764584402)
    assert d["slope1"] == pytest.approx(0.75)
    assert d["ratio2"] == pytest.approx(0.6)
    assert d["caRatio1"] == pytest.approx(24 / 50)
    assert d["caRatio2"] == pytest.approx(24 / 50)
    assert d["K"] == pytest.approx(0.4)
    assert d["land"] == 6
    assert d["clearT"] == pytest.approx(25 - 2 * (50 - math.sqrt(2500 - 24**2)))
    assert lens(ET=5)["CT"] == 25


def test_concave():
    d = lens(R1=-50.0, R2=50.0, CT=3.0)
    assert d["ET"] == 23 and d["minT"] == 3
    assert d["K"] == pytest.approx(0.4)
    assert d["clamp"] == pytest.approx(47.15635695640367)


def test_meniscus():
    d = lens(R1=50, R2=100, d2=50)
    assert d["K"] == pytest.approx(0.075)
    assert lens(R2=50)["K"] == 0
    assert lens(R2=50)["ET"] == 25


def test_flat():
    d = lens(R1=math.inf, R2=math.inf, CT=5)
    assert d["K"] == d["slope1"] == d["angle2"] == 0
    assert d["caRatio1"] == 0 and d["caRatio2"] == 0
    assert d["volume"] == pytest.approx(math.pi * 4.5)
    assert d["mass"] == pytest.approx(math.pi * 11.25)
    assert lens(R1=math.inf)["K"] == pytest.approx(0.2)


def test_equator():
    d = lens(R1=30, R2=math.inf, CT=35)
    assert d["slope1"] is None and d["angle1"] == 90
    assert d["volume"] == pytest.approx(math.pi * (4.5 + 18))


@pytest.mark.parametrize(
    "r1,r2",
    [(45.0, -90.0), (-45.0, 90.0), (70.0, 80.0), (-60.0, -80.0), (math.inf, -60.0)],
)
def test_volume_quadrature(r1, r2):
    # 独立采用球心截距表达式与等面积圆环积分
    def z(R, s):
        return 0 if math.isinf(R) else R - math.copysign(math.sqrt(R * R - s), R)

    n = 10000
    expected = (
        math.pi
        * 0.9
        * sum(25 + z(r2, s) - z(r1, s) for s in ((i + 0.5) * 900 / n for i in range(n)))
        / n
    )
    assert lens(R1=r1, R2=r2)["volume"] == pytest.approx(expected, rel=1e-8)


@pytest.mark.parametrize(
    "changes",
    [
        dict(CT=18),
        dict(R1=0),
        dict(R2=29),
        dict(CA=61),
        dict(D=-1),
        dict(d2=61),
        dict(d1=0),
        dict(rho=0),
        dict(ET=-5),
        dict(R1=-50, R2=50, ET=10),
    ],
)
def test_impossible(changes):
    with pytest.raises(ValueError):
        lens(**changes)


def test_gui_manufacturing(win, app):
    w = win
    w._go("探测器与视场")
    assert w.key == "camera"
    assert not any("规划中" in t.text() for t in w.findChildren(QLabel))
    assert "成像质量" not in w.nav
    w.open_module("fabrication")
    e = w.page

    def typein(k, s):
        f = e.fields[k]
        f.setFocus()
        f.selectAll()
        QTest.keyClicks(f, s)

    typein("R1", "INF")
    typein("R2", "INF")
    typein("ET", "8")
    assert e.valid and e.data["CT"] == 8 and e.data["K"] == 0
    e.commit()
    e.reset()
    w._go("历史记录")
    w._restore()
    assert math.isinf(e.data["R1"]) and e.data["CT"] == 8
    w.toggle()
    assert w.mini.isVisible()
    w.toggle()
    typein("CA", "60")
    assert not e.valid and not e.fields["K"].text()


