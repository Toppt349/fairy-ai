r"""Measure screen control on this computer: run real tasks and check the result on the screen yourself.

    .\.venv\Scripts\python.exe -m fairy.control_bench --provider NVIDIA --model <model> --cloud --repeat 3
    .\.venv\Scripts\python.exe -m fairy.control_bench --list --level all
    .\.venv\Scripts\python.exe -m fairy.control_bench --model <model> --level complex --train

The model's own "done" is never trusted: after each task the window it should have changed is read through UI Automation.
Do not touch the mouse or keyboard while it runs. It opens and closes only its own Notepad, Calculator, Settings and File Explorer
windows (a Notepad is closed without saving). The screen text goes to the chosen model, so a cloud model needs --cloud.

Tasks come in three levels: basic (one app, one step), intermediate (edits and chained steps in one app) and complex
(several apps or a settings page). With --train, only a run that the screen itself confirmed (`checked`) is turned into a
verified playbook and saved for Fairy to reuse; a run that only claimed "done" is never saved.
"""

import argparse
import asyncio
import json
import statistics
import time
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime

from . import desktop_control as desktop
from .agent import Agent
from .core import CLOUD_PROVIDERS, DEFAULT_ENDPOINTS, FairyError, Profile, Provider

TASK_SECONDS = 180
LEVELS = ("basic", "intermediate", "complex", "platforms")


@dataclass(frozen=True)
class Task:
    id: str
    goal: str
    where: str  # notepad, calculator, explorer or settings: the window read afterwards
    expect: tuple[str, ...]  # any of these in that window's text counts as done
    level: str = "basic"  # basic, intermediate or complex


