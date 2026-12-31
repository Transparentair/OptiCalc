import csv
from decimal import Decimal, localcontext
import math
import numpy as np
import pytest
from core.asphere import Surface, fit


@pytest.mark.parametrize("radius", [100, -100, math.inf])
@pytest.mark.parametrize("mode", [0, 1, 2])
def test_sphere(radius, mode):
    f = fit(Surface(radius, 50, 0), mode=mode)
    assert f.radius == radius and f.h == 0
    assert not f.rows([0, 10, 25])[:, [3, 7, 9, 11]].any()


def test_tiny_departure_against_60_digit_reference():
    s = Surface(100, 50, 1e-14, (0.0, 1e-23))
    with localcontext() as context:
        context.prec = 60

        def q(k):
            return Decimal("6.25") / (1 + (1 - (1 + k) * Decimal("0.0625")).sqrt())

        ref = q(Decimal("1e-14")) - q(0) + Decimal("1e-23") * 25**4
    assert s.sag(25, 0.01)[0] == pytest.approx(float(ref), rel=2e-15, abs=1e-31)


@pytest.mark.parametrize("side", [-1, 1])
def test_parabolic_contact_and_exact_volume(side):
    f = fit(Surface(100, 50, -1), mode=2, side=side)
    assert f.radius == pytest.approx(101.5625, abs=1e-11)
    expected = 0 if side == -1 else 0.01220703125
    assert f.h == pytest.approx(expected, abs=1e-14)
    # Difference between volumes of paraboloid and spherical cap.
    v = math.pi * 3.125**3 / 6
    assert f.volume == pytest.approx(v if side == -1 else v / 2, abs=1e-11)
    rows = f.rows(np.linspace(0, 25, 100001))
    assert np.max(side * rows[:, 11]) < 1e-13
    assert np.min(rows[:, 4]) >= 0


def test_zemax_2026_r1_sag_table_air_to_glass():
    f = fit(Surface(100, 50, -1), mode=2)
    data = f.rows([9, 25])
    np.testing.assert_allclose(
        data[0, :8],
        [9, 0.405, 0.3995552, 0.005444828, 0.005444828, 0.09, 0.08896538, 0.001034618],
        rtol=5e-7,
    )
    assert data[1, 7] == pytest.approx(0.003968254, abs=5e-10)
    _, slopes, depth = f.summary()
    assert slopes[1] == pytest.approx(0.001608877, abs=5e-10)
    assert depth == pytest.approx(8.910301, abs=5e-7)


@pytest.mark.parametrize("weighted", [True, False])
def test_annulus_rms_normal_equations(weighted):
    s = Surface(-70, 45, -0.8, (0.0002, -2e-7, 3e-10, 1e-13, 0, 0, 0, -1e-24))
    r = np.linspace(4, 21, 1001 if weighted else 1000)
    w = r if weighted else np.ones_like(r)
    scores = []
    for mode in (0, 1):
        f = fit(s, 4, 21, mode, weighted=weighted)
        root = np.sqrt(1 - (f.c * r) ** 2)
        diff = s.sag(r)[0] - f.c * r * r / (1 + root) - f.h
        if mode == 0:
            assert abs(np.average(diff, weights=w)) < 2e-14
        else:
            assert f.h == 0
        assert abs(np.average(diff * r * r / (root * (1 + root)), weights=w)) < 1e-11
        scores.append(np.average(diff**2, weights=w))
    assert scores[0] <= scores[1]


def test_base_domain_and_vertical_edge():
    f = fit(Surface(10, 30, -1))
    assert f.summary()[0][0] is None
    assert np.isnan(f.rows([15])[0, 9])
    assert np.isfinite(f.rows([15])[0, 11])
    with pytest.raises(ValueError):
        fit(Surface(10, 30, 0))
    edge = fit(Surface(10, 20, 0)).rows([10])[0]
    assert edge[1] == 10 and not np.isfinite(edge[5])


def test_analysis_window(win, app, tmp_path, monkeypatch):
    from ui.asphere import QFileDialog

    win.open_module("sag")
    win.open_asphere()
    d = win.asphere
    assert d.window() is win and not d.isWindow()
    assert not win.sidearea.isVisible()
    assert d.residual.isVisible() and d.plot.isVisible()
    for n in range(2, 17, 2):
        assert d.fields[f"A{n}"].accessibleName() == f"A{n}"
    assert d.residual.getAxis("bottom").labelText == "半口径方向（+Y）/ mm"
    d.view.setCurrentIndex(1)
    assert d.plot.getAxis("bottom").labelText == "半口径方向（+Y）/ mm"
    d.view.setCurrentIndex(0)
    np.testing.assert_allclose(d.plot.listDataItems()[0].yData, d.curves[:, 1])
    np.testing.assert_allclose(
        d.residual.listDataItems()[0].yData, 1000 * d.curves[:, 11]
    )
    win.rightbtn.click()
    assert d.inputs.isHidden()
    win.rightbtn.click()
    d.switch(1)
    assert d.table.isVisible() and not d.plot.isVisible()
    first = d.result
    d.fields["step"].setText("3")
    d.calculate()
    assert d.result == first
    assert d.data[-1, 0] == 25 and len(d.data) == 10
    d.query.setText("8.5")
    assert "+Y 8.5 mm" in d.point.text()
    assert d.marker.value() == 8.5
    assert d.markers[1].value() == 8.5
    d.layout_mode.setCurrentIndex(1)
    d.table.selectRow(1)
    assert float(d.query.text()) == 3
    dest = tmp_path / "表.csv"
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *args: (str(dest), ""))
    d.export("csv")
    with dest.open(encoding="utf-8-sig") as stream:
        rows = list(csv.reader(stream))
    assert len(rows[-1]) == 12
    assert float(rows[-1][3]) == d.data[-1, 3]
    assert rows[-1][4] == ""
    d.fields["R"].setText("0")
    d.calculate()
    assert d.output.isHidden()
    d.close()


