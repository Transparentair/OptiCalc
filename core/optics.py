"""全部长度为 mm，角度为度，曲率为 mm⁻¹。非法几何抛 ValueError。"""

import math as m


def require(ok: bool, reason: str) -> None:
    """物理条件不成立时给出中文错误。"""
    if not ok:
        raise ValueError(reason)


def reciprocal(x: float, radius: bool = False) -> float:
    """带符号倒数。radius 表示输入半径，零曲率对应平面。"""
    require(not m.isnan(x) and (m.isfinite(x) or radius), "仅半径允许无穷大")
    if x == 0:
        require(not radius, "半径为零，曲率无定义")
        return m.inf
    y = 1 / x
    require(m.isfinite(y), "倒数超出数值范围")
    return y


def sphere(v: dict[str, float]) -> dict[str, float]:
    """给 R/C、D/r、z 三类中的两类，求近顶点球面及边缘法线角绝对值。"""
    require(
        len(v) == 2
        and len({"R" if k == "C" else "r" if k == "D" else k for k in v}) == 2,
        "须指定两类相互独立的参数",
    )
    r = v.get("r", v["D"] / 2 if "D" in v else None)
    z = v.get("z")
    if r is not None:
        require(r >= 0, "半口径不能为负")
    if "C" in v or "R" in v:
        R = v["R"] if "R" in v else reciprocal(v["C"])
        c = reciprocal(R, True)
        if r is None:
            require(c != 0, "平面无法由矢高确定口径")
            require(
                (z == 0 or (z > 0) == (R > 0)) and abs(z) <= abs(R),
                "矢高应与半径同号且 |z| ≤ |R|",
            )
            r = m.sqrt(abs(z)) * m.sqrt(abs(R)) * m.sqrt(2 - abs(z / R))
            if r > abs(R):
                r = abs(R)
        require(r <= abs(R), "半口径不能超过半径绝对值")
        if z is None:
            z = (
                (r / R) * r / (1 + m.sqrt(((abs(R) - r) / abs(R)) * (1 + abs(r / R))))
                if c
                else 0.0
            )
            require(z != 0 or r == 0 or c == 0, "矢高低于浮点范围")
    else:
        require(r > 0 and abs(z) <= r, "近顶点分支要求 r > 0 且 |z| ≤ r")
        t = z / r
        require(not z or t != 0, "半径溢出")
        R = (r / 2) * (1 + t * t) / t if z else m.inf
        if abs(R) < r and m.isclose(abs(R), r, rel_tol=1e-15):
            R = m.copysign(r, R)
        require(not z or m.isfinite(R), "半径溢出")
        c = reciprocal(R, True)
    ratio = abs(r / R)
    return dict(R=R, C=c, r=r, D=2 * r, z=z, normal=m.degrees(m.asin(ratio)), ratio=ratio)


def trig(v: dict[str, float]) -> dict:
    """给角 A、sin/cos/tan 值或坐标 x,y，返回主值、函数值及一周解。"""
    k = next(iter(v))
    t = v[k]
    if "x" in v:
        require(v["x"] != 0 or v["y"] != 0, "原点方向无定义")
        a = m.degrees(m.atan2(v["y"], v["x"]))
    elif k == "A":
        a = t
    else:
        require(k == "tan" or abs(t) <= 1, "正弦和余弦须在 [-1, 1] 内")
        a = m.degrees({"sin": m.asin, "cos": m.acos, "tan": m.atan}[k](t))
    d = m.remainder(a, 360)
    q = m.radians(d)
    s = 0.0 if d % 180 == 0 else m.sin(q)
    c = 0.0 if abs(d) == 90 else m.cos(q)
    out = dict(A=a, rad=a, sin=s, cos=c, tan=s / c if c else None)
    if "x" not in v:
        out.update(x=c, y=s)
    if k in ("sin", "cos", "tan"):
        other = {"sin": 180 - a, "cos": -a, "tan": 180 + a}[k]
        out[k] = t
        wrap = lambda deg: 0.0 if (u := deg % 360) == 360 else u
        out["solutions"] = sorted({wrap(a), wrap(other)})
    return out


