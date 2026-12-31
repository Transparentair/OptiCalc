"""光学设计与像质计算。内部量为 mm、度及波数。"""

import math as m
from core.optics import require, reciprocal, sphere


def steepness(v, model=0):
    r = v.get("r", v.get("D", 0) / 2)
    if "Rmin" in v:
        require(v["Rmin"] > 0, "半径下限必须为正")
        c = reciprocal(v["Rmin"], True)
    else:
        c = v.get("Cmax", 0)
    require(c >= 0, "曲率上限不能为负")
    if "theta" in v:
        require(0 <= v["theta"] <= 90, "法线角应在 0° 至 90° 之间")
        u = m.sin(m.radians(v["theta"]))
    elif "slope" in v:
        s = v["slope"]
        require(s >= 0, "斜率绝对值不能为负")
        u = s / m.hypot(1, s)
    elif "fts" in v:
        require(v["fts"] >= 0.5, "标准镜 F 数至少为 0.5")
        u = 0.5 / v["fts"]
    else:
        u = v.get("u", r * c)
    require(0 <= u <= 1, "陡度比须在 0 至 1 之间")
    if not {"r", "D"} & v.keys():
        require(c > 0 and u > 0, "平面或零陡度无法确定口径")
        r = u / c
    require(r > 0, "口径必须为正")
    cos = m.sqrt((1 - u) * (1 + u))
    return dict(
        D=2 * r,
        r=r,
        u=u,
        theta=m.degrees(m.asin(u)),
        slope=u / cos if cos else None,
        fts=0.5 / u if u else m.inf,
        Rmin=r / u if u else m.inf,
        Cmax=u / r,
        zmax=r * u / (1 + cos),
    )


def _power(f):
    require(f != 0, "焦距不能为零")
    return 1 / f


def _other(phi, known, t):
    denom = 1 - t * known
    require(denom != 0, "反算光焦度时分母为零")
    return (phi - known) / denom


def lens_power(v, model=0):
    n, ct = v["n"], v["CT"]
    require(n > 1 and ct >= 0, "折射率须大于 1，中厚不能为负")
    b, t = n - 1, ct / n
    if "R1" in v:
        c1 = reciprocal(v["R1"], True)
    if "R2" in v:
        c2 = reciprocal(v["R2"], True)
    if "f" in v or "phi" in v:
        phi = v["phi"] if "phi" in v else _power(v["f"])
        require(phi != 0, "零光焦度无法反算面形")
        if "q" in v:
            q = v["q"]
            disc = b * b * (1 + t * (q * q - 1) * phi)
            require(disc >= 0, "弯曲因子与目标光焦度无实数解")
            half = phi / (b + m.sqrt(disc))
            c1, c2 = (1 + q) * half, (q - 1) * half
        elif "R1" in v:
            c2 = -_other(phi, b * c1, t) / b
        else:
            c1 = _other(phi, -b * c2, t) / b
    p1, p2 = b * c1, -b * c2
    phi = p1 + p2 - t * p1 * p2
    f = reciprocal(phi)
    h1 = h2 = ratio = None
    back = front = m.inf
    if phi:
        h1, h2 = f * t * p2, -f * t * p1
        back, front = f + h2, -f + h1
        ratio = max(abs(p1), abs(p2)) / abs(phi)
    return dict(
        R1=reciprocal(c1),
        R2=reciprocal(c2),
        f=f,
        phi=phi,
        q=(c1 + c2) / (c1 - c2) if c1 != c2 else None,
        BFL=back,
        FFL=front,
        H1=h1,
        H2=h2,
        phi1=p1,
        phi2=p2,
        bendRatio=ratio,
    )


def airgap(v, model=0):
    D, ds = v["D"], v["ds"]
    require(0 < ds <= D, "隔圈直径须为正且不超过检查口径")

    def sag(key, diameter):
        require(abs(v[key]) >= D / 2, "曲率半径绝对值不能小于半口径")
        return sphere(dict(R=v[key], D=diameter))["z"]

    a, b = sag("Ra", D), sag("Rb", D)
    edge, spacer = b - a, sag("Rb", ds) - sag("Ra", ds)
    if "t0" in v:
        t = v["t0"]
    elif "gEdge" in v:
        t = v["gEdge"] - edge
    else:
        t = v["hSpacer"] - spacer
    require(min(t, t + edge, t + spacer) > 0, "镜片接触或相交。请增大空气间隔。")
    return dict(
        t0=t, gEdge=t + edge, gMin=min(t, t + edge), hSpacer=t + spacer, za=a, zb=b
    )


