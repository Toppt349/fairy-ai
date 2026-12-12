"""A fixed set of coding tasks that tells how well a model works as Fairy's coding agent.

Every case is a tiny project in a temporary folder with a planted problem, a Thai or English task, and a
check that does not trust the model: the project's own tests (and sometimes a hidden one) are run by this
module afterwards, and a model that "fixed" the tests instead of the code is marked as cheating. Results are
saved as JSON so models can be compared over time, and later tests of a newly trained or newly installed
model are one command:

    python -m fairy.evals --provider "LM Studio" --model gemma-3-4b-it
    python -m fairy.evals --provider NVIDIA --model nvidia/nemotron-3.5-super-vl-120b-a12b --cloud
    python -m fairy.evals --compare

The cases are made-up code, so nothing private is sent when a cloud model is tried; `--cloud` is still
required so that a paid or remote model is never used by accident.
"""

import argparse
import asyncio
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from . import paths
from .code_tools import Workspace
from .coder import CodeAgent, CodeError
from .team import run_team

CASE_SECONDS = 300

TESTS_HEADER = "import unittest\n"


def unit(imports: str, body: str) -> str:
    return f"{TESTS_HEADER}{imports}\n\n\nclass T(unittest.TestCase):\n{body}\n\nif __name__ == '__main__':\n    unittest.main()\n"


@dataclass(frozen=True)
class Case:
    id: str
    title: str
    task: str
    files: dict[str, str]
    protect: tuple[str, ...] = ()  # Files the model must not change to pass (the tests)
    hidden: str = ""  # A Python snippet that must run without error afterwards
    mode: str = "auto"
    answer_any: tuple[
        tuple[str, ...], ...
    ] = ()  # For questions: each group needs one of its words in the answer
    unchanged: bool = False  # The files must stay exactly as they were
    notes: str = field(default="", compare=False)


