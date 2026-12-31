"""球面加工的独立几何基准和输入联动。"""

import math
import pytest
from core.catalog import calculate, REG
from core.fabrication import (
    edge_geometry,
    centering,
    radius_tolerance,
    irregularity,
    iso_indication,
    drawing_indication,
    drawing_copy,
    wave_fraction,
)
from PySide6.QtWidgets import QApplication, QLabel
from PySide6.QtTest import QTest
from ui.flow import FlowWindow
from ui.main_window import Window


@pytest.mark.parametrize("radius", [100, -100])
def test_radius_tolerance(radius):
    v = dict(R=radius, D=50, N=2, wlTest=0.000625)
    result = radius_tolerance(v)
    assert result["dh"] == pytest.approx(0.000625)
    assert result["dR"] == pytest.approx(0.02)
    assert result["lower"] == pytest.approx(radius - 0.02)
    assert result["upper"] == pytest.approx(radius + 0.02)
    assert radius_tolerance(v | dict(D=25))["dR"] == pytest.approx(0.08)
    assert radius_tolerance(v | dict(N=0))["dR"] == 0
    base = dict(R=radius, D=50, wlTest=0.000625)
    assert radius_tolerance(base | dict(dR=0.02))["N"] == pytest.approx(2)
    assert radius_tolerance(base | dict(dh=0.000625))["dR"] == pytest.approx(0.02)


@pytest.mark.parametrize("radius", [100, -100])
def test_surface_spec_and_indication(radius):
    assert wave_fraction(0.02) == "λ/50"
    assert wave_fraction(0.025) == "λ/40"
    assert wave_fraction(0.0125) == "λ/80"
    assert wave_fraction(0) == "0"
    # 用户真实图纸算例：R=45.29, D0=53, N=2, ΔN=0.1, λ=632.8nm
    real = calculate(
        "surface_spec",
        dict(R=45.29, D=53.0, wlTest=0.0006328, kpr=4.0, N=2.0, dn=0.1),
    )
    assert real["dR"] == pytest.approx(4 * 2 * 0.0006328 * (45.29 / 53.0) ** 2)
    assert real["pv"] == pytest.approx(31.64e-6)
    assert real["rmsW"] == pytest.approx(0.0125)
    assert wave_fraction(real["rmsW"]) == "λ/80"
    # 12 种组合互逆校验
    base = dict(R=radius, D=50, wlTest=0.0006328, kpr=4.0)
    expected = calculate("surface_spec", base | dict(dR=0.01, pv=63.28e-6))
    assert expected["dh"] == pytest.approx(312.5e-6)
    assert expected["dn"] == pytest.approx(0.2)
    assert expected["rms"] == pytest.approx(15.82e-6)
    assert expected["rmsW"] == pytest.approx(0.025)
    assert drawing_indication(expected, 0) == f"N={expected['N']:.10g}  ΔN=0.2"
    assert drawing_indication(expected, 1) == "3/312.5 nm(63.28 nm)"
    assert drawing_indication(expected, 2) == "3/—(63.28 nm)"
    assert iso_indication(expected) == "3/312.5 nm(63.28 nm)"
    assert iso_indication(expected, separate_radius=True) == "3/—(63.28 nm)"
    for mode in REG["surface_spec"].modes:
        out = calculate("surface_spec", {k: expected[k] for k in mode})
        for key in ("dR", "dh", "N", "pv", "dn", "rms", "rmsW"):
            assert out[key] == pytest.approx(expected[key], rel=1e-11)
    # RMS 波数 λ/50 输入校验
    rms50 = calculate("surface_spec", base | dict(N=2.0, rmsW=1 / 50))
    assert rms50["rms"] == pytest.approx(12.656e-6)
    assert rms50["dn"] == pytest.approx(0.16)
    zero = calculate("surface_spec", base | dict(dR=0, pv=0))
    assert iso_indication(zero) == "3/0 nm(0 nm)"
    for bad in (
        dict(dR=-1, pv=0),
        dict(dR=0, pv=-1),
        dict(dR=100, pv=0),
        dict(N=1, rmsW=-0.01),
        dict(kpr=1, dR=0.01, pv=63.28e-6),
        dict(D=201, dR=0.01, pv=63.28e-6),
    ):
        with pytest.raises(ValueError):
            calculate("surface_spec", base | bad)


@pytest.mark.parametrize("sign", [1, -1])
def test_radius_limits_cover_aperture(sign):
    seed = REG["surface_spec"].seed
    with pytest.raises(ValueError, match="检测半径"):
        calculate("surface_spec", seed | dict(R=sign * 50, D=100))
    assert calculate("surface_spec", seed | dict(R=sign * 50, D=100, N=0))["dR"] == 0


def test_drawing_preserves_measurement_conditions():
    seed = REG["surface_spec"].seed
    green = calculate("surface_spec", seed | dict(wlTest=546.07e-6, D=40))
    assert drawing_copy(green, 0) == "N=2  ΔN=0.1  λ=546.07 nm  D₀=40 mm"
    for k in (4, 8):
        v = dict(R=100, D=50, wlTest=632.8e-6, N=2, kpr=k, rms=12.656e-6)
        d = calculate("surface_spec", v)
        assert drawing_copy(d, 1) == "3/632.8 nm(—) RMSi < 12.656 nm"
        assert "ΔN" not in drawing_copy(d, 0)
        assert d["pv"] == pytest.approx(k * v["rms"])


