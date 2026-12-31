"""Reasoning vs Execution: two deterministic agents solving pricing tasks."""
from __future__ import annotations

import json
import math
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Callable

MAX_STEPS = 10
MAX_PERCENT = 100.0

# Deterministic local tools: no network, credentials, or external side effects.
PRICE_CATALOG = {
    "laptop": 800.0,
    "mouse": 20.0,
    "keyboard": 45.0,
    "monitor": 250.0,
}


def _number(value: Any, name: str, *, minimum: float = 0.0, maximum: float | None = None) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number")
    result = float(value)
    if not math.isfinite(result) or result < minimum or (maximum is not None and result > maximum):
        limit = f" and at most {maximum}" if maximum is not None else ""
        raise ValueError(f"{name} must be finite, at least {minimum}{limit}")
    return result


def get_price(item: str) -> float:
    if not isinstance(item, str) or not item.strip():
        raise ValueError("item must be a non-empty string")
    key = item.strip().lower()
    if key not in PRICE_CATALOG:
        raise ValueError(f"unknown item: {item}")
    return PRICE_CATALOG[key]


def apply_discount(amount: float, pct: float) -> float:
    amount = _number(amount, "amount")
    pct = _number(pct, "discount", maximum=MAX_PERCENT)
    return round(amount * (1.0 - pct / 100.0), 2)


def add_tax(amount: float, pct: float) -> float:
    amount = _number(amount, "amount")
    pct = _number(pct, "tax", maximum=MAX_PERCENT)
    return round(amount * (1.0 + pct / 100.0), 2)


def add_fee(amount: float, fee: float) -> float:
    """Additional tool required by Task 5: add a fixed fee to an amount."""
    amount = _number(amount, "amount")
    fee = _number(fee, "fee")
    return round(amount + fee, 2)


Tool = Callable[..., float]
TOOLS: dict[str, Tool] = {
    "get_price": get_price,
    "apply_discount": apply_discount,
    "add_tax": add_tax,
    "add_fee": add_fee,
}
TOOL_COSTS = {"get_price": 0.01, "apply_discount": 0.01, "add_tax": 0.01, "add_fee": 0.01}


@dataclass
class Result:
    agent: str
    answer: float | None
    steps: list[str] = field(default_factory=list)
    tool_calls: int = 0
    seconds: float = 0.0
    correct: bool = False
    tool_cost: float = 0.0


def validate_task(task: dict[str, Any]) -> None:
    if not isinstance(task, dict):
        raise ValueError("task must be a dictionary")
    required = {"item", "discount", "tax"}
    missing = required.difference(task)
    if missing:
        raise ValueError(f"task missing required fields: {', '.join(sorted(missing))}")
    if not isinstance(task["item"], str) or not task["item"].strip():
        raise ValueError("item must be a non-empty string")
    _number(task["discount"], "discount", maximum=MAX_PERCENT)
    _number(task["tax"], "tax", maximum=MAX_PERCENT)
    if "fee" in task:
        _number(task["fee"], "fee")


def reason(task: dict[str, Any]) -> list[tuple[Any, ...]]:
    """Create an ordered plan only. This function never accesses the tool registry."""
    validate_task(task)
    plan: list[tuple[Any, ...]] = [
        ("get_price", task["item"]),
        ("apply_discount", "$prev", task["discount"]),
        ("add_tax", "$prev", task["tax"]),
    ]
    if "fee" in task:
        plan.append(("add_fee", "$prev", task["fee"]))
    if len(plan) > MAX_STEPS:
        raise ValueError(f"plan exceeds maximum step limit of {MAX_STEPS}")
    return plan


def execute(plan: list[tuple[Any, ...]]) -> tuple[float, int]:
    """Execute a validated plan, resolving $prev and enforcing a hard step cap."""
    if not isinstance(plan, list):
        raise ValueError("plan must be a list")
    if len(plan) == 0:
        raise ValueError("plan must contain at least one step")
    if len(plan) > MAX_STEPS:
        raise ValueError(f"plan exceeds maximum step limit of {MAX_STEPS}")

    previous: float | None = None
    calls = 0
    for index, step in enumerate(plan, start=1):
        if not isinstance(step, tuple) or len(step) < 2:
            raise ValueError(f"step {index} must be a tuple of tool name and arguments")
        name, *args = step
        if not isinstance(name, str) or name not in TOOLS:
            raise ValueError(f"unknown tool: {name}")
        resolved = []
        for arg in args:
            if arg == "$prev":
                if previous is None:
                    raise ValueError(f"step {index} uses $prev before a result exists")
                resolved.append(previous)
            else:
                resolved.append(arg)
        try:
            result = TOOLS[name](*resolved)
        except TypeError as exc:
            raise ValueError(f"invalid arguments for tool '{name}' at step {index}: {exc}") from exc
        previous = _number(result, f"output from {name}")
        calls += 1
    assert previous is not None
    return round(previous, 2), calls


