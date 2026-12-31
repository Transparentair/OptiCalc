"""Axisymmetric even aspheres. Lengths in mm, slopes in mm/mm."""

from dataclasses import dataclass
import math
import numpy as np
from scipy.optimize import brentq
from scipy.integrate import quad

MODES = ("最小 RMS · 允许偏移", "最小 RMS · 共顶点", "最小去除体积")
WEIGHTS = ("半径加权 · 1000 段", "径向等权 · 1000 点", "Zemax 对照 · 近似")


def sampling(a, b, weighted):
    r = np.linspace(a, b, 1001 if weighted else 1000)
    return r, r / r.sum() if weighted else np.full_like(r, 1 / len(r))


def conic(r, c, k=0.0):
    r = np.asarray(r, dtype=float)
    rad = 1 - (1 + k) * (c * r) ** 2
    root = np.sqrt(np.where(rad < -2e-15, np.nan, np.maximum(rad, 0)))
    with np.errstate(divide="ignore", invalid="ignore"):
        return c * r * r / (1 + root), c * r / root


@dataclass(frozen=True)
class Surface:
    R: float
    D: float
    K: float
    coeff: tuple = ()

    def __post_init__(self):
        if (
            math.isnan(self.R)
            or self.R == 0
            or self.D <= 0
            or len(self.coeff) > 8
            or not all(map(math.isfinite, (self.D, self.K, *self.coeff)))
        ):
            raise ValueError("检查处方，D 须为正，R 不可为零，平面请输入 ∞。")

    def sag(self, r, reference=None):
        r = np.asarray(r, dtype=float)
        z, p = conic(r, 1 / self.R, self.K)
        if reference is not None:
            # Rationalize both root and curvature differences for shallow departures.
            c, q = 1 / self.R, reference
            s, slope = conic(r, q)
            u = np.maximum(0, 1 - (1 + self.K) * (c * r) ** 2) ** 0.5
            v = np.maximum(0, 1 - (q * r) ** 2) ** 0.5
            with np.errstate(invalid="ignore", divide="ignore"):
                gap = ((c - q) * (c + q) + self.K * c * c) * r * r / (u + v)
                gap = np.where(u + v == 0, 0, gap)
                z = np.where(
                    np.isfinite(s + z),
                    r * r * ((c - q) + q * gap / (1 + v)) / (1 + u),
                    np.nan,
                )
                p = np.where(u * v > 0, r * ((c - q) + q * gap / v) / u, p - slope)
        for n, v in enumerate(self.coeff, 1):
            if v:
                z = z + v * r ** (2 * n)
                p = p + 2 * n * v * r ** (2 * n - 1)
        return z, p


def minimize(fun, lo, hi):
    ratio = (math.sqrt(5) - 1) / 2
    x, y = hi - ratio * (hi - lo), lo + ratio * (hi - lo)
    fx, fy = fun(x), fun(y)
    for _ in range(72):
        if fx < fy:
            hi, y, fy = y, x, fx
            x = hi - ratio * (hi - lo)
            fx = fun(x)
        else:
            lo, x, fx = x, y, fy
            y = lo + ratio * (hi - lo)
            fy = fun(y)
    return x if fx < fy else y


def extrema(surface, c, grid):
    """Bracket stationary radii, including zones close to a vertical edge."""
    diff = surface.sag(grid, c)[1]
    idx = np.flatnonzero(np.signbit(diff[:-1]) != np.signbit(diff[1:]))
    left, right = grid[idx], grid[idx + 1]
    if idx.size:
        for _ in range(42):
            mid = (left + right) / 2
            sign = np.signbit(surface.sag(mid, c)[1])
            same = sign == np.signbit(diff[idx])
            left, right = np.where(same, mid, left), np.where(same, right, mid)
    return np.unique(np.r_[grid[0], left, grid[-1]])


def rms(x, w):
    return np.sqrt(np.dot(w, x * x))


@dataclass(frozen=True)
class Fit:
    surface: Surface
    a: float
    b: float
    mode: int
    side: int
    c: float
    h: float
    volume: float | None
    weighted: bool

    @property
    def radius(self):
        return 1 / self.c if self.c else math.inf

    def rows(self, r):
        z, p = self.surface.sag(r)
        base = conic(r, 1 / self.surface.R)[0]
        s, q = conic(r, self.c)
        d, delta = self.surface.sag(r, self.c)
        residual = d - self.h
        if self.mode == 2 and np.any(self.side * residual > 1e-10):
            raise ValueError("检测到负去除量，请复核拟合范围。")
        remove = (
            np.maximum(0, -self.side * residual)
            if self.mode == 2
            else np.full_like(z, np.nan)
        )
        with np.errstate(invalid="ignore"):
            return np.column_stack(
                (
                    r,
                    z,
                    s,
                    d,
                    remove,
                    p,
                    q,
                    abs(delta),
                    base,
                    self.surface.sag(r, 1 / self.surface.R)[0],
                    s + self.h,
                    residual,
                )
            )

    def reference_rows(self, r):
        """OpticStudio 2026 R1 Sag Table presentation observed in RMS with offset."""
        rows = self.rows(r)
        if self.mode == 0:
            rows[:, 2] -= self.h
            rows[:, 3] += self.h
        return rows

    def summary(self, reference=False):
        grid, w = sampling(self.a, self.b, self.weighted)
        rows = self.rows(grid)
        stats = []
        for col, c in ((9, 1 / self.surface.R), (11, self.c)):
            d = rows[:, col]
            if not np.isfinite(d).all():
                stats.append(None)
                continue
            r = extrema(self.surface, c, np.linspace(self.a, self.b, 16385))
            values = self.rows(r)[:, col]
            i = np.argmax(abs(values))
            stats.append(
                (
                    1000 * d[-1],
                    1000 * abs(values[i]),
                    r[i],
                    1000 * np.ptp(values),
                    1000 * rms(d, w),
                )
            )
        if reference and not self.weighted:
            grid, w = sampling(self.a, self.b, True)
            rows = self.rows(grid)
        slope = rows[:, 7]
        return stats, (np.max(abs(slope)), rms(slope, w)), rms(rows[:, 4], w) * 1000


