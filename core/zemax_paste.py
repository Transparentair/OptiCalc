"""Read a single millimetre-based Even Asphere from clipboard text."""

import math
import re
import unicodedata

from core.asphere import Surface


def _trim_tail(cells: list[str]) -> list[str]:
    while cells and cells[-1].strip() in ("", "\\"):
        cells.pop()
    if cells:
        cells[-1] = cells[-1].rstrip().removesuffix("\\")
    return cells


def column(name):
    key = re.sub(r"[\s_.\-()^/]+", "", name.lower()).removesuffix("mm")
    if key in ("radius", "radiusofcurvature", "半径", "曲率半径", "r"):
        return "R"
    if key in (
        "conic",
        "conicconstant",
        "圆锥系数",
        "圆锥常数",
        "二次曲面系数",
        "二次曲面常数",
        "k",
    ):
        return "K"
    if key in (
        "clearsemidiameter",
        "clearsemidia",
        "semidiameter",
        "semidia",
        "半口径",
        "净半口径",
        "净半径",
        "半直径",
        "通光半径",
        "通光半口径",
        "有效半口径",
    ):
        return "semi"
    if key in ("d", "diameter", "直径", "通光直径"):
        return "D"
    if key in ("type", "surfacetype", "类型", "面型", "表面类型", "面类型"):
        return "type"
    m = re.fullmatch(r"(?:par|parm|param|parameter|参数)(\d+)", key)
    if m:
        return "A" + str(2 * int(m[1]))
    m = re.fullmatch(
        r"(?:a|r|系数)(\d+)(?:nd|th|st|rd|阶)?(?:order)?(?:term|coefficient|coeff|系数|项)?|"
        r"(\d+)(?:(?:nd|th|st|rd|阶)(?:order)?(?:term|coefficient|coeff|系数|项)?|"
        r"(?:order)?(?:term|coefficient|coeff|系数|项))",
        key,
    )
    if m:
        return "A" + str(int(m[1] or m[2]))


def numeric(raw):
    value = float(raw.strip().replace("D", "E").replace("d", "e"))
    if not math.isfinite(value):
        raise ValueError("数值必须有限。")
    return value


def surface_choices(text):
    """Keep each row intact and parse only the selected surface."""
    text = unicodedata.normalize("NFKC", text).replace("\ufeff", "")
    if re.search(r"(?im)^\s*UNIT\s+(?!MM\b)\S+", text):
        raise ValueError("仅支持毫米处方。")
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        raise ValueError("剪贴板为空。")
    blocks = re.split(r"(?im)(?=^[ \t]*SURF[ \t]+\d+)", text)
    options = []
    if len(blocks) > 2:
        for block in blocks[1:]:
            if re.search(r"(?im)^\s*TYPE\s+EVENASPH\s*$", block):
                name = block.strip().splitlines()[0]
                curv = re.search(r"(?im)^\s*CURV\s+(\S+)", block)
                options.append((name + "    曲率 " + (curv[1] if curv else "—"), block))
    elif lines and "\t" in lines[0]:
        head = lines[0].split("\t")
        names = [column(x) for x in head]
        has_header = "R" in names
        if len(lines) <= 1 + int(has_header):
            return [("", text)]
        for j, line in enumerate(lines[int(has_header) :], 1):
            cols = line.split("\t")
            if has_header:

                def read(key):
                    index = names.index(key) if key in names else len(cols)
                    return cols[index].strip() if index < len(cols) else ""

                kind = read("type")
                if kind and re.sub(r"[\s_-]", "", kind.lower()) not in (
                    "evenasphere",
                    "evenasph",
                    "偶次非球面",
                    "偶次非球面型",
                ):
                    continue
                identifier = (
                    cols[0]
                    if head[0].strip("\\ ") in ("#", "面号", "Surface")
                    else str(j)
                )
                radius = read("R")
                conic = read("K")
                candidate = lines[0] + "\n" + line
            else:
                cols = _trim_tail(cols)
                start = next(
                    (
                        i
                        for i, v in enumerate(cols)
                        if re.sub(r"\s", "", v.lower())
                        in ("evenasphere", "evenasph", "偶次非球面")
                    ),
                    None,
                )
                if (
                    start is None
                    and len(cols) > 1
                    and any(
                        v.strip().lower() in ("standard", "标准面", "标准")
                        for v in cols[:2]
                    )
                ):
                    continue
                cells = cols[start + 2 :] if start is not None else cols
                if start is None and len(cells) > 17:
                    continue
                if start is None and len(cells) not in (15, 16, 17):
                    return [("", text)]
                identifier = cols[0] if start else str(j)
                radius = cells[0] if cells else ""
                conic = (
                    cells[-10 if len(cells) == 17 else -9] if len(cells) >= 9 else ""
                )
                candidate = line
            options.append((f"面 {identifier}    R {radius}    K {conic}", candidate))
    else:
        return [("", text)]
    if not options:
        raise ValueError("没有找到偶次非球面。")
    return options


