"""注册表中模式为独立已知量的有序元组，未列入任何模式的字段只读。"""

from dataclasses import dataclass
from itertools import combinations, product
from typing import Callable
import math
from core.optics import aperture, detector, reciprocal, sphere, triangle, trig
from core import design
from core.units import L, A
from core.fabrication import fabrication, surface_spec


@dataclass
class Module:
    title: str
    category: str
    labels: dict[str, tuple[str, str]]
    modes: list[tuple]
    seed: dict
    solve: Callable
    formula: str
    note: str
    models: tuple = ()
    presets: tuple[tuple[str, str, str], ...] = ()


REG = {}
INFINITE = frozenset(
    "R R1 R2 Ra Rb Rmin f f1 f2 BFL FFL TTL fts s sensorDist sFar frontDOF backDOF totalDOF".split()
)


def register(
    key: str,
    title: str,
    category: str,
    fields: str,
    modes: list,
    seed: dict,
    solve: Callable,
    formula: str,
    note: str,
    models: tuple = (),
    presets: tuple = (),
) -> None:
    """以唯一键注册模块。字段格式为 键:中文名:单位；求解器接受内部量字典与模型序号。"""
    labels = {}
    for line in fields.split():
        k, name, u = line.split(":")
        labels[k] = (name, u)
    if key in REG or set(seed) != set(modes[0]):
        raise ValueError(key)
    REG[key] = Module(
        title,
        category,
        labels,
        [tuple(x) for x in modes],
        seed,
        solve,
        formula,
        note,
        models,
        presets,
    )


def calculate(key: str, values: dict, model: int = 0) -> dict:
    """检查模式、有限值和溢出，返回含全部已知量的结果。允许平面与无焦极限。"""
    mod = REG[key]
    if not any(set(values) == set(t) for t in mod.modes):
        raise ValueError("已知量不足或冲突")
    if any(
        not math.isfinite(x) and not (k in INFINITE and math.isinf(x))
        for k, x in values.items()
    ):
        raise ValueError("输入值超出允许范围")
    out = mod.solve(values, model)
    for k, x in out.items():
        if (
            k != "solutions"
            and x is not None
            and not (k in INFINITE and math.isinf(x))
            and not math.isfinite(x)
        ):
            raise ValueError("计算结果溢出")
    return out | values


def _convert(v, i):
    return dict.fromkeys((A, L)[i], next(iter(v.values())))


def _curve(v, i):
    return dict(C=reciprocal(v["R"], True)) if "R" in v else dict(R=reciprocal(v["C"]))


rc = "R:曲率半径_R:mm C:曲率_C:mm⁻¹"

