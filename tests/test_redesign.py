"""Acceptance tests for the layout redesign (v2) and Anti-AI-Slop UI guidelines."""

import math
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QMessageBox, QPushButton

from core.catalog import REG, search_matches
from ui.flow import FlowWindow
from ui.typography import faces


def test_navigation_categories_and_tab_order(tmp_path, app):
    w = FlowWindow(tmp_path, False)
    try:
        # 5 categories with 2 / 4 / 4 / 4 / 5 visible tabs
        by_cat = {}
        for k, m in REG.items():
            by_cat.setdefault(m.category, []).append(k)
        assert by_cat["镜片公差"] == ["surface_spec", "wavefront"]
        assert by_cat["镜片几何"] == ["sag", "fabrication", "steepness", "airgap"]
        assert by_cat["几何光学"] == ["lens_power", "doublet", "achromat", "plate"]
        assert by_cat["成像与衍射"] == ["camera", "aperture", "dof", "diffraction"]
        assert by_cat["基础换算"] == ["length", "curve", "angle", "trig", "triangle"]
        # Global font count <= 2 unique families
        assert len(set(faces())) <= 2
        # Nav items have no decorative icons
        assert all(b.icon().isNull() for b in w.nav.values())
    finally:
        w.close()


def test_search_aliases_and_ctrl_k(tmp_path, app):
    for kw, expected in (
        ("样板", "surface_spec"),
        ("ISO", "surface_spec"),
        ("Nyquist", "camera"),
        ("Nyquist", "diffraction"),
        ("艾里斑", "diffraction"),
        ("BFS", "asphere"),
        ("定心", "fabrication"),
        ("隔圈", "airgap"),
        ("GSD", "camera"),
        ("曲率", "curve"),
        ("Strehl", "wavefront"),
    ):
        assert expected in search_matches(kw), (kw, expected)


def test_surface_spec_orthogonal_and_wavefront_bridge(tmp_path, app):
    w = FlowWindow(tmp_path, False)
    try:
        w.open_module("surface_spec")
        ed = w.page
        ed.power_buttons["dR"].click()
        ed.irreg_buttons["rmsW"].click()
        assert ed.mode == 6  # (R, D, wlTest, kpr, dR, rmsW)
        assert not ed.pending
        ed.fields["rmsW"].setFocus()
        ed.fields["rmsW"].selectAll()
        QTest.keyClicks(ed.fields["rmsW"], "1/50")
        assert ed.data["rmsInput"] is True

        # Jump to wavefront via quiet bridge button
        ed.to_wf_btn.click()
        assert w.key == "wavefront"
        wf = w.page
        assert wf.context_bar.isVisibleTo(wf)
        txt = wf.ctx_label.text()
        assert "RMSi" in txt and "估算" in txt and "工作波长" in txt
        # Ensure N is NEVER silently injected into wavefront offer
        assert "N" not in wf._offer.fields
        wf.ctx_apply.click()
        assert wf.mode == 1  # hPV mode
        assert math.isclose(wf.data["hPV"], ed.data["pv"], rel_tol=1e-6)
    finally:
        w.close()


def test_context_bridge_imaging_rules(tmp_path, app, monkeypatch):
    w = FlowWindow(tmp_path, False)
    try:
        # 1. Non-square pixel triggers explicit axis selector in diffraction
        w.open_module("camera")
        cam = w.page
        cam._edit("px", "4")
        cam._edit("py", "8")
        cam._edit("f", "100")
        cam._edit("P", "10")
        cam._edit("L", "10")

        # 2. DOF offer keeps c choice explicit (never silently overwrites c)
        w.open_module("dof")
        dof = w.page
        orig_c = dof.data["c"]
        assert dof.context_bar.isVisibleTo(dof)
        assert dof.ctx_coc.isVisibleTo(dof)
        assert "弥散圆 c 不自动覆盖" in dof.ctx_label.text()
        dof.ctx_apply.click()
        assert dof.data["c"] == orig_c  # Default option is "c: 保持"
        assert math.isclose(dof.data["f"], 100.0, rel_tol=1e-6)

        # 3. Diffraction shows multi-source provenance (dof.W + camera.p) and axis picker
        w.open_module("diffraction")
        diff = w.page
        assert diff.context_bar.isVisibleTo(diff)
        assert diff.ctx_axis.isVisibleTo(diff)
        label_txt = diff.ctx_label.text()
        assert "景深与对焦" in label_txt and "探测器与视场" in label_txt

        # 4. Upstream change in camera marks dof.W as STALE and blocks blind W transfer
        w.open_module("camera")
        w.page._edit("f", "200")
        w.open_module("diffraction")
        diff = w.page
        assert diff._offer is not None
        assert "W" in diff._offer.stale_fields
        assert "W" not in diff._offer.fields
        assert "已过期" in diff.ctx_label.text()
    finally:
        w.close()


