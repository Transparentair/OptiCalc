from core.optics import *
import pytest
from pytest import approx


@pytest.mark.parametrize(
    "r,c", [(100, 0.01), (-200, -0.005), (m.inf, 0), (1e200, 1e-200)]
)
def test_curve(r, c):
    assert reciprocal(r, True) == c and reciprocal(c) == r


def test_trig():
    assert trig(dict(A=30))["sin"] == approx(0.5)
    assert trig(dict(A=60))["cos"] == approx(0.5)
    assert trig(dict(A=45))["tan"] == approx(1)
    assert trig(dict(sin=0.5))["solutions"] == approx([30, 150])
    assert trig(dict(x=-1, y=1))["A"] == 135
    assert trig(dict(A=-450))["tan"] is None
    assert trig(dict(A=90 - 1e-8))["tan"] > 1e9
    assert trig(dict(sin=-1e-16))["solutions"] == approx([0.0, 180.0])
    assert trig(dict(tan=-1e-16))["solutions"] == approx([0.0, 180.0])
    assert all(0 <= s < 360 for s in trig(dict(sin=-1e-16))["solutions"])


def test_triangle():
    assert triangle(dict(a=3, b=4))["h"] == 5
    assert triangle(dict(h=5, k=0.75))["b"] == approx(3)
    assert triangle(dict(a=1.0, k=1e12))["b"] == approx(1e12, rel=1e-14)
    assert triangle(dict(a=1.0, k=1e16))["b"] == approx(1e16, rel=1e-14)
    assert triangle(dict(h=5.0, k=1e200))["b"] == approx(5.0)


@pytest.mark.parametrize(
    "R,r,z",
    [
        (100, 50, 13.3974596215561),
        (-100, 50, -13.3974596215561),
        (1e100, 1, 5e-101),
        (5, 5, 5),
    ],
)
def test_sag(R, r, z):
    assert sphere(dict(R=R, D=r * 2))["z"] == approx(z, rel=1e-13, abs=0)
    assert sphere(dict(R=R, D=r * 2))["ratio"] == approx(abs(r / R))
    assert sphere(dict(r=r, z=z))["R"] == approx(R)
    assert sphere(dict(C=1 / R, z=z))["r"] == approx(r)


@pytest.mark.parametrize("R", [100.0, -50.0, 0.3, 7.0, 1e10])
def test_sag_near_equator(R):
    out = sphere({"R": R, "z": m.nextafter(R, 0.0)})
    assert out["r"] <= abs(R)
    assert out["ratio"] <= 1.0


def test_camera():
    assert aperture(dict(f=2000, P=100))["N"] == 20
    v = dict(nx=1280, ny=1024, px=0.005, py=0.005, P=100, f=2000, L=4000)
    d = detector(v)
    assert (d["w"], d["height"], d["fx"]) == (6.4, 5.12, 100)
    assert detector(v, True)["cw"] == 6.4
    for mode in [True, False]:
        for k in ("H", "T", "gx", "N"):
            w = v.copy()
            w.pop("f")
            w[k] = detector(v, mode)[k]
            assert detector(w, mode)["f"] == approx(2000)


@pytest.mark.parametrize(
    "fn,v",
    [
        (trig, dict(x=0, y=0)),
        (trig, dict(sin=1.001)),
        (sphere, dict(R=1, r=2)),
        (sphere, dict(z=-2, R=5)),
        (sphere, dict(z=3, r=2)),
        (triangle, dict(h=3, a=4)),
        (sphere, dict(R=0, r=1)),
        (sphere, dict(r=1e200, z=1e-200)),
    ],
)
def test_bad(fn, v):
    with pytest.raises(ValueError):
        fn(v)
