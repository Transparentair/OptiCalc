from core.catalog import REG, calculate
from core.units import parse
import pytest, math


@pytest.mark.parametrize("k", REG)
def test_modes(k):
    mod = REG[k]
    for i in range(len(mod.models) or 1):
        expected = calculate(k, mod.seed, i)
        for mode in mod.modes:
            if k == "triangle" and i and not set(mode) & set("Abk"):
                with pytest.raises(ValueError):
                    calculate(k, {j: expected[j] for j in mode}, i)
                continue
            d = calculate(k, {j: expected[j] for j in mode}, i)
            for j, x in expected.items():
                if k == "surface_spec" and j == "rmsInput":
                    assert d[j] is bool({"rmsW", "rms"}.intersection(mode))
                    continue
                assert d[j] == pytest.approx(x, rel=1e-11), (mode, j, d)


def test_plane():
    assert calculate("sag", dict(C=0, D=10))["z"] == 0
    assert math.isinf(calculate("sag", dict(r=5, z=0))["R"])
    with pytest.raises(ValueError):
        calculate("sag", dict(C=0, z=0))


def test_finite():
    with pytest.raises(ValueError):
        calculate("camera", REG["camera"].seed | {"L": 2000}, 1)
    with pytest.raises(ValueError):
        calculate("camera", REG["camera"].seed | {"nx": 1.1})