TASKS = (
    Task(
        "notepad-type", "เปิด Notepad แล้วพิมพ์ว่า สวัสดีมาสเตอร์ Fairy", "notepad", ("สวัสดีมาสเตอร์ Fairy",)
    ),
    Task(
        "notepad-two", 'เปิด Notepad พิมพ์ว่า "รายการซื้อของ: นม ไข่ ขนมปัง"', "notepad", ("นม ไข่ ขนมปัง",)
    ),
    Task("calc-times", "เปิด Calculator แล้วคำนวณ 125 คูณ 8", "calculator", ("1000", "1,000")),
    Task("calc-plus", "เปิด Calculator แล้วคำนวณ 99 บวก 1", "calculator", ("100",)),
    Task(
        "calc-to-notepad",
        'เปิด Calculator คำนวณ 125 คูณ 8 แล้วเปิด Notepad พิมพ์ว่า "ผลลัพธ์คือ" ตามด้วยตัวเลขที่ได้',
        "notepad",
        ("ผลลัพธ์คือ 1000", "ผลลัพธ์คือ 1,000", "ผลลัพธ์คือ1000", "ผลลัพธ์คือ1,000"),
    ),
    Task(
        "explorer-downloads",
        "เปิด File Explorer แล้วไปที่โฟลเดอร์ Downloads",
        "explorer",
        ("Downloads", "ดาวน์โหลด"),
    ),
    # Intermediate: an edit or a chain of steps inside one app
    Task(
        "notepad-edit-year",
        'เปิด Notepad พิมพ์ว่า "แผนงานปี 2026" แล้วแก้เลข 2026 เป็น 2027',
        "notepad",
        ("แผนงานปี 2027",),
        "intermediate",
    ),
    Task(
        "notepad-multiline",
        'เปิด Notepad พิมพ์บรรทัดแรกว่า "หัวข้อ: ประชุมทีม" แล้วขึ้นบรรทัดใหม่พิมพ์ว่า "สถานะ: พร้อม"',
        "notepad",
        ("สถานะ: พร้อม",),
        "intermediate",
    ),
    Task(
        "calc-chain",
        "เปิด Calculator คำนวณ 45 บวก 55 แล้วคูณด้วย 3",
        "calculator",
        ("300",),
        "intermediate",
    ),
    Task(
        "explorer-documents",
        "เปิด File Explorer แล้วไปที่โฟลเดอร์ Documents",
        "explorer",
        ("Documents", "เอกสาร"),
        "intermediate",
    ),
    # Complex: more than one app, a text replacement or a settings page
    Task(
        "calc-budget-to-notepad",
        'เปิด Calculator คำนวณ 250 คูณ 4 แล้วเปิด Notepad พิมพ์สรุปว่า "งบประมาณรวม 1000 บาท"',
        "notepad",
        ("งบประมาณรวม 1000 บาท", "งบประมาณรวม 1,000 บาท"),
        "complex",
    ),
    Task(
        "notepad-replace-word",
        'เปิด Notepad พิมพ์ว่า "สถานะระบบ: รอตรวจสอบ" แล้วเปลี่ยนคำว่า รอตรวจสอบ เป็น เสร็จสมบูรณ์',
        "notepad",
        ("สถานะระบบ: เสร็จสมบูรณ์",),
        "complex",
    ),
    Task(
        "settings-system",
        "เปิด Windows Settings แล้วไปที่หมวด System",
        "settings",
        ("System", "ระบบ", "Settings", "การตั้งค่า"),
        "complex",
    ),
    Task(
        "explorer-then-notepad",
        'เปิด File Explorer ไปที่โฟลเดอร์ Downloads แล้วสลับไปเปิด Notepad พิมพ์ว่า "ตรวจโฟลเดอร์ Downloads แล้ว"',
        "notepad",
        ("ตรวจโฟลเดอร์ Downloads แล้ว",),
        "complex",
    ),
    # Platforms & All-Calculator: comprehensive Calculator modes + Chrome, YouTube, Facebook, Instagram, Spotify, Paint, Settings
    Task(
        "calc-subtract",
        "เปิด Calculator แล้วคำนวณ 500 ลบ 175",
        "calculator",
        ("325",),
        "platforms",
    ),
    Task(
        "calc-divide",
        "เปิด Calculator แล้วคำนวณ 144 หาร 12",
        "calculator",
        ("12",),
        "platforms",
    ),
    Task(
        "calc-percent",
        "เปิด Calculator แล้วคำนวณ 200 คูณ 15 เปอร์เซ็นต์",
        "calculator",
        ("30",),
        "platforms",
    ),
    Task(
        "calc-scientific-pow",
        "เปิด Calculator สลับเป็นโหมด Scientific แล้วคำนวณ 2 ยกกำลัง 10",
        "calculator",
        ("1024", "1,024"),
        "platforms",
    ),
    Task(
        "calc-sqrt",
        "เปิด Calculator สลับเป็นโหมด Scientific แล้วหารากที่สองของ 625",
        "calculator",
        ("25",),
        "platforms",
    ),
    Task(
        "calc-history-notepad",
        "เปิด Calculator คำนวณ 88 บวก 12 แล้วเปิด Notepad พิมพ์คำตอบที่ได้",
        "notepad",
        ("100",),
        "platforms",
    ),
    Task(
        "chrome-search-python",
        "เปิด Google Chrome แล้วค้นหาคำว่า Python 3.12",
        "chrome",
        ("Python 3.12", "Python", "Google"),
        "platforms",
    ),
    Task(
        "youtube-search-lofi",
        "เปิด YouTube ใน Chrome แล้วค้นหาคำว่า lo-fi hip hop",
        "chrome",
        ("lo-fi hip hop", "YouTube"),
        "platforms",
    ),
    Task(
        "youtube-play-first",
        "เปิด YouTube ใน Chrome ค้นหาคำว่า piano relax แล้วกดเล่นคลิปวิดีโอแรก",
        "chrome",
        ("YouTube", "piano"),
        "platforms",
    ),
    Task(
        "facebook-open",
        "เปิดเว็บไซต์ Facebook ใน Chrome",
        "chrome",
        ("Facebook", "Meta"),
        "platforms",
    ),
    Task(
        "instagram-open",
        "เปิดเว็บไซต์ Instagram ใน Chrome",
        "chrome",
        ("Instagram",),
        "platforms",
    ),
    Task(
        "spotify-search",
        "เปิดเว็บไซต์ Spotify ใน Chrome แล้วค้นหาคำว่า Chill Hits",
        "chrome",
        ("Spotify", "Chill"),
        "platforms",
    ),
    Task(
        "paint-open",
        "เปิดโปรแกรม Paint",
        "paint",
        ("Paint", "Untitled", "ไม่มีชื่อ"),
        "platforms",
    ),
    Task(
        "paint-draw-rect",
        "เปิดโปรแกรม Paint แล้วเลือกเครื่องมือรูปสี่เหลี่ยม จากนั้นลากวาดสี่เหลี่ยมตรงกลางกระดาษ",
        "paint",
        ("Paint", "Untitled", "ไม่มีชื่อ"),
        "platforms",
    ),
    Task(
        "paint-draw-circle-red",
        "เปิดโปรแกรม Paint เลือกสีแดงแล้ววาดรูปวงกลมตรงกลางหน้ากระดาษ",
        "paint",
        ("Paint", "Untitled", "ไม่มีชื่อ"),
        "platforms",
    ),
    Task(
        "paint-brush-line",
        "เปิดโปรแกรม Paint เลือกแปรง Brush แล้วลากเส้นตรงกลางหน้ากระดาษ",
        "paint",
        ("Paint", "Untitled", "ไม่มีชื่อ"),
        "platforms",
    ),
    Task(
        "settings-display",
        "เปิด Windows Settings แล้วไปที่หมวด Display",
        "settings",
        ("Display", "จอแสดงผล", "System", "ระบบ", "Settings", "การตั้งค่า"),
        "platforms",
    ),
    Task(
        "settings-personalization",
        "เปิด Windows Settings แล้วไปที่หมวด Personalization",
        "settings",
        ("Personalization", "การตั้งค่าส่วนบุคคล", "Settings", "การตั้งค่า"),
        "platforms",
    ),
    Task(
        "notepad-draft-message",
        "เปิด Notepad แล้วพิมพ์ข้อความร่างสำหรับแชทว่า สวัสดีครับ วันนี้สะดวกคุยไหม",
        "notepad",
        ("สวัสดีครับ วันนี้สะดวกคุยไหม",),
        "platforms",
    ),
)
KINDS = {
    "notepad": ("Notepad", None),
    "calculator": ("ApplicationFrameWindow", "Calculator"),
    "explorer": ("CabinetWClass", None),
    "settings": ("ApplicationFrameWindow", "Settings"),
    "chrome": ("Chrome_WidgetWin_1", None),
    "paint": ("MSPaintApp", None),
}
# Window-name words that identify a kind (the Settings window is named in the Windows display language)
NAME_WORDS = {"settings": ("Settings", "การตั้งค่า")}
HEADINGS = 8  # Most headings read from a Settings window
WALK_NODES = 160  # Most controls looked at while reading headings