def test_asphere_history_roundtrip(win, monkeypatch):
    from PySide6.QtWidgets import QInputDialog

    win.open_asphere()
    d = win.asphere
    assert not win.store.search("非球面")
    d.fields["A6"].setText("1.234567890123456e-10")
    d.fields["a"].setText("5")
    d.fields["b"].setText("20")
    d.weights.setCurrentIndex(2)
    monkeypatch.setattr(QInputDialog, "getText", lambda *args: ("抛物面甲", True))
    d.save_named()
    expected = d.result
    d.fields["D"].setText("60")
    d.history()
    assert len(win.records) == 2
    win.query.setText("抛物面甲")
    assert len(win.records) == 1
    win._restore()
    assert d.result == expected and d.weights.currentIndex() == 2
    assert d.fields["A6"].text() == "1.234567890123456e-10"
    d.layout_mode.setCurrentIndex(2)
    np.testing.assert_allclose(d.model.values[:, 3], d.data[:, 3] + expected.h)
    d.fields["R"].setText("0")
    d.close()
    assert len(win.store.search("非球面")) == 2
    assert win.cfg["last"]["asphere"]["fields"]["R"] == "100"


def test_auto_save_restart(tmp_path, app):
    from ui.main_window import Window

    w = Window(tmp_path, False)
    w.open_asphere()
    d = w.asphere
    d.mode.setCurrentIndex(2)
    d.side.setCurrentIndex(1)
    d.fields["R"].setText("∞")
    d.fields["A4"].setText("2e-7")
    d.timer.stop()
    d.timer.timeout.emit()
    d.record_timer.timeout.emit()
    assert len(w.store.search("非球面")) == 1
    w.close()
    other = Window(tmp_path, False)
    other.open_asphere()
    assert other.asphere.result == d.result
    assert other.asphere.result.side == 1
    assert other.asphere.result.surface.R == math.inf
    other.close()


def test_zemax_offset_columns_and_annulus():
    f = fit(Surface(100, 50, -1), 5, 20, weighted=False)
    z = f.reference_rows([5, 20])
    assert abs(f.radius - 100.9857) < 0.0003
    assert abs(f.h - 0.003292849) < 5e-6
    assert abs(z[0, 3] - 0.004437022) < 6e-6
    assert z[0, 3] - z[0, 11] == pytest.approx(2 * f.h)
    assert np.isnan(z[:, 4]).all()
    fixed = fit(Surface(100, 50, -1), 5, 20, mode=1, weighted=False)
    assert abs(fixed.radius - 100.7176) < 0.0002
    # Pin the independently solved residual, then check the effect of the
    # rounded Zemax radius separately (Sag Table, r=20 mm).
    assert fixed.reference_rows([20])[0, 3] == pytest.approx(
        -0.005718822632975258, abs=1e-13
    )
    zemax_sag = 400 / (100.7176 + math.sqrt(100.7176**2 - 400))
    assert abs(2 - zemax_sag + 0.005722262) < 0.73e-6


def test_restore_invalid_preserves_state_and_startup_defaults(tmp_path, app):
    import json
    from ui.main_window import Window

    bad_state = {
        "key": "asphere",
        "fields": {
            "R": "0",
            "D": "50",
            "K": "-1",
            **{f"A{i}": "" for i in range(2, 17, 2)},
            "a": "0",
            "b": "",
            "step": "",
        },
        "mode": 0,
        "side": 0,
        "weights": 0,
    }
    (tmp_path / "settings.json").write_text(
        json.dumps({"last": {"asphere": bad_state}}), encoding="utf8"
    )
    w = Window(tmp_path, False)
    try:
        w.open_asphere()
        page = w.asphere
        assert hasattr(page, "result")
        assert not page.output.isHidden()
        assert page.result.surface.R == 100
        expected = page.result
        assert not page.restore(bad_state)
        assert page.result == expected
        assert page.fields["R"].text() == "100"
        assert not page.output.isHidden()
    finally:
        w.close()


def test_asphere_inputs_theme_nav_home_and_plane_export(win, app):
    from PySide6.QtWidgets import QLabel
    from ui.asphere_export import double_chart
    from ui.tokens import palette

    win.open_asphere()
    page = win.asphere
    page.fields["R"].setText("Infinity")
    page.fields["K"].setText("0")
    page.fields["A4"].setText("−1D-6")
    page.fields["a"].setText("0")
    assert page.calculate()
    assert math.isinf(page.result.surface.R)
    assert page.result.surface.coeff[1] == -1e-6
    page.query.setText("   ")
    page.lookup()
    assert "+Y 25 mm" in page.point.text()
    assert double_chart(page.result, "最小 RMS", "半径加权").width() == 2200
    assert page.section.image().width() == 2200

    # Theme sync reaches open AspherePage and uses higher-contrast selection bg
    win._pref("dark", True)
    assert page.section.dark is True
    assert palette(True)["primary_hover"] in page.table.styleSheet()

    # Clicking 镜片几何 while in asphere stays on asphere
    win._go("镜片几何")
    assert win.asphere_active is True
    assert win.title.text() == "偶次非球面矢高"

    # Home search discovers the asphere module
    win._go("首页")
    win.home_query.setText("非球面")
    app.processEvents()
    heads = [lb.text() for lb in win.home_list.findChildren(QLabel, "head")]
    assert "偶次非球面矢高" in heads
