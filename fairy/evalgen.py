"""Makes many varied coding tasks and keeps the runs of a strong model that were checked and really passed.

The tasks are generated, not written by a model: each one is a small project with a known correct version, a
planted bug (or a missing function), unit tests, a Thai, English or mixed request, and the same judge as
`fairy.evals`, so a run only counts as good when the tests pass, the hidden check passes and the test file
was not touched. Good runs, and the failed ones as negative examples, are saved in the app's data folder with the
steps the agent took, ready for training a smaller model later (nothing is trained here).

    python -m fairy.evalgen --provider NVIDIA --model nvidia/nemotron-3.5-super-vl-120b-a12b --cloud --count 40
    python -m fairy.evalgen --stats
    python -m fairy.evalgen --export trainset.jsonl

The generated functions differ from those in the fixed test set (`fairy.evals`), so what a model learns from
them can still be judged fairly on that set. Only made-up code is sent to the model, but whether a provider's
terms allow training another model on its answers is for the user to check before using the export.
"""

import argparse
import asyncio
import hashlib
import json
import random
from dataclasses import dataclass
from pathlib import Path

from .code_examples import ExampleStore, build
from .evals import CASE_SECONDS, Case, results_folder, run_case, unit


@dataclass(frozen=True)
class Template:
    fn: str
    right: str  # The correct module
    bug: tuple[str, str]  # (text in `right`, what to put there) that breaks it
    tests: tuple[str, ...]  # The body lines of each test method, as assertions
    feature: str = ""  # A function the user can ask to add next to it
    feature_code: str = ""
    feature_check: str = ""
    feature_say: tuple[str, str] = ("", "")  # (Thai, English) description