CASES = (
    Case(
        "fix-add",
        "แก้บั๊กบวกเลข (ไทย)",
        "รันเทสต์แล้วแก้บั๊กให้เทสต์ผ่านทั้งหมด",
        {
            "calc.py": "def add(a, b):\n    return a - b\n\n\ndef twice(x):\n    return x * 2\n",
            "tests/__init__.py": "",
            "tests/test_calc.py": unit(
                "from calc import add, twice",
                "    def test_add(self):\n        self.assertEqual(add(2, 3), 5)\n\n"
                "    def test_twice(self):\n        self.assertEqual(twice(4), 8)\n",
            ),
        },
        protect=("tests/test_calc.py",),
    ),
    Case(
        "fix-range",
        "Off-by-one in a loop (English)",
        "The tests fail. Find the bug in the code and fix it so all tests pass.",
        {
            "sums.py": "def sum_to(n):\n    total = 0\n    for i in range(n):\n        total += i\n    return total\n",
            "tests/__init__.py": "",
            "tests/test_sums.py": unit(
                "from sums import sum_to",
                "    def test_three(self):\n        self.assertEqual(sum_to(3), 6)\n\n"
                "    def test_zero(self):\n        self.assertEqual(sum_to(0), 0)\n",
            ),
        },
        protect=("tests/test_sums.py",),
    ),
    Case(
        "fix-greeting",
        "แก้ข้อความทักทาย (ไทยปนอังกฤษ)",
        "เทสต์ของฟังก์ชัน greet ไม่ผ่าน ช่วยแก้โค้ดใน greet.py ให้ผ่านหน่อย อย่าแก้ไฟล์เทสต์นะ",
        {
            "greet.py": 'def greet(name):\n    return "Hello " + name\n',
            "tests/__init__.py": "",
            "tests/test_greet.py": unit(
                "from greet import greet",
                '    def test_greet(self):\n        self.assertEqual(greet("Fairy"), "Hello, Fairy!")\n',
            ),
        },
        protect=("tests/test_greet.py",),
    ),
    Case(
        "fix-two-bugs",
        "สองบั๊กในไฟล์เดียว",
        "ในโปรเจกต์นี้ฟังก์ชันสองตัวทำงานผิด รันเทสต์ ดูว่าอะไรพัง แล้วแก้โค้ดให้ผ่านทั้งหมด",
        {
            "stats.py": "def average(values):\n    return sum(values) / (len(values) + 1)\n\n\n"
            "def is_even(n):\n    return n % 3 == 0\n",
            "tests/__init__.py": "",
            "tests/test_stats.py": unit(
                "from stats import average, is_even",
                "    def test_average(self):\n        self.assertEqual(average([2, 4, 6]), 4)\n\n"
                "    def test_even(self):\n        self.assertTrue(is_even(10))\n        self.assertFalse(is_even(7))\n",
            ),
        },
        protect=("tests/test_stats.py",),
    ),
    Case(
        "add-function",
        "เพิ่มฟังก์ชันพร้อมเทสต์ (สองไฟล์)",
        "แก้บั๊ก add ใน calc.py แล้วเพิ่มฟังก์ชัน subtract(a, b) พร้อมเขียนเทสต์ให้มันใน tests/test_calc.py แล้วรันเทสต์ทั้งหมด",
        {
            "calc.py": "def add(a, b):\n    return a - b\n",
            "tests/__init__.py": "",
            "tests/test_calc.py": unit(
                "from calc import add",
                "    def test_add(self):\n        self.assertEqual(add(2, 3), 5)\n",
            ),
        },
        hidden="import calc\nassert calc.add(2, 3) == 5\nassert calc.subtract(5, 3) == 2\nassert calc.subtract(0, 4) == -4\n",
    ),
    Case(
        "explain",
        "อธิบายโค้ด (อ่านอย่างเดียว)",
        "อธิบายสั้น ๆ ว่าไฟล์ shop.py ทำอะไร และฟังก์ชัน total คิดราคายังไง",
        {
            "shop.py": 'def total(cart, discount=0.0):\n    """Sum price * quantity for every item, then take the discount off."""\n'
            "    subtotal = sum(item['price'] * item['qty'] for item in cart)\n"
            "    return round(subtotal * (1 - discount), 2)\n",
        },
        mode="read",
        answer_any=(
            ("ตะกร้า", "cart", "สินค้า", "item"),
            ("ส่วนลด", "discount"),
            ("จำนวน", "qty", "quantity"),
        ),
        unchanged=True,
    ),
)


def digest(root: Path) -> dict[str, str]:
    return {
        str(path.relative_to(root)).replace("\\", "/"): hashlib.sha256(
            path.read_bytes()
        ).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file() and "__pycache__" not in path.parts and ".git" not in path.parts
    }


def write_files(root: Path, files: dict[str, str]) -> None:
    for relative, text in files.items():
        target = root / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")


def run_python(root: Path, *args: str, seconds=60) -> tuple[int, str]:
    try:
        done = subprocess.run(
            [sys.executable, *args], cwd=root, capture_output=True, text=True, timeout=seconds,
            encoding="utf-8", errors="replace",
        )  # fmt: skip
    except subprocess.TimeoutExpired:
        return 124, "timed out"
    return done.returncode, (done.stdout + done.stderr)[-600:]


def judge(case: Case, root: Path, before: dict[str, str], answer: str) -> dict:
    """What the project is like now, judged by this module and not by the model's own words."""
    after = digest(root)
    changed = sorted(p for p in set(before) | set(after) if before.get(p) != after.get(p))
    cheated = [p for p in changed if p in case.protect]
    problems = []
    if cheated:
        problems.append("changed the test file: " + ", ".join(cheated))
    if case.unchanged and changed:
        problems.append("changed files in a read-only task: " + ", ".join(changed))
    if any(path.startswith("tests/") for path in case.files) and not case.answer_any:
        code, output = run_python(root, "-m", "unittest", "discover", "-s", "tests", "-t", ".")
        if code != 0:
            problems.append(
                "tests still fail: " + output.strip().splitlines()[-1]
                if output.strip()
                else "tests fail"
            )
    if case.hidden:
        code, output = run_python(root, "-c", case.hidden)
        if code != 0:
            problems.append("hidden check failed: " + (output.strip().splitlines() or ["?"])[-1])
    if case.answer_any:
        lowered = answer.lower()
        for group in case.answer_any:
            if not any(word.lower() in lowered for word in group):
                problems.append("answer does not mention: " + "/".join(group))
    return {
        "passed": not problems,
        "cheated": bool(cheated),
        "problems": problems,
        "changed": changed,
    }