def prescription(text):
    text = unicodedata.normalize("NFKC", text).replace("−", "-").replace("\ufeff", "")
    lines = [line for line in text.splitlines() if line.strip()]
    if not lines:
        raise ValueError("剪贴板为空。")
    values = {}

    def put(key, raw):
        if key is None:
            return
        if key in values:
            raise ValueError("重复列或多个光学面，请一次只复制一个面。")
        if key == "type":
            if re.sub(r"[\s_-]", "", raw.lower()) not in (
                "evenasph",
                "evenasphere",
                "偶次非球面",
                "偶次非球面型",
            ):
                raise ValueError("仅支持 Even Asphere 偶次非球面。")
            values[key] = raw
            return
        if not raw.strip() and key.startswith("A"):
            raw = "0"
        if key == "R" and raw.strip().lower() in (
            "∞",
            "inf",
            "infinity",
            "无限",
            "无穷大",
        ):
            values[key] = math.inf
        else:
            values[key] = numeric(raw)
        if key.startswith("A") and key not in {f"A{i}" for i in range(2, 17, 2)}:
            raise ValueError(f"无法导入 {key}，仅支持 A2 至 A16 偶次项。")

    if re.search(r"(?im)^\s*TYPE\s+EVENASPH\s*$", text):
        source = "ZMX 单面"
        if len(re.findall(r"(?im)^\s*SURF\s+", text)) > 1:
            raise ValueError("请只复制一个 SURF 块。")
        for line in lines:
            parts = line.split()
            op = parts[0].upper()
            if op in ("TYPE", "CURV", "DIAM", "CONI", "PARM", "UNIT"):
                if len(parts) < (3 if op == "PARM" else 2):
                    raise ValueError("ZMX 字段不完整。")
                if op == "UNIT":
                    if parts[1].upper() != "MM":
                        raise ValueError("仅支持毫米处方。")
                elif op == "PARM":
                    put("A" + str(2 * int(parts[1])), parts[2])
                elif op == "CURV":
                    c = numeric(parts[1])
                    put("R", str(1 / c) if c else "∞")
                else:
                    put({"TYPE": "type", "DIAM": "semi", "CONI": "K"}[op], parts[1])
        values.setdefault("K", 0.0)
    elif (
        len(lines) == 2
        and "\t" in lines[0]
        and "R" in [column(v) for v in lines[0].split("\t")]
    ):
        source = "编辑器表头"
        head, data = [line.split("\t") for line in lines]
        # Preserve interior empty cells (Comment, Coating) and blank parameters.
        head = _trim_tail(head)
        while len(data) > len(head) and data[-1].strip() in ("", "\\"):
            data.pop()
        if len(head) != len(data):
            raise ValueError(
                f"表头有 {len(head)} 列，数据有 {len(data)} 列。请同时复制同一范围的表头和数据。"
            )
        for key, v in zip(head, data):
            name = column(key)
            if name is None and re.search(r"\d|阶|order|coeff|系数", key, re.I):
                raise ValueError("无法识别列 " + key)
            put(name, v)
    elif len(lines) == 1 and "\t" in lines[0]:
        cells = lines[0].split("\t")
        types = [
            i
            for i, v in enumerate(cells)
            if re.sub(r"\s", "", v.lower()) in ("evenasphere", "evenasph", "偶次非球面")
        ]
        if types:
            cells = cells[types[0] + 2 :]  # skip type and comment
        cells = _trim_tail(cells)
        if len(cells) not in (15, 16, 17):
            raise ValueError("无表头请从半径复制到 A16，或同时复制表头。")
        source = "标准列顺序，按第 5 列为净半口径"
        if len(cells) == 17:
            source += "，按第 9 列为 TCE"
            cells.pop(8)
        for k, v in zip(["R", "semi", "K"], [cells[0], cells[4], cells[-9]]):
            put(k, v)
        for n, v in enumerate(cells[-8:], 1):
            put(f"A{2 * n}", v)
    else:
        source = "带名称的参数"
        for line in lines:
            parts = re.split(r"\s*[:=]\s*|\t+", line.strip(), maxsplit=1)
            if len(parts) != 2 or not column(parts[0]):
                raise ValueError("无法识别字段，请复制带表头的单面数据。")
            put(column(parts[0]), parts[1])
    if "semi" in values:
        put("D", str(2 * values["semi"]))
    if not all(k in values for k in ("R", "K", "D")) or (
        source != "ZMX 单面" and not any(k.startswith("A") for k in values)
    ):
        raise ValueError("缺少半径、口径、圆锥常数或偶次系数。")
    surface = Surface(
        values["R"],
        values["D"],
        values["K"],
        tuple(values.get(f"A{i}", 0.0) for i in range(2, 17, 2)),
    )
    if not math.isfinite(surface.sag(surface.D / 2)[0]):
        raise ValueError("处方在外缘超出定义域。")
    return source, surface