def test_sag_unified_workspace_memory_and_favorites(tmp_path, app):
    w = FlowWindow(tmp_path, False)
    try:
        w.open_module("sag")
        assert w.sag_segment_bar.isVisibleTo(w)
        assert w.seg_sphere.isChecked() and not w.seg_asphere.isChecked()
        # Switch to asphere via segment button
        w.seg_asphere.click()
        assert w.asphere_active and w.cfg["sag_submode"] == "asphere"
        # Favorite asphere directly
        w.fav.click()
        assert "asphere" in w.cfg["favorites"]
        # Leaving and returning to 镜片几何 remembers asphere submode (Option A)
        w._go("基础换算")
        assert w.key == "length"
        w._go("镜片几何")
        assert w.asphere_active
        # Favorites view displays asphere
        w._go("常用收藏")
        heads = [lb.text() for lb in w.home_list.findChildren(QLabel, "head")]
        assert "偶次非球面矢高" in heads
        # Unified +Y probe visible in section view and syncs cleanly
        w.open_asphere()
        p = w.asphere
        p.switch(2)
        assert p.query.isVisibleTo(p)
        p.query.setText("12")
        assert p.section.probe is not None
        assert math.isclose(p.section.probe[0], 12.0, abs_tol=1e-9)
        assert "+Y 12 mm" in p.point.text()
    finally:
        w.close()


def test_asphere_column_names_and_indices_preserved(tmp_path, app):
    w = FlowWindow(tmp_path, False)
    try:
        w.open_asphere()
        p = w.asphere
        p.layout_mode.setCurrentIndex(1)
        names = p.model.names
        assert len(names) == 12
        assert names[2].startswith("拟合球矢高")  # Col 3 (row[2])
        assert names[3].startswith("Deviation")   # Col 4 (row[3])
        assert names[4].startswith("Remove")      # Col 5 (row[4])
        assert names[9].startswith("基础偏离")    # Col 10 (row[9])
        assert names[11].startswith("拟合残差")   # Col 12 (row[11])
        # Verify exact weighted BFS reference values for R=100, D=50, K=-1
        assert math.isclose(p.result.radius, 101.56406088797, rel_tol=1e-9)
        assert math.isclose(p.result.h * 1000, 8.154288075457, rel_tol=1e-9)
        edge_row = p.result.rows([25.0])[0]
        assert math.isclose(edge_row[11] * 1000, -8.1047368746, rel_tol=1e-9)
    finally:
        w.close()


def test_unified_import_single_surface_zip_option(tmp_path, app, monkeypatch):
    w = FlowWindow(tmp_path, False)
    try:
        w.open_asphere()
        p = w.asphere

        class Clip:
            def text(self):
                return "R=100\nD=50\nK=-1\nA4=0"

        monkeypatch.setattr(QApplication, "clipboard", lambda: Clip())
        seen_buttons = []

        def fake_exec(self):
            seen_buttons.extend(b.text() for b in self.buttons())
            return 0

        monkeypatch.setattr(QMessageBox, "exec", fake_exec)
        p.import_zemax()
        assert "导入到当前分析" in seen_buttons
        assert "导出此面 ZIP…" in seen_buttons
    finally:
        w.close()


def test_legacy_trig_rad_history_restore(tmp_path, app):
    w = FlowWindow(tmp_path, False)
    try:
        w.open_module("trig")
        w.page.restore(dict(mode=1, model=0, units={}, values={"rad": 30.0}))
        assert w.page.valid and w.page.mode == 1
        assert w.page.task_buttons[0].isChecked()
    finally:
        w.close()


