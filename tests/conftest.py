from PySide6.QtWidgets import QApplication
from ui.main_window import Window
import pytest


@pytest.fixture(scope="session")
def app():
    app = QApplication.instance() or QApplication([])
    app.setStyle("Fusion")
    return app


@pytest.fixture
def win(tmp_path, app):
    w = Window(tmp_path, False)
    w.show()
    app.processEvents()
    yield w
    w.close()
    app.processEvents()