def triangle(v: dict[str, float], signed: bool = False) -> dict:
    """a 水平、b 竖直、h 斜边，A 对 b，B 对 a，k=b/a。锐角三角形。"""
    if signed:
        signs = [x < 0 for k, x in v.items() if k in ("A", "b", "k")]
        require(
            len(signs) > 0 and len(set(signs)) == 1,
            "有向坡度模式须指定高度差、倾角或斜率，且方向符号须一致",
        )
        if any(x == 0 for k, x in v.items() if k in ("A", "b", "k")):
            require("a" in v or "h" in v, "水平状态还须指定水平边或斜边")
            w = v.get("a", v.get("h"))
            require(w > 0, "边长必须为正")
            return dict(a=w, b=0.0, h=w, A=0.0, B=90.0, k=0.0)
        out = triangle({k: abs(x) if k in ("A", "b", "k") else x for k, x in v.items()})
        if signs[0]:
            for k in ("A", "b", "k"):
                out[k] = -out[k]
        return out
    require(len(v) == 2 and all(x > 0 for x in v.values()), "两项输入均须大于零")
    a, b, h = map(v.get, "abh")
    if a and b:
        h = m.hypot(a, b)
    elif h and (a or b):
        x = a or b
        require(h > x, "斜边应大于直角边")
        y = m.sqrt(h - x) * m.sqrt(h) * m.sqrt(1 + x / h)
        a, b = a or y, b or y
    else:
        require(any((a, b, h)), "至少指定一条边")
        if "k" in v:
            k = v["k"]
            if a:
                b = a * k
                h = m.hypot(a, b)
            elif b:
                a = b / k
                h = m.hypot(a, b)
            elif k >= 1:
                b = h / m.hypot(1.0, 1.0 / k)
                a = b / k
            else:
                a = h / m.hypot(1.0, k)
                b = a * k
            require(
                a > 0 and b > 0 and m.isfinite(a) and m.isfinite(b) and m.isfinite(h),
                "数值超出范围",
            )
        else:
            A = v["A"] if "A" in v else 90 - v["B"]
            require(0 < A < 90, "锐角须在 0° 与 90° 之间")
            q = m.radians(A)
            h = h or (a / m.cos(q) if a else b / m.sin(q))
            a, b = a or h * m.cos(q), b or h * m.sin(q)
    return dict(
        a=a, b=b, h=h, A=m.degrees(m.atan2(b, a)), B=m.degrees(m.atan2(a, b)), k=b / a
    )


def aperture(v: dict[str, float]) -> dict:
    """f 有效焦距、P 入瞳直径、N 标称 F 数，M 为横向倍率绝对值，瞳倍率假定为 1。"""
    M = v.get("M", 0)
    require(
        M >= 0 and all(x > 0 for k, x in v.items() if k != "M"),
        "焦距、入瞳和 F 数须为正，倍率非负",
    )
    w = {k: x for k, x in v.items() if k != "M"}
    if "W" in w:
        w["N"] = w.pop("W") / (1 + M)
    require(len(w) == 2, "须指定两个独立参数")
    f = w["f"] if "f" in w else w["N"] * w["P"]
    P = w["P"] if "P" in w else f / w["N"]
    return dict(f=f, P=P, N=f / P, M=M, W=f / P * (1 + M))


def field(size: float, distance: float) -> float:
    """直线投影，像宽与投影距离同单位，返回全视场度。"""
    return 2 * m.degrees(m.atan(size / (2 * distance)))


def detector(v: dict[str, float], finite: bool = False) -> dict:
    """nx,ny 为像素数，px,py 为像元，L 为物距。给 f 或一个视场、采样或 F 数约束反求 f。"""
    require(all(x > 0 for x in v.values()), "探测器和光路参数均须为正")
    v = v.copy()
    for axis, size, freq in [("x", "w", "fx"), ("y", "height", "fy")]:
        if size in v:
            v["p" + axis] = v[size] / v["n" + axis]
        if freq in v:
            v["p" + axis] = 0.5 / v[freq]
    for axis in "HVT":
        if axis + "2" in v:
            v[axis] = 2 * v[axis + "2"]
    for axis in "xy":
        if "a" + axis in v:
            v["i" + axis] = v["a" + axis]
    nx, ny, px, py, L, P = (v[k] for k in ("nx", "ny", "px", "py", "L", "P"))
    require(
        int(nx) == nx and int(ny) == ny and max(nx, ny) < 2**53,
        "像素数须为可精确表示的正整数（小于 2⁵³）",
    )
    w, h = nx * px, ny * py
    sizes = dict(H=w, V=h, T=m.hypot(w, h), ix=px, iy=py)
    if "f" in v:
        f = v["f"]
    elif "N" in v:
        f = P * v["N"]
    else:
        k = next(k for k in (*sizes, "gx", "gy", "cw", "ch") if k in v)
        if k in sizes:
            require(v[k] < 180, "全视场须小于 180°")
            d = sizes[k] / (2 * m.tan(m.radians(v[k] / 2)))
        else:
            d = L * dict(gx=px, gy=py, cw=w, ch=h)[k] / v[k]
        f = d / (1 + d / L) if finite else d
    require(not finite or L > f, "有限共轭成实像要求物距大于焦距")
    d = f / (1 - f / L) if finite else f
    out = dict(
        nx=nx,
        ny=ny,
        px=px,
        py=py,
        L=L,
        P=P,
        f=f,
        w=w,
        height=h,
        diag=sizes["T"],
        image=d,
        fx=0.5 / px,
        fy=0.5 / py,
        cw=L * w / d,
        ch=L * h / d,
        gx=L * px / d,
        gy=L * py / d,
        N=f / P,
    )
    for k, x in sizes.items():
        out[k] = field(x, d)
        if k in "HVT":
            out[k + "2"] = out[k] / 2
    out.update(ax=out["ix"], ay=out["iy"])
    return out