def doublet(v, model=0):
    for k in ("f1", "f2"):
        if k in v:
            require(m.isfinite(v[k]) and v[k] != 0, "组元焦距须有限且非零")
    if "f" in v:
        phi = _power(v["f"])
    if "d" in v:
        d = v["d"]
        if "f1" not in v or "f2" not in v:
            key = "f1" if "f1" in v else "f2"
            known = v[key]
            require(d != known, "主面距等于已知焦距，无法反算")
            require(phi != 1 / known, "反算得到的组元焦距为无穷大")
            other = (1 - d / known) / (phi - 1 / known) if phi else d - known
            require(m.isfinite(other) and other != 0, "组元焦距须有限且非零")
            v = v | {"f2" if key == "f1" else "f1": other}
    a, b = v["f1"], v["f2"]
    if "d" not in v:
        d = a + b - a * b * phi
        if abs(d) <= 2 * m.ulp(a + b):
            d = 0.0
    require(d >= 0, "主面距不能为负")
    phi = phi if "f" in v else (a + b - d) / a / b
    f = reciprocal(phi)
    if not phi:
        return dict(
            f1=a, f2=b, d=d, phi=0, f=f, BFL=f, FFL=f, TTL=f, tele=None, mag=-a / b
        )
    back = f * (1 - d / a)
    return dict(
        f1=a,
        f2=b,
        d=d,
        phi=phi,
        f=f,
        BFL=back,
        FFL=-f * (1 - d / b),
        TTL=d + back,
        tele=(d + back) / f,
        mag=None,
    )


def achromat(v, model=0):
    a, b = v["V1"], v["V2"]
    require(min(a, b) > 0 and a != b, "阿贝数须为正且互不相等")
    key = next(k for k in ("f", "f1", "f2") if k in v)
    require(m.isfinite(v[key]), "消色差分配需要有限焦距")
    phi = _power(v[key]) * {"f": 1, "f1": (a - b) / a, "f2": (b - a) / b}[key]
    p1, p2 = phi * a / (a - b), phi * b / (b - a)
    return dict(
        f=reciprocal(phi),
        f1=reciprocal(p1),
        f2=reciprocal(p2),
        phi1=p1,
        phi2=p2,
        dV=abs(a - b),
        powerRatio=max(a, b) / abs(a - b),
    )


def _strehl(rms):
    x = m.tau * rms
    return m.exp(-x * x)


def diffraction(v, model=0):
    wl, nu = v["wl"], v["nu"]
    require(wl > 0 and nu >= 0, "波长须为正，评价频率不能为负")
    require(
        all(v.get(k, 1) > 0 for k in ("p", "NA", "fc", "Q", "dof")),
        "像元、NA、截止频率、采样因子与焦深须为正",
    )
    if "W" in v:
        w = v["W"]
    elif "NA" in v:
        w = 0.5 / v["NA"]
    elif "fc" in v:
        w = 1 / v["fc"] / wl
    elif "Q" in v:
        w = v["Q"] * v["p"] / wl
    elif "dof" in v:
        w = m.sqrt(v["dof"] / wl) / 2
    elif "rAiry" in v:
        w = v["rAiry"] / (1.22 * wl)
    else:
        w = v["dAiry"] / (2.44 * wl)
    require(w >= 0.5, "工作 F 数至少为 0.5")
    if "strehl" in v:
        require(0 < v["strehl"] <= 1, "Strehl 比须大于 0 且不超过 1")
        rms = m.sqrt(-m.log(v["strehl"])) / m.tau
    else:
        rms = v["wrms"]
    require(rms >= 0, "波前 RMS 不能为负")
    scale = wl * w
    p = v["p"] if "p" in v else scale / v["Q"]
    fc = 1 / scale
    x = nu / fc
    mtf = 2 / m.pi * (m.acos(x) - x * m.sqrt(1 - x * x)) if x < 1 else 0.0
    return dict(
        W=w,
        NA=0.5 / w,
        p=p,
        wrms=rms,
        rAiry=1.22 * scale,
        dAiry=2.44 * scale,
        fc=fc,
        fNyq=0.5 / p,
        Q=scale / p,
        dofHalf=2 * scale * w,
        dof=4 * scale * w,
        mtf=mtf,
        strehl=_strehl(rms),
    )


