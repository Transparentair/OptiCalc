from copy import deepcopy

import pytest
from PySide6.QtTest import QTest

from core.catalog import REG, calculate
from services.storage import DEFAULT
from ui.bench import BenchEditor, BenchWindow


@pytest.mark.parametrize("key", REG)
def test_bench_modes(app, key):
    m = REG[key]
    ed = BenchEditor(key, deepcopy(DEFAULT))
    ed.show()
    for model in range(len(m.models) or 1):
        data = calculate(key, m.seed, model)
        for i, pair in enumerate(m.modes):
            ed.restore(dict(model=model, mode=i, units={}, values={k: data[k] for k in pair}))
            assert ed.mode == i
            assert ed.main not in pair
            assert ed.valid == ed.allowed(pair)
            if not ed.valid:
                assert not ed.copy_main.isEnabled() and ed.feedback.isVisible()
                continue
            assert ed.copy_main.isEnabled()
            assert ed._format(ed.main) in ed.value.text()
            assert all(ed.rows[k].isVisible() for k in pair)
            if not ed.direct:
                assert all(ed.fields[k].isReadOnly() == (k not in pair) for k in ed.fields)
            if ed.more.isVisible():
                ed.more.click()
                assert all(w.isVisible() for w in ed.rows.values())
                ed.more.click()
    ed.reset()
    for i in range(ed.goal.count()):
        ed.pick_goal(i)
        assert ed.main == ed.goal.itemData(i)
        assert not ed.timer.isActive()
    ed.close()


def test_bench_workflow(app, tmp_path):
    w = BenchWindow(tmp_path, False)
    w.show()
    w.open_module("sag")
    p = w.page
    p.pick_goal(p.goal.findData("R"))
    p.fields["z"].selectAll()
    QTest.keyClicks(p.fields["z"], "10")
    assert p.data["R"] == 130
    p.commit()
    p._edit("z", "60")
    assert not p.valid and not p.copy_main.isEnabled() and not w.sketch.data
    w._go("历史记录")
    w._restore()
    assert p.data["R"] == 130 and p.main == "R"
    p.free.click()
    assert not p.fields["R"].isReadOnly()
    p.free.click()
    w.resize(730, 440)
    app.processEvents()
    assert p.value.isVisible()
    w.toggle()
    for key in REG:
        w.open_module(key)
        assert w.page.value.isVisible()
    w.toggle()
    w.close()
