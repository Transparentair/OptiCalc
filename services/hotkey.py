import ctypes, sys
from ctypes import wintypes
from PySide6.QtCore import QAbstractNativeEventFilter, QTimer


class Hotkey(QAbstractNativeEventFilter):
    def __init__(self, callback):
        super().__init__()
        self.callback = callback
        self.error = 0
        self.ident = 0

    def bind(self, sequence: str) -> bool:
        """注册 Windows 修饰键加字母、数字或功能键；失败保留原键。"""
        self.error = 87
        if sys.platform != "win32":
            return False
        parts = sequence.upper().split("+")
        name = parts.pop()
        keys = {
            **{x: ord(x) for x in "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"},
            **{"F" + str(i): 111 + i for i in range(1, 25)},
        }
        mods = {"CTRL": 2, "ALT": 1, "SHIFT": 4, "META": 8}
        if not parts or name not in keys or any(x not in mods for x in parts):
            return False
        n = 1972 if self.ident != 1972 else 1973
        user = ctypes.WinDLL("user32", use_last_error=True)
        if not user.RegisterHotKey(
            None, n, 16384 + sum(mods[x] for x in parts), keys[name]
        ):
            self.error = ctypes.get_last_error()
            return False
        self.error = 0
        self.release()
        self.ident = n
        return True

    def release(self) -> None:
        """注销本实例快捷键。"""
        if self.ident:
            ctypes.windll.user32.UnregisterHotKey(None, self.ident)
        self.ident = 0

    def nativeEventFilter(self, typ: bytes, message: int) -> tuple[bool, int]:
        """将系统热键消息转交 Qt 主线程。"""
        msg = wintypes.MSG.from_address(int(message))
        if msg.message == 786 and msg.wParam == self.ident:
            QTimer.singleShot(0, self.callback)
            return True, 0
        return False, 0