def select_tasks(level: str = "basic", task_ids: Sequence[str] = ()) -> tuple[Task, ...]:
    """The tasks of one level (or all), optionally only the listed ids."""
    if level != "all" and level not in LEVELS:
        raise ValueError(f"level: {', '.join((*LEVELS, 'all'))}")
    known = {task.id for task in TASKS}
    unknown = [name for name in task_ids if name not in known]
    if unknown:
        raise ValueError("unknown task: " + ", ".join(unknown))
    wanted = set(task_ids)
    return tuple(
        task
        for task in TASKS
        if (level == "all" or task.level == level) and (not wanted or task.id in wanted)
    )


def windows(ua, where):
    """Top-level windows of one kind, as UI Automation controls."""
    klass, word = KINDS[where]
    words = NAME_WORDS.get(where) or ((word,) if word else ())
    found = []
    try:
        children = ua.GetRootControl().GetChildren()
    except Exception:  # noqa: BLE001 - transient UIA root error while windows change
        return found
    for w in children:
        try:
            if w.ClassName == klass and (not words or any(name in (w.Name or "") for name in words)):
                found.append(w)
        except Exception:  # noqa: BLE001 - a window vanished between GetChildren() and property read
            continue
    return found


def headings(window, limit=HEADINGS):
    """The first visible text lines of a window (page headings), read breadth-first within a small budget."""
    found, seen = [], 0
    try:
        queue = list(window.GetChildren())
    except Exception:  # noqa: BLE001 - a window that closed while it was read
        return found
    while queue and seen < WALK_NODES and len(found) < limit:
        control = queue.pop(0)
        seen += 1
        try:
            if control.ControlTypeName == "TextControl" and control.Name:
                found.append(control.Name)
            queue.extend(control.GetChildren())
        except Exception:  # noqa: BLE001 - a control that vanished while it was read
            continue
    return found


