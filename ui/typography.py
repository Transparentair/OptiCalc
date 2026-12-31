"""Logical-pixel typography for the Windows desktop interface."""
from functools import lru_cache
from html import escape
import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QFont, QFontDatabase, QFontMetricsF
from PySide6.QtWidgets import QLabel


@lru_cache(maxsize=1)
def _body_face() -> str:
    available = set(QFontDatabase.families())
    return next(
        (f for f in ("Source Han Sans SC", "Noto Sans SC", "Microsoft YaHei UI") if f in available),
        "Microsoft YaHei",
    )


@lru_cache(maxsize=1)
def mono_face() -> str:
    available = set(QFontDatabase.families())
    return next(
        (f for f in ("JetBrains Mono", "Cascadia Mono", "Consolas") if f in available),
        _body_face(),
    )


@lru_cache(maxsize=1)
def faces():
    """Global typography strictly limited to at most 2 font families."""
    return _body_face(), mono_face()


def ui_font(px=14, weight=QFont.Normal):
    font = QFont(faces()[0])
    font.setPixelSize(px)
    font.setWeight(weight)
    font.setHintingPreference(QFont.PreferNoHinting)
    font.setStyleStrategy(QFont.PreferAntialias)
    return font


def mono_font(px=15, weight=QFont.Normal):
    """Tabular monospace numerals with explicit CJK UI fallback (never SimSun)."""
    font = QFont()
    font.setFamilies([mono_face(), faces()[0]])
    font.setPixelSize(px)
    font.setWeight(weight)
    font.setHintingPreference(QFont.PreferNoHinting)
    font.setStyleStrategy(QFont.PreferAntialias)
    return font


class Reading(QLabel):
    """Keep raw numbers for copy operations. Typeset only the visible readout."""
    def __init__(self):
        super().__init__(objectName="reading")
        self.raw = ""
        self.setTextFormat(Qt.RichText)
        self.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.setMinimumHeight(38)

    def setText(self, text):
        self.raw = text
        self.setAccessibleName(text)
        self.setToolTip(text)
        self.render_value()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.render_value()

    def render_value(self):
        callout = self.raw.startswith(("3/", "N="))
        if callout:
            value, unit = self.raw, ""
        else:
            value, _, unit = self.raw.partition(" ")
        if not value or re.search(r"[一-鿿]", self.raw):
            super().setText(f'<span style="font-size:19px;font-weight:500">{escape(self.raw)}</span>')
            return
        number = faces()[1]
        value = re.sub(r"([°′])(?=\d)", r"\1 ", value)
        unit = re.sub(r"([a-zA-Zμ])([⁻²³])", r"\1 \2", unit)
        # Qt reports device-independent dimensions. Never multiply by screen DPI.
        width = self.contentsRect().width()
        size = 26
        min_size = 14 if callout else 16
        while True:
            f = QFont(number)
            f.setWeight(QFont.DemiBold)
            f.setPixelSize(size)
            length = QFontMetricsF(f).horizontalAdvance(value)
            f.setPixelSize(max(14, size-7))
            length += QFontMetricsF(f).horizontalAdvance(unit) + 14
            if length <= width or size <= min_size:
                break
            size -= 1
        formatted = (f'<span style="font-family:{number};font-size:{size}px;'
                     f'font-weight:600">{escape(value)}</span>')
        if unit:
            gap = "<br>" if length > width else "&nbsp;&nbsp;"
            formatted += (gap + f'<span style="font-family:{number};font-size:{max(14,size-7)}px;'
                          f'font-weight:400">{escape(unit)}</span>')
        if self.text() != formatted:
            super().setText(formatted)
