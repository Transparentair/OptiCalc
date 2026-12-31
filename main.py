from pathlib import Path
import sys, tempfile
from PySide6.QtCore import QStandardPaths, QTimer
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QIcon
from ui.flow import FlowWindow as Window
from ui.typography import ui_font


def main() -> int:
    """启动本地 GUI，--verify 用临时配置执行发布版自检。"""
    app = QApplication(sys.argv)
    app.setApplicationName("OptiCalc")
    app.setStyle("Fusion")
    app.setFont(ui_font())
    app.setWindowIcon(QIcon(str(Path(__file__).with_name("optical.ico"))))
    check = "--verify" in sys.argv
    if check:
        tmp = tempfile.TemporaryDirectory()
    win = Window(
        Path(
            tmp.name
            if check
            else QStandardPaths.writableLocation(QStandardPaths.AppLocalDataLocation)
        ),
        not check,
    )
    version = Path(__file__).with_name("VERSION").read_text(encoding="utf8").strip()
    win.setWindowTitle(f"OptiCalc {version}    /    光学计算器")
    win.show()
    if check:

        def verify():
            try:
                for k in win.editors:
                    win.open_module(k)
                    app.processEvents()
                    win.page.reset()
                    assert win.page.valid
                    assert not win.page.choice.isVisible()
                    assert not win.page.goal.isVisible()
                    if k in ("trig", "sag", "steepness", "diffraction"):
                        win._plot()
                        app.processEvents()
                        assert len(win.chart.listDataItems()) > 0
                    assert not win.grab().isNull()
                win.open_module("sag")
                win.open_asphere()
                assert win.asphere.data.shape == (101, 12)
                win.asphere.mode.setCurrentIndex(2)
                win.asphere.calculate()
                assert win.asphere.result.volume > 0
                assert win.asphere.window() is win
                win.asphere.switch(2)
                win.asphere.factor.setValue(5)
                assert not win.asphere.section.image().isNull()
                from core.zemax_paste import prescription
                from ui.asphere_export import double_chart
                from ui.asphere_batch import export_zip
                sample = "R=100\nD=50\nK=-1\nA4=0"
                assert prescription(sample)[1].D == 50
                assert double_chart(win.asphere.result,win.asphere.mode.currentText(),win.asphere.weights.currentText()).width()==2200
                assert export_zip(Path(tmp.name) / "batch.zip", [("s1", sample)], 0, -1, 0) == 1
                win.open_module("sag")
                win.page.clear()
                win.page._edit("D", "100")
                win.page._edit("z", "10")
                assert win.page.data["R"] == 130
                win.open_module("camera")
                win.page.task_buttons[1].click()
                win.page.options[11].click()
                assert win.page.main == "f"
                assert abs(win.page.data["f"] - 2000) < 1e-8
                assert win.editors["camera"].data["fx"] == 100
                assert abs(win.editors["fabrication"].data["K"] - 11 / 48) < 1e-12
                assert win.editors["diffraction"].data["fNyq"] == 100
                assert abs(win.editors["steepness"].data["Cmax"] - 0.022) < 1e-12
                assert win.editors["airgap"].data["gMin"] == 5
                assert win.editors["wavefront"].data["wRefl"] > 2
                win._go("镜片公差")
                assert win.key == "surface_spec"
                assert win.editors["surface_spec"].data["dh"] > 0
                assert win.editors["surface_spec"].data["rmsW"] > 0
                win.page.activate(2)
                win.page.change_model(1)
                assert "RMSi <" in win.page.value.raw
                win.page.reset()
                win._go("成像与衍射")
                assert win.key == "camera"
                assert win.editors["dof"].data["totalDOF"] > 0
                assert win.editors["dof"].data["sensorDist"] > win.editors["dof"].data["s"]
                win._go("基础换算")
                assert win.key == "length"
                win.toggle()
                app.processEvents()
                assert win.mini.isVisible()
                win.toggle()
                win._go("历史记录")
                win._go("首页")
                win._go("设置")
                win.close()
                app.exit(0)
            except Exception:
                import traceback
                traceback.print_exc()
                app.exit(2)

        QTimer.singleShot(350, verify)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
