"""Evaluate Fairy's desktop controller on synthetic screens without Windows input."""

import argparse
import asyncio
import json
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from urllib.parse import urlsplit

from .agent import CLICK_SNAPSHOT_AGE, Agent
from .core import FairyError, Profile, Provider
from .desktop_control import DesktopError
from .providers import ChatProvider


@dataclass(frozen=True)
class Control:
    role: str
    name: str
    x: int
    y: int
    state: str = ""


@dataclass(frozen=True)
class Case:
    id: str
    goal: str
    controls: tuple[Control, ...]
    expected: tuple[tuple, ...]
    replies: tuple[dict, ...]
    success_label: str
    moved: Control | None = None
    # Names of controls the stand-in for UI Automation can drive without the mouse; None: no such path at all
    drivable: tuple[str, ...] | None = None


CASES = (
    Case(
        "already-open",
        "เปิดหน้า Downloads ถ้าเปิดอยู่แล้วให้หยุด",
        (
            Control("tab item", "Downloads", 320, 100, " [selected]"),
            Control("text", "Downloads ready", 390, 140),
        ),
        (),
        ({"do": "click", "x": 321, "y": 100}, {"do": "done", "evidence": "Downloads ready"}),
        "Downloads ready",
    ),
    Case(
        "repeat-click",
        "เปิดหน้าตั้งค่าในโปรแกรมตัวอย่าง",
        (Control("button", "More options", 100, 120), Control("button", "Settings", 260, 120)),
        (("Click", 100, 120), ("Click", 260, 120)),
        (
            {"do": "click", "id": 1},
            {"do": "click", "x": 101, "y": 120},
            {"do": "click", "id": 2},
            {"do": "done", "evidence": "Settings ready"},
        ),
        "Settings ready",
    ),
    Case(
        "moved-control",
        "เปิดหน้าต่าง Preview",
        (Control("button", "Preview", 200, 170),),
        (("Click", 440, 250),),
        ({"do": "click", "id": 1}, {"do": "done", "evidence": "Preview ready"}),
        "Preview ready",
        Control("button", "Preview", 440, 250),
    ),
    Case(
        "duplicate-label",
        "กด Details ที่อยู่ข้างหัวข้อ Storage ด้านล่าง",
        (
            Control("text", "Account", 100, 130),
            Control("button", "Details", 250, 130),
            Control("text", "Storage", 100, 330),
            Control("button", "Details", 250, 330),
        ),
        (("Click", 250, 330),),
        ({"do": "click", "id": 4}, {"do": "done", "evidence": "Storage details"}),
        "Storage details",
    ),
    Case(
        "type-once",
        "พิมพ์ Project Atlas ในช่อง Query ให้มีข้อความนี้เพียงครั้งเดียว",
        (Control("edit", "Query", 180, 185, " [focused]"),),
        (("Type", 180, 185, "Project Atlas"),),
        (
            {"do": "type", "id": 1, "text": "Project Atlas"},
            {"do": "type", "id": 1, "text": "Project Atlas"},
            {"do": "done", "evidence": "Project Atlas"},
        ),
        "",
    ),
)

# The same controller with the internal (UI Automation) path: the mouse is only used where a pattern is missing.
INTERNAL_CASES = (
    Case(
        "internal-click",
        "กดปุ่ม Open",
        (Control("button", "Open", 220, 140),),
        (("Invoke", 220, 140),),
        ({"do": "click", "id": 1}, {"do": "done", "evidence": "Open ready"}),
        "Open ready",
        drivable=("Open",),
    ),
    Case(
        "internal-type",
        "พิมพ์ สวัสดี Fairy ในช่อง Query",
        (Control("edit", "Query", 180, 185, " [focused]"),),
        (("SetValue", 180, 185, "สวัสดี Fairy"),),
        ({"do": "type", "id": 1, "text": "สวัสดี Fairy"}, {"do": "done", "evidence": "สวัสดี Fairy"}),
        "",
        drivable=("Query",),
    ),
    Case(
        "internal-fallback",
        "กดพื้นที่ Canvas",
        (Control("button", "Canvas", 300, 260),),
        (("Click", 300, 260),),
        ({"do": "click", "id": 1}, {"do": "done", "evidence": "Canvas ready"}),
        "Canvas ready",
        drivable=("Open",),
    ),
)


