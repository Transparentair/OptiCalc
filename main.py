from pathlib import Path
import sys, tempfile
from PySide6.QtCore import QStandardPaths, QTimer
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QIcon
from ui.main_window import Window


def main() -> int:
    """启动本地 GUI，--verify 用临时配置执行发布版自检。"""
    app = QApplication(sys.argv)
    app.setApplicationName("OptiCalc")
    app.setStyle("Fusion")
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
    win.show()
    if check:

        def verify():
            try:
                for k in win.editors:
                    win.open_module(k)
                    app.processEvents()
                    assert win.page.valid
                    if k in ("trig", "sag", "steepness", "diffraction"):
                        win._plot()
                        app.processEvents()
                        assert len(win.chart.listDataItems()) > 0
                    assert not win.grab().isNull()
                assert win.editors["camera"].data["fx"] == 100
                assert abs(win.editors["fabrication"].data["K"] - 11 / 48) < 1e-12
                assert win.editors["diffraction"].data["fNyq"] == 100
                assert abs(win.editors["steepness"].data["Cmax"] - 0.022) < 1e-12
                assert win.editors["airgap"].data["gMin"] == 5
                assert win.editors["wavefront"].data["wRefl"] > 2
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
                app.exit(2)

        QTimer.singleShot(350, verify)
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