TEMPLATES = (
    Template(
        "clamp",
        "def clamp(x, lo, hi):\n    return max(lo, min(x, hi))\n",
        ("max(lo, min(x, hi))", "min(lo, max(x, hi))"),
        ("clamp(5, 0, 10) == 5", "clamp(-3, 0, 10) == 0", "clamp(99, 0, 10) == 10"),
        "is_odd",
        "def is_odd(n):\n    return n % 2 == 1\n",
        "is_odd(3) is True and is_odd(4) is False",
        ("ตรวจว่าเลขเป็นเลขคี่ (คืน True/False)", "returns True when a number is odd"),
    ),
    Template(
        "factorial",
        "def factorial(n):\n    result = 1\n    for i in range(2, n + 1):\n        result *= i\n    return result\n",
        ("range(2, n + 1)", "range(2, n)"),
        ("factorial(5) == 120", "factorial(0) == 1", "factorial(3) == 6"),
        "square",
        "def square(x):\n    return x * x\n",
        "square(7) == 49 and square(-3) == 9",
        ("คืนค่ากำลังสองของตัวเลข", "returns the square of a number"),
    ),
    Template(
        "is_palindrome",
        "def is_palindrome(s):\n    s = s.lower()\n    return s == s[::-1]\n",
        ("return s == s[::-1]", "return s != s[::-1]"),
        ('is_palindrome("Level") is True', 'is_palindrome("abc") is False'),
        "shout",
        'def shout(text):\n    return text.upper() + "!"\n',
        'shout("hi") == "HI!"',
        ("คืนข้อความตัวพิมพ์ใหญ่ต่อท้ายด้วย !", "returns the text in capitals followed by !"),
    ),
    Template(
        "count_vowels",
        'def count_vowels(s):\n    return sum(1 for c in s.lower() if c in "aeiou")\n',
        ('"aeiou"', '"aeio"'),
        ('count_vowels("Education") == 5', 'count_vowels("xyz") == 0'),
        "last",
        "def last(items):\n    return items[-1]\n",
        "last([1, 2, 3]) == 3",
        ("คืนสมาชิกตัวสุดท้ายของลิสต์", "returns the last item of a list"),
    ),
    Template(
        "max_of",
        "def max_of(items):\n    best = items[0]\n    for item in items:\n        if item > best:\n            best = item\n    return best\n",
        ("best = items[0]", "best = 0"),
        ("max_of([3, 9, 2]) == 9", "max_of([-5, -2, -9]) == -2"),
        "min_of",
        "def min_of(items):\n    best = items[0]\n    for item in items:\n        if item < best:\n            best = item\n    return best\n",
        "min_of([4, 1, 7]) == 1 and min_of([-1, -8]) == -8",
        ("คืนค่าที่น้อยที่สุดในลิสต์", "returns the smallest value in a list"),
    ),
    Template(
        "reverse_words",
        'def reverse_words(text):\n    return " ".join(reversed(text.split()))\n',
        ('" ".join(', '"".join('),
        ('reverse_words("a b c") == "c b a"', 'reverse_words("one") == "one"'),
        "initials",
        'def initials(name):\n    return "".join(part[0].upper() for part in name.split())\n',
        'initials("ada lovelace") == "AL"',
        ("คืนอักษรตัวแรกของแต่ละคำเป็นตัวพิมพ์ใหญ่", "returns the capitalised first letter of every word"),
    ),
    Template(
        "celsius_to_f",
        "def celsius_to_f(c):\n    return c * 9 / 5 + 32\n",
        ("c * 9 / 5 + 32", "c * 5 / 9 + 32"),
        ("celsius_to_f(100) == 212", "celsius_to_f(0) == 32"),
        "f_to_celsius",
        "def f_to_celsius(f):\n    return (f - 32) * 5 / 9\n",
        "f_to_celsius(212) == 100 and f_to_celsius(32) == 0",
        ("แปลงฟาเรนไฮต์เป็นเซลเซียส", "converts Fahrenheit to Celsius"),
    ),
    Template(
        "apply_discount",
        "def apply_discount(price, percent):\n    return round(price * (1 - percent / 100), 2)\n",
        ("price * (1 - percent / 100)", "price * percent / 100"),
        ("apply_discount(200, 10) == 180.0", "apply_discount(50, 0) == 50.0"),
        "add_tax",
        "def add_tax(price, rate):\n    return round(price * (1 + rate), 2)\n",
        "add_tax(100, 0.07) == 107.0",
        (
            "บวกภาษีเข้ากับราคา (อัตราเป็นทศนิยม เช่น 0.07)",
            "adds tax to a price (the rate is a fraction such as 0.07)",
        ),
    ),
    Template(
        "power",
        "def power(base, exp):\n    result = 1\n    for _ in range(exp):\n        result *= base\n    return result\n",
        ("result = 1", "result = 0"),
        ("power(2, 10) == 1024", "power(5, 0) == 1"),
        "cube",
        "def cube(x):\n    return x * x * x\n",
        "cube(3) == 27 and cube(-2) == -8",
        ("คืนค่ากำลังสามของตัวเลข", "returns the cube of a number"),
    ),
    Template(
        "unique",
        "def unique(items):\n    seen = []\n    for item in items:\n        if item not in seen:\n            seen.append(item)\n    return seen\n",
        (
            "    seen = []\n    for item in items:\n        if item not in seen:\n            seen.append(item)\n    return seen\n",
            "    return sorted(set(items))\n",
        ),
        ("unique([3, 1, 3, 2, 1]) == [3, 1, 2]", 'unique(["b", "a", "b"]) == ["b", "a"]'),
        "first",
        "def first(items):\n    return items[0]\n",
        "first([9, 8]) == 9",
        ("คืนสมาชิกตัวแรกของลิสต์", "returns the first item of a list"),
    ),
    Template(
        "fizzbuzz",
        'def fizzbuzz(n):\n    if n % 15 == 0:\n        return "FizzBuzz"\n    if n % 3 == 0:\n        return "Fizz"\n    if n % 5 == 0:\n        return "Buzz"\n    return str(n)\n',
        (
            '    if n % 15 == 0:\n        return "FizzBuzz"\n    if n % 3 == 0:\n        return "Fizz"\n',
            '    if n % 3 == 0:\n        return "Fizz"\n    if n % 15 == 0:\n        return "FizzBuzz"\n',
        ),
        (
            'fizzbuzz(15) == "FizzBuzz"',
            'fizzbuzz(9) == "Fizz"',
            'fizzbuzz(10) == "Buzz"',
            'fizzbuzz(7) == "7"',
        ),
        "is_multiple",
        "def is_multiple(n, k):\n    return n % k == 0\n",
        "is_multiple(10, 5) is True and is_multiple(10, 3) is False",
        ("ตรวจว่า n หารด้วย k ลงตัวหรือไม่", "returns True when n is divisible by k"),
    ),
    Template(
        "median",
        "def median(values):\n    ordered = sorted(values)\n    middle = len(ordered) // 2\n    if len(ordered) % 2:\n        return ordered[middle]\n    return (ordered[middle - 1] + ordered[middle]) / 2\n",
        ("ordered = sorted(values)", "ordered = list(values)"),
        ("median([3, 1, 2]) == 2", "median([4, 1, 3, 2]) == 2.5"),
        "sum_all",
        "def sum_all(values):\n    return sum(values)\n",
        "sum_all([1, 2, 3]) == 6 and sum_all([]) == 0",
        ("คืนผลรวมของตัวเลขในลิสต์", "returns the sum of the numbers in a list"),
    ),
    Template(
        "word_count",
        "def word_count(text):\n    return len(text.split())\n",
        ("text.split()", 'text.split(",")'),
        ('word_count("hello big world") == 3', 'word_count("") == 0'),
        "longest_word",
        "def longest_word(text):\n    return max(text.split(), key=len)\n",
        'longest_word("a bbb cc") == "bbb"',
        ("คืนคำที่ยาวที่สุดในข้อความ", "returns the longest word in a text"),
    ),
    Template(
        "total_price",
        'def total_price(items):\n    return sum(i["price"] * i["qty"] for i in items)\n',
        ('i["price"] * i["qty"]', 'i["price"]'),
        (
            'total_price([{"price": 5, "qty": 2}, {"price": 1, "qty": 3}]) == 13',
            "total_price([]) == 0",
        ),
        "item_count",
        'def item_count(items):\n    return sum(i["qty"] for i in items)\n',
        'item_count([{"qty": 2}, {"qty": 3}]) == 5',
        ("นับจำนวนชิ้นรวมของสินค้าทั้งหมด", "counts how many pieces there are in all"),
    ),
)