# 1. 镜片公差（高频入口，默认打开 surface_spec）
register(
    "surface_spec",
    "镜片面形公差 · 国标 / ISO",
    "镜片公差",
    """R:标称半径_R:mm D:检测直径_D₀:mm wlTest:检测波长_λ:nm kpr:假设_PV/RMS:
    N:光圈_N（条纹）: dn:局部光圈_ΔN（δN）: dR:半径公差_±ΔR:mm
    dh:Power_A（SAG）:nm pv:残余_PV_B（IRR）:nm
    rms:表面_RMS（估算）:nm rmsW:表面_RMS_(λ):
    lower:半径下限:mm upper:半径上限:mm""",
    [
        ("R", "D", "wlTest", "kpr", a, b)
        for a in ("N", "dR", "dh")
        for b in ("dn", "pv", "rmsW", "rms")
    ],
    dict(R=100.0, D=50.0, wlTest=0.0006328, kpr=4.0, N=2.0, dn=0.1),
    surface_spec,
    "ΔR ≈ 4Nλ(R/D)²    A = Nλ/2    B = ΔNλ/2\nRMS ≈ B / k    3/A(B)",
    "默认按国标 GB/T 13323 预览 N、ΔN（δN）、±ΔR、检测直径 D₀ 及 RMS 波数（如 λ/50，可直接输入 1/50）。也可切换 ISO 10110-5 的 3/A(B) 或「ISO 半径另注」3/—(B)。\n国标复制附波长和检测直径。ΔN 按等效条纹计。输入 RMS 时独立标注 RMSi，估算 PV 不作验收限。半径换算限近轴、小偏差。PV 看极差，RMS 还取决于偏差分布；涉及 RMS 的换算仅供估算，示例 k=4 非标准规定，验收须按实测面形评定。",
    models=("国标 N / ΔN", "ISO 3/A(B)", "ISO 半径另注"),
    presets=(
        ("wlTest", "546.07nm", "546.07nm"),
        ("wlTest", "587.6nm", "587.6nm"),
        ("wlTest", "632.8nm", "632.8nm"),
        ("wlTest", "532nm", "532nm"),
    ),
)
register(
    "wavefront",
    "光圈、PV/RMS 与波前换算",
    "镜片公差",
    """wlTest:检测波长_λ0:nm wlUse:工作波长_λ:nm n:材料折射率_n: kpr:PV/RMS_比值: N:光圈数_N: hPV:表面矢高_PV:nm opdTrans:透射_OPD:nm opdRefl:反射_OPD:nm wTrans:透射波数_λ: wRefl:反射波数_λ: rmsTrans:透射_RMS_(λ): rmsRefl:反射_RMS_(λ): sTrans:透射_Strehl: sRefl:反射_Strehl:""",
    [
        ("wlTest", "wlUse", "n", "kpr", k)
        for k in ("N", "hPV", "opdTrans", "opdRefl", "wTrans", "wRefl")
    ],
    dict(wlTest=0.0006328, wlUse=0.000248, n=1.508, kpr=4.0, N=1.0),
    design.wavefront,
    "hPV = N λ₀ / 2    OPDᵣ = 2 hPV",
    "适用于单面近法向入射。峰谷值与均方根值之比（PV/RMS）由输入指定。像差较大时，斯特列尔比（Strehl）仅供参考。",
    presets=(
        ("wlUse", "248nm", "248nm"),
        ("wlUse", "355nm", "355nm"),
        ("wlUse", "532nm", "532nm"),
        ("wlUse", "632.8nm", "632.8nm"),
        ("wlUse", "1064nm", "1064nm"),
    ),
)

