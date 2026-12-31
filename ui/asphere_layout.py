"""Meridional Y–Z sections of the surface and its fitted sphere with smooth pan/zoom."""

import math
import numpy as np
from PySide6.QtCore import Qt, QRectF, QPointF, Signal
from PySide6.QtGui import QPainter, QPen, QColor, QImage, QPainterPath, QFont
from PySide6.QtWidgets import QWidget
from ui.tokens import palette


class SectionView(QWidget):
    inspected = Signal(str)

    def __init__(self, parent):
        super().__init__(parent)
        self.fit = None
        self.dark = False
        self.factor = 0.0
        self.probe = None
        self.locked = False
        # Interactive viewport state (applies only to right magnified panel).
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.view_zoom = 1.0
        self._drag_origin = None
        self._drag_start_pan = (0.0, 0.0)
        self._dragging = False
        self._path_cache = {}
        self.setMouseTracking(True)
        self.setCursor(Qt.CrossCursor)
        self.setMinimumHeight(225)

    def set_fit(self, fit):
        self.inspected.emit("")
        self.locked = False
        self.probe = None
        self.fit = fit
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.view_zoom = 1.0
        self._path_cache.clear()
        self.data = fit.rows(np.linspace(fit.a, fit.b, 2001))
        self.update()

    def reset_view(self):
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.view_zoom = 1.0
        self.update()

    def magnify(self, value):
        self.factor = value
        self.pan_x = 0.0
        self.pan_y = 0.0
        self.view_zoom = 1.0
        self._path_cache.clear()
        self.update()

    def _metrics(self, w: float, h: float):
        f = self.fit
        low = min(0.0, self.data[:, [1, 10]].min())
        high = max(0.0, self.data[:, [1, 10]].max())
        mid = (low + high) / 2
        span = high - low
        cy = (h + 15) / 2
        scale = min((h - 105) / (2 * f.b), (w / 2 - 78) / span if span else np.inf)
        auto_zoom = max(1.0, (w / 2 - 78) / (scale * span)) if span else 1.0
        zoom = self.factor or auto_zoom
        return low, high, mid, span, cy, scale, zoom

    def _panel_y(self, pos) -> float:
        if self.fit is None or not hasattr(self, "geometry_y"):
            return math.nan
        cy, scale = self.geometry_y
        if pos.x() >= self.width() / 2:
            return (cy + self.pan_y - pos.y()) / (scale * self.view_zoom)
        return (cy - pos.y()) / scale

    def _build_paths(self, mid: float, sx: float, sy: float):
        key = (id(self.fit), round(mid, 12), round(sx, 12), round(sy, 12))
        cached = self._path_cache.get(key)
        if cached is not None:
            return cached
        # Keep cache bounded across rapid wheel zoom ticks.
        if len(self._path_cache) > 48:
            self._path_cache.clear()
        paths = {}
        for col in (1, 10):
            path = QPainterPath()
            for sign in (1, -1):
                ys = -sign * sy * self.data[:, 0]
                xs = (self.data[:, col] - mid) * sx
                if len(xs):
                    path.moveTo(xs[0], ys[0])
                    for x, y in zip(xs[1:], ys[1:]):
                        path.lineTo(x, y)
            paths[col] = path
        self._path_cache[key] = paths
        return paths

    def set_probe_y(self, y: float | None) -> None:
        if self.fit is None or y is None or not self.fit.a <= abs(y) <= self.fit.b:
            self.probe = None
            self.locked = False
            self.update()
            return
        row = self.fit.rows([abs(y)])[0]
        self.probe = (y, row)
        self.locked = True
        self.update()

    def inspect(self, pos):
        if self.fit is None or not hasattr(self, "geometry_y"):
            return
        y = self._panel_y(pos)
        if not math.isfinite(y) or not self.fit.a <= abs(y) <= self.fit.b:
            self.probe = None
            self.inspected.emit("")
        else:
            row = self.fit.rows([abs(y)])[0]
            self.probe = (y, row)
            state = "已固定" if self.locked else "点击固定"
            self.inspected.emit(
                f"Y {y:.8g} mm    非球面 {row[1]:.9g} mm    拟合球 {row[10]:.9g} mm    偏离 {row[11] * 1000:.9g} µm    {state}"
            )
        self.update()

    def mouseMoveEvent(self, event):
        if self._drag_origin is not None:
            delta = event.position() - self._drag_origin
            if not self._dragging and (abs(delta.x()) >= 4 or abs(delta.y()) >= 4):
                self._dragging = True
                self.setCursor(Qt.ClosedHandCursor)
            if self._dragging:
                self.pan_x = self._drag_start_pan[0] + delta.x()
                self.pan_y = self._drag_start_pan[1] + delta.y()
                self.update()
                return
        if not self.locked:
            self.inspect(event.position())

    def mousePressEvent(self, event):
        if event.button() == Qt.LeftButton:
            if event.position().x() >= self.width() / 2:
                self._drag_origin = event.position()
                self._drag_start_pan = (self.pan_x, self.pan_y)
                self._dragging = False
            else:
                self.locked = not self.locked
                self.inspect(event.position())
                if self.probe is None:
                    self.locked = False

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.LeftButton and self._drag_origin is not None:
            was_drag = self._dragging
            self._drag_origin = None
            self._dragging = False
            self.setCursor(Qt.CrossCursor)
            if not was_drag:
                self.locked = not self.locked
                self.inspect(event.position())
                if self.probe is None:
                    self.locked = False

    def mouseDoubleClickEvent(self, event):
        if event.button() == Qt.LeftButton and event.position().x() >= self.width() / 2:
            self.reset_view()

    def wheelEvent(self, event):
        if self.fit is None or not hasattr(self, "geometry_y"):
            return super().wheelEvent(event)
        pos = event.position()
        if pos.x() < self.width() / 2:
            return super().wheelEvent(event)
        delta_y = event.angleDelta().y()
        if not delta_y:
            return
        step = 1.15 if delta_y > 0 else 1.0 / 1.15
        old_vz = self.view_zoom
        new_vz = max(0.25, min(50.0, old_vz * step))
        if new_vz == old_vz:
            return
        cx = self.width() * 0.75
        cy = self.geometry_y[0]
        dx = (pos.x() - cx - self.pan_x) / old_vz
        dy = (pos.y() - cy - self.pan_y) / old_vz
        self.view_zoom = new_vz
        self.pan_x = pos.x() - cx - dx * new_vz
        self.pan_y = pos.y() - cy - dy * new_vz
        self.update()
        event.accept()

    def leaveEvent(self, event):
        if not self.locked and not self._dragging:
            self.probe = None
            self.inspected.emit("")
            self.update()

    def paintEvent(self, event):
        if self.fit is None:
            return
        painter = QPainter(self)
        try:
            self.render_section(painter, self.width(), self.height(), self.dark, True)
        finally:
            painter.end()

    def image(self):
        pic = QImage(2200, 1300, QImage.Format_RGB32)
        p = QPainter(pic)
        try:
            p.scale(2, 2)
            self.render_section(p, 1100, 650, False, False)
        finally:
            p.end()
        return pic

    def render_section(self, p, w, h, dark, screen=False):
        t = palette(dark)
        f = self.fit
        p.fillRect(0, 0, w, h, QColor(t["surface"]))
        p.setRenderHint(QPainter.Antialiasing)

        def pen(color, width=1, style=Qt.SolidLine):
            p.setPen(QPen(QColor(t[color]), width, style))

        def line(x1, y1, x2, y2, color="border", style=Qt.SolidLine):
            pen(color, 1, style)
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        def text(x, y, width, value, color="ink", size=12):
            font = QFont("Microsoft YaHei")
            font.setPixelSize(size)
            p.setFont(font)
            pen(color)
            p.drawText(QRectF(x, y, width, 21), Qt.AlignCenter, value)

        text(0, 2, w / 2, "━━  非球面", "primary", 14)
        text(w / 2, 2, w / 2, "┄┄  最佳拟合球面（含偏移）", "accent", 14)
        line(w / 2, 28, w / 2, h - 30)
        low, high, mid, span, cy, scale, zoom = self._metrics(w, h)
        if screen:
            self.geometry_y = cy, scale
        cropped = zoom * scale * span * (self.view_zoom if screen else 1.0) > w / 2 - 12
        for n, ratio in enumerate([1.0, zoom]):
            x0 = n * w / 2
            cx = x0 + w / 4
            vz = self.view_zoom if (screen and n == 1) else 1.0
            px = self.pan_x if (screen and n == 1) else 0.0
            py = self.pan_y if (screen and n == 1) else 0.0
            sx = scale * ratio * vz
            sy = scale * vz
            ox = cx + px
            oy = cy + py

            if not n:
                subtitle = "等比例  Y : Z = 1 : 1"
            else:
                subtitle = f"轴向倍率  ×{ratio:.5g}"
                if vz != 1.0:
                    subtitle += f"  ·  视图 ×{vz:.3g}"
                if cropped or px != 0.0 or py != 0.0:
                    subtitle += "  ·  拖动平移 / 滚轮缩放"
            text(x0, 26, w / 2, subtitle, "ink_muted")

            line(x0 + 14, oy if 49 <= oy <= h - 31 else cy, x0 + w / 2 - 19, oy if 49 <= oy <= h - 31 else cy, "ink_subtle", Qt.DashDotLine)
            text(x0 + w / 2 - 38, (oy if 60 <= oy <= h - 31 else cy) - 21, 36, "+Z", "ink_muted")
            text(x0 + 3, 49, 38, "+Y", "ink_muted")
            p.save()
            p.setClipRect(QRectF(x0 + 3, 48, w / 2 - 6, h - 77))
            z_zero_x = ox + (0.0 - mid) * sx
            line(z_zero_x, 49, z_zero_x, h - 31, "border_strong", Qt.DotLine)
            paths = self._build_paths(mid, sx, sy)
            p.save()
            p.translate(ox, oy)
            for col, color, style in [
                (1, "primary", Qt.SolidLine),
                (10, "accent", Qt.DashLine),
            ]:
                pen(color, 2.2, style)
                p.drawPath(paths[col])
                if f.a == 0:
                    p.setBrush(QColor(t[color]))
                    p.drawEllipse(QPointF((self.data[0, col] - mid) * sx, 0.0), 2.5, 2.5)
                    p.setBrush(Qt.NoBrush)
            p.restore()
            if screen and self.probe is not None:
                y, row = self.probe
                yy = oy - y * sy
                line(x0 + 6, yy, x0 + w / 2 - 6, yy, "ink_subtle", Qt.DashLine)
                for col, color in [(1, "primary"), (10, "accent")]:
                    pen(color, 2)
                    p.setBrush(QColor(t["surface"]))
                    p.drawEllipse(QPointF(ox + (row[col] - mid) * sx, yy), 4, 4)
            p.restore()
        radius = f"{f.radius:.9g} mm" if math.isfinite(f.radius) else "∞"
        text(
            0,
            h - 26,
            w,
            f"半径 {f.a:.7g} – {f.b:.7g} mm     ·     顶点偏移 {f.h * 1000:.8g} µm     ·     最佳拟合球面半径 {radius}",
            "ink_muted",
        )
