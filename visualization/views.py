"""归一化工程示意与按真实坐标绘制的函数曲线。"""

import math as m
import numpy as np
import pyqtgraph as pg
from PySide6.QtWidgets import QWidget
from PySide6.QtGui import QPainter, QPen, QColor, QPolygonF
from PySide6.QtCore import Qt, QPointF, QRectF
from core.units import L
from ui.typography import ui_font
from core.fabrication import edge_geometry

BLUE = "#3688de"
TEAL = "#0ca79c"
GOLD = "#dc8a28"


class Sketch(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(215)
        self.key = ""
        self.data = {}
        self.dark = False

    def paintEvent(self, event: object) -> None:
        """重绘当前截面。图中长度仅示意，数值以内部单位标注。"""
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        scale = min(self.width() / 360, self.height() / 250)
        p.translate((self.width() - 360 * scale) / 2, (self.height() - 250 * scale) / 2)
        p.scale(scale, scale)
        ink = "#cedcec" if self.dark else "#364f69"
        grid = "#33475a" if self.dark else "#edf2f8"

        def line(x, y, X, Y, c=BLUE, w=2, dash=False):
            p.setPen(QPen(QColor(c), w, Qt.DashLine if dash else Qt.SolidLine))
            p.drawLine(QPointF(x, y), QPointF(X, Y))

        def txt(x, y, s, c=ink):
            p.setPen(QColor(c))
            p.setFont(ui_font(14))
            p.drawText(QRectF(x - 100, y - 12, 200, 24), Qt.AlignCenter, str(s))

        def dot(x, y, c=BLUE):
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(c))
            p.drawEllipse(QPointF(x, y), 4, 4)
            p.setBrush(Qt.NoBrush)

        for x in range(0, 361, 20):
            line(x, 5, x, 245, grid, 1)
        for y in range(5, 246, 20):
            line(0, y, 360, y, grid, 1)
        d, k = self.data, self.key
        if not d:
            txt(180, 125, "待输入有效参数")
        elif k == "steepness":
            u = d["u"]

            def cap(t):
                return 96 + 74 * u * t * t / (1 + m.sqrt(max(0, 1 - (t * u) ** 2)))

            for i in range(-50, 50):
                line(
                    cap(i / 50),
                    105 + 74 * i / 50,
                    cap((i + 1) / 50),
                    105 + 74 * (i + 1) / 50,
                )
            x = cap(1)
            line(35, 105, 325, 105, ink, 1, True)
            line(x, 31, x + 125, 31, ink, 1, True)
            line(x, 31, x + 125 * m.sqrt(1 - u * u), 31 + 125 * u, TEAL)
            dot(x, 31, GOLD)
            txt(268, 81, f"θ = {d['theta']:.2f}°")
            txt(244, 148, f"|R|min = {d['Rmin']:.5g} mm")
            for a, b, color in [
                (0, 0.55, TEAL),
                (0.55, 0.7, GOLD),
                (0.7, 1, "#df5151"),
            ]:
                line(30 + 300 * a, 205, 30 + 300 * b, 205, color, 7)
            line(30 + 300 * u, 193, 30 + 300 * u, 216, ink, 3)
            for a in (0, 0.55, 0.7, 1):
                txt(30 + 300 * a, 231, a)
        elif k in ("lens_power", "doublet"):
            single = k == "lens_power"
            line(12, 120, 348, 120, ink, 1, True)
            gap = d["CT"] if single else d["d"]
            back = d["BFL"]
            length = max(gap, abs(back) if m.isfinite(back) else 0, 1e-12)
            # 厚度与焦距差异大时放大元件，保留焦点方向。
            span = (45 if single else 92) + 40 * gap / length if gap else 0
            x1 = 188 - span / 2 if back < 0 else 96
            x2 = x1 + span
            if single:
                power = max(abs(d["phi1"]), abs(d["phi2"]), 1e-30)
                a, b = 16 * d["phi1"] / power, -16 * d["phi2"] / power
                for i in range(-30, 30):
                    for x, c in ((x1, a), (x2, b)):
                        line(
                            x + c * (i / 30) ** 2,
                            120 + 2 * i,
                            x + c * ((i + 1) / 30) ** 2,
                            122 + 2 * i,
                        )
                for y in (60, 180):
                    line(x1 + a, y, x2 + b, y)
                for x, h, name, y in [(x1, d["H1"], "H", 33), (x2, d["H2"], "H′", 207)]:
                    if h is not None:
                        pos = x + max(-55, min(55, span * h / gap)) if gap else x
                        line(pos, 48, pos, 192, TEAL, 1.5, True)
                        txt(pos, y, name, TEAL)
                txt(
                    278,
                    28,
                    "无焦"
                    if not m.isfinite(back)
                    else "发散"
                    if d["f"] < 0
                    else "会聚",
                )
            else:
                for x in (x1, x2):
                    line(x, 51, x, 186, TEAL, 3)
                line(x1, 38, x2, 38, ink, 1)
                txt((x1 + x2) / 2, 19, f"d = {gap:.4g} mm")
                txt(x1, 202, "组 1")
                txt(x2, 202, "组 2")
            if m.isfinite(back):
                focus = x2 + (324 - x2 if back >= 0 else x2 - 34) * back / length
                line(x2, 148, focus, 148, GOLD, 2, back < 0)
                dot(focus, 120, GOLD)
                txt(focus, 96, "F′", GOLD)
            txt(
                180,
                232,
                f"BFL = {back:.5g} mm" if m.isfinite(back) else "无焦 · F′ 在无穷远",
            )
        elif k == "airgap":
            width = max(0, d["za"]) - min(0, d["zb"])
            scale = 235 / (width + d["t0"] + abs(d["za"]) + abs(d["zb"]))
            origin = 180 - scale * (d["t0"] + min(0, d["za"]) + max(0, d["zb"])) / 2

            def face(side, t):
                q = d["D"] / 2 / d["R" + side]
                z = d["D"] / 2 * t * t * q / (1 + m.sqrt(max(0, 1 - (t * q) ** 2)))
                return origin + scale * (z + (d["t0"] if side == "b" else 0))

            for side, color in (("a", BLUE), ("b", TEAL)):
                for i in range(-40, 40):
                    line(
                        face(side, i / 40),
                        120 + i * 2,
                        face(side, (i + 1) / 40),
                        122 + i * 2,
                        color,
                    )
            for t, name in [(0, "t₀"), (-1, "gEdge")]:
                y = 120 + 80 * t
                line(face("a", t), y, face("b", t), y, ink, 1, True)
                txt(180, y - 18, f"{name} = {d['t0' if not t else 'gEdge']:.4g} mm")
            for sign in (-1, 1):
                t = sign * d["ds"] / d["D"]
                y = 120 + 80 * t
                line(face("a", t), y, face("b", t), y, GOLD, 3)
                for side in ("a", "b"):
                    dot(face(side, t), y, GOLD)
            txt(180, 228, f"ds = {d['ds']:.4g}   隔圈 {d['hSpacer']:.4g} mm", GOLD)
        elif k == "achromat":
            peak = max(abs(d["phi1"]), abs(d["phi2"]))
            line(180, 34, 180, 194, ink, 1, True)
            for i, (value, color) in enumerate(
                [(d["phi1"], BLUE), (d["phi2"], TEAL), (1 / d["f"], GOLD)]
            ):
                y = 56 + i * 62
                line(180, y, 180 + 138 * value / peak, y, color, 10)
                txt(180, y - 23, f"{('φ₁', 'φ₂', '合计')[i]}  {value:+.5g} mm⁻¹")
            txt(180, 225, f"ΔV = {d['dV']:.4g}    放大 {d['powerRatio']:.3g} 倍")
        elif k == "diffraction":
            q = d["Q"]
            pitch = 165 / max(3, 2.44 * q)
            radius = 1.22 * q * pitch
            p.setPen(QPen(QColor(BLUE), 2))
            p.setBrush(QColor(54, 136, 222, 52))
            p.drawEllipse(QPointF(180, 111), radius, radius)
            p.setBrush(Qt.NoBrush)
            for i in (-1.5, -0.5, 0.5, 1.5):
                h = 1.5 * pitch
                line(180 + i * pitch, 111 - h, 180 + i * pitch, 111 + h, ink, 1)
                line(180 - h, 111 + i * pitch, 180 + h, 111 + i * pitch, ink, 1)
            state = (
                "Nyquist 匹配" if m.isclose(q, 2) else "过采样" if q > 2 else "欠采样"
            )
            txt(180, 211, f"艾里斑直径 = {2.44 * q:.4g} 像元")
            txt(180, 233, f"Q = {q:.4g}  ·  {state}", TEAL if q >= 2 else GOLD)
        elif k == "plate":
            i, r = (m.radians(d[key]) for key in ("theta1", "theta2"))
            half = min(55, 40 / max(0.01, m.tan(r)))
            x, y = 180 - half, 120 - half * m.tan(r)
            X, Y = 360 - x, 240 - y
            for a in (x, X):
                line(a, 24, a, 210, TEAL, 3)
            line(25, y, 335, y, ink, 1, True)
            txt(58, y - 15, "法线")
            dx, dy = 65 * m.cos(i), 65 * m.sin(i)
            line(x - dx, y - dy, x, y)
            line(x, y, X, Y)
            line(X, Y, X + dx, Y + dy)
            offset = 2 * half * m.sin(i - r) / m.cos(r)
            a, b = X - offset * m.sin(i), Y + offset * m.cos(i)
            line(x, y, a, b, ink, 1, True)
            line(a, b, X, Y, GOLD, 3)
            txt(180, 41, f"n = {d['n']:.4g}")
            txt(180, 227, f"Δy {d['dy']:.4g}    Δz {d['dz']:.4g} mm")
        elif k == "wavefront":
            count = d["N"]
            bow = min(68, 14 * count)
            line(44, 38, 316, 38, TEAL, 3)
            txt(180, 18, "参考平晶")
            for j in range(80):
                t = (j - 40) / 40

                def profile(u):
                    return bow * (1 - u * u)

                x = 44 + 3.4 * j
                for base in [49 + i * 14 for i in range(5)] + [128]:
                    line(
                        x,
                        base + profile(t),
                        x + 3.4,
                        base + profile(t + 0.025),
                        BLUE if base == 128 else GOLD,
                        3 if base == 128 else 1.5,
                    )
            txt(
                180,
                207,
                f"被检面 · N = {count:.4g}"
                + ("（压缩示意）" if count > 68 / 14 else ""),
            )
            txt(180, 230, f"透射 {d['wTrans']:.3g} λ    反射 {d['wRefl']:.3g} λ")
        elif k == "fabrication":
            # 真实截面采样，横纵方向分别缩放，虚线标记通光边缘。
            D = d["D"]
            front = min(0, d["z1"])
            back = d["CT"] + max(0, d["z2"])

            def point(side, fraction):
                z = edge_geometry(d["R" + str(side)], abs(fraction) * D)["z"]
                x = z if side == 1 else d["CT"] + z
                return QPointF(
                    102 + 156 * ((x - front) / (back - front)), 112 + fraction * 75
                )

            one = [point(1, t / 80) for t in range(-80, 81)]
            two = [point(2, t / 80) for t in range(-80, 81)]
            p.setBrush(QColor(50, 139, 222, 37))
            p.setPen(QPen(QColor(BLUE), 1.8))
            p.drawPolygon(QPolygonF(one + two[::-1]))
            p.setBrush(Qt.NoBrush)
            line(53, 112, 307, 112, ink, 1, True)
            for sign in (-1, 1):
                y = 112 + sign * 75 * d["CA"] / D
                line(78, y, 282, y, TEAL, 1, True)
                for i in (1, 2):
                    pt = point(i, sign * d["d" + str(i)] / D)
                    x = 65 if i == 1 else 295
                    line(x, pt.y(), pt.x(), pt.y(), GOLD, 1.7)
                    dot(pt.x(), pt.y(), GOLD)
            txt(48, 84, "d₁", GOLD)
            txt(312, 84, "d₂", GOLD)
            txt(51, 157, "R₁", BLUE)
            txt(309, 157, "R₂", BLUE)
            txt(180, 17, f"边缘厚度  {d['ET']:.5g} mm")
            txt(180, 96, f"CT  {d['CT']:.5g}", ink)
            txt(180, 206, f"定心系数 K = {d['K']:.5g}", ink)
            txt(90, 232, f"前缘角  {d['angle1']:.4g}°", TEAL)
            txt(270, 232, f"后缘角  {d['angle2']:.4g}°", TEAL)
        elif k in ("angle", "trig"):
            a = d.get("A", d.get("°"))
            q = m.radians(m.remainder(a, 360))
            X, Y = 180 + 91 * m.cos(q), 125 - 91 * m.sin(q)
            line(42, 125, 318, 125, ink, 1)
            line(180, 18, 180, 232, ink, 1)
            p.setPen(QPen(QColor(BLUE), 1.6))
            p.drawEllipse(QPointF(180, 125), 91, 91)
            p.setPen(QPen(QColor(GOLD), 2))
            p.drawArc(QRectF(150, 95, 60, 60), 0, int(m.fmod(a, 360) * 16))
            line(X, Y, X, 125, TEAL, 2, True)
            line(180, 125, X, 125, TEAL)
            line(180, 125, X, Y)
            dot(X, Y)
            txt(302, 20, f"{a:.5g}°", GOLD)
            txt(328, 125, "X")
            txt(195, 17, "Y")
            txt(55, 228, "r = 1")
        elif k == "triangle":
            f = min(245 / max(1e-300, d["a"]), 155 / max(1e-300, abs(d["b"])))
            x, y = 50 + f * d["a"], 200 - f * abs(d["b"])
            if d["b"] < 0:
                p.translate(0, 250)
                p.scale(1, -1)
            line(50, 200, x, 200)
            line(x, 200, x, y, TEAL)
            line(50, 200, x, y)
            line(x - 10, 200, x - 10, 190, ink, 1)
            line(x - 10, 190, x, 190, ink, 1)
            if d["b"] < 0:
                p.scale(1, -1)
                p.translate(0, -250)
                txt((50 + x) / 2, 30, f"a = {d['a']:.5g}")
                txt(x + 25, 150 - y / 2, "b")
                txt((50 + x) / 2 - 10, 165 - y / 2, f"h = {d['h']:.4g}")
                txt(75, 65, "α", GOLD)
                txt(x - 13, 224 - y, "β", GOLD)
                p.end()
                return
            txt((50 + x) / 2, 221, f"a = {d['a']:.5g}")
            txt(x + 27, (200 + y) / 2, "b")
            txt((50 + x) / 2 - 20, (200 + y) / 2 - 16, f"h = {d['h']:.4g}")
            txt(77, 186, "α", GOLD)
            txt(x - 13, y + 28, "β", GOLD)
        elif k in ("curve", "sag"):
            R = d["R"]
            s = 1 if R > 0 else -1
            v = 180 - 100 * s if m.isfinite(R) else 180
            line(10, 125, 347, 125, ink, 1, True)
            txt(329, 143, "+Z →")
            if m.isinf(R):
                line(v, 25, v, 225)
                txt(237, 62, "平面  R = ∞")
            else:
                theta = d.get("normal", 35)
                t = m.radians(min(90, max(16, theta)))
                radius = min(205, 95 / m.sin(t))
                center = v + s * radius
                x = center - s * radius * m.cos(t)
                y = 125 - radius * m.sin(t)
                p.setPen(QPen(QColor(BLUE), 3))
                p.drawPolyline(
                    QPolygonF(
                        [
                            QPointF(
                                center - s * radius * m.cos(q), 125 - radius * m.sin(q)
                            )
                            for q in np.linspace(-t, t, 100)
                        ]
                    )
                )
                line(center, 125, x, y, TEAL)
                dot(center, 125, TEAL)
                txt(center, 107, "O")
                txt(center, 163, "曲率中心")
                txt((center + x) / 2 + 14 * s, (125 + y) / 2 - 15, "R", TEAL)
                if k == "sag" and d["r"] > 0:
                    line(x, y, x, 125, GOLD, 1.6, True)
                    line(v, y, v, 125, ink, 1, True)
                    line(v, y, x, y, GOLD)
                    txt((x + v) / 2, y - 13, "z", GOLD)
                    txt(x - 12 * s, (y + 125) / 2, "r", GOLD)
                    txt(180, 231, f"边缘法线角  {theta:.5g}°")
                txt(180, 195, "R > 0" if s > 0 else "R < 0", TEAL)
            dot(v, 125)
            txt(v - 23 * s, 145, "顶点 V")
        elif k == "length":
            for i, (u, r) in enumerate(L.items()):
                y = 30 + i * 37
                a = abs(d["mm"])
                n = (m.log10(a) - m.log10(r)) if a else 0
                txt(30, y, u)
                line(
                    172,
                    y,
                    172 + max(-100, min(100, n * 11)),
                    y,
                    BLUE if n >= 0 else TEAL,
                    8,
                )
                txt(318, y, f"{n:.2f}" if a else "—")
            line(172, 13, 172, 234, ink, 1)
        else:
            line(10, 125, 350, 125, ink, 1, True)
            if k == "camera":
                h = 30 + min(58, d["H"] * 1.7)
                line(32, 125 - h, 32, 125 + h, TEAL, 4)
                line(32, 125 - h, 309, 125 + h * 0.46)
                line(32, 125 + h, 309, 125 - h * 0.46)
                line(309, 125 - h * 0.46, 309, 125 + h * 0.46, GOLD, 4)
                line(222, 61, 222, 189, TEAL, 3)
                txt(220, 43, "薄透镜")
                txt(307, 196, "探测器")
                txt(54, 19, "目标面")
                txt(150, 229, f"水平全视场  {d['H']:.5g}°")
            else:
                h = 27 + min(64, 160 / d["N"])
                line(54, 125 - h, 54, 125 + h, TEAL, 4)
                line(54, 125 - h, 308, 125)
                line(54, 125 + h, 308, 125)
                dot(308, 125)
                txt(28, 103, "D")
                txt(307, 102, "F′")
                txt(74, 16, "入瞳")
                line(54, 220, 308, 220, GOLD, 1.5)
                txt(180, 234, f"f = {d['f']:.5g} mm")
        p.end()


