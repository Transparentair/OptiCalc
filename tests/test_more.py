import pytest, math
from core.catalog import calculate, REG
from core.units import show, parse
from core.optics import triangle, trig


@pytest.mark.parametrize("k,v", [("k", -0.75), ("b", -3.0), ("A", -36.86989764584402)])
def test_signed(k, v):
    out = triangle({"a": 4, k: v}, True)
    assert out["b"] == pytest.approx(-3)
    assert out["h"] == pytest.approx(5)
    assert out["A"] == pytest.approx(-36.86989764584402)


@pytest.mark.parametrize(
    "s",
    [
        "1e309",
        "1e-309",
        "1.e-309",
        "1/0",
        "10**309",
        "(-2)**0.5",
        "1e308*1e308",
        "sin(1,2)",
        "sqrt(1,2)",
        "open(1)",
        "1<<20",
        "[1]",
        "{}.keys()",
        "(lambda:2)()",
    ],
)
def test_reject(s):
    with pytest.raises(ValueError):
        parse(s)


def test_extremes():
    assert show(-1e-13, "", 3, "固定小数") == "0"
    assert show(1e12, "", 4, "科学计数", False) == "1.000e+12"
    assert show(None) == "无定义"
    with pytest.raises(ValueError):
        calculate("curve", {"C": 1e-320})
    with pytest.raises(ValueError):
        calculate("camera", REG["camera"].seed | {"nx": 1e308})
    assert calculate("sag", {"R": -1e12, "r": 0.001})["z"] == pytest.approx(
        -5e-19, rel=1e-13, abs=0
    )
    assert trig(dict(cos=-1))["solutions"] == [180]
    assert trig(dict(tan=-1))["solutions"] == pytest.approx([135, 315])
    assert trig(dict(sin=-1))["solutions"] == [270]
    assert parse("1.57mrad", "°") == pytest.approx(0.089954373956)