# 2. 镜片几何
register(
    "sag",
    "球面矢高",
    "镜片几何",
    rc
    + " D:通光直径_D:mm r:半口径_r:mm z:矢高_z:mm normal:边缘法线角:° ratio:陡度比_r/|R|:",
    list(product("RC", "Dr")) + list(product("RCDr", "z")),
    dict(R=100.0, D=100.0),
    lambda v, i: sphere(v),
    "z = Cr² / (1 + √(1 − C²r²))\nR = (r² + z²) / (2z)\nu = |r / R| = sin θ    θ = asin u",
    "通光直径 D = 2r。近顶点分支满足 |z| ≤ r ≤ |R|。非零矢高与曲率半径同号。\n陡度比 u = r/|R| = sin θ。加工与镀膜的常用参考上限为 0.5–0.6（θ 约 30°–37°）。当 u 超过 0.65–0.7 时，抛光、干涉检测与镀膜难度增大，软脆晶体（如 CaF₂）尤为明显。",
)
base_lens = ("R1", "R2", "D", "CA", "d1", "d2", "rho")
register(
    "fabrication",
    "镜片加工",
    "镜片几何",
    """R1:前表面半径_R1:mm R2:后表面半径_R2:mm D:机械外径_D:mm CA:通光直径_CA:mm CT:中心厚度_CT:mm ET:边缘厚度_ET:mm
 d1:前夹头直径_d1:mm d2:后夹头直径_d2:mm K:定心系数_K: clamp:接触法线夹角:°
 angle1:前缘法线角:° angle2:后缘法线角:° slope1:前缘斜率绝对值: slope2:后缘斜率绝对值: ratio1:前缘陡度比: ratio2:后缘陡度比:
 caAngle1:通光边角_前:° caAngle2:通光边角_后:° caRatio1:通光陡度比_前: caRatio2:通光陡度比_后: z1:前面矢高:mm z2:后面矢高:mm clearT:通光边厚:mm minT:最小厚度:mm land:单侧留边:mm aspect:外径_/_中厚: edgeAspect:外径_/_边厚:
 rho:玻璃密度:g/cm³ volume:净体积:cm³ mass:估计质量:g""",
    [base_lens + ("CT",), base_lens + ("ET",)],
    dict(R1=80.0, R2=-120.0, D=50.0, CA=46.0, CT=10.0, d1=44.0, d2=44.0, rho=2.5),
    fabrication,
    "ET = CT + z₂ − z₁\nK = |d₁/R₁ − d₂/R₂| / 4\nu = r / |R| = sin θ    |z′| = tan θ",
    "光轴向右为正。双凸镜片取 R1 > 0、R2 < 0。平面半径输入 INF。外径与通光口径分别计算陡度。\n以下工艺范围仅供参考，实际限值取决于材料与工艺。\n• 陡度比 r/|R| 的常用上限为 0.5–0.6（θ 约 30°–37°）。超过 0.65–0.7 时，抛光、干涉检测、定心及宽带或深紫外镀膜难度增大。\n• 定心系数 K ≥ 0.15 时通常可采用机械定心。0.07 ≤ K < 0.15 为过渡区。K < 0.07 时建议采用光学定心。\n• 径厚比 D/CT 的常用上限为 8–10。超过 15 时镜片易变形。边缘厚度 ET 通常至少为 1.5–2 mm，单侧留边通常至少为 1–2 mm，小口径镜片可减至 0.5 mm。\n体积未扣除倒角。质量估算应采用实际材料密度。",
)
register(
    "steepness",
    "陡度与曲率控制边界",
    "镜片几何",
    """D:口径_D:mm r:半口径_r:mm u:陡度比_r/|R|: theta:边缘法线角_θ:° slope:边缘斜率_|z′|: fts:标准镜上限_F#TS: Rmin:最小半径_|R|min:mm Cmax:最大曲率_|C|max:mm⁻¹ zmax:最大矢高_|z|max:mm""",
    list(product(("D", "r"), ("u", "theta", "slope", "fts", "Rmin", "Cmax")))
    + list(product(("Rmin", "Cmax"), ("u", "theta", "slope", "fts"))),
    dict(D=50.0, u=0.55),
    design.steepness,
    "u = sin θ = r / |R|min\n|C|max = u / r    F#TS = 0.5 / u",
    "允许曲率范围为 −Cmax 至 +Cmax。绿色表示陡度比 u ≤ 0.55，橙色表示 0.55 < u ≤ 0.70，红色表示 u > 0.70。工艺阈值仅供参考。",
    presets=(
        ("u", "0.45 DUV", "0.45"),
        ("u", "0.55 常规", "0.55"),
        ("u", "0.60 CaF2", "0.6"),
        ("u", "0.667 f/0.75", "1/1.5"),
        ("u", "0.70 红线", "0.7"),
    ),
)
register(
    "airgap",
    "镜片间空气间隔与隔圈高度",
    "镜片几何",
    """Ra:前片后表面_Ra:mm Rb:后片前表面_Rb:mm D:检查口径_D:mm ds:隔圈直径_ds:mm t0:轴上间隔_t0:mm gEdge:边缘间隙:mm gMin:全口径最小间隙:mm hSpacer:隔圈高度:mm za:前表面边缘矢高:mm zb:后表面边缘矢高:mm""",
    [
        ("Ra", "Rb", "D", "ds", "t0"),
        ("Ra", "Rb", "D", "ds", "gEdge"),
        ("Ra", "Rb", "D", "ds", "hSpacer"),
    ],
    dict(Ra=-80.0, Rb=100.0, D=50.0, ds=46.0, t0=5.0),
    design.airgap,
    "g = t₀ + zᵦ − zₐ",
    "采用球面近顶点分支。隔圈高度按接触直径计算。轴上间隔与边缘间隙均须大于零。",
)