def read(ua, where):
    """The text a window of this kind shows now (document text, calculator display, headings or window title)."""
    texts = []
    for window in windows(ua, where):
        try:
            if where == "notepad":
                texts.append(window.DocumentControl().GetValuePattern().Value or "")
            elif where == "calculator":
                texts.append(window.TextControl(AutomationId="CalculatorResults").Name)
            elif where == "settings":
                texts.extend(headings(window))
            elif where == "chrome":
                texts.extend(headings(window))
            texts.append(window.Name)
        except Exception:  # noqa: BLE001 - a window that closed while it was read
            continue
    return texts


def squeeze(text):
    """The text without commas, spaces and zero-width or no-break spaces (numbers read the same either way)."""
    for mark in (",", " ", "\u00a0", "\u200b"):
        text = text.replace(mark, "")
    return text


def passed(task, texts):
    """Whether the window shows the answer (commas and spaces are ignored in numbers)."""
    squeezed = [squeeze(text) for text in texts]
    return any(
        want in text or squeeze(want) in squeeze_text
        for want in task.expect
        for text, squeeze_text in zip(texts, squeezed, strict=True)
    )


def close_new(ua, before):
    """Close the windows this run opened; a Notepad with text is closed without saving."""
    for where in KINDS:
        for window in windows(ua, where):
            if window.NativeWindowHandle in before:
                continue
            try:
                window.GetWindowPattern().Close()
                time.sleep(0.8)
                dialog = ua.GetForegroundControl()
                if dialog is not None:
                    for label in ("Don't save", "Don't Save", "ไม่บันทึก"):
                        button = dialog.ButtonControl(Name=label)
                        if button.Exists(0.4):
                            button.GetInvokePattern().Invoke()
                            break
            except Exception:  # noqa: BLE001 - leave a window that will not close
                continue


async def attempt(task, provider, seconds):
    """Run one task through the same planning Fairy's chat uses; returns what happened, before any check."""
    plan = desktop.command(task.goal)
    began, outcome, steps, inputs, actions, agent = time.perf_counter(), "", 0, 0, [], None
    raw_steps = []
    try:
        async with asyncio.timeout(seconds):
            if plan is None:
                outcome = "not_a_command"
            elif plan.action == "agent" or task.level != "basic":
                # A chained or editing goal must reach the agent whole: the quick Notepad launcher would type
                # the sentence itself, and only an agent run leaves the steps a playbook is made from
                goal = plan.target if plan.action == "agent" else task.goal
                agent = Agent(
                    goal, provider, lambda *_: None, can_ask=False
                )
                outcome, _ = await agent.run()
            else:
                outcome, _ = await desktop.execute(plan, lambda *_: None)
                if plan.target:
                    step_do = "open_app" if plan.action == "launch" else plan.action
                    raw_steps = [({"do": step_do, "name": plan.target}, str(outcome))]
                    if plan.action == "launch" and isinstance(plan.value, str) and plan.value.strip():
                        raw_steps.append(
                            ({"do": "type", "name": "Text editor", "text": plan.value.strip()}, str(outcome))
                        )
    except desktop.DesktopError as error:
        outcome = error.reason
    except FairyError as error:
        outcome = f"provider:{error.code}"
    except TimeoutError:
        outcome = "timeout"
    if agent is not None:  # Also when it failed: what it did before that is the evidence
        steps, inputs, actions = len(agent.log), agent.internal_inputs, list(agent.log)
        raw_steps = list(agent.steps)
    result = {
        "outcome": outcome,
        "steps": steps,
        "without_mouse": inputs,
        "seconds": round(time.perf_counter() - began, 1),
        "actions": actions,
    }
    if raw_steps:
        result["raw_steps"] = raw_steps
    return result


