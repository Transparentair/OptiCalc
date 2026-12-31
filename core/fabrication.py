"""同轴双球面加工几何，沿光轴向右为正。长度 mm、角度 °。"""

import math
from core.optics import require, sphere


def radius_tolerance(v: dict[str, float], model: int = 0) -> dict:
    """空气中样板干涉的近轴换算。检测直径、半径和波长均以 mm 计。"""
    R, D, wl = (v[k] for k in ("R", "D", "wlTest"))
    require(math.isfinite(R) and R != 0, "标称半径须为有限非零值")
    require(0 < D <= 2 * abs(R), "检测直径须为正且不超过 2|R|")
    require(wl > 0, "检测波长须为正")
    if "dR" in v:
        dh = v["dR"] * (D / R) ** 2 / 8
    elif "dh" in v:
        dh = v["dh"]
    else:
        dh = v["N"] * wl / 2
    require(dh >= 0, "光圈数和公差幅值不能为负")
    delta = 8 * dh * (R / D) ** 2
    require(delta < abs(R), "公差达到标称半径，超出小偏差近似范围")
    require(abs(R) - delta >= D / 2, "公差范围内的最小 |R| 小于检测半径，请减小口径或公差")
    return dict(dR=delta, lower=R - delta, upper=R + delta, dh=dh, N=2 * dh / wl)


def irregularity(v: dict[str, float], model: int = 0) -> dict:
    """去除 Power 后的表面高度。ΔN（δN）按等效条纹间距定义，rmsW 为表面 RMS 波数（λ）。"""
    wl, ratio = v["wlTest"], v["kpr"]
    require(wl > 0, "检测波长须为正")
    require(ratio >= 2, "去均值的残余面形要求 PV/RMS ≥ 2")
    if "dn" in v:
        pv = v["dn"] * wl / 2
    elif "pv" in v:
        pv = v["pv"]
    elif "rmsW" in v:
        pv = v["rmsW"] * wl * ratio
    else:
        pv = v["rms"] * ratio
    require(pv >= 0, "ΔN、PV 和 RMS 不能为负")
    rms = pv / ratio
    return dict(dn=2 * pv / wl, pv=pv, rms=rms, rmsW=rms / wl)


def surface_spec(v: dict[str, float], model: int = 0) -> dict:
    """同一球面、同一评价口径和波长。独立给定 Power 与去 Power 残余面形。"""
    return radius_tolerance(v) | irregularity(v) | {
        "rmsInput": "rms" in v or "rmsW" in v,
    }


def iso_indication(data: dict, separate_radius: bool = False) -> str:
    """RMSi 预算独立标注，不把 k 倍估算值变成 PV 验收限。"""
    power = "—" if separate_radius else f"{data['dh'] * 1e6:.10g} nm"
    if data.get("rmsInput") and data["rms"] > 0:
        return f"3/{power}(—) RMSi < {data['rms'] * 1e6:.10g} nm"
    return f"3/{power}({data['pv'] * 1e6:.10g} nm)"


def wave_fraction(waves: float) -> str:
    """将波数格式化为常见图纸写法（如 λ/50、λ/40 或 0.8 λ）。"""
    if waves == 0:
        return "0"
    if 0 < waves <= 0.5:
        return f"λ/{1 / waves:.4g}"
    return f"{waves:.4g} λ"


def drawing_indication(data: dict, model: int = 0) -> str:
    """model=0 为国标 N/ΔN，model=1 为 ISO 3/A(B)，model=2 为 ISO 半径另注 3/—(B)。"""
    if model == 0:
        if data.get("rmsInput"):
            return f"N={data['N']:.10g}  RMSi={data['rms'] * 1e6:.10g} nm"
        return f"N={data['N']:.10g}  ΔN={data['dn']:.10g}"
    return iso_indication(data, separate_radius=(model == 2))