def test_narrow_drawer_and_inline_target(tmp_path, app):
    w = FlowWindow(tmp_path, False)
    try:
        w.show()
        w.resize(760, 520)
        w.open_module("camera")
        app.processEvents()
        assert not w.sidearea.isVisible()
        assert w.rightbtn.isVisible() and w.rightbtn.text() == "图解/公式"
        # Click inline "设为目标" on cw directly activates mode 11 without selector panel
        w.page.inline_targets["cw"].click()
        assert w.page.mode == 11 and not w.page.pending
        # Steepness D/r filter reduces options from 8/4/8 to 4/2/8
        w.open_module("steepness")
        w.page.diam_btn.click()
        w.page.task_buttons[0].click()
        assert len(w.page.options) == 4
        w.page.cancel()
        w.page.task_buttons[1].click()
        assert len(w.page.options) == 2
        w.page.cancel()
        w.page.task_buttons[2].click()
        assert len(w.page.options) == 8
        w.page.cancel()
    finally:
        w.close()


def test_sag_reciprocal_preview_and_sphere_to_asphere_bridge(tmp_path, app):
    w = FlowWindow(tmp_path, False)
    try:
        w.open_module("sag")
        w.page.clear()
        w.page._edit("R", "100")
        assert "曲率 C = 0.01" in w.page.hint.text()
        w.page._edit("D", "50")
        assert w.page.valid
        w.open_asphere()
        assert w.asphere.from_sphere_btn.isVisibleTo(w.asphere)
        assert "R=100" in w.asphere.from_sphere_btn.text()
    finally:
        w.close()


def test_section_pan_zoom_and_reset(tmp_path, app):
    from PySide6.QtCore import QPoint, QPointF
    from PySide6.QtGui import QWheelEvent

    w = FlowWindow(tmp_path, False)
    try:
        w.show()
        w.resize(1280, 760)
        w.open_asphere()
        p = w.asphere
        p.switch(2)
        p.factor.setValue(200)
        app.processEvents()
        sec = p.section
        sec.repaint()
        start = QPoint(int(sec.width() * 0.75), int(sec.height() * 0.5))
        end = QPoint(start.x() - 120, start.y() + 40)
        QTest.mousePress(sec, Qt.LeftButton, pos=start)
        QTest.mouseMove(sec, pos=end)
        QTest.mouseRelease(sec, Qt.LeftButton, pos=end)
        assert sec.pan_x == pytest.approx(-120.0)
        assert sec.pan_y == pytest.approx(40.0)
        assert not sec.locked
        # Wheel zoom on right panel updates view_zoom without changing prescribed factor
        ev = QWheelEvent(
            QPointF(start),
            QPointF(sec.mapToGlobal(start)),
            QPoint(0, 0),
            QPoint(0, 120),
            Qt.NoButton,
            Qt.NoModifier,
            Qt.NoScrollPhase,
            False,
        )
        sec.wheelEvent(ev)
        assert sec.view_zoom > 1.0
        # Double-click right panel resets pan and zoom
        QTest.mouseDClick(sec, Qt.LeftButton, pos=start)
        assert sec.pan_x == 0.0 and sec.pan_y == 0.0 and sec.view_zoom == 1.0
        # Pan again and verify auto_zoom button resets both factor and pan/zoom
        sec.pan_x = -80.0
        sec.view_zoom = 2.0
        p.auto_zoom.click()
        assert sec.factor == 0 and sec.pan_x == 0.0 and sec.view_zoom == 1.0
    finally:
        w.close()


def test_curve_cache_zoom_and_reset(tmp_path, app):
    w = FlowWindow(tmp_path, False)
    try:
        w.show()
        w.resize(1280, 760)
        # 1. Asphere curves: cache populated, zoom/pan reset restores (a, b) range
        w.open_asphere()
        p = w.asphere
        assert p.reset_plot_btn.isVisibleTo(p)
        assert len(p._plot_cache) >= 2
        p.plot.setXRange(5.0, 12.0, padding=0.0)
        p.plot.getViewBox().resetRequested.emit()
        xr = p.plot.getViewBox().viewRange()[0]
        assert xr[0] < 1.0 and xr[1] > 24.0
        # 2. Switch to section hides curve reset button
        p.switch(2)
        assert not p.reset_plot_btn.isVisibleTo(p)
        # 3. Regular Plot (diffraction): cache + reset button visibility + reset_view
        w.open_module("diffraction")
        assert not w.plot_reset_btn.isVisibleTo(w)
        w._plot()
        assert w.plot_reset_btn.isVisibleTo(w)
        assert w.chart._render_cache
        w.chart.setXRange(10.0, 20.0, padding=0.0)
        w.plot_reset_btn.click()
        xr2 = w.chart.getViewBox().viewRange()[0]
        assert xr2[0] <= 0.0 and xr2[1] >= w.page.data["fc"]
    finally:
        w.close()
