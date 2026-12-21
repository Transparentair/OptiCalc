"""单位倍率表示一个显示单位含多少内部单位。表达式只接受整体后缀。"""

import ast, math as m, operator as op, re
from scipy.constants import inch
from decimal import Decimal, localcontext

L = {"mm": 1, "cm": 10, "m": 1000, "μm": 0.001, "nm": 1e-6, "inch": inch * 1000}
C = {"mm⁻¹": 1, "cm⁻¹": 0.1, "m⁻¹": 0.001}
A = {
    "°": 1,
    "rad": 180 / m.pi,
    "mrad": 0.18 / m.pi,
    "μrad": 0.00018 / m.pi,
    "′": 1 / 60,
    "″": 1 / 3600,
    "DMS": 1,
}
S = {"": 1}
TABLE = {
    u: g
    for g in (L, C, A, S, {"lp/mm": 1}, {"g/cm³": 1}, {"cm³": 1}, {"g": 1}, {"px": 1})
    for u in g
}
OPS = {
    ast.Add: op.add,
    ast.Sub: op.sub,
    ast.Mult: op.mul,
    ast.Div: op.truediv,
    ast.Pow: op.pow,
}
FN = {
    "sqrt": m.sqrt,
    "abs": abs,
    "sin": m.sin,
    "cos": m.cos,
    "tan": m.tan,
    "log": m.log,
    "exp": m.exp,
}


def _calc(n, depth=0):
    if depth > 14:
        raise ValueError("表达式嵌套过深")
    rec = lambda t: _calc(t, depth + 1)
    if isinstance(n, ast.Constant) and type(n.value) in (int, float):
        x = float(n.value)
    elif isinstance(n, ast.Name) and n.id in ("pi", "e"):
        x = getattr(m, n.id)
    elif isinstance(n, ast.UnaryOp) and type(n.op) in (ast.UAdd, ast.USub):
        x = rec(n.operand) * (-1 if isinstance(n.op, ast.USub) else 1)
    elif isinstance(n, ast.BinOp) and type(n.op) in OPS:
        a, b = rec(n.left), rec(n.right)
        if isinstance(n.op, ast.Pow) and abs(b) > 308:
            raise ValueError("指数绝对值上限为 308")
        x = OPS[type(n.op)](a, b)
    elif (
        isinstance(n, ast.Call)
        and isinstance(n.func, ast.Name)
        and n.func.id in FN
        and len(n.args) == 1
        and not n.keywords
    ):
        x = FN[n.func.id](rec(n.args[0]))
    else:
        raise ValueError("不支持的表达式")
    if isinstance(x, complex) or not m.isfinite(x):
        raise ValueError("结果超出实数范围")
    return x


def parse(raw: str, unit: str = "", radius: bool = False) -> float:
    """解析受限数学式，按默认或末尾显式单位转内部值。裸 pi 角度按弧度。错误抛 ValueError。"""
    s = (
        raw.strip()
        .lower()
        .replace("π", "pi")
        .replace("−", "-")
        .replace("µ", "μ")
        .replace("um", "μm")
        .replace("urad", "μrad")
        .replace("arcsec", "″")
        .replace("arcmin", "′")
        .replace("deg", "°")
        .replace("^-1", "⁻¹")
        .replace("'", "′")
        .replace('"', "″")
    )
    if not s or len(s) > 128:
        raise ValueError("输入长度须为 1 至 128 个字符")
    if radius and re.fullmatch(r"[+-]?(inf(inity)?|∞)(\s*(m|cm|mm|μm|nm|inch))?", s):
        return m.inf
    group = TABLE[unit]
    if group is A:
        t = re.fullmatch(
            r"([+-]?)(\d+)\s*[°:]\s*(\d+)(?:[′:]\s*(\d+(?:\.\d*)?)″?|′)?", s
        )
        if t:
            sign, d, b, c = t.groups()
            if int(b) >= 60 or float(c or 0) >= 60:
                raise ValueError("分、秒须小于 60")
            return (-1 if sign == "-" else 1) * (
                int(d) + int(b) / 60 + float(c or 0) / 3600
            )
    for u in sorted(group, key=len, reverse=True):
        if u and s.endswith(u.lower()):
            unit, s = u, s[: -len(u)].strip()
            break
    else:
        if group is A and "pi" in s:
            unit = "rad"
    s = s.replace("^", "**")
    if (
        re.search(r"[^a-z0-9.+*/() \-]", s)
        or s.count("(") > 14
        or any(abs(int(e)) > 308 for e in re.findall(r"(?:\d|\.)e([+-]?\d+)", s))
    ):
        raise ValueError("单位、字符、括号或指数不符合输入规则")
    try:
        x = _calc(ast.parse(s, mode="eval").body)
        y = x * group[unit]
        if not m.isfinite(y) or (x and not y):
            raise ValueError("单位换算超出范围")
        return y
    except SyntaxError:
        raise ValueError("数值或表达式不完整") from None
    except ZeroDivisionError:
        raise ValueError("分母不能为零") from None
    except OverflowError:
        raise ValueError("数值溢出") from None
    except ValueError as e:
        raise ValueError(
            "超出函数定义域" if str(e) == "math domain error" else str(e)
        ) from None


def dms(a: float, digits: int = 5) -> str:
    """度转带整体符号的度分秒，按总角秒舍入后再拆分。"""
    with localcontext() as ctx:
        ctx.prec = 350
        scale = 10**digits
        ticks = round(Decimal(str(abs(a))) * 3600 * scale)
        d, r = divmod(ticks, 3600 * scale)
        b, c = divmod(r, 60 * scale)
        sec = format(Decimal(c) / scale, "f")
        return ("-" if a < 0 and ticks else "") + f"{d}°{b:02}′{sec}″"


def show(
    x: float | None, u: str = "", p: int = 8, style: str = "自动", trim: bool = True
) -> str:
    """内部量转显示字符串；p 为有效位或固定小数位，未定义值为 None。"""
    if x is None or m.isnan(x):
        return "无定义"
    if m.isinf(x):
        return "∞"
    if u == "DMS":
        return dms(x, max(0, p - 3) if style != "固定小数" else p)
    v = x / TABLE[u][u]
    if not m.isfinite(v):
        return "显示溢出"
    spec = (
        f".{p}f"
        if style == "固定小数"
        else f".{p - 1}e"
        if style == "科学计数"
        else ("" if trim else "#") + f".{p}g"
    )
    base, sep, exp = format(v or 0.0, spec).partition("e")
    if trim and "." in base:
        base = base.rstrip("0").rstrip(".")
    if base.startswith("-") and float(base) == 0:
        base = base[1:]
    return base + sep + exp