async def run_task(ua, task, provider, seconds):
    with ua.UIAutomationInitializerInThread():
        before = {w.NativeWindowHandle for where in KINDS for w in windows(ua, where)}
    if (
        task.where == "calculator" or "Calculator" in task.goal
    ):  # A Calculator left open keeps its last number; every round starts from zero
        with ua.UIAutomationInitializerInThread():
            for window in windows(ua, "calculator"):
                button = window.ButtonControl(AutomationId="clearButton")
                if button.Exists(0.5):
                    button.GetInvokePattern().Invoke()
    result = await attempt(task, provider, seconds)
    await asyncio.sleep(1.0)
    with ua.UIAutomationInitializerInThread():
        texts = read(ua, task.where)
        result["checked"] = passed(task, texts)
        result["saw"] = [text[:80] for text in texts][:3]
        close_new(ua, before)
    result["id"] = task.id
    return result


def service_failure(result):
    """The run ended because the provider failed or was too slow, which says nothing about the model's work."""
    return result["outcome"].startswith("provider:") or result["outcome"] == "timeout"


def summarize(results, playbooks_saved=None):
    """Pass rate, mean time and mouse-free share, overall and per task."""
    by_task = {}
    for result in results:
        by_task.setdefault(result["id"], []).append(result)
    rows = {
        name: {
            "runs": len(runs),
            "passed": sum(run["checked"] for run in runs),
            "mean_seconds": round(statistics.mean(run["seconds"] for run in runs), 1),
            "steps": round(statistics.mean(run["steps"] for run in runs), 1),
        }
        for name, runs in by_task.items()
    }
    total = sum(row["runs"] for row in rows.values())
    service = sum(service_failure(result) for result in results)
    summary = {
        "runs": total,
        "passed": sum(row["passed"] for row in rows.values()),
        "service_failures": service,
        "tasks": rows,
    }
    if playbooks_saved is not None:
        summary["playbooks_saved"] = playbooks_saved
    return summary


def public(result):
    """A run without the raw agent steps, for printing and for the saved report."""
    return {key: value for key, value in result.items() if key != "raw_steps"}


def _trainer():
    """The playbook builder, imported only when training is asked for."""
    from . import desktop_trainer

    return desktop_trainer


def verified_goals(store=None) -> set[str]:
    """Casefolded goals already verified in Storage, for --skip-trained / saturation loops."""
    opened = store is None
    if opened:
        from . import paths
        from .storage import Storage

        store = Storage(paths.data_dir() / "fairy.sqlite3")
    try:
        rows = store.desktop_playbooks(limit=1000)
    finally:
        if opened:
            store.close()
    return {
        " ".join(str(row.get("goal") or "").split()).casefold()
        for row in rows
        if row.get("verified")
    }


def remaining_tasks(tasks: Sequence[Task], done_goals: set[str]) -> tuple[Task, ...]:
    """Tasks whose normalized goal is not yet in `done_goals`."""
    return tuple(
        task for task in tasks if " ".join(task.goal.split()).casefold() not in done_goals
    )


