from core.units import *
import pytest


@pytest.mark.parametrize(
    "s,u,value",
    [
        ("pi/4", "°", 45),
        ("180°", "rad", 180),
        ("1inch", "mm", 25.4),
        ("-0°30′0″", "°", -0.5),
        ("1arcsec", "°", 1 / 3600),
        ("532nm", "mm", 0.000532),
        ("0.6328um", "mm", 0.0006328),
        ("sqrt(2)**2", "", 2),
        ("1/18", "", 1 / 18),
        ("1.25e-4", "", 0.000125),
        ("0.5rad", "°", 28.64788975654),
        ("10urad", "rad", 0.000572957795),
    ],
)
def test_parsing(s, u, value):
    assert parse(s, u) == pytest.approx(value)


def test_format():
    assert show(180, "rad", 15) == "3.14159265358979"
    assert show(1 / 3600, "μrad", 10) == "4.848136811"
    assert dms(-1.9999999999999, 4) == "-2°00′0″"
    assert show(-0.0) == "0"
    for u in (*L, *C, *A):
        assert parse(show(-0.125, u, 15), u) == pytest.approx(-0.125, rel=1e-12)
    for s in ("INF", "Infinity", "∞"):
        assert parse(s, "mm", True) == m.inf


@pytest.mark.parametrize(
    "s",
    [
        "0/0",
        "1e999",
        "1e-400",
        "2**9999",
        "sqrt(-1)",
        "1j",
        "nan",
        "inf",
        "a.b",
        "(1,2)",
        "9" * 129,
        "(" * 16 + "1" + ")" * 16,
        '__import__("os")',
        "30°60′",
        "1mm",
    ],
)
def test_invalid(s):
    with pytest.raises(ValueError):
        parse(s, "°")