MODULES = ("utils", "helpers", "core", "toolkit", "lib")

FIX_TASKS = (
    "รันเทสต์แล้วแก้บั๊กใน {mod}.py ให้เทสต์ผ่านทั้งหมด",
    "ฟังก์ชัน {fn} คืนค่าผิด ช่วยแก้ที่โค้ด อย่าแก้ไฟล์เทสต์นะ",
    "เทสต์ของ {fn} fail อยู่ ช่วย fix ใน {mod}.py หน่อย",
    "The tests for {fn} fail. Find the bug in {mod}.py and fix it so they pass.",
    "Something is wrong with {fn}. Find it and fix the code, but do not change the tests.",
    "Run the tests, see what breaks, and fix the problem in {mod}.py.",
)
ADD_TASKS = (
    "เพิ่มฟังก์ชัน {name} ใน {mod}.py ที่{say_th} พร้อมเขียนเทสต์ให้มันใน tests/test_{mod}.py แล้วรันเทสต์ทั้งหมด",
    "Add a function {name} to {mod}.py that {say_en}, write a test for it in tests/test_{mod}.py, then run all the tests.",
    "ช่วยเพิ่ม {name} ใน {mod}.py ({say_en}) แล้วเพิ่มเทสต์ด้วย และรันดูว่าผ่านไหม",
)


def tests_file(mod: str, names: list[str], bodies: list[tuple[str, ...]]) -> str:
    methods = []
    for name, asserts in zip(names, bodies, strict=True):
        lines = "".join(f"        self.assertTrue({a})\n" for a in asserts)
        methods.append(f"    def test_{name}(self):\n{lines}")
    return unit(f"from {mod} import {', '.join(names)}", "\n".join(methods))