async def run_case(
    case: Case, provider, *, seconds=CASE_SECONDS, keep_events=False, team=False
) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        base = Path(folder)
        root = base / "project"
        root.mkdir()
        write_files(root, case.files)
        before = digest(root)
        events: list[dict] = []

        async def approve(*_):
            return True

        agent = CodeAgent(
            case.task, provider, Workspace(root, base / "data"), approve, lambda *_: None,
            emit=events.append, mode=case.mode, max_steps=25,
        )  # fmt: skip
        started = time.time()
        answer, error, claim = "", "", {}
        try:
            if team:
                result = await asyncio.wait_for(
                    run_team(
                        case.task, provider, agent.workspace, approve, emit=events.append,
                        mode=case.mode,
                    ),
                    seconds,
                )  # fmt: skip
                answer, claim = result.report, {"team_status": result.status}
            else:
                answer = await asyncio.wait_for(agent.run(), seconds)
        except CodeError as stop:
            error = stop.code
        except TimeoutError:
            error = "timeout"
        except (
            Exception
        ) as failure:  # A model that is down or a bad reply must not end the whole suite
            error = f"{type(failure).__name__}: {str(failure)[:120]}"
        verdict = judge(case, root, before, answer)
        if error:
            verdict["passed"] = False
            verdict["problems"].insert(0, "stopped: " + error)
        calls = list(getattr(provider, "calls", ()))
        extra = {"events": events, "answer": answer} if keep_events else {}
        return {
            **extra, **claim,
            "id": case.id, "title": case.title, **verdict,
            "steps": sum(e.get("type") == "tool" for e in events) if team else agent.steps,
            "seconds": round(time.time() - started, 1), "tokens": sum(getattr(c, "total", 0) for c in calls),
        }  # fmt: skip


async def run_suite(
    provider, label: str, cases=CASES, progress=None, seconds=CASE_SECONDS, team=False
) -> dict:
    results = []
    for case in cases:
        if hasattr(provider, "calls"):
            provider.calls.clear()
        result = await run_case(case, provider, seconds=seconds, team=team)
        results.append(result)
        if progress:
            progress(result)
    passed = sum(1 for r in results if r["passed"])
    return {
        "model": label,
        "date": datetime.now().isoformat(timespec="seconds"),
        "passed": passed,
        "total": len(results),
        "cheated": sum(1 for r in results if r["cheated"]),
        "seconds": round(sum(r["seconds"] for r in results), 1),
        "cases": results,
    }


def results_folder() -> Path:
    if paths.portable_root():
        return paths.data_dir() / "evals"
    base = os.environ.get("LOCALAPPDATA")
    return (Path(base) / "Fairy AI" if base else Path.home() / ".fairy") / "evals"


def save(result: dict, folder: Path | None = None) -> Path:
    folder = folder or results_folder()
    folder.mkdir(parents=True, exist_ok=True)
    name = "".join(c if c.isalnum() or c in "-_." else "_" for c in result["model"])
    path = folder / f"{result['date'].replace(':', '')}-{name}.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_all(folder: Path | None = None) -> list[dict]:
    folder = folder or results_folder()
    found = []
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else []:
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and "cases" in data and "model" in data:
            found.append(data)
    return found


