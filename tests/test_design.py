import math
import pytest
from PySide6.QtWidgets import QPushButton
from core.catalog import REG, calculate


def test_limits():
    d = calculate("steepness", dict(D=60, theta=30))
    assert [d[k] for k in ("Rmin", "fts", "slope", "zmax")] == pytest.approx(
        [60, 1, 1 / math.sqrt(3), 60 - 30 * math.sqrt(3)]
    )
    flat = calculate("steepness", dict(r=30, fts=math.inf))
    assert flat["Rmin"] == math.inf and flat["zmax"] == 0
    eq = calculate("steepness", dict(D=60, Rmin=30))
    assert eq["theta"] == 90 and eq["slope"] is None and eq["zmax"] == 30


def test_cardinal_points():
    v = dict(n=1.5, CT=6, R1=50, R2=-50)
    thick = calculate("lens_power", v)
    assert thick["phi"] == pytest.approx(0.0196)
    assert thick["BFL"] == pytest.approx(0.96 / 0.0196)
    assert thick["FFL"] == pytest.approx(-thick["BFL"])
    thin = calculate("lens_power", v | dict(CT=0))
    assert thin["f"] == 50 and thin["q"] == 0
    plano = calculate("lens_power", dict(n=1.5, CT=2, f=100, q=1))
    assert plano["R1"] == 50 and plano["R2"] == math.inf
    flat = calculate("lens_power", v | dict(R1=math.inf, R2=math.inf))
    assert flat["f"] == math.inf and flat["H1"] is flat["q"] is None


def test_spacer():
    d = calculate("airgap", dict(Ra=5, Rb=math.inf, D=8, ds=6, t0=3))
    assert d["gMin"] == pytest.approx(1)
    assert d["hSpacer"] == pytest.approx(2)


def test_groups():
    d = calculate("doublet", dict(f1=100, f2=-50, d=50))
    assert d["TTL"] == d["f"] == math.inf and d["mag"] == 2 and d["tele"] is None
    assert calculate("doublet", dict(f=math.inf, f1=100, d=50))["f2"] == -50
    d = calculate("doublet", dict(f1=100, f2=100, d=100))
    assert d["f"] == 100 and d["BFL"] == 0 and d["tele"] == 1
    d = calculate("achromat", dict(V1=60, V2=30, f=100))
    assert (d["f1"], d["f2"], d["powerRatio"]) == (50, -100, 2)


def test_sampling():
    v = dict(wl=0.0005, W=4, p=0.001, nu=250, strehl=math.exp(-1))
    d = calculate("diffraction", v)
    assert d["wrms"] == pytest.approx(1 / math.tau)
    assert d["mtf"] == pytest.approx(2 / 3 - math.sqrt(3) / (2 * math.pi))
    assert d["dAiry"] == pytest.approx(0.00488)
    assert d["fc"] == d["fNyq"] == 500 and d["Q"] == 2
    assert calculate("diffraction", v | dict(nu=500))["mtf"] == 0


def test_window_and_fringe():
    d = calculate("plate", dict(n=2, d=4, theta1=0))
    assert d["dy"] == 0 and d["dz"] == 2 and d["opl"] == 8
    d = calculate("wavefront", REG["wavefront"].seed)
    assert d["hPV"] == pytest.approx(0.0003164)
    assert d["wRefl"] == pytest.approx(632.8 / 248)
    assert d["rmsTrans"] == pytest.approx(316.4 * 0.508 / 248 / 4)
    assert calculate("wavefront", REG["wavefront"].seed | dict(N=0))["sRefl"] == 1


@pytest.mark.parametrize(
    "key,values",
    [
        ("steepness", dict(D=1, u=1.01)),
        ("steepness", dict(Cmax=0, u=0)),
        ("steepness", dict(r=3, fts=0.49)),
        ("steepness", dict(D=1, slope=-1)),
        ("lens_power", dict(n=1.5, CT=6, f=1, q=0)),
        ("lens_power", dict(n=1.5, CT=6, f=math.inf, q=1)),
        ("lens_power", dict(n=1.5, CT=6, f=3, R1=2)),
        ("airgap", dict(Ra=5, Rb=-5, D=8, ds=6, t0=3)),
        ("airgap", dict(Ra=5, Rb=-5, D=8, ds=9, t0=10)),
        ("doublet", dict(f1=2, f2=3, d=-1)),
        ("doublet", dict(f1=2, f=3, d=2)),
        ("achromat", dict(f=10, V1=40, V2=40)),
        ("diffraction", dict(wl=0.001, p=0.01, W=2, nu=1, strehl=0)),
        ("diffraction", REG["diffraction"].seed | dict(W=0.49)),
        ("plate", dict(theta1=0, n=1.5, dy=0)),
        ("plate", dict(theta1=0, d=1, dz=1)),
        ("wavefront", REG["wavefront"].seed | dict(N=-1)),
        ("wavefront", REG["wavefront"].seed | dict(kpr=0)),
    ],
)
def test_invalid(key, values):
    with pytest.raises(ValueError):
        calculate(key, values)


def test_design_gui(win, app):
    win.nav["像质与公差"].click()
    assert win.key == "diffraction"

    def click(text):
        next(b for b in win.page.findChildren(QPushButton) if b.text() == text).click()

    e = win.page
    e.units["wl"].setCurrentText("μm")
    click("248nm")
    assert e.data["wl"] == pytest.approx(0.000248)
    e.locks["wl"].setChecked(True)
    click("355nm")
    assert e.data["wl"] == pytest.approx(0.000248) and "解锁" in e.sol.text()
    for key in ("diffraction", "steepness"):
        win.open_module(key)
        win.plotbtn.click()
        app.processEvents()
        assert win.fig.currentIndex() == 1 and win.chart.listDataItems()
        win.plotbtn.click()
        assert win.fig.currentIndex() == 0
    click("0.667 f/0.75")
    assert win.page.data["fts"] == pytest.approx(0.75)
    win.open_module("airgap")
    e = win.page
    e._edit("Ra", "INF")
    snapshot = win.cfg["last"]["airgap"]
    assert snapshot["values"]["Ra"] == "∞"
    e.reset()
    e.restore(snapshot)
    assert e.valid and e.data["Ra"] == math.inf


def test_legacy_snapshot(win):
    old = dict(
        key="sag",
        mode=0,
        values=dict(R="∞", D=50.123456789123),
        units={"D": "cm"},
        model=0,
        locks=["D"],
    )
    win.open_module("sag")
    win.page.restore(old)
    assert win.page.valid and win.page.data["z"] == 0
    saved = win.cfg["last"]["sag"]
    assert saved["values"] == old["values"] and saved["locks"] == ["D"]
    assert saved["units"]["D"] == "cm"


def test_category_switch_hides_old_tabs(win, app):
    win.open_module("diffraction")
    app.processEvents()
    previous = win.tabs.itemAt(0).widget()
    win.open_module("lens_power")
    assert previous.isHidden()
    assert win.mini.pick.currentText() == REG["lens_power"].title
    win._favorite()
    assert "lens_power" in win.cfg["favorites"]
    win._go("首页")
    assert set(REG) <= set(win.cfg["order"])