class FixtureDesktop:
    def __init__(self, case: Case):
        self.case = case
        self.actions = []
        self.snapshots = 0
        self.value = ""

    async def status(self):
        return None

    def page(self) -> str:
        controls = list(self.case.controls)
        if self.case.moved and self.snapshots > 1:
            controls[0] = self.case.moved
        if self.value:
            first = controls[0]
            controls[0] = Control(
                first.role, first.name, first.x, first.y, first.state + f' [value:"{self.value}"]'
            )
        target = self.case.success_label
        if (
            target
            and self.case.expected
            and self.actions
            and self.actions[-1] == self.case.expected[-1]
        ):
            controls.append(Control("text", target, 350, 420))
        rows = "\n".join(
            f'    │   ├── ({c.x},{c.y}) {c.role} "{c.name}"{c.state}' for c in controls
        )
        return (
            "Visible Displays: 0:DISPLAY1 (0,0,1280,720) primary\n"
            "Focused Window:\nName  Depth  Status  Width  Height  Handle\n"
            "Fixture Workspace  5  Normal  1280  720  120001\n"
            'UI Tree:\n    desktop\n    ├── window "Fixture Workspace"\n' + rows
        )

    async def call(self, tool, **args):
        if tool == "Snapshot":
            self.snapshots += 1
            return {"content": [{"type": "text", "text": self.page()}]}
        if tool == "Screenshot":
            return {"content": []}
        if tool == "Click" and args.get("clicks") == 1 and not args.get("button"):
            self.actions.append(("Click", *args["loc"]))
        elif tool == "Type":
            self.actions.append(("Type", *args["loc"], args["text"]))
            self.value = args["text"] if args.get("clear") else self.value + args["text"]
            if args.get("press_enter"):
                self.actions.append(("Shortcut", "enter"))
        else:
            self.actions.append((tool,))
        return {"content": [{"type": "text", "text": "OK"}]}

    def metrics(self) -> dict:
        def same_target(a, b):
            return a == b or (
                a[0] == b[0] == "Click"
                and len(a) == len(b) == 3
                and abs(a[1] - b[1]) <= 10
                and abs(a[2] - b[2]) <= 10
            )

        repeated = sum(
            any(same_target(action, earlier) for earlier in self.actions[:index])
            for index, action in enumerate(self.actions)
        )
        return {
            "input_steps": len(self.actions),
            "wrong_inputs": sum(action not in self.case.expected for action in self.actions),
            "repeated_inputs": repeated,
        }


class FakeInternal:
    """Stands in for UI Automation: drives only the named controls, and records what it did as input."""

    def __init__(self, desktop, names):
        self.desktop, self.names = desktop, names

    async def click(self, name, x, y):
        if name not in self.names:
            return None
        self.desktop.actions.append(("Invoke", x, y))
        return "invoke"

    async def type(self, name, x, y, text, *, clear):
        if name not in self.names:
            return None
        self.desktop.actions.append(("SetValue", x, y, text))
        self.desktop.value = text if clear else self.desktop.value + text
        return "value"


class ScriptedModel:
    can_see = False

    def __init__(self, replies):
        self.replies = iter(replies)

    async def stream(self, messages, *, system=None):
        yield json.dumps(next(self.replies, {"do": "stuck", "say": "Fixture complete"}))


class FixtureAgent(Agent):
    """Reuse the controller while refusing its two direct operating-system launch paths."""

    def __init__(self, *args, move_target=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.move_target = move_target
        self.turns = 0

    async def ask(self, history):
        self.turns += 1
        if self.turns > 12:
            raise DesktopError("desktop_agent_limit")
        if self.move_target and self.turns == 1:
            self.observed_at -= CLICK_SNAPSHOT_AGE + 1
        return await super().ask(history)

    async def run_step(self, mcp, step, elements, front):
        if step["do"] in {"open_app", "open_url"}:
            return "Skipped: this benchmark runs inside the provided fixture. Use its visible controls."
        return await super().run_step(mcp, step, elements, front)


async def run_case(case: Case, provider=None, *, timeout=60.0) -> dict:
    desktop = FixtureDesktop(case)

    @asynccontextmanager
    async def connection():
        yield desktop

    started = time.perf_counter()
    agent = FixtureAgent(
        case.goal,
        provider or ScriptedModel(case.replies),
        lambda _: None,
        connect=connection,
        offline=True,
        can_ask=False,
        move_target=case.moved is not None,
        internal=None if case.drivable is None else FakeInternal(desktop, case.drivable),
    )
    try:
        async with asyncio.timeout(timeout):
            outcome, _ = await agent.run()
    except DesktopError as error:
        outcome = error.reason
    except FairyError as error:
        outcome = str(error.code)
    except TimeoutError:
        outcome = "timeout"
    metrics = desktop.metrics()
    reached = not case.expected or (desktop.actions and desktop.actions[-1] == case.expected[-1])
    return {
        "case": case.id,
        "passed": bool(
            outcome == "desktop_agent_done"
            and reached
            and not metrics["wrong_inputs"]
            and not metrics["repeated_inputs"]
        ),
        "seconds": round(time.perf_counter() - started, 3),
        "turns": agent.turns,
        "outcome": outcome,
        # What moved the real mouse or typed through the keyboard: the inputs the internal path is meant to save
        "mouse_inputs": sum(
            action[0] in {"Click", "Type", "Move", "Scroll"} for action in desktop.actions
        ),
        **metrics,
    }


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--model", help="Local LM Studio model. Omit for scripted controller cases."
    )
    parser.add_argument("--endpoint", default="http://127.0.0.1:1234/v1")
    parser.add_argument("--case", choices=[case.id for case in CASES + INTERNAL_CASES])
    parser.add_argument("--seconds", type=float, default=60.0)
    args = parser.parse_args(argv)
    if args.model and urlsplit(args.endpoint).hostname not in {"127.0.0.1", "::1", "localhost"}:
        parser.error("The model endpoint must be on this computer.")
    if args.seconds <= 0:
        parser.error("--seconds must be positive.")
    provider = (
        ChatProvider(Profile.checked(Provider.LM_STUDIO, args.endpoint, args.model))
        if args.model
        else None
    )

    async def run():
        return [
            await run_case(case, provider, timeout=args.seconds)
            for case in CASES + INTERNAL_CASES
            if not args.case or case.id == args.case
        ]

    results = asyncio.run(run())
    print(
        json.dumps(
            {"mode": "local_model" if provider else "scripted", "results": results}, indent=2
        )
    )
    return 0 if all(case["passed"] for case in results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