# 3. 几何光学
register(
    "lens_power",
    "单片光焦度与弯曲因子",
    "几何光学",
    """n:折射率_n: R1:前表面半径_R1:mm R2:后表面半径_R2:mm CT:中心厚度_CT:mm f:有效焦距_f:mm phi:总光焦度_φ:mm⁻¹ q:弯曲因子_q: BFL:后截距_BFL:mm FFL:前截距_FFL:mm H1:物方主面_H1:mm H2:像方主面_H2:mm phi1:前表面光焦度:mm⁻¹ phi2:后表面光焦度:mm⁻¹ bendRatio:弯曲强度比:""",
    [
        ("n", "CT", "R1", "R2"),
        ("n", "CT", "f", "q"),
        ("n", "CT", "phi", "q"),
        ("n", "CT", "f", "R1"),
        ("n", "CT", "f", "R2"),
    ],
    dict(n=1.5168, CT=6.0, R1=80.0, R2=-120.0),
    design.lens_power,
    "φ = φ₁ + φ₂ − CT φ₁φ₂ / n\nq = (C₁ + C₂) / (C₁ − C₂)",
    "介质为空气，光轴向右为正。主面位置和焦点截距分别以对应表面顶点为基准。中心厚度 CT = 0 时采用薄透镜模型。按弯曲因子 q 反算时，选取与薄透镜解连续的根。",
    presets=(
        ("q", "q=0 等双凸", "0"),
        ("q", "q=1 前凸平", "1"),
        ("q", "q=-1 后平凸", "-1"),
        ("CT", "CT=0 薄透镜", "0"),
    ),
)
register(
    "doublet",
    "双组组合焦距 · Gullstrand",
    "几何光学",
    """f1:前组焦距_f1:mm f2:后组焦距_f2:mm d:组间主面距_d:mm f:组合焦距_f:mm phi:组合光焦度:mm⁻¹ BFL:后截距_BFL:mm FFL:前截距_FFL:mm TTL:总长_TTL:mm tele:远摄比_TTL/f: mag:无焦放大率:""",
    [("f1", "f2", "d"), ("f", "f1", "d"), ("f", "f2", "d"), ("f", "f1", "f2")],
    dict(f1=100.0, f2=-150.0, d=40.0),
    design.doublet,
    "φ = 1/f₁ + 1/f₂ − d/(f₁f₂)",
    "两组焦距均须为有限值，主面间距 d ≥ 0。无焦系统显示角放大率。",
)
register(
    "achromat",
    "消色差双胶合光焦度分配",
    "几何光学",
    """f:目标焦距_f:mm V1:正镜阿贝数_V1: V2:负镜阿贝数_V2: f1:前片焦距_f1:mm f2:后片焦距_f2:mm phi1:前片光焦度:mm⁻¹ phi2:后片光焦度:mm⁻¹ dV:阿贝数差_|V1-V2|: powerRatio:光焦度放大比:""",
    [("f", "V1", "V2"), ("f1", "V1", "V2"), ("f2", "V1", "V2")],
    dict(f=100.0, V1=64.17, V2=36.37),
    design.achromat,
    "φ₁/V₁ + φ₂/V₂ = 0",
    "采用两片薄透镜密接近似。阿贝数差的建议下限为 15–20。差值过小时，各片所需光焦度的绝对值增大，系统对公差更敏感。",
)
register(
    "plate",
    "平行平板焦移与横移",
    "几何光学",
    """d:平板厚度_d:mm n:折射率_n: theta1:入射角_θ1:° theta2:折射角_θ2:° dz:轴向焦移_Δz:mm dy:光束横移_Δy:mm lray:板内斜程_L:mm opl:板内光程_OPL:mm""",
    [
        ("d", "n", "theta1"),
        ("dz", "n", "theta1"),
        ("dy", "n", "theta1"),
        ("d", "dz", "theta1"),
    ],
    dict(d=5.0, n=1.5168, theta1=30.0),
    design.plate,
    "Δz = d(1 − 1/n)\nΔy = d sin(θ₁ − θ₂) / cos θ₂",
    "轴向焦移按近轴正入射条件估算。光束横移按实际入射角计算。",
)

