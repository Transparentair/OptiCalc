"""归一化工程示意与按真实坐标绘制的函数曲线。"""

import math as m
import numpy as np
import pyqtgraph as pg
from PySide6.QtWidgets import QWidget
from PySide6.QtGui import QPainter, QPen, QColor, QPolygonF, QFont
from PySide6.QtCore import Qt, QPointF, QRectF, Signal
from core.units import L
from ui.tokens import palette
from ui.typography import ui_font
from core.fabrication import edge_geometry, iso_indication, wave_fraction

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
        self.model = 0

    def paintEvent(self, event: object) -> None:
        """重绘当前截面。图中长度仅示意，数值以内部单位标注。"""
        tok = palette(self.dark)
        BLUE = tok["primary"]
        TEAL = tok["accent"]
        GOLD = tok["warn"]
        danger = tok["danger"]
        p = QPainter(self)
        try:
            p.setRenderHint(QPainter.Antialiasing)
            p.fillRect(self.rect(), QColor(tok["surface"]))
            scale = min(self.width() / 360, self.height() / 250)
            p.translate((self.width() - 360 * scale) / 2, (self.height() - 250 * scale) / 2)
            p.scale(scale, scale)
            ink = tok["ink"]
            grid = tok["grid"]

            def line(x, y, X, Y, c=BLUE, w=2, dash=False):
                p.setPen(QPen(QColor(c), w, Qt.DashLine if dash else Qt.SolidLine))
                p.drawLine(QPointF(x, y), QPointF(X, Y))

            def txt(x, y, s, c=ink, w=200, size=14, weight=QFont.Normal):
                p.setPen(QColor(c))
                p.setFont(ui_font(size, weight))
                p.drawText(QRectF(x - w / 2, y - 14, w, 28), Qt.AlignCenter, str(s))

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
                txt(244, 148, "|R|min = ∞" if not m.isfinite(d["Rmin"]) else f"|R|min = {d['Rmin']:.5g} mm")
                for a, b, color in [
                    (0, 0.55, TEAL),
                    (0.55, 0.7, GOLD),
                    (0.7, 1, danger),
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
            elif k == "surface_spec":
                if self.model == 0:
                    txt(180, 20, "国标光学图纸公差预览（GB/T 13323）", w=336)
                    p.setPen(QPen(QColor(ink), 1.4))
                    p.drawRect(QRectF(22, 36, 316, 84))
                    for y in (64, 92):
                        line(22, y, 338, y, ink, 1)
                    for x in (80, 180, 238):
                        line(x, 36, x, 120, ink, 1)
                    txt(51, 50, "N", w=54)
                    txt(130, 50, f"{d['N']:.5g}", BLUE, w=96, weight=QFont.DemiBold)
                    txt(209, 50, "估ΔN" if d["rmsInput"] else "ΔN", w=54)
                    txt(288, 50, f"{d['dn']:.5g}", BLUE, w=96, weight=QFont.DemiBold)
                    txt(51, 78, "±ΔR", w=54)
                    txt(130, 78, f"±{d['dR']:.4g}", w=96)
                    txt(209, 78, "D₀", w=54)
                    txt(288, 78, f"Φ{d['D']:.5g}", w=96)
                    txt(51, 106, "R", w=54)
                    txt(130, 106, f"{d['R']:.6g}", w=96)
                    txt(209, 106, "λ", w=54)
                    txt(288, 106, f"{d['wlTest'] * 1e6:.5g}nm", w=96)
                    txt(180, 144, f"残余 PV ≈ {d['pv'] * 1e6:.5g} nm（{wave_fraction(d['pv'] / d['wlTest'])}）", w=336)
                    txt(180, 170, f"表面 RMSi ≈ {wave_fraction(d['rmsW'])}（{d['rms'] * 1e6:.5g} nm）", TEAL, w=336, weight=QFont.DemiBold)
                    txt(180, 198, f"ISO 对照  {iso_indication(d, False)}", w=336, size=12 if d["rmsInput"] else 15)
                    txt(180, 226, f"按假设 PV/RMS = {d['kpr']:.4g} 估算 · 单位 mm", w=336, size=13)
                else:
                    separate = self.model == 2
                    accent = TEAL if separate else BLUE
                    fill = QColor(TEAL) if separate else QColor(BLUE)
                    fill.setAlpha(32)
                    callout = iso_indication(d, separate)
                    txt(180, 22, "ISO 10110-5 单面标注预览", w=330)
                    p.setPen(QPen(QColor(accent), 2))
                    p.setBrush(fill)
                    p.drawRoundedRect(QRectF(24, 42, 312, 44), 8, 8)
                    p.setBrush(Qt.NoBrush)
                    callout_size = 18 if len(callout) <= 22 else 15 if len(callout) <= 28 else 13
                    if " RMSi " in callout:
                        power, rms_limit = callout.split(" RMSi ")
                        txt(180, 54, power, accent, w=300, size=14)
                        txt(180, 74, "RMSi " + rms_limit, accent, w=300, size=14)
                    else:
                        txt(180, 64, callout, accent, w=300, size=callout_size, weight=QFont.DemiBold)
                    if separate:
                        txt(180, 110, f"半径尺寸  R = {d['R']:.7g} ± {d['dR']:.5g} mm", GOLD, w=336)
                    else:
                        txt(180, 110, f"R = {d['R']:.7g} mm（±{d['dR']:.5g}）", ink, w=336)
                    line(36, 130, 324, 130, ink, 1)
                    txt(180, 152, f"N = {d['N']:.5g}    ΔN = {d['dn']:.5g} 条纹", w=336)
                    txt(180, 178, f"RMS ≈ {wave_fraction(d['rmsW'])}（{d['rms'] * 1e6:.5g} nm, k = {d['kpr']:.4g}）", w=336)
                    txt(180, 204, f"Ø{d['D']:.5g} mm    λ = {d['wlTest'] * 1e6:.5g} nm", w=336)
                    txt(180, 230, "ΔN 与 PV 仅供估算 · 请另注检测直径" if d["rmsInput"] else "RMS 仅供估算 · 请另注检测直径", w=336, size=13)
            elif k == "dof":
                txt(180, 22, f"超焦距 H = {d['H'] / 1000:.5g} m    W = F/{d['W']:.4g}", w=336)
                line(24, 76, 336, 76, ink, 1)
                if m.isinf(d["sFar"]):
                    line(120, 76, 330, 76, TEAL, 6)
                    line(120, 64, 120, 88, ink, 2)
                    dot(330 if m.isinf(d["s"]) else 210, 76, GOLD)
                else:
                    line(85, 76, 275, 76, TEAL, 6)
                    for x in (85, 275):
                        line(x, 64, x, 88, ink, 2)
                    frac = d["frontDOF"] / d["totalDOF"] if d["totalDOF"] else 0.5
                    dot(85 + 190 * frac, 76, GOLD)
                txt(78, 106, f"近 {d['sNear'] / 1000:.4g} m", w=120)
                txt(180, 106, "对焦 ∞" if m.isinf(d["s"]) else f"对焦 {d['s'] / 1000:.4g} m", GOLD, w=130)
                txt(282, 106, "远 ∞" if m.isinf(d["sFar"]) else f"远 {d['sFar'] / 1000:.4g} m", w=120)
                txt(180, 136, "总景深  ∞" if m.isinf(d["totalDOF"]) else f"总景深  {d['totalDOF'] / 1000:.5g} m", BLUE, w=336, weight=QFont.DemiBold)
                line(36, 156, 324, 156, ink, 1)
                txt(180, 180, f"像方焦深  ±{d['dofImgHalf'] * 1000:.4g} μm（全 {d['dofImg'] * 1000:.4g} μm）", w=336)
                txt(180, 206, f"调焦行程 Δv = {d['ext']:.5g} mm    |m| = {d['m']:.4g}", w=336)
                txt(180, 232, "前主面物距 s · 物体至像面 ∞" if not m.isfinite(d["sensorDist"]) else f"前主面物距 s · 物体至像面 {d['sensorDist']/1000:.6g} m", w=336, size=13)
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
        finally:
            p.end()


class InteractiveViewBox(pg.ViewBox):
    """Smooth left-drag pan, right-drag box zoom, wheel zoom, and double-click reset."""

    resetRequested = Signal()

    def __init__(self, *args, **kwargs):
        kwargs.setdefault("enableMenu", False)
        super().__init__(*args, **kwargs)
        self.setMouseMode(pg.ViewBox.PanMode)
        self._zoom_rect = None

    def mouseDragEvent(self, ev, axis=None):
        if ev.button() == Qt.RightButton:
            ev.accept()
            if ev.isFinish():
                start = ev.buttonDownPos()
                end = ev.pos()
                if self.rbScaleBox is not None:
                    self.rbScaleBox.hide()
                if abs(end.x() - start.x()) >= 4 and abs(end.y() - start.y()) >= 4:
                    p1 = self.mapToView(start)
                    p2 = self.mapToView(end)
                    x0, x1 = sorted((p1.x(), p2.x()))
                    y0, y1 = sorted((p1.y(), p2.y()))
                    if x1 > x0 and y1 > y0:
                        self.setRange(QRectF(x0, y0, x1 - x0, y1 - y0), padding=0.0)
            else:
                self.updateScaleBox(ev.buttonDownPos(), ev.pos())
            return
        super().mouseDragEvent(ev, axis=axis)

    def mouseDoubleClickEvent(self, ev):
        if ev.button() == Qt.LeftButton:
            ev.accept()
            self.resetRequested.emit()
            return
        super().mouseDoubleClickEvent(ev)


class Plot(pg.PlotWidget):
    def __init__(self):
        vb = InteractiveViewBox()
        super().__init__(background=None, viewBox=vb)
        self.vb = vb
        self.vb.resetRequested.connect(self.reset_view)
        self.setMinimumHeight(220)
        self.setMenuEnabled(False)
        self.showGrid(x=True, y=True, alpha=0.18)
        self.setClipToView(True)
        self.setDownsampling(auto=True, mode="peak")
        self._render_cache: dict = {}
        self._default_range = None

    def reset_view(self) -> None:
        if self._default_range is not None:
            xr, yr = self._default_range
            self.setXRange(xr[0], xr[1], padding=xr[2])
            self.setYRange(yr[0], yr[1], padding=yr[2])
        else:
            self.autoRange()

    def render_values(self, key: str, d: dict, dark: bool) -> None:
        """绘制当前模块的函数曲线（带采样缓存，支持拖动平移、右键框选放大与双击复位）。"""
        tok = palette(dark)
        blue, teal, gold = tok["primary"], tok["accent"], tok["warn"]
        self.clear()
        self._default_range = None
        self.setBackground(tok["surface"])
        for axis in ("bottom", "left"):
            self.getAxis(axis).setTickFont(ui_font(13))
            self.getAxis(axis).label.setFont(ui_font(14))
        self.getAxis("bottom").setPen(tok["border_strong"])
        self.getAxis("left").setPen(tok["border_strong"])
        for axis in ["left", "bottom"]:
            self.getAxis(axis).setTextPen(tok["ink_muted"])
        if not d:
            return
        if len(self._render_cache) > 64:
            self._render_cache.clear()
        if key == "steepness":
            r = d["r"]
            ckey = ("steepness", round(r, 12))
            if ckey not in self._render_cache:
                x = np.linspace(0.05, 1, 501)
                self._render_cache[ckey] = (x, r / x)
            x, y = self._render_cache[ckey]
            self.plot(x, y, pen=pg.mkPen(blue, width=2))
            if d["u"]:
                self.plot([d["u"]], [d["Rmin"]], symbol="o", symbolBrush=gold)
            self.setLabel(
                "bottom", "陡度比 u" if d["u"] else "u = 0 · 平面，半径无穷大"
            )
            self.setLabel("left", "|R|min (mm)")
        elif key == "diffraction":
            fc = d["fc"]
            ckey = ("diffraction", round(fc, 12))
            if ckey not in self._render_cache:
                x = np.linspace(0, 1, 501)
                self._render_cache[ckey] = (
                    x * fc,
                    2 / np.pi * (np.arccos(x) - x * np.sqrt(1 - x * x)),
                )
            x, y = self._render_cache[ckey]
            self.plot(x, y, pen=pg.mkPen(blue, width=2))
            self.addLine(x=d["nu"], pen=gold)
            self.addLine(x=d["fNyq"], pen=teal)
            self.setLabel("bottom", "lp/mm · 橙 评价频率 · 绿 Nyquist")
            self.setLabel("left", "MTF")
            xmax = max(fc, d["fNyq"], d["nu"])
            self._default_range = ((0, xmax, 0.03), (0, 1, 0.04))
            self.reset_view()
            return
        elif key in ("angle", "trig"):
            ckey = ("trig",)
            if ckey not in self._render_cache:
                x = np.linspace(0, 360, 721)
                rad = np.deg2rad(x)
                self._render_cache[ckey] = (x, np.sin(rad), np.cos(rad))
            x, s, c = self._render_cache[ckey]
            self.plot(x, s, pen=pg.mkPen(blue, width=2))
            self.plot(x, c, pen=pg.mkPen(teal, width=2))
            self.addLine(x=d.get("A", d.get("°")) % 360, pen=gold)
            self.setLabel("bottom", "θ (°)    蓝 sin    绿 cos")
            self.setLabel("left", "函数值")
        else:
            R = d["R"]
            r = d.get("r", abs(R) * 0.8 if m.isfinite(R) else 1.0)
            if not 1e-100 < r < 1e100:
                return
            ckey = ("sag", round(R, 12) if m.isfinite(R) else "inf", round(r, 12))
            if ckey not in self._render_cache:
                x = np.linspace(-r, r, 301)
                q = x / R
                self._render_cache[ckey] = (
                    x,
                    x * q / (1 + np.sqrt(np.maximum(0, 1 - q * q))),
                )
            x, y = self._render_cache[ckey]
            self.plot(x, y, pen=pg.mkPen(blue, width=2))
            self.setLabel("bottom", "径向坐标 (mm)")
            self.setLabel("left", "矢高 (mm)")
        self.reset_view()
