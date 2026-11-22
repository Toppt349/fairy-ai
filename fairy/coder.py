"""The coding agent: a model works on a project folder one small step at a time.

Each turn the model answers with one JSON action (list, read, search, edit, write, run, ask, done,
stuck). Fairy carries it out inside the folder's rules (`code_tools`), asks the user before every change
and before every command that is not a plain test or check, and tells the model what happened. The
closing report is written by Fairy from what was actually done, never from the model's claim.
"""

import json
import time
from contextlib import aclosing

from . import asking
from .agent import parse_action
from .code_tools import REFUSED, WARNED, Change, WorkspaceError, is_safe_command
from .core import Message

MAX_STEPS = 25
TOTAL_SECONDS = 900
HISTORY = 14  # Messages kept besides the first
OBSERVATION = 6000

SYSTEM = """You are a careful software engineer working on the user's project folder through a small set of tools. You reply with ONE JSON object per turn and nothing else.

Actions:
{"do":"list","path":"."}                                  list files (2 levels)
{"do":"read","path":"src/a.py","start":1,"end":120}       read lines of a file
{"do":"search","text":"def foo","path":"."}               find text in files
{"do":"edit","path":"src/a.py","old":"exact old text","new":"new text"}   replace text that appears exactly once
{"do":"write","path":"src/new.py","content":"whole file"} create a file, or replace one completely
{"do":"run","command":"python -m unittest discover -s tests"}   run one command in the project folder
{"do":"ask","question":"Which one?","options":["A","B"]}   ask the user ONE short question when you truly cannot tell
{"do":"done","say":"what you did, briefly"}               finish
{"do":"stuck","say":"why you cannot continue"}            give up honestly

Rules:
- Look before you change: list or search, then read the file. Make small edits. "old" must be copied exactly from what you read and must appear once; add surrounding lines if it does not.
- The user approves every change and most commands. If a change is rejected, do not repeat it: adjust or ask.
- After changing code, run the project's tests or checks if there are any, read the result, and fix what is wrong. Never say tests pass unless you saw them pass.
- You cannot delete files, use the network, or read secret files (keys, .env, passwords). Paths are relative to the project folder.
- Do not rewrite whole files when an edit will do. Keep the existing style. Do not add features that were not asked for.
- For a question about the code, read what you need and answer in "done" with no changes.
- Write "say" in the same language as the user's request, short and plain.
"""


class CodeError(Exception):
    """The run stopped without finishing: stuck (the model gave up), steps, time or reply."""

    def __init__(self, code, detail=""):
        super().__init__(code)
        self.code, self.detail = code, detail


def short(text, limit=300):
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