# 4. 成像与衍射
camera = """nx:水平像素数:px ny:垂直像素数:px px:像元尺寸_X:μm py:像元尺寸_Y:μm f:有效焦距_f:mm P:入瞳直径_D:mm L:物距_L:m
w:靶面宽:mm height:靶面高:mm diag:靶面对角线:mm H:水平全视场:° H2:水平半视场:° V:垂直全视场:° V2:垂直半视场:° T:对角全视场:° T2:对角半视场:°
ix:中心_IFOV_X:μrad iy:中心_IFOV_Y:μrad ax:像元角分辨_X:″ ay:像元角分辨_Y:″ fx:Nyquist_X:lp/mm fy:Nyquist_Y:lp/mm
cw:覆盖宽度:m ch:覆盖高度:m gx:GSD_X:mm gy:GSD_Y:mm N:标称_F#: image:投影距离:mm"""
register(
    "camera",
    "探测器与视场",
    "成像与衍射",
    camera,
    [
        ("nx", "ny", "px", "py", "P", "L", k)
        for k in "f H V T H2 V2 T2 ix iy ax ay cw ch gx gy N".split()
    ]
    + [("nx", "ny", "py", "P", "L", "f", k) for k in ("w", "fx")]
    + [("nx", "ny", "px", "P", "L", "f", k) for k in ("height", "fy")],
    dict(nx=1280.0, ny=1024.0, px=0.005, py=0.005, P=100.0, L=4000000.0, f=2000.0),
    detector,
    "FOV = 2 atan(s / 2v)\nFN = 1 / (2p)    GSD = Lp / v\nv = f  或  fL / (L − f)",
    "采用无畸变直线投影。物距 L 从物方主平面起算。远场近似要求 L ≫ f。有限共轭采用薄透镜模型，要求 L > f。\n角分辨率指中心像元张角，不计衍射。视场角、瞬时视场（IFOV）、覆盖范围、地面采样距离（GSD）或 F 数可用于反算焦距。靶面尺寸或奈奎斯特频率可用于反算像元尺寸。",
    ("远场近似", "有限共轭 · 薄透镜"),
)
register(
    "aperture",
    "焦距、口径与 F 数",
    "成像与衍射",
    "f:有效焦距_f:mm P:入瞳直径_D:mm N:标称_F#: M:倍率绝对值: W:工作_F#:",
    [tuple(s + "M") for s in ["fP", "fN", "PN", "fW", "PW"]],
    dict(f=2000.0, P=100.0, M=0.0),
    lambda v, i: aperture(v),
    "N = f / D\nNw ≈ N (1 + |m|)",
    "D 为入瞳直径。模型假定空气中近轴成像、实像倒立、瞳倍率为 1。物体位于无限远时，倍率取 0。有限共轭时，输入实际倍率的绝对值。\n常用成像范围为 F/1.4 至 F/8。F 数小于 1.2 时对像差较敏感，大于 11 时衍射影响增大。",
)
register(
    "dof",
    "镜头景深、焦深与最近对焦",
    "成像与衍射",
    """f:有效焦距_f:mm N:标称_F#: c:允许弥散圆_c:μm s:前主面物距_s:m sensorDist:物体至像面距离:m ext:调焦行程_Δv:mm
    H:超焦距_H:m sNear:近景深距离:m sFar:远景深距离:m frontDOF:前景深:m backDOF:后景深:m totalDOF:总景深_DOF:m
    dofImgHalf:单侧焦深_±δv:μm dofImg:全焦深_2δv:μm m:放大率_|m|: W:工作_F#:""",
    [
        ("f", "N", "c", "s"),
        ("f", "N", "c", "ext"),
        ("f", "c", "s", "dofImg"),
        ("f", "c", "s", "H"),
    ],
    dict(f=50.0, N=4.0, c=0.01, s=2000.0),
    design.dof,
    "H = f²/(Nc) + f    s = f²/Δv + f\nW = N(1 + |m|)    2δv = 2Wc",
    "采用空气中薄透镜近轴模型（瞳倍率 = 1），未计主面间距 HH′。允许弥散圆 c 常取 1–2 倍像元尺寸，或与衍射艾里斑比较。\n整体调焦时，给定最大调焦伸出量 Δv（相对无穷远焦面），最近物距 s 从前主面起算。物体至像面距离约为 s + f + Δv；对焦物距输入 INF 表示对焦无穷远，此时近景深为 f²/(Nc)。",
    presets=(
        ("c", "5μm", "5um"),
        ("c", "10μm", "10um"),
        ("c", "20μm", "20um"),
        ("c", "30μm", "30um"),
        ("s", "对焦 ∞", "INF"),
    ),
)
register(
    "diffraction",
    "衍射极限与采样匹配",
    "成像与衍射",
    """wl:波长_λ:nm W:工作_F#: NA:像方_NA: p:像元尺寸_p:μm nu:评价频率_ν:lp/mm wrms:波前_RMS_(λ): rAiry:艾里斑半径:μm dAiry:艾里斑直径:μm fc:衍射截止_fc:lp/mm fNyq:Nyquist_fN:lp/mm Q:采样因子_Q: dofHalf:瑞利半焦深:μm dof:全焦深_DOF:μm mtf:理想衍射_MTF: strehl:Strehl_比:""",
    [
        ("wl", "p", "nu", "wrms", k)
        for k in ("W", "NA", "rAiry", "dAiry", "fc", "Q", "dof")
    ]
    + [("wl", "W", "p", "nu", "strehl"), ("wl", "W", "Q", "nu", "wrms")],
    dict(wl=0.000532, W=4.0, p=0.005, nu=50.0, wrms=0.07),
    design.diffraction,
    "dAiry = 2.44 λ W    Q = λ W / p\nfc = 1 / (λ W)",
    "采用空气中理想圆孔的非相干调制传递函数（MTF）。采样因子 Q = 2 时，衍射截止频率等于奈奎斯特频率。斯特列尔比（Strehl）采用小像差近似。",
    presets=(
        ("wl", "248nm", "248nm"),
        ("wl", "355nm", "355nm"),
        ("wl", "532nm", "532nm"),
        ("wl", "587.6nm", "587.6nm"),
        ("wl", "632.8nm", "632.8nm"),
        ("wl", "1064nm", "1064nm"),
    ),
)