def fit(surface, a=0, b=None, mode=0, side=-1, weighted=True):
    b = surface.D / 2 if b is None else b
    if not 0 <= a < b <= surface.D / 2 or mode not in range(3) or side not in (-1, 1):
        raise ValueError("区间须满足 0 ≤ 内半径 < 外半径 ≤ D/2。")
    r, w = sampling(a, b, weighted)
    z, _ = surface.sag(r)
    if not np.isfinite(z).all():
        raise ValueError("非球面超出实数定义域，请检查 K、半径与口径。")
    if (surface.K == 0 or math.isinf(surface.R)) and not any(surface.coeff):
        return Fit(
            surface,
            a,
            b,
            mode,
            side,
            1 / surface.R,
            0.0,
            0.0 if mode == 2 else None,
            weighted,
        )

    # The area average of a sphere follows from integrating sqrt(1-c²r²)
    # in r². Rationalization keeps the plane limit well conditioned.
    def sphere_mean(c):
        u, v = np.sqrt(np.maximum(0, 1 - (c * np.array([a, b])) ** 2))
        return c * (a * a / (1 + u) + b * b / (1 + v)) / 2 - c**3 * (
            b * b - a * a
        ) ** 2 / (6 * (u + v) ** 3)

    def objective(c):
        d = surface.sag(r, c)[0]
        if mode == 2:
            return np.max(side * d) + side * sphere_mean(c)
        return np.dot(w, (d - (np.dot(w, d) if mode == 0 else 0)) ** 2)

    grid = np.linspace(-1 / b, 1 / b, 81)
    cost = np.array([objective(x) for x in grid])
    candidates = [0.0, -1 / b, 1 / b]
    if abs(1 / surface.R) <= 1 / b:
        candidates.append(1 / surface.R)
    for i in range(1, len(grid) - 1):
        if cost[i] <= min(cost[i - 1], cost[i + 1]):
            candidates.append(minimize(objective, grid[i - 1], grid[i + 1]))
    for i, j in [(0, 1), (-1, -2)]:
        if cost[i] <= cost[j]:
            candidates.append(minimize(objective, *sorted((grid[i], grid[j]))))
    c = min(candidates, key=objective)
    # Polish RMS stationary points using the analytic curvature derivative.
    if mode != 2:

        def gradient(x):
            d = surface.sag(r, x)[0]
            root = np.sqrt(1 - (x * r) ** 2)
            return np.dot(
                w,
                ((np.dot(w, d) if mode == 0 else 0) - d) * r * r / (root * (1 + root)),
            )

        lo, hi = (
            max(c - 0.025 / b, (-1 + 1e-14) / b),
            min(c + 0.025 / b, (1 - 1e-14) / b),
        )
        if gradient(lo) < 0 < gradient(hi):
            c = brentq(gradient, lo, hi, xtol=1e-30, rtol=1e-15)
    h = np.dot(w, surface.sag(r, c)[0]) if mode == 0 else 0.0
    volume = None
    if mode == 2:

        def contact(x):
            t = extrema(surface, x, r)
            return np.max(side * surface.sag(t, x)[0])

        def refined(x):
            return contact(x) + side * sphere_mean(x)

        other = minimize(refined, max(-1 / b, c - 0.025 / b), min(1 / b, c + 0.025 / b))
        c = min((c, other), key=refined)
        fine = np.unique(
            np.r_[
                np.linspace(a, b, 16385),
                a + (b - a) * np.sin(np.linspace(0, np.pi / 2, 4097)) ** 2,
            ]
        )

        # Area mean of dS/dc equals its value at root=(u+v)/2.
        # Its radius separates contacts with opposite volume derivatives.
        def balance(x):
            u, v = np.sqrt(np.maximum(0, 1 - (x * np.array([a, b])) ** 2))
            split = np.sqrt(
                (a * a + b * b) / 2 + (x * (b * b - a * a) / (u + v)) ** 2 / 4
            )
            radii = extrema(surface, x, fine)
            d = side * surface.sag(radii, x)[0]
            return side * (max(d[radii <= split]) - max(d[radii >= split]))

        lo, hi = max(c - 0.025 / b, -1 / b), min(c + 0.025 / b, 1 / b)
        if balance(lo) < 0 < balance(hi):
            c = brentq(balance, lo, hi, xtol=1e-30, rtol=1e-15)
        t = extrema(surface, c, fine)
        h = side * np.max(side * surface.sag(t, c)[0])
        if abs(h) < 8 * np.finfo(float).eps * np.max(abs(z)):
            h = 0.0
        depth = side * (h - surface.sag(fine, c)[0])
        if np.min(depth) < -1e-10:
            raise ValueError("去除深度复核失败，请检查输入。")

        def integrand(x):
            return 2 * math.pi * x * side * (h - surface.sag(x, c)[0])

        volume, err = quad(integrand, a, b, epsabs=1e-13, epsrel=1e-11, points=t[1:-1])
        if volume < -1e-12 or err > max(1e-12, abs(volume) * 1e-9):
            raise ValueError("体积积分未收敛，请检查输入。")
        volume = max(volume, 0.0)
    return Fit(surface, a, b, mode, side, c, h, volume, weighted)