def plate(v, model=0):
    angle = v["theta1"]
    require(0 <= angle < 90, "入射角应在 [0°, 90°) 内")
    if "n" in v:
        n = v["n"]
    else:
        require(0 < v["dz"] < v["d"], "焦移必须为正且小于厚度")
        n = v["d"] / (v["d"] - v["dz"])
    require(n > 1, "折射率须大于 1")
    i = m.radians(angle)
    r = m.asin(m.sin(i) / n)
    shift = m.sin(i - r) / m.cos(r)
    if "dy" in v:
        require(shift != 0, "零度入射时横移为零，无法反算厚度")
        d = v["dy"] / shift
    elif "d" in v:
        d = v["d"]
    else:
        d = v["dz"] / (1 - 1 / n)
    require(d > 0, "平板厚度须为正")
    ray = d / m.cos(r)
    return dict(
        d=d,
        n=n,
        theta2=m.degrees(r),
        dz=d * (1 - 1 / n),
        dy=d * shift,
        lray=ray,
        opl=n * ray,
    )


def wavefront(v, model=0):
    test, wl, n, k = (v[key] for key in ("wlTest", "wlUse", "n", "kpr"))
    require(min(test, wl, k) > 0 and n > 1, "两波长及 PV/RMS 比须为正，折射率须大于 1")
    factors = dict(
        N=test / 2,
        hPV=1,
        opdTrans=1 / (n - 1),
        opdRefl=0.5,
        wTrans=wl / (n - 1),
        wRefl=wl / 2,
    )
    h = next(v[key] * factor for key, factor in factors.items() if key in v)
    require(h >= 0, "光圈数及面形误差不能为负")
    t, r = (n - 1) * h / wl, 2 * h / wl
    return dict(
        N=2 * h / test,
        hPV=h,
        opdTrans=(n - 1) * h,
        opdRefl=2 * h,
        wTrans=t,
        wRefl=r,
        rmsTrans=t / k,
        rmsRefl=r / k,
        sTrans=_strehl(t / k),
        sRefl=_strehl(r / k),
    )


def dof(v: dict[str, float], model: int = 0) -> dict:
    """空气中薄透镜近轴模型（瞳倍率 = 1），计算超焦距、景深、像方焦深及调焦行程/MOD。"""
    f, c = v["f"], v["c"]
    require(m.isfinite(f) and f > 0, "焦距须为有限正值")
    require(m.isfinite(c) and c > 0, "允许弥散圆须为有限正值")
    if "ext" in v:
        N, ext = v["N"], v["ext"]
        require(m.isfinite(ext) and ext >= 0, "调焦行程不能为负且须为有限值")
        s = m.inf if ext == 0 else f * f / ext + f
    elif "dofImg" in v:
        s, dof_img = v["s"], v["dofImg"]
        require(m.isfinite(dof_img) and dof_img > 0, "全焦深须为有限正值")
        require(s > f, "对焦物距须大于焦距")
        mag = 0.0 if m.isinf(s) else f / (s - f)
        N = (dof_img / (2 * c)) / (1 + mag)
    elif "H" in v:
        s, H = v["s"], v["H"]
        require(m.isfinite(H) and H > f, "超焦距须大于焦距且为有限值")
        N = f * f / (c * (H - f))
    else:
        N, s = v["N"], v["s"]
    require(m.isfinite(N) and N > 0, "标称 F 数须为有限正值")
    require(s > f, "对焦物距须大于焦距")
    H0 = f * f / (N * c)
    H = H0 + f
    if m.isinf(s):
        ext = 0.0
        mag = 0.0
        W = N
        s_near = H0
        s_far = m.inf
        front_dof = None
        back_dof = None
        total_dof = m.inf
    else:
        ext = f * f / (s - f)
        mag = f / (s - f)
        W = N * (1 + mag)
        s_near = H0 * s / (H0 + (s - f))
        front_dof = s - s_near
        if s >= H:
            s_far = m.inf
            back_dof = m.inf
            total_dof = m.inf
        else:
            s_far = H0 * s / (H0 - (s - f))
            back_dof = s_far - s
            total_dof = s_far - s_near
    dof_img_half = W * c
    return dict(
        N=N,
        s=s,
        ext=ext,
        H=H,
        sNear=s_near,
        sensorDist=s + f + ext,
        sFar=s_far,
        frontDOF=front_dof,
        backDOF=back_dof,
        totalDOF=total_dof,
        dofImgHalf=dof_img_half,
        dofImg=2 * dof_img_half,
        m=mag,
        W=W,
    )