def test_copy_feedback_retries(tmp_path, app, monkeypatch):
    from PySide6.QtCore import QTimer
    w = FlowWindow(tmp_path, False)
    try:
        ed = w.page
        before = len(ed.findChildren(QTimer))
        monkeypatch.setattr("ui.flow.copy_text", lambda _: True)
        for _ in range(100):
            ed.copy_main.click()
        assert len(ed.findChildren(QTimer)) == before + 1
        assert ed.copy_main.property("copied")
        monkeypatch.setattr("ui.flow.copy_text", lambda _: False)
        ed.copy_main.click()
        assert not ed.copy_main.property("copied")
        monkeypatch.setattr("ui.editor.copy_text", lambda _: False)
        ed.all.click()
        assert not ed.all.property("copied")
        ed._edit("D", "80")
        assert "陡面" in ed.feedback.text()
        ed._edit("D", "200")
        assert not ed.valid and not ed.copy_main.isEnabled()
    finally:
        w.close()


def test_drawing_tolerance_flow(tmp_path, app, monkeypatch):
    from PySide6.QtWidgets import QPushButton

    copied = []
    monkeypatch.setattr("ui.flow.copy_text", copied.append)
    monkeypatch.setattr("ui.editor.copy_text", copied.append)
    w = FlowWindow(tmp_path, False)
    try:
        w.show()
        assert w.key == "surface_spec"
        assert list(w.nav) == [
            "首页",
            "常用收藏",
            "镜片公差",
            "镜片几何",
            "几何光学",
            "成像与衍射",
            "基础换算",
            "历史记录",
            "设置",
        ]
        assert "radius_tol" not in REG and "irregularity" not in REG
        assert w.page.model.currentIndex() == 0
        assert w.page.caption.text() == "国标标注"
        assert w.page.value.raw == "N=2  ΔN=0.1"
        assert w.sketch.model == 0
        w.page.copy_main.click()
        assert copied[-1] == "N=2  ΔN=0.1  λ=632.8 nm  D₀=50 mm"
        w.page._group()
        assert "国标标注\tN=2  ΔN=0.1" in copied[-1]
        assert "RMS ≈ λ/80" in copied[-1]
        # 切换按 RMS (λ/X) 模式 (N + rmsW -> mode 2) 并输入 1/50（正交双排胶囊直达，0 页内面板）
        w.page.irreg_buttons["rmsW"].click()
        assert w.page.mode == 2
        assert w.page.caption.text() == "国标 RMSi"
        w.page.fields["rmsW"].setFocus()
        w.page.fields["rmsW"].selectAll()
        QTest.keyClicks(w.page.fields["rmsW"], "1/50")
        assert w.page.data["dn"] == pytest.approx(0.16)
        assert w.page.data["rms"] == pytest.approx(12.656e-6)
        # 切换 ISO 3/A(B) 与 ISO 半径另注
        w.page.model_buttons[1].click()
        assert w.page.value.raw == "3/632.8 nm(—) RMSi < 12.656 nm"
        assert w.sketch.model == 1
        w.page.copy_main.click()
        assert copied[-1] == "3/632.8 nm(—) RMSi < 12.656 nm"
        w.page.model_buttons[2].click()
        assert w.page.value.raw == "3/—(—) RMSi < 12.656 nm"
        assert w.sketch.model == 2
        w.page.copy_main.click()
        assert copied[-1] == "3/—(—) RMSi < 12.656 nm"
        w.page._group()
        assert "ISO 10110-5\t3/—(—) RMSi < 12.656 nm" in copied[-1]
        # 验证 rmsInput=True 且 rms == 0 边界分支
        w.page.fields["rmsW"].setFocus()
        w.page.fields["rmsW"].selectAll()
        QTest.keyClicks(w.page.fields["rmsW"], "0")
        w.page.model_buttons[1].click()
        assert w.page.value.raw == "3/632.8 nm(0 nm)"
        w.page.model_buttons[2].click()
        assert w.page.value.raw == "3/—(0 nm)"
        next(b for b in w.page.findChildren(QPushButton) if b.text() == "546.07nm").click()
        assert w.page.data["wlTest"] == pytest.approx(0.00054607)
        for dark in (False, True):
            w._pref("dark", dark)
            w.open_module("surface_spec")
            for m in range(3):
                w.page.model_buttons[m].click()
                app.processEvents()
                assert not w.sketch.grab().isNull()
            for key in ("wavefront", "dof"):
                w.open_module(key)
                app.processEvents()
                assert not w.sketch.grab().isNull()
        w.nav["镜片几何"].click()
        assert w.key == "sag"
        w.nav["成像与衍射"].click()
        assert w.key == "camera"
        w.nav["基础换算"].click()
        assert w.key == "length"
        # 遗留旧版历史记录不应导致崩溃
        w.store.add("旧版半径公差", dict(key="radius_tol", mode=0, model=0, values={}, units={}))
        w._go("历史记录")
        assert w.items.count() == 0
    finally:
        w.close()


@pytest.mark.parametrize("bad", [
    dict(R=0), dict(R=float("inf")), dict(D=0), dict(D=201),
    dict(N=-1), dict(wlTest=0), dict(D=0.01),
])
def test_invalid_radius_tolerance(bad):
    seed = dict(R=100.0, D=50.0, N=1.0, wlTest=0.0006328)
    with pytest.raises(ValueError):
        radius_tolerance(seed | bad)


def test_surface_budget():
    base = dict(wlTest=0.0006328, kpr=4)
    out = irregularity(base | dict(dn=0.2))
    assert out["pv"] == pytest.approx(63.28e-6)
    assert out["rms"] == pytest.approx(15.82e-6)
    assert irregularity(base | dict(rms=15.82e-6))["dn"] == pytest.approx(0.2)
    assert irregularity(base | dict(pv=63.28e-6, kpr=8))["dn"] == pytest.approx(0.2)
    for bad in (dict(kpr=1), dict(wlTest=0), dict(dn=-1)):
        with pytest.raises(ValueError):
            irregularity(base | dict(dn=1) | bad)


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
    w._go("成像与衍射")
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