# 5. 基础换算
register(
    "length",
    "长度转换",
    "基础换算",
    " ".join(f"{k}:{n}:{k}" for k, n in zip(L, "毫米 厘米 米 微米 纳米 英寸".split())),
    [(k,) for k in L],
    dict(mm=1.0),
    lambda v, i: _convert(v, 1),
    "1 inch = 25.4 mm\n1 mm = 1000 μm",
    "长度可为正或负。单位可附在数值后，如 532 nm 或 0.6328 μm。图中显示各单位下读数绝对值的十进制数量级。",
)
register(
    "curve",
    "曲率与曲率半径",
    "基础换算",
    rc,
    ["R", "C"],
    dict(R=100.0),
    _curve,
    "C = 1 / R",
    "光轴向右为正。曲率中心位于顶点右侧时，R > 0。平面对应 R = ∞、C = 0。半径可输入 INF 或 ∞。",
)
register(
    "angle",
    "角度转换",
    "基础换算",
    " ".join(
        f"{k}:{n}:{k}"
        for k, n in zip(A, "角度 弧度 毫弧度 微弧度 角分 角秒 度分秒".split())
    ),
    [(k,) for k in A],
    {"°": 30.0},
    lambda v, i: _convert(v, 0),
    "π rad = 180°\n1° = 60′ = 3600″",
    "表达式含 pi 且未指定单位时，按弧度计算。度分秒格式中，负号作用于整个角度。例如 −0°15′20″ 表示负角。",
    presets=tuple(
        ("°", f"{a}°", str(a)) for a in (0, 15, 30, 45, 60, 90, 180, 270, 360)
    ),
)
register(
    "trig",
    "三角函数与反函数",
    "基础换算",
    "A:角度_θ:° rad:弧度:rad sin:sin: cos:cos: tan:tan: x:坐标_X: y:坐标_Y:",
    [("A",), ("rad",), ("sin",), ("cos",), ("tan",), ("x", "y")],
    dict(A=30.0),
    lambda v, i: trig({"A": v["rad"]} if "rad" in v else v),
    "tan θ = sin θ / cos θ\nθ = atan2(y, x)",
    "反函数主值范围为 arcsin ∈ [−90°, 90°]、arccos ∈ [0°, 180°]、arctan ∈ (−90°, 90°)。角度模式显示单位圆坐标，坐标模式保留输入值。周期内的解按 [0°, 360°) 列出。",
)
register(
    "triangle",
    "直角三角形",
    "基础换算",
    "a:水平边_a:mm b:高度差_b:mm h:斜边_h:mm A:倾角_α:° B:余角_β:° k:斜率_k:",
    list(combinations("abh", 2)) + list(product("abh", "ABk")),
    dict(a=3.0, b=4.0),
    triangle,
    "h² = a² + b²\nk = b / a = tan α",
    "普通模式下，边长为正，α 和 β 均为锐角。有向坡度模式须指定高度差 b、倾角 α 或斜率 k 中的至少一项。向下时 b、α、k 为负，β 为正。",
    ("普通三角形", "有向坡度"),
)