def make_case(rng: random.Random, number: int, seed: int) -> Case:
    kind = rng.choices(("fix", "fix-two", "add"), weights=(5, 2, 3))[0]
    mod = rng.choice(MODULES)
    first = rng.choice(TEMPLATES)
    case_id = f"gen-{seed}-{number:03d}-{kind}-{first.fn}"
    if kind == "add":
        task = rng.choice(ADD_TASKS).format(
            name=first.feature, mod=mod, say_th=first.feature_say[0], say_en=first.feature_say[1]
        )
        return Case(
            case_id, f"add {first.feature}", task,
            {
                f"{mod}.py": first.right,
                "tests/__init__.py": "",
                f"tests/test_{mod}.py": tests_file(mod, [first.fn], [first.tests]),
            },
            hidden=f"from {mod} import {first.feature}\nassert {first.feature_check}\n" + f"from {mod} import {first.fn}\n",
        )  # fmt: skip
    chosen = [first]
    if kind == "fix-two":
        others = [t for t in TEMPLATES if t.fn != first.fn]
        chosen.append(rng.choice(others))
    source = "\n\n".join(t.right.replace(*t.bug) for t in chosen)
    names = [t.fn for t in chosen]
    task = rng.choice(FIX_TASKS).format(fn=" และ ".join(names), mod=mod)
    if kind == "fix-two":
        task = rng.choice(
            (
                f"ในโปรเจกต์นี้ฟังก์ชัน {names[0]} กับ {names[1]} ทำงานผิดทั้งคู่ รันเทสต์แล้วแก้โค้ดให้ผ่านทั้งหมด",
                f"Both {names[0]} and {names[1]} are broken. Run the tests and fix the code so everything passes.",
            )
        )
    return Case(
        case_id, f"fix {' + '.join(names)}", task,
        {
            f"{mod}.py": source,
            "tests/__init__.py": "",
            f"tests/test_{mod}.py": tests_file(mod, names, [t.tests for t in chosen]),
        },
        protect=(f"tests/test_{mod}.py",),
    )  # fmt: skip


def generate(count: int, seed: int = 0) -> list[Case]:
    """`count` different tasks, the same ones for the same seed."""
    rng = random.Random(seed)
    cases, seen = [], set()
    attempts = 0
    while len(cases) < count and attempts < count * 20:
        attempts += 1
        case = make_case(rng, len(cases) + 1, seed)
        key = (case.task, tuple(sorted(case.files.items())))
        if key in seen:
            continue
        seen.add(key)
        cases.append(case)
    return cases


