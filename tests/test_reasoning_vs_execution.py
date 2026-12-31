import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import reasoning_vs_execution as rve


def test_reason_does_not_call_tools(monkeypatch):
    def forbidden(*args, **kwargs):
        raise AssertionError("planning must not call tools")
    for name in list(rve.TOOLS):
        monkeypatch.setitem(rve.TOOLS, name, forbidden)
    plan = rve.reason({"item": "laptop", "discount": 10, "tax": 18})
    assert plan == [("get_price", "laptop"), ("apply_discount", "$prev", 10), ("add_tax", "$prev", 18)]


def test_execute_three_step_plan():
    answer, calls = rve.execute(rve.reason({"item": "laptop", "discount": 10, "tax": 18}))
    assert answer == 849.6
    assert calls == 3


def test_execute_one_step_plan():
    assert rve.execute([("get_price", "mouse")]) == (20.0, 1)


def test_unknown_tool_has_clear_error():
    with pytest.raises(ValueError, match="unknown tool: missing"):
        rve.execute([("missing", 1)])


def test_reasoning_baseline_can_be_wrong():
    task = {"item": "laptop", "discount": 10, "tax": 18}
    expected, _ = rve.execute(rve.reason(task))
    result = rve.reasoning_agent(task)
    assert result.tool_calls == 0
    assert result.answer != expected


@pytest.mark.parametrize("task,expected", [
    ({"item": "laptop", "discount": 10, "tax": 18}, 849.6),
    ({"item": "mouse", "discount": 5, "tax": 8}, 20.52),
    ({"item": "monitor", "discount": 15, "tax": 12}, 238.0),
])
def test_execution_correct_on_three_tasks(task, expected):
    result = rve.execution_agent(task)
    assert result.answer == expected
    assert result.tool_calls == 3


def test_new_add_fee_tool():
    assert rve.execute([("add_fee", 100, 7.5)]) == (107.5, 1)


def test_step_limit_rejects_oversized_plan():
    plan = [("get_price", "mouse")] * (rve.MAX_STEPS + 1)
    with pytest.raises(ValueError, match="maximum step limit"):
        rve.execute(plan)


def test_validation_rejects_invalid_discount():
    with pytest.raises(ValueError, match="discount"):
        rve.reason({"item": "laptop", "discount": 101, "tax": 18})


def test_validation_rejects_unknown_item():
    with pytest.raises(ValueError, match="unknown item"):
        rve.execute(rve.reason({"item": "spaceship", "discount": 0, "tax": 0}))


def test_prev_cannot_be_used_before_first_result():
    with pytest.raises(ValueError, match="before a result exists"):
        rve.execute([("apply_discount", "$prev", 10)])


def test_verifier_and_tool_cost_counter():
    task = {"item": "laptop", "discount": 10, "tax": 18}
    result = rve.execution_agent(task)
    assert rve.verify_answer(task, result.answer)
    assert result.tool_cost == pytest.approx(0.03)
    assert not rve.verify_answer(task, result.answer + 1)


def test_fee_is_included_in_plan_and_result():
    task = {"item": "mouse", "discount": 0, "tax": 0, "fee": 3}
    assert rve.execution_agent(task).answer == 23.0
