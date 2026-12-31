"""Render both plots at fixed resolution, independent of window size or zoom."""

import math
import numpy as np
from PySide6.QtCore import Qt, QRectF
from PySide6.QtGui import QImage, QPainter, QPainterPath, QPen, QColor, QFont

RADIAL_AXIS = "半口径方向（+Y）/ mm"

def double_chart(fit, mode, weight):
    image = QImage(2200, 1500, QImage.Format_RGB32)
    image.fill(Qt.white)
    p = QPainter(image)
    p.setRenderHint(QPainter.Antialiasing)

    def text(x, y, w, h, value, size=26, color="#304563", align=Qt.AlignLeft):
        font = QFont("Microsoft YaHei")
        font.setPixelSize(size)
        p.setFont(font)
        p.setPen(QColor(color))
        p.drawText(QRectF(x, y, w, h), align | Qt.AlignVCenter, value)

    def line(x, y, u, v, color="#DCE4EF", width=2):
        p.setPen(QPen(QColor(color), width))
        p.drawLine(int(x), int(y), int(u), int(v))

    try:
        s = fit.surface
        text(90, 30, 2000, 68, "偶次非球面矢高与最佳拟合球面偏离", 46, "#142841")
        base_r = f"{s.R:.11g} mm" if math.isfinite(s.R) else "∞"
        fit_r = f"{fit.radius:.12g} mm" if math.isfinite(fit.radius) else "∞"
        text(
            90,
            105,
            2070,
            46,
            f"R = {base_r}      D = {s.D:.11g} mm      K = {s.K:.11g}       {mode}      {weight}",
            28,
        )
        direction = (
            ("     空气侧 +Z" if fit.side > 0 else "     空气侧 −Z")
            if fit.mode == 2
            else ""
        )
        text(
            90,
            155,
            2030,
            44,
            f"最佳拟合球面半径  {fit_r}       顶点偏移  {fit.h * 1000:.10g} µm       分析半径  {fit.a:g} – {fit.b:g} mm"
            + direction,
        )
        r = np.linspace(fit.a, fit.b, 5001)
        data = fit.rows(r)
        for top, title, values, color in [
            (290, "矢高  / mm", data[:, 1], "#1D4ED8"),
            (
                890,
                "相对最佳拟合球面的偏离  / µm    （含顶点偏移）",
                data[:, 11] * 1000,
                "#087F75",
            ),
        ]:
            text(90, top - 75, 2000, 52, title, 32, color)
            low, high = values.min(), values.max()
            pad = (high - low) * 0.08 or max(abs(low) * 0.05, 1e-6)
            low -= pad
            high += pad
            for i in range(11):
                x = 265 + i * 181
                line(x, top, x, top + 450)
                text(
                    x - 110,
                    top + 459,
                    220,
                    40,
                    f"{r[i * 500]:.8g}",
                    23,
                    align=Qt.AlignHCenter,
                )
            target = (high - low) / 6
            scale = 10.0 ** np.floor(np.log10(target))
            step = next(v * scale for v in (1, 2, 2.5, 5, 10) if v * scale >= target)
            for i in range(int(np.ceil(low / step)), int(np.floor(high / step)) + 1):
                y = top + 450 * (high - i * step) / (high - low)
                line(265, y, 2075, y)
                text(
                    10,
                    y - 22,
                    232,
                    44,
                    f"{i * step:.8g}",
                    23,
                    align=Qt.AlignRight,
                )
            if low <= 0 <= high:
                y = top + 450 * high / (high - low)
                line(265, y, 2075, y, "#90A5BD", 3)
            path = QPainterPath()
            for i, v in enumerate(values):
                (path.lineTo if i else path.moveTo)(
                    265 + 1810 * i / (len(r) - 1), top + 450 * (high - v) / (high - low)
                )
            p.setPen(QPen(QColor(color), 5))
            p.drawPath(path)
        text(265, 1404, 1810, 52, RADIAL_AXIS, 28, align=Qt.AlignHCenter)
        text(90, 1404, 170, 52, "OptiCalc", 25)
    finally:
        p.end()
    return image