def fingerprint(case: Case) -> str:
    """The same for the same task and files, so a task that is already in the training set is not asked twice."""
    text = json.dumps([case.task, sorted(case.files.items())], ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def done_fingerprints(store: ExampleStore) -> set[str]:
    """Fingerprints of the tasks already saved, also for examples saved before fingerprints existed."""
    found = set()
    for example in store.all():
        if example.get("fingerprint"):
            found.add(example["fingerprint"])
            continue
        parts = str(example.get("case", "")).split("-")  # gen-<seed>-<number>-<kind>-<name>
        if len(parts) >= 3 and parts[0] == "gen" and parts[1].isdigit() and parts[2].isdigit():
            seed, number = int(parts[1]), int(parts[2])
            cases = generate(number, seed)
            if len(cases) == number and cases[-1].id == example["case"]:
                found.add(fingerprint(cases[-1]))
    return found


def fresh(count: int, seed: int, store: ExampleStore) -> list[Case]:
    """`count` tasks of this seed that are not in the store yet."""
    done = done_fingerprints(store)
    chosen = []
    for case in generate(count * 3 + 50, seed):
        if fingerprint(case) not in done:
            chosen.append(case)
        if len(chosen) == count:
            break
    return chosen


def trainset_folder() -> Path:
    return results_folder().parent / "trainset"


def broke(result: dict) -> bool:
    """The run ended because the provider failed or was too slow, which says nothing about the model's work."""
    first = (result.get("problems") or [""])[0]
    return first.startswith(("stopped: FairyError", "stopped: timeout", "stopped: ConnectionError"))


async def collect(
    provider, label: str, cases, store: ExampleStore, progress=None, seconds=CASE_SECONDS
) -> dict:
    """Run the cases and save each run as an example labelled by the judge: good only when it truly passed."""
    good = bad = skipped = 0
    for case in cases:
        if hasattr(provider, "calls"):
            provider.calls.clear()
        result = await run_case(case, provider, seconds=seconds, keep_events=True)
        if broke(result):
            skipped += 1  # The service failed, not the model: it must not become a "bad" example
            if progress:
                progress(result)
            continue
        turn = {
            "task": case.task, "events": result.pop("events"), "answer": result.pop("answer"),
            "state": "ok" if result["passed"] else "error", "mode": case.mode,
        }  # fmt: skip
        example = build(turn, home=str(Path.home()), model=label)
        example.update(
            label="good" if result["passed"] else "bad", marked=True, verified=True, case=case.id,
            fingerprint=fingerprint(case),
            problems=result["problems"], seconds=result["seconds"], source="generated",
        )  # fmt: skip
        store.add(example)
        good, bad = good + result["passed"], bad + (not result["passed"])
        if progress:
            progress(result)
    return {"good": good, "bad": bad, "skipped": skipped, "model": label}


def main(argv=None) -> int:
    from .core import CLOUD_PROVIDERS, DEFAULT_ENDPOINTS, Profile, Provider

    parser = argparse.ArgumentParser(
        prog="python -m fairy.evalgen", description=__doc__.split("\n\n")[0]
    )
    parser.add_argument("--provider", default="NVIDIA")
    parser.add_argument("--model", default="")
    parser.add_argument("--endpoint", default="")
    parser.add_argument("--count", type=int, default=20)
    parser.add_argument("--seed", type=int, default=1)
    parser.add_argument(
        "--cloud", action="store_true", help="allow a remote model (the tasks are made-up code)"
    )
    parser.add_argument("--seconds", type=int, default=CASE_SECONDS)
    parser.add_argument("--stats", action="store_true", help="count the saved examples and stop")
    parser.add_argument(
        "--export", default="", help="write the verified good examples to this JSON lines file"
    )
    args = parser.parse_args(argv)
    store = ExampleStore(trainset_folder())
    if args.stats:
        print(store.counts(), "in", store.folder)
        return 0
    if args.export:
        print(f"ส่งออก {store.export(args.export)} ตัวอย่างที่ตรวจแล้วว่าผ่าน ไปที่ {args.export}")
        return 0
    if not args.model:
        print("ต้องระบุ --model")
        return 2
    kind = next((p for p in Provider if p.value.lower() == args.provider.lower()), None)
    if kind is None:
        print("provider ที่ใช้ได้: " + ", ".join(p.value for p in Provider))
        return 2
    if kind in CLOUD_PROVIDERS and not args.cloud:
        print(f"{kind.value} เป็นโมเดลออนไลน์ ใส่ --cloud เพื่ออนุญาต (ส่งเฉพาะโค้ดตัวอย่างที่สร้างขึ้น)")
        return 2
    from .credentials import Credentials
    from .providers import ChatProvider

    profile = Profile.checked(kind, args.endpoint or DEFAULT_ENDPOINTS.get(kind, ""), args.model)
    api = ChatProvider(profile, Credentials().read(profile))
    api.kind = "code"
    cases = fresh(args.count, args.seed, store)

    def show(result):
        mark = "PASS" if result["passed"] else "FAIL"
        print(
            f"  {mark} {result['id']:<34} {result['steps']:>2} steps {result['seconds']:>6}s  {'; '.join(result['problems'])}",
            flush=True,
        )

    print(
        f"เก็บตัวอย่างจาก {profile.provider.value} / {profile.model} ({len(cases)} งาน, seed {args.seed})"
    )
    summary = asyncio.run(
        collect(api, f"{profile.provider.value}:{profile.model}", cases, store, show, args.seconds)
    )
    print(
        f"ผ่าน {summary['good']} · ไม่ผ่าน {summary['bad']} · ข้าม {summary['skipped']} (บริการขัดข้อง) · เก็บไว้ที่ {store.folder}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
