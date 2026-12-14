"""在真实 Qt 窗口中截取使用手册插图，不写入用户配置。"""

import tempfile
from pathlib import Path
from ui.main_window import Window, QApplication

app = QApplication([])
app.setStyle("Fusion")
with tempfile.TemporaryDirectory() as tmp:
    w = Window(Path(tmp), False)
    w.show()
    for k in (
        "diffraction",
        "steepness",
        "lens_power",
        "fabrication",
        "sag",
        "camera",
        "trig",
        "triangle",
        "curve",
        "angle",
    ):
        w.open_module(k)
        if k == "trig":
            w._pref("dark", True)
            w._plot()
        if k == "triangle":
            w._pref("dark", False)
        app.processEvents()
        w.grab().save("docs/" + k + ".png")
    w.toggle()
    app.processEvents()
    w.mini.grab().save("docs/mini.png")
    w.toggle()
    w.close()