def drawing_copy(data: dict, model: int) -> str:
    text = drawing_indication(data, model)
    if model == 0:
        text += f"  λ={data['wlTest'] * 1e6:.10g} nm  D₀={data['D']:.10g} mm"
    return text


def edge_geometry(radius: float, diameter: float) -> dict:
    """给带符号 R 和全直径 D，计算矢高、陡度比、法线角和斜率绝对值。赤道斜率无定义。"""
    surface = sphere({"R": radius, "D": diameter})
    ratio = abs(surface["r"] / radius)
    # 不把近赤道时的精度损失引入分母
    if math.isinf(radius):
        slope = 0.0
    elif surface["r"] == abs(radius):
        slope = None
    else:
        slope = ratio / math.sqrt(
            ((abs(radius) - surface["r"]) / abs(radius)) * (1 + ratio)
        )
    return dict(z=surface["z"], ratio=ratio, angle=surface["normal"], slope=slope)


def centering(R1: float, R2: float, d1: float, d2: float) -> dict:
    """球面机械定心。夹头接触圆直径 d1、d2，半径使用顺序光学符号。K 无量纲，夹角为差角绝对值。"""
    require(
        R1 != 0 and R2 != 0 and 0 < d1 <= 2 * abs(R1) and 0 < d2 <= 2 * abs(R2),
        "夹头直径须大于零，且不得超过对应曲率半径绝对值的两倍",
    )
    a, b = d1 / 2 / R1, d2 / 2 / R2
    return dict(K=abs(a - b) / 2, clamp=abs(math.degrees(math.asin(a) - math.asin(b))))


def cap_volume(z: float, r: float) -> float:
    """有向球冠体积 mm³。z 为有向矢高，r 为底面半径。"""
    return math.pi * z * (3 * r * r + z * z) / 6


def fabrication(v: dict[str, float], model: int = 0) -> dict:
    """由外径 D、净口径 CA、R1/R2、CT 或 ET、夹头 d1/d2、密度 rho (g/cm³) 求加工参数。越界抛 ValueError。"""
    D, ca, r1, r2, d1, d2, rho = (
        v[k] for k in ("D", "CA", "R1", "R2", "d1", "d2", "rho")
    )
    require(0 < ca <= D, "通光直径须大于零，且不得超过机械外径")
    require(0 < d1 <= D and 0 < d2 <= D, "两侧接触直径须为正且不超过外径")
    require(rho > 0, "密度必须为正")
    require(
        "CT" in v and "ET" not in v or "ET" in v and "CT" not in v, "中厚和边厚选一项"
    )
    result = centering(r1, r2, d1, d2)
    ca_z = []
    for i, R in enumerate((r1, r2), 1):
        require(R != 0 and abs(R) >= D / 2, f"第 {i} 面要求 |R| ≥ 外径的一半且 R ≠ 0")
        edge = edge_geometry(R, D)
        result.update({k + str(i): x for k, x in edge.items()})
        ca_edge = edge_geometry(R, ca)
        result["caAngle" + str(i)] = ca_edge["angle"]
        result["caRatio" + str(i)] = ca_edge["ratio"]
        ca_z.append(ca_edge["z"])
    z1, z2 = result["z1"], result["z2"]
    delta = z2 - z1
    CT = v["CT"] if "CT" in v else v["ET"] - delta
    ET = v["ET"] if "ET" in v else CT + delta
    require(CT > 0 and ET > 0, "中心厚度和边缘厚度均须大于零。请调整厚度、外径或曲率半径。")
    clear = CT + (ca_z[1] - ca_z[0])
    r = D / 2
    volume = (
        math.fsum((math.pi * r * r * ET, cap_volume(z1, r), -cap_volume(z2, r))) / 1000
    )
    require(volume > 0, "体积超出有效数值范围")
    return result | dict(
        CT=CT,
        ET=ET,
        minT=min(CT, ET),
        clearT=clear,
        land=(D - ca) / 2,
        aspect=D / CT,
        edgeAspect=D / ET,
        volume=volume,
        mass=volume * rho,
    )