class Plot(pg.PlotWidget):
    def __init__(self):
        super().__init__(background=None)
        self.setMinimumHeight(220)
        self.setMenuEnabled(False)
        self.showGrid(x=True, y=True, alpha=0.18)

    def render_values(self, key: str, d: dict, dark: bool) -> None:
        """绘制当前模块的函数曲线。"""
        self.clear()
        self.setBackground("#1e2b3a" if dark else "#ffffff")
        for axis in ("bottom", "left"):
            self.getAxis(axis).setTickFont(ui_font(13))
            self.getAxis(axis).label.setFont(ui_font(14))
        self.getAxis("bottom").setPen("#7189a0")
        self.getAxis("left").setPen("#7189a0")
        for axis in ["left", "bottom"]:
            self.getAxis(axis).setTextPen("#bdcfdf" if dark else "#48647d")
        if not d:
            return
        if key == "steepness":
            x = np.linspace(0.05, 1, 501)
            self.plot(x, d["r"] / x, pen=pg.mkPen(BLUE, width=2))
            if d["u"]:
                self.plot([d["u"]], [d["Rmin"]], symbol="o", symbolBrush=GOLD)
            self.setLabel(
                "bottom", "陡度比 u" if d["u"] else "u = 0 · 平面，半径无穷大"
            )
            self.setLabel("left", "|R|min (mm)")
        elif key == "diffraction":
            x = np.linspace(0, 1, 501)
            self.plot(
                x * d["fc"],
                2 / np.pi * (np.arccos(x) - x * np.sqrt(1 - x * x)),
                pen=pg.mkPen(BLUE, width=2),
            )
            self.addLine(x=d["nu"], pen=GOLD)
            self.addLine(x=d["fNyq"], pen=TEAL)
            self.setLabel("bottom", "lp/mm · 橙 评价频率 · 绿 Nyquist")
            self.setLabel("left", "MTF")
            self.setXRange(0, max(d["fc"], d["fNyq"], d["nu"]), padding=0.03)
            self.setYRange(0, 1, padding=0.04)
            return
        elif key in ("angle", "trig"):
            x = np.linspace(0, 360, 721)
            self.plot(x, np.sin(np.deg2rad(x)), pen=pg.mkPen(BLUE, width=2))
            self.plot(x, np.cos(np.deg2rad(x)), pen=pg.mkPen(TEAL, width=2))
            self.addLine(x=d.get("A", d.get("°")) % 360, pen=GOLD)
            self.setLabel("bottom", "θ (°)    蓝 sin    绿 cos")
            self.setLabel("left", "函数值")
        else:
            R = d["R"]
            r = d.get("r", abs(R) * 0.8 if m.isfinite(R) else 1.0)
            if not 1e-100 < r < 1e100:
                return
            x = np.linspace(-r, r, 301)
            q = x / R
            self.plot(
                x,
                x * q / (1 + np.sqrt(np.maximum(0, 1 - q * q))),
                pen=pg.mkPen(BLUE, width=2),
            )
            self.setLabel("bottom", "径向坐标 (mm)")
            self.setLabel("left", "矢高 (mm)")
        self.autoRange()
