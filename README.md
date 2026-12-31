# Reasoning vs Execution — Hands-On Assessment

A small, deterministic Python implementation comparing a reasoning-only pricing agent with an agent that plans and executes registered tools. It uses only the Python standard library at runtime; `pytest` is needed for tests. No API key is required.

## Requirements
- Python 3.11 or newer
- `pytest`

## Setup (Windows PowerShell)
```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

## Run
From the project root:
```powershell
python src/reasoning_vs_execution.py
```
The command prints the ordered plan and agent comparison for three tasks. It also writes `evidence/run_output.txt` and `evidence/comparison.json`.

## Tests
```powershell
pytest tests/test_reasoning_vs_execution.py -q
```

## Design and assessment mapping
- **Reason:** `reason()` validates the task and returns an ordered plan. It does not access or call the tool registry.
- **Execute:** `execute()` runs each registered tool in order, substitutes `$prev`, counts calls, validates outputs, and stops at a hard limit of 10 steps.
- **Reasoning-only baseline:** `reasoning_agent()` estimates a result from rough built-in estimates and makes zero tool calls. The laptop example intentionally differs from the executed result.
- **Comparison:** `compare()` records answer, correctness (one-cent tolerance), tool calls, elapsed seconds, and estimated tool cost. The main run compares three tasks and saves JSON evidence.
- **New tool:** `add_fee()` adds a fixed fee and has a dedicated test.
- **Stretch task:** `verify_answer()` independently recomputes the total and flags differences over one cent. Tool costs are counted at $0.01 per registered call as a deterministic illustrative measure, not a real provider charge.

## Short explanation: when to reason and when to execute
Reasoning without tools is suitable when the output is exploratory and no external fact needs to be confirmed, such as brainstorming, outlining alternatives, or drafting a plan. It is fast and has no tool side effects, but an estimate can be wrong because it relies on assumptions or remembered values. Execution is needed when an answer depends on exact or changing data, such as current prices, dates, balances, inventory, or a calculation that must use a trusted source. The executor makes the planned actions observable, passes each result to the next step, and provides a measurable call count and trace. Planning and execution are deliberately separate: planning only describes actions, while only the executor touches the fixed tool registry.

## Safety and determinism
- A hard maximum of 10 plan steps is enforced.
- Inputs and tool outputs are validated; unknown tools and malformed plans raise clear `ValueError` messages.
- Tool functions are local, deterministic, and use no network or credentials.
- Plans are dispatched through an allow-listed registry. The project does not use `eval()` or Python `exec()` to interpret model output.
- No secrets or personal data are required or stored.

## Expected key result
For the laptop task (`10%` discount, then `18%` tax), the executed result is `$849.60` with 3 tool calls. The reasoning-only baseline intentionally gives a different estimate and makes 0 tool calls. Timings vary slightly by machine.
