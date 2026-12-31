"""Windows 剪贴板被短暂占用时做有限次重试。"""

import time
from PySide6.QtWidgets import QApplication, QToolTip
from PySide6.QtGui import QCursor


def copy_text(content: str) -> bool:
    """写入并核验复制结果，短暂占用时最多额外等待 60 ms。"""
    clipboard = QApplication.clipboard()
    for delay in (0, 0.01, 0.02, 0.03):
        if delay:
            time.sleep(delay)
        clipboard.setText(content)
        if clipboard.text() == content:
            return True
    QToolTip.showText(QCursor.pos(), "剪贴板被占用，请重新复制")
    return False