def record_verified_runs(results, store=None):
    """Save a playbook for every run the screen itself confirmed; returns how many were saved.

    A run counts only when `checked` is exactly True and it has steps: the model's own "done" is never enough.
    """
    goals = {task.id: task.goal for task in TASKS}
    wanted = [
        result
        for result in results
        if result.get("checked") is True and result.get("raw_steps") and result.get("id") in goals
    ]
    if not wanted:
        return 0
    trainer, opened = _trainer(), store is None
    if opened:
        from . import paths
        from .storage import Storage

        store = Storage(paths.data_dir() / "fairy.sqlite3")
    saved = 0
    try:
        for result in wanted:
            playbook = trainer.build_playbook(
                goals[result["id"]], result["raw_steps"], verified=True, seconds=result["seconds"]
            )
            if playbook is not None and store.save_desktop_playbook(playbook) is not None:
                saved += 1
    finally:
        if opened:
            store.close()
    return saved


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m fairy.control_bench", description=__doc__.split("\n\n")[0]
    )
    parser.add_argument("--provider", default="NVIDIA")
    parser.add_argument("--model", default="", help="required unless --list is used")
    parser.add_argument("--endpoint", default="")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument(
        "--level",
        choices=(*LEVELS, "all"),
        default="basic",
        help="which tasks to run (a --task id outside basic is found without --level)",
    )
    parser.add_argument(
        "--task",
        action="append",
        choices=[task.id for task in TASKS],
        help="only this task id (repeat the flag for several)",
    )
    parser.add_argument("--seconds", type=int, default=TASK_SECONDS)
    parser.add_argument(
        "--cloud", action="store_true", help="allow a remote model to see the window text"
    )
    parser.add_argument(
        "--list", action="store_true", help="print the selected tasks as JSON and exit"
    )
    parser.add_argument(
        "--train",
        action="store_true",
        help="save a verified playbook for every run the screen confirmed",
    )
    parser.add_argument(
        "--skip-trained",
        action="store_true",
        help="skip tasks that already have a verified playbook in Storage",
    )
    parser.add_argument(
        "--cooldown",
        type=float,
        default=0.0,
        help="seconds to pause between tasks (helps avoid API rate limits and heat)",
    )
    parser.add_argument(
        "--until-saturated",
        "--saturate",
        action="store_true",
        help="repeat remaining unverified tasks until all pass or no new progress is made",
    )
    parser.add_argument(
        "--max-rounds",
        type=int,
        default=5,
        help="maximum rounds when --until-saturated is enabled (default: 5)",
    )
    args = parser.parse_args(argv)
    if not args.list and not args.model:
        parser.error("the following arguments are required: --model")
    return args


def chosen_tasks(args):
    level = "all" if args.task and args.level == "basic" else args.level
    return select_tasks(level, args.task or ())


