"""Explicit, provenance-tracked cross-module parameter transfer (ContextBridge).

Rules enforced:
1. Multi-source provenance: each field records its own source module title and value.
2. Non-square pixel axis selection: camera px != py requires explicit axis choice before applying to diffraction.p.
3. Upstream staleness detection: changing camera/aperture f, P, N, L increments the imaging revision;
   dof.W computed from an older revision is marked stale and blocked from blind transfer to diffraction.
4. Reverse-mode protection: never silently overwrite incompatible knowns/locks; offer switching mode with undo backup.
5. Physical safety:
   - surface_spec -> wavefront passes ONLY de-powered residual pv (plus wlTest, kpr), never N.
     If sourced from rms/rmsW (rmsInput=True), the estimate tag is mandatory, and wlUse must be confirmed.
   - camera -> dof NEVER silently overwrites circle of confusion c; user picks keep / 1×p / 2×p.
   - lens_power <-> fabrication passes ONLY R1, R2, CT (never D/CA/d1/d2).
   - sag -> steepness passes ONLY D and |R| (when R is finite).
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
from core.catalog import REG


@dataclass
class Entry:
    value: float
    source_key: str
    source_title: str
    revision: int
    extra: dict = field(default_factory=dict)


@dataclass
class Offer:
    target_key: str
    fields: dict[str, Entry] = field(default_factory=dict)
    stale_fields: dict[str, str] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    needs_pixel_axis: tuple[float, float] | None = None
    needs_coc_choice: float | None = None
    signature: str = ""

    @property
    def usable(self) -> bool:
        return bool(self.fields)


class ContextBridge:
    """Tracks validated values across modules without mutating any editor automatically."""

    def __init__(self) -> None:
        self.enabled: bool = True
        self.imaging_rev: int = 0
        self.entries: dict[str, dict[str, Entry]] = {}
        self.dismissed: dict[str, str] = {}

    def record(self, key: str, data: dict, valid: bool) -> None:
        if not valid or not data:
            return
        title = {
            "surface_spec": "面形公差",
            "wavefront": "波前换算",
            "sag": "矢高 · 球面",
            "asphere": "偶次非球面",
            "steepness": "陡度边界",
            "fabrication": "镜片加工",
            "lens_power": "单片",
            "camera": "探测器与视场",
            "aperture": "F 数与口径",
            "dof": "景深与对焦",
            "diffraction": "衍射与采样",
            "angle": "角度",
            "trig": "三角函数",
        }.get(key, REG[key].title if key in REG else key)

        prev = self.entries.get(key, {})
        bucket: dict[str, Entry] = {}

        def changed(fields: tuple[str, ...]) -> bool:
            for fk in fields:
                if fk not in data or data[fk] is None:
                    continue
                old = prev.get(fk)
                if old is None:
                    return True
                try:
                    if not math.isclose(float(old.value), float(data[fk]), rel_tol=1e-12, abs_tol=1e-15):
                        return True
                except (TypeError, ValueError):
                    if old.value != data[fk]:
                        return True
            return False

        if key in ("camera", "aperture"):
            core = ("f", "P", "N", "L") if key == "camera" else ("f", "P", "N")
            if changed(core):
                self.imaging_rev += 1
            rev = self.imaging_rev
        else:
            rev = self.imaging_rev

        for fk, val in data.items():
            if val is None or isinstance(val, (list, tuple, dict, bool)):
                continue
            extra = {}
            if key == "surface_spec" and fk == "pv":
                extra["rmsInput"] = bool(data.get("rmsInput", False))
                extra["kpr"] = data.get("kpr")
            bucket[fk] = Entry(value=float(val), source_key=key, source_title=title, revision=rev, extra=extra)
        self.entries[key] = bucket

    def get_entry(self, source_key: str, field_key: str) -> Entry | None:
        return self.entries.get(source_key, {}).get(field_key)

    def _differs(self, target_data: dict, field_key: str, value: float) -> bool:
        if field_key not in target_data or target_data[field_key] is None:
            return True
        cur = target_data[field_key]
        if math.isinf(value) and math.isinf(cur):
            return (value > 0) != (cur > 0)
        if not (math.isfinite(value) and math.isfinite(cur)):
            return True
        return not math.isclose(cur, value, rel_tol=1e-9, abs_tol=1e-12)

    def build_offer(self, target_key: str, target_data: dict, current_pair: tuple[str, ...]) -> Offer | None:
        if not self.enabled:
            return None
        offer = Offer(target_key=target_key)

        if target_key == "wavefront":
            src = self.entries.get("surface_spec", {})
            pv = src.get("pv")
            wl = src.get("wlTest")
            kpr = src.get("kpr")
            if pv and wl and kpr:
                if any(self._differs(target_data, k, e.value) for k, e in (("hPV", pv), ("wlTest", wl), ("kpr", kpr))):
                    offer.fields = {"wlTest": wl, "kpr": kpr, "hPV": pv}
                    if pv.extra.get("rmsInput"):
                        offer.warnings.append("由 RMSi × k 估算（未计 Power，仅供参考）")
                    else:
                        offer.warnings.append("去 Power 残余 PV（未计 Power）")
                    offer.warnings.append("请核对工作波长 λ")

        elif target_key == "dof":
            cam = self.entries.get("camera", {})
            apt = self.entries.get("aperture", {})
            f_e = cam.get("f") or apt.get("f")
            n_e = cam.get("N") or apt.get("N")
            s_e = cam.get("L")
            if f_e and self._differs(target_data, "f", f_e.value):
                offer.fields["f"] = f_e
            if n_e and self._differs(target_data, "N", n_e.value):
                offer.fields["N"] = n_e
            if s_e and math.isfinite(f_e.value if f_e else target_data.get("f", 0)):
                f_chk = f_e.value if f_e else target_data.get("f", 0)
                if s_e.value > f_chk and self._differs(target_data, "s", s_e.value):
                    offer.fields["s"] = s_e
            px = cam.get("px")
            py = cam.get("py")
            if px and py:
                p_ref = min(px.value, py.value)
                offer.needs_coc_choice = p_ref
                if not offer.fields:
                    return None
                offer.warnings.append("弥散圆 c 不自动覆盖")

        elif target_key == "diffraction":
            dof = self.entries.get("dof", {})
            apt = self.entries.get("aperture", {})
            cam = self.entries.get("camera", {})
            w_e = dof.get("W") or apt.get("W")
            if w_e:
                if w_e.source_key == "dof" and w_e.revision < self.imaging_rev:
                    offer.stale_fields["W"] = "W 已过期（上游焦距/口径/物距已变更，请先刷新景深与对焦）"
                elif w_e.value >= 0.5 and self._differs(target_data, "W", w_e.value):
                    offer.fields["W"] = w_e
            px = cam.get("px")
            py = cam.get("py")
            if px and py:
                if math.isclose(px.value, py.value, rel_tol=1e-12, abs_tol=1e-15):
                    if self._differs(target_data, "p", px.value):
                        offer.fields["p"] = px
                else:
                    offer.needs_pixel_axis = (px.value, py.value)
                    offer.fields["p"] = px
                    offer.warnings.append("非方形像元，请选轴")

        elif target_key == "aperture":
            cam = self.entries.get("camera", {})
            for k in ("f", "P"):
                e = cam.get(k)
                if e and self._differs(target_data, k, e.value):
                    offer.fields[k] = e

        elif target_key == "fabrication":
            lp = self.entries.get("lens_power", {})
            for k in ("R1", "R2", "CT"):
                e = lp.get(k)
                if e and (k != "CT" or e.value > 0) and self._differs(target_data, k, e.value):
                    offer.fields[k] = e

        elif target_key == "lens_power":
            fb = self.entries.get("fabrication", {})
            for k in ("R1", "R2", "CT"):
                e = fb.get(k)
                if e and self._differs(target_data, k, e.value):
                    offer.fields[k] = e

        elif target_key == "steepness":
            sag = self.entries.get("sag", {})
            d_e = sag.get("D")
            r_e = sag.get("R")
            if d_e and d_e.value > 0 and self._differs(target_data, "D", d_e.value):
                offer.fields["D"] = d_e
            if r_e and math.isfinite(r_e.value) and r_e.value != 0:
                abs_r = abs(r_e.value)
                if self._differs(target_data, "Rmin", abs_r):
                    offer.fields["Rmin"] = Entry(abs_r, r_e.source_key, r_e.source_title, r_e.revision)

        if not offer.fields and not offer.stale_fields:
            return None

        parts = [
            f"{k}={e.value:.12g}@{e.source_key}:{e.revision}:{e.extra.get('rmsInput', '')}"
            for k, e in sorted(offer.fields.items())
        ] + [f"stale:{k}:{self.imaging_rev}" for k in sorted(offer.stale_fields)]
        offer.signature = f"{target_key}|{'|'.join(parts)}"
        if self.dismissed.get(target_key) == offer.signature:
            return None
        return offer

    def dismiss(self, offer: Offer) -> None:
        self.dismissed[offer.target_key] = offer.signature