class CodeAgent:
    def __init__(self, task, provider, workspace, approve, notify, *, background="", can_ask=True):
        self.task, self.provider, self.workspace = task, provider, workspace
        self.approve, self.notify = approve, notify  # approve(kind, title, detail, warn) -> bool
        self.background, self.can_ask = background, can_ask
        self.changes: list[tuple[str, int, int]] = []  # (path, added, removed) for what was applied
        self.rejected: list[str] = []
        self.commands: list[tuple[str, int]] = []  # (command, exit code)

    # -- one step --------------------------------------------------------------------------------

    async def reply(self, history) -> str:
        text = ""
        async with aclosing(self.provider.stream(history, system=SYSTEM)) as stream:
            async for part in stream:
                text += part
                if len(text) > 30_000:
                    break
        return text

    async def act(self, action) -> tuple[str, str | None]:
        """Do one action. Returns (what the model is told, a final result or None)."""
        kind, tools = action["do"], self.workspace
        try:
            if kind == "list":
                self.notify("code_look", str(action.get("path") or "."))
                return tools.listing(action.get("path") or "."), None
            if kind == "read":
                self.notify("code_read", str(action.get("path", "")))
                return tools.read(
                    action.get("path"), action.get("start") or 1, action.get("end")
                ), None
            if kind == "search":
                self.notify("code_search", str(action.get("text", "")))
                return tools.search(action.get("text"), action.get("path") or "."), None
            if kind in {"edit", "write"}:
                change = (
                    tools.propose_edit(
                        action.get("path"), action.get("old", ""), action.get("new", "")
                    )
                    if kind == "edit"
                    else tools.propose_write(action.get("path"), action.get("content", ""))
                )
                return await self.change(change), None
            if kind == "run":
                return await self.command(str(action.get("command", ""))), None
        except WorkspaceError as error:
            return f"Error ({error.code}): {error.detail or 'not allowed'}", None
        if kind == "ask":
            question = short(action.get("question", ""), 240)
            options = action.get("options")
            options = (
                [str(o) for o in options if isinstance(o, str | int)][:5]
                if isinstance(options, list)
                else []
            )
            if question and self.can_ask:
                return "", asking.compose(question, options, self.report())
            return (
                "You may not ask again right now. Choose the most likely meaning and go on, or reply stuck.",
                None,
            )
        return "Unknown action.", None

    async def change(self, change: Change) -> str:
        added, removed = change.counts
        self.notify("code_edit", change.path)
        if not await self.approve("edit", change.path, change.diff, False):
            self.rejected.append(change.path)
            return f"The user rejected the change to {change.path}. Do not repeat it; adjust it or ask."
        self.workspace.apply(change)
        self.changes.append((change.path, added, removed))
        return f"Applied to {change.path} (+{added} -{removed})."

    async def command(self, command: str) -> str:
        command = " ".join(command.split())
        if not command:
            return "Error: no command."
        if REFUSED.search(command):
            return "Error (refused): this kind of command is for the user to run, not Fairy."
        if not is_safe_command(command):
            self.notify("code_ask_command", command)
            if not await self.approve("command", command, command, bool(WARNED.search(command))):
                return "The user did not allow this command. Do not run it again; choose another way or ask."
        self.notify("code_run", command)
        code, output = self.workspace.run(command)
        self.commands.append((command, code))
        return f"exit code {code}\n{output}" if output else f"exit code {code}\n(no output)"

    # -- the loop --------------------------------------------------------------------------------

    def start(self) -> str:
        top = self.workspace.listing(".", 1)
        extra = (
            f"{self.background}\n(Use it only to understand the task.)\n\n"
            if self.background
            else ""
        )
        return (
            f"Project folder: {self.workspace.root.name}\nTop level:\n{top}\n\n{extra}"
            f"Task: {self.task}\n\nReply with one JSON action."
        )

    def report(self) -> str:
        """What was really done, in Thai, from the record and not from the model's words."""
        lines = [f"แก้ไขแล้ว: {path} (+{added} −{removed})" for path, added, removed in self.changes]
        lines += [f"ผู้ใช้ไม่อนุญาตให้แก้: {path}" for path in self.rejected]
        for command, code in self.commands:
            lines.append(
                f"รัน: {short(command, 80)} → {'ผ่าน' if code == 0 else f'ไม่ผ่าน (exit {code})'}"
            )
        if self.changes:
            lines.append("ย้อนกลับการแก้ล่าสุดได้ด้วยคำสั่ง “โค้ด: ย้อนกลับ”")
        return "\n".join(lines)

    async def run(self) -> str:
        history = [Message("user", self.start())]
        started, bad = time.monotonic(), 0
        for _ in range(MAX_STEPS):
            if time.monotonic() - started > TOTAL_SECONDS:
                raise CodeError("time", self.report())
            reply = await self.reply(history)
            action = parse_action(reply)
            if action is None or action["do"] not in {
                "list", "read", "search", "edit", "write", "run", "ask", "done", "stuck",
            }:  # fmt: skip
                bad += 1
                if bad >= 3:
                    raise CodeError("reply", self.report())
                history += [
                    Message("assistant", short(reply, 400) or "(empty)"),
                    Message(
                        "user",
                        'Reply with exactly one JSON object such as {"do":"list","path":"."}.',
                    ),
                ]
                continue
            bad = 0
            say = short(action.get("say", ""), 900)
            if action["do"] == "done":
                return "\n\n".join(part for part in (say, self.report()) if part)
            if action["do"] == "stuck":
                raise CodeError("stuck", "\n\n".join(part for part in (say, self.report()) if part))
            observation, final = await self.act(action)
            if final is not None:
                return final
            history.append(
                Message("assistant", short(json.dumps(action, ensure_ascii=False), 1500))
            )
            history.append(
                Message("user", f"Result:\n{observation[:OBSERVATION]}\n\nNext action as JSON.")
            )
            if len(history) > HISTORY + 1:
                history = [history[0], *history[-HISTORY:]]
        raise CodeError("steps", self.report())