def reasoning_agent(task: dict[str, Any]) -> Result:
    start = time.perf_counter()
    plan = reason(task)
    # A deliberately simple estimate: approximate catalog prices and a fixed $5 adjustment.
    estimates = {"laptop": 800.0, "mouse": 18.0, "keyboard": 40.0, "monitor": 240.0}
    base = estimates.get(task["item"].strip().lower(), 100.0)
    guess = round(base * (1 - float(task["discount"]) / 100) * (1 + float(task["tax"]) / 100) - 5, 2)
    if "fee" in task:
        guess = round(guess + float(task["fee"]), 2)
    return Result("reasoning-only", guess, [str(step) for step in plan], 0,
                  time.perf_counter() - start, tool_cost=0.0)


def execution_agent(task: dict[str, Any]) -> Result:
    start = time.perf_counter()
    plan = reason(task)
    answer, calls = execute(plan)
    trace = [f"step {i}: {step[0]}{step[1:]}" for i, step in enumerate(plan, start=1)]
    cost = round(sum(TOOL_COSTS[step[0]] for step in plan), 4)
    return Result("reason+execute", answer, trace, calls, time.perf_counter() - start,
                  tool_cost=cost)


def compare(task: dict[str, Any], expected: float) -> list[dict[str, Any]]:
    expected = _number(expected, "expected")
    rows = []
    for agent in (reasoning_agent, execution_agent):
        result = agent(task)
        result.correct = result.answer is not None and abs(result.answer - expected) <= 0.01
        rows.append({
            "agent": result.agent,
            "answer": result.answer,
            "correct": result.correct,
            "tool_calls": result.tool_calls,
            "seconds": round(result.seconds, 8),
            "tool_cost": result.tool_cost,
        })
    return rows


def verify_answer(task: dict[str, Any], answer: float) -> bool:
    """Stretch task: independently recompute with plain Python and compare to one cent."""
    validate_task(task)
    expected = get_price(task["item"])
    expected = round(expected * (1 - float(task["discount"]) / 100), 2)
    expected = round(expected * (1 + float(task["tax"]) / 100), 2)
    if "fee" in task:
        expected = round(expected + float(task["fee"]), 2)
    return abs(_number(answer, "answer") - expected) <= 0.01


TASKS = [
    {"item": "laptop", "discount": 10, "tax": 18},
    {"item": "mouse", "discount": 5, "tax": 8},
    {"item": "monitor", "discount": 15, "tax": 12},
]


def main() -> None:
    output_dir = Path(__file__).resolve().parents[1] / "evidence"
    output_dir.mkdir(exist_ok=True)
    lines: list[str] = []
    all_rows: list[dict[str, Any]] = []
    for index, task in enumerate(TASKS, start=1):
        plan = reason(task)
        expected, _ = execute(plan)
        lines.append(f"TASK {index}: {task}")
        lines.append(f"Reasoned plan (no tools called): {plan}")
        rows = compare(task, expected)
        for row in rows:
            lines.append(str(row))
            all_rows.append({"task": index, **row})
        lines.append(f"Expected answer: {expected:.2f}")
        lines.append("")
    lines.append("Stretch verifier: " + str(verify_answer(TASKS[0], execute(reason(TASKS[0]))[0])))
    lines.append("Safety note: no eval() or exec() is used; plans are dispatched only through the fixed tool registry.")
    run_text = "\n".join(lines) + "\n"
    (output_dir / "run_output.txt").write_text(run_text, encoding="utf-8")
    (output_dir / "comparison.json").write_text(json.dumps(all_rows, indent=2) + "\n", encoding="utf-8")
    print(run_text, end="")


if __name__ == "__main__":
    main()
