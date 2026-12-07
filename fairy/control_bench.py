r"""Measure screen control on this computer: run real tasks and check the result on the screen yourself.

    .\.venv\Scripts\python.exe -m fairy.control_bench --provider NVIDIA --model <model> --cloud --repeat 3

The model's own "done" is never trusted: after each task the window it should have changed is read through UI Automation.
Do not touch the mouse or keyboard while it runs. It opens and closes only its own Notepad, Calculator and File Explorer
windows (a Notepad is closed without saving). The screen text goes to the chosen model, so a cloud model needs --cloud.
"""

import argparse
import asyncio
import json
import statistics
import time
from dataclasses import dataclass
from datetime import datetime

from . import desktop_control as desktop
from . import uia
from .agent import Agent
from .core import CLOUD_PROVIDERS, DEFAULT_ENDPOINTS, FairyError, Profile, Provider

TASK_SECONDS = 180


@dataclass(frozen=True)
class Task:
    id: str
    goal: str
    where: str  # notepad, calculator or explorer: the window read afterwards
    expect: tuple[str, ...]  # any of these in that window's text counts as done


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
)
KINDS = {
    "notepad": ("Notepad", None),
    "calculator": ("ApplicationFrameWindow", "Calculator"),
    "explorer": ("CabinetWClass", None),
}


def windows(ua, where):
    """Top-level windows of one kind, as UI Automation controls."""
    klass, word = KINDS[where]
    return [
        w
        for w in ua.GetRootControl().GetChildren()
        if w.ClassName == klass and (not word or word in w.Name)
    ]


def read(ua, where):
    """The text a window of this kind shows now (document text, calculator display or window title)."""
    texts = []
    for window in windows(ua, where):
        try:
            if where == "notepad":
                texts.append(window.DocumentControl().GetValuePattern().Value or "")
            elif where == "calculator":
                texts.append(window.TextControl(AutomationId="CalculatorResults").Name)
            texts.append(window.Name)
        except Exception:  # noqa: BLE001 - a window that closed while it was read
            continue
    return texts


def passed(task, texts):
    """Whether the window shows the answer (commas and spaces are ignored in numbers)."""
    squeezed = [text.replace(",", "").replace(" ", "") for text in texts]
    return any(
        want in text or want.replace(",", "").replace(" ", "") in squeeze
        for want in task.expect
        for text, squeeze in zip(texts, squeezed, strict=True)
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
                button = dialog.ButtonControl(Name="Don't save")
                if dialog is not None and button.Exists(1):
                    button.GetInvokePattern().Invoke()
            except Exception:  # noqa: BLE001 - leave a window that will not close
                continue


async def attempt(task, provider, seconds):
    """Run one task through the same planning Fairy's chat uses; returns what happened, before any check."""
    plan = desktop.command(task.goal)
    began, outcome, steps, inputs, actions, agent = time.perf_counter(), "", 0, 0, [], None
    try:
        async with asyncio.timeout(seconds):
            if plan is None:
                outcome = "not_a_command"
            elif plan.action == "agent":
                agent = Agent(
                    plan.target, provider, lambda *_: None, can_ask=False, internal=uia.Internal()
                )
                outcome, _ = await agent.run()
            else:
                outcome, _ = await desktop.execute(plan, lambda *_: None)
    except desktop.DesktopError as error:
        outcome = error.reason
    except FairyError as error:
        outcome = f"provider:{error.code}"
    except TimeoutError:
        outcome = "timeout"
    if agent is not None:  # Also when it failed: what it did before that is the evidence
        steps, inputs, actions = len(agent.log), agent.internal_inputs, list(agent.log)
    return {
        "outcome": outcome,
        "steps": steps,
        "without_mouse": inputs,
        "seconds": round(time.perf_counter() - began, 1),
        "actions": actions,
    }


async def run_task(ua, task, provider, seconds):
    with ua.UIAutomationInitializerInThread():
        before = {w.NativeWindowHandle for where in KINDS for w in windows(ua, where)}
    if (
        task.where == "calculator"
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


def summarize(results):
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
    return {
        "runs": total,
        "passed": sum(row["passed"] for row in rows.values()),
        "service_failures": service,
        "tasks": rows,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="python -m fairy.control_bench", description=__doc__.split("\n\n")[0]
    )
    parser.add_argument("--provider", default="NVIDIA")
    parser.add_argument("--model", required=True)
    parser.add_argument("--endpoint", default="")
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--task", choices=[task.id for task in TASKS])
    parser.add_argument("--seconds", type=int, default=TASK_SECONDS)
    parser.add_argument(
        "--cloud", action="store_true", help="allow a remote model to see the window text"
    )
    args = parser.parse_args(argv)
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
    chosen = [task for task in TASKS if not args.task or task.id == args.task]
    print("อย่าแตะเมาส์หรือคีย์บอร์ดระหว่างทดสอบ", flush=True)
    results = []

    async def go():
        for round_number in range(args.repeat):
            for task in chosen:
                result = await run_task(ua, task, provider, args.seconds)
                results.append(result)
                mark = "PASS" if result["checked"] else "FAIL"
                print(
                    f"  {mark} {task.id:<20} {result['seconds']:>6}s {result['steps']:>2} steps  {result['outcome']}",
                    flush=True,
                )

    asyncio.run(go())
    summary = summarize(results)
    print(
        f"ผ่าน {summary['passed']} จาก {summary['runs']} รอบ "
        f"(บริการของโมเดลล้มเหลว {summary['service_failures']} รอบ ซึ่งไม่ใช่ความผิดของระบบควบคุม)"
    )
    folder = results_folder()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"control-{datetime.now():%Y%m%d-%H%M%S}.json"
    path.write_text(
        json.dumps(
            {"model": f"{kind.value}:{args.model}", "summary": summary, "runs": results},
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    print("บันทึกผลที่", path)
    return 0 if summary["passed"] == summary["runs"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