SEARCH_ALIASES: dict[str, str] = {
    "surface_spec": "面形公差 国标 gb/t 13323 13323 iso 10110 iso10110 样板 光圈 局部光圈 δn Δn sag irr power rmsi 半径公差",
    "wavefront": "波前换算 光圈 pv rms opd 光程差 透射 反射 strehl 斯特列尔 检测波长 工作波长",
    "sag": "矢高 球面矢高 球面曲率 半径反算 边缘法线角 sag sphere",
    "asphere": "非球面 偶次非球面 矢高 bfs best fit sphere 最佳拟合球面 基础球面偏离 拟合残差 去除量 去除体积 zemax evenasph 侧视图 矢高表 批量 zip",
    "fabrication": "镜片加工 中厚 边厚 ct et 定心 机械定心 夹头 留边 径厚比 体积 质量",
    "steepness": "陡度 陡度比 陡度边界 最小半径 最大曲率 标准镜 f#ts 工艺红线 caf2 duv",
    "airgap": "空气间隔 隔圈 隔圈高度 边缘间隙 轴上间隔 碰镜 检查",
    "curve": "曲率 曲率半径 倒数 平面 inf curvature radius",
    "aperture": "f数 f/# 焦距 口径 入瞳 工作f数 标称f数 倍率 aperture f-number",
    "lens_power": "单片 光焦度 弯曲因子 主面 后截距 前截距 bfl ffl 薄透镜 厚透镜",
    "doublet": "双组 组合焦距 gullstrand 主面距 总长 ttl 远摄比 无焦",
    "achromat": "消色差 双胶合 阿贝数 光焦度分配",
    "plate": "平行平板 焦移 横移 光程 斜程",
    "camera": "探测器 视场 fov ifov gsd nyquist 奈奎斯特 覆盖范围 靶面 像元 反算焦距 有限共轭 远场",
    "dof": "景深 焦深 几何焦深 超焦距 最近对焦 mod 调焦行程 弥散圆 物距 物体至像面距离",
    "diffraction": "衍射 采样 艾里斑 airy 瑞利焦深 截止频率 nyquist 奈奎斯特 mtf strehl 斯特列尔",
    "length": "长度 单位换算 mm cm m um μm nm inch 英寸 微米 纳米",
    "angle": "角度 单位换算 dms 度分秒 弧度 毫弧度 微弧度 角分 角秒 rad mrad urad μrad arcsec arcmin",
    "trig": "三角函数 反三角 sin cos tan asin acos atan atan2 坐标 象限 周期解",
    "triangle": "直角三角形 坡度 有向坡度 倾角 斜率 勾股 斜边",
}


def search_matches(keyword: str, candidates: list[str] | None = None) -> list[str]:
    """按标题、分类、公式、字段名与工程别名检索模块键（含 asphere）。"""
    kw = keyword.strip().lower()
    pool = list(candidates) if candidates is not None else [*REG.keys(), "asphere"]
    if not kw:
        return pool
    hits = []
    for k in pool:
        if k == "asphere":
            hay = "偶次非球面矢高 镜片几何 z = q(c,k,r) + Σ a2n r2n " + SEARCH_ALIASES["asphere"]
        elif k in REG:
            m = REG[k]
            field_text = " ".join(f"{fk} {name}" for fk, (name, _) in m.labels.items())
            hay = " ".join(
                (k, m.title, m.category, m.formula, field_text, SEARCH_ALIASES.get(k, ""))
            ).lower()
        else:
            continue
        if kw in hay:
            hits.append(k)
    return hits