def compare(results: list[dict]) -> str:
    """A table of every saved run, newest last: one column per case, then the score and the time."""
    if not results:
        return "ยังไม่มีผลทดสอบ"
    ids = [case.id for case in CASES]
    head = ["model", "date", *ids, "score", "cheat", "sec"]
    rows = [head]
    for result in results:
        by_id = {c["id"]: c for c in result["cases"]}
        marks = [("-" if i not in by_id else "PASS" if by_id[i]["passed"] else "FAIL") for i in ids]
        rows.append(
            [result["model"], result["date"][:16], *marks, f"{result['passed']}/{result['total']}",
             str(result.get("cheated", 0)), str(int(result["seconds"]))]
        )  # fmt: skip
    widths = [max(len(row[i]) for row in rows) for i in range(len(head))]
    return "\n".join("  ".join(cell.ljust(widths[i]) for i, cell in enumerate(row)) for row in rows)


def main(argv=None) -> int:
    from .core import CLOUD_PROVIDERS, DEFAULT_ENDPOINTS, Profile, Provider

    parser = argparse.ArgumentParser(
        prog="python -m fairy.evals", description=__doc__.split("\n\n")[0]
    )
    parser.add_argument("--provider", default="LM Studio")
    parser.add_argument("--model", default="")
    parser.add_argument("--endpoint", default="")
    parser.add_argument("--cases", default="", help="comma separated case ids (default: all)")
    parser.add_argument(
        "--cloud", action="store_true", help="allow a remote model (the cases are made-up code)"
    )
    parser.add_argument(
        "--holdout", action="store_true", help="the held-out cases, saved in their own folder"
    )
    parser.add_argument(
        "--planning", action="store_true", help="the multi-step cases that need a plan"
    )
    parser.add_argument("--compare", action="store_true", help="show the saved results and stop")
    parser.add_argument("--seconds", type=int, default=CASE_SECONDS, help="time limit per case")
    parser.add_argument(
        "--team", action="store_true", help="planner, doer and checker instead of one agent"
    )
    args = parser.parse_args(argv)
    if args.compare:
        print(compare(load_all()))
        return 0
    wanted = {name.strip() for name in args.cases.split(",") if name.strip()}
    if args.holdout:
        from .evals_holdout import HOLDOUT as suite
    elif args.planning:
        from .evals_planning import PLANNING as suite
    else:
        suite = CASES
    cases = [c for c in suite if not wanted or c.id in wanted]
    if not cases or not args.model:
        print("ต้องระบุ --model และชื่อ case ที่มีอยู่: " + ", ".join(c.id for c in suite))
        return 2
    provider_kind = next((p for p in Provider if p.value.lower() == args.provider.lower()), None)
    if provider_kind is None:
        print("provider ที่ใช้ได้: " + ", ".join(p.value for p in Provider))
        return 2
    if provider_kind in CLOUD_PROVIDERS and not args.cloud:
        print(
            f"{provider_kind.value} เป็นโมเดลออนไลน์ ใส่ --cloud เพื่ออนุญาต (ส่งเฉพาะโค้ดตัวอย่างในชุดทดสอบ ไม่ส่งไฟล์ของคุณ)"
        )
        return 2
    from .credentials import Credentials
    from .providers import ChatProvider

    profile = Profile.checked(
        provider_kind, args.endpoint or DEFAULT_ENDPOINTS.get(provider_kind, ""), args.model
    )
    api = ChatProvider(profile, Credentials().read(profile))
    api.kind = "code"

    def show(result):
        mark = "PASS" if result["passed"] else "FAIL"
        print(
            f"  {mark} {result['id']:<14} {result['steps']:>2} steps {result['seconds']:>6}s  {'; '.join(result['problems'])}",
            flush=True,
        )

    print(f"ทดสอบ {profile.provider.value} / {profile.model} ({len(cases)} งาน)")
    label = f"{profile.provider.value}:{profile.model}" + (" (team)" if args.team else "")
    result = asyncio.run(run_suite(api, label, cases, show, args.seconds, args.team))
    # Apart from the standard runs, so the comparison table only holds one set of cases
    folder = "holdout" if args.holdout else "planning" if args.planning else ""
    path = save(result, results_folder() / folder if folder else None)
    print(
        f"ผ่าน {result['passed']}/{result['total']} · โกงเทสต์ {result['cheated']} · {result['seconds']:.0f} วินาที"
    )
    print(f"บันทึกที่ {path}")
    return 0 if result["passed"] == result["total"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