def main(argv=None):
    args = parse_args(argv)
    chosen = chosen_tasks(args)
    if args.list:
        rows = [
            {"id": task.id, "level": task.level, "where": task.where, "goal": task.goal}
            for task in chosen
        ]
        print(json.dumps(rows, ensure_ascii=False, indent=2))
        return 0
    kind = next((p for p in Provider if p.value.lower() == args.provider.lower()), None)
    if kind is None:
        print("provider: " + ", ".join(p.value for p in Provider))
        return 2
    if kind in CLOUD_PROVIDERS and not args.cloud:
        print(f"{kind.value} เป็นโมเดลออนไลน์ ใส่ --cloud เพื่ออนุญาตให้เห็นข้อความบนหน้าต่างระหว่างทดสอบ")
        return 2
    import uiautomation as ua

    from .credentials import Credentials
    from .evalgen import results_folder
    from .providers import ChatProvider

    profile = Profile.checked(kind, args.endpoint or DEFAULT_ENDPOINTS.get(kind, ""), args.model)
    provider = ChatProvider(profile, Credentials().read(profile))
    provider.kind = "control"
    print("อย่าแตะเมาส์หรือคีย์บอร์ดระหว่างทดสอบ", flush=True)
    results = []
    skip = args.skip_trained or args.until_saturated
    pending = remaining_tasks(chosen, verified_goals()) if skip else tuple(chosen)
    if not pending:
        print("ทุกโจทย์ผ่านการเทรนครบสมบูรณ์แล้ว (ถึงจุดอิ่มตัว)", flush=True)
        return 0

    total_saved = 0
    rounds = max(1, args.max_rounds) if args.until_saturated else max(1, args.repeat)
    cooldown = max(0.0, float(args.cooldown))
    if args.until_saturated and cooldown <= 0.0:
        cooldown = 3.0

    async def go():
        nonlocal pending, total_saved
        stale_rounds = 0
        service_streak = 0
        for round_number in range(1, rounds + 1):
            if not pending:
                print("ถึงจุดอิ่มตัว: ผ่านครบทุกโจทย์แล้ว!", flush=True)
                break
            if args.until_saturated:
                print(f"\n--- รอบที่ {round_number}/{rounds} (เหลือ {len(pending)} โจทย์) ---", flush=True)
            round_results = []
            for idx, task in enumerate(pending):
                print(f"  [{idx + 1}/{len(pending)}] กำลังรัน {task.id}...", flush=True)
                result = await run_task(ua, task, provider, args.seconds)
                results.append(result)
                round_results.append(result)
                mark = "PASS" if result["checked"] else "FAIL"
                print(
                    f"  {mark} {task.id:<22} {result['seconds']:>6}s {result['steps']:>2} steps  {result['outcome']}",
                    flush=True,
                )
                if service_failure(result):
                    service_streak += 1
                    if result["outcome"] in {"provider:auth", "provider:missing_key", "provider:bad_request"}:
                        print("หยุดทันที: ตรวจสอบการตั้งค่า Provider / API Key / ชื่อโมเดลใน Fairy Settings", flush=True)
                        service_streak = 3
                        break
                    if result["outcome"] == "provider:rate_limit":
                        wait_s = min(60.0, max(15.0, cooldown * 4))
                        print(f"  [rate_limit] พักรอ {wait_s:.0f} วินาที...", flush=True)
                        await asyncio.sleep(wait_s)
                    if service_streak >= 2:
                        print("หยุดลูปชั่วคราว: โมเดล/เซิร์ฟเวอร์ไม่ตอบสนองต่อเนื่อง (ตรวจสอบชื่อโมเดลหรือโควต้าใน Settings)", flush=True)
                        service_streak = 3
                        break
                else:
                    service_streak = 0
                if cooldown > 0.0 and idx + 1 < len(pending):
                    await asyncio.sleep(cooldown)
            if args.train or args.until_saturated:
                newly_saved = record_verified_runs(round_results)
                total_saved += newly_saved
                if args.until_saturated:
                    pending = remaining_tasks(pending, verified_goals())
                    if not pending:
                        print("ถึงจุดอิ่มตัว: ผ่านครบทุกโจทย์แล้ว!", flush=True)
                        break
                    if newly_saved == 0:
                        stale_rounds += 1
                        if stale_rounds >= 2:
                            print("ถึงจุดอิ่มตัว: ไม่พบความคืบหน้าใหม่ติดต่อกัน 2 รอบ (หยุดอัตโนมัติ)", flush=True)
                            break
                    else:
                        stale_rounds = 0
            if service_streak >= 3:
                break

    asyncio.run(go())
    saved = total_saved if (args.train or args.until_saturated) else None
    summary = summarize(results, saved)
    print(
        f"ผ่าน {summary['passed']} จาก {summary['runs']} รอบ "
        f"(บริการของโมเดลล้มเหลว {summary['service_failures']} รอบ ซึ่งไม่ใช่ความผิดของระบบควบคุม)"
    )
    if saved is not None:
        print(f"บันทึกแผนที่ตรวจแล้ว {saved} แผน")
    folder = results_folder()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"control-{datetime.now():%Y%m%d-%H%M%S}.json"
    path.write_text(
        json.dumps(
            {
                "model": f"{kind.value}:{args.model}",
                "summary": summary,
                "runs": [public(result) for result in results],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print("บันทึกผลที่", path)
    return 0 if summary["passed"] == summary["runs"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
