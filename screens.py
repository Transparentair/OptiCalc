"""在真实 Qt 窗口中截取使用手册插图，不写入用户配置。"""

import tempfile
from pathlib import Path
from PySide6.QtWidgets import QApplication
from ui.flow import FlowWindow as Window
from ui.typography import ui_font

app = QApplication([])
app.setStyle("Fusion")
app.setFont(ui_font())
with tempfile.TemporaryDirectory() as tmp:
    w = Window(Path(tmp), False)
    w.resize(1200,780)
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
        w.page.reset()
        if k == "trig":
            w._pref("dark", True)
            w._plot()
        if k == "triangle":
            w._pref("dark", False)
        app.processEvents()
        w.grab().save("docs/" + k + ".png")
    w.mini.body.addWidget(w.page)
    w.page.show()
    app.processEvents()
    w.mini.grab().save("docs/mini.png")
    w.holder.addWidget(w.page)
    w.close()
