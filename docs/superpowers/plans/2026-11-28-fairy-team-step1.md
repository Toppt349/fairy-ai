# Fairy Team, step 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** A planner, doer and checker controller for coding tasks, measured against the single agent.

**Architecture:** `fairy/team.py` runs the order in plain Python; the doer is the existing `CodeAgent`, one run per step. The checker trusts the project's tests first and a model only where there are none. No screen yet.

**Tech Stack:** Python 3.12, unittest, existing `coder`, `code_tools`, `evals`, `deck_agent.ask_json`.

**Spec:** [../specs/2026-11-28-fairy-team-design.md](../specs/2026-11-28-fairy-team-design.md) (phases 1 and 3; the UI, per-role models and web pipeline are later plans, only after the measurement)

## Global Constraints

- At most 6 plan steps; at most 2 repairs per step (3 attempts).
- The user sees the plan and must accept it before anything runs.
- A model never turns a program "failed" into "passed"; without a program check the best status is `unverified`.
- Team mode asks before running tests.
- A ceiling on model calls per task: 40.
- One role at a time; no screen control; no new dependency; normal chat and coding unchanged.

## Review Focus

- Plan that is not JSON, empty, or longer than 6 steps → `noplan`, or cut to 6.
- User refuses the test command → `unverified`, never `passed`.
- The doer edits an existing test to make it pass → not `passed`, warned.
- Checker model answers nonsense → `unverified`.
- Stop pressed mid-run → cancellation passes through, nothing swallows it.

---

### Task 1: The coding agent can ask before tests

**Files:** Modify `fairy/coder.py` (`CodeAgent.__init__`, `command`); Test `tests/test_team.py`

**Interfaces:** Produces `CodeAgent(..., ask_tests: bool = False)`: when True every command, safe ones too, goes through `approve("command", command, command, risky)`, in every mode.

- [ ] Write `test_the_agent_can_be_told_to_ask_before_tests`; see it fail.
- [ ] Implement; see it pass; `tests.test_coder` still passes.

### Task 2: The controller

**Files:** Create `fairy/team.py`; Test `tests/test_team.py`

**Interfaces:** Produces
`async run_team(task, provider, workspace, approve, notify=lambda *_: None, *, emit=None, mode="ask") -> TeamResult`;
`TeamResult(status, steps, report)` with status `passed|failed|unverified|refused|noplan`;
`StepResult(goal, done_when, status, reason, attempts)`.
Plan approval is `approve("plan", task, numbered_steps, False)`. Test command: `python -m unittest discover -s tests`, used when `tests/test_*.py` exists.

- [ ] Tests: passing fix; wrong fix ends `failed` after 3 attempts; refused plan; refused test run; changed test file; no tests with checker PASS, FAIL and nonsense; bad plan; call ceiling; cancellation. See them fail.
- [ ] Implement; see them pass; ruff.

### Task 3: Measure against the single agent

**Files:** Modify `fairy/evals.py` (`run_case`, `run_suite`, `main`); Test `tests/test_team.py`

**Interfaces:** Produces `run_case(case, provider, *, team=False)`, `run_suite(..., team=False)`, CLI `--team` (label ends ` (team)`). Same `judge` for both.

- [ ] Test `test_the_benchmark_judges_the_team_like_the_single_agent`; fail, implement, pass; `tests.test_evals` passes.
- [ ] Run `python -m fairy.evals --provider "LM Studio" --model gemma-4-e2b-it` with and without `--team`, record passes and seconds in PROJECT_STATE.md.
- [ ] Gate: go on to the screen only if the team clearly passes more than the single agent.
