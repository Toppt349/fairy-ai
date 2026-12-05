# Ten AI Features Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give Fairy ten more abilities the user asked for on 2026-12-06 (self-checking, better sources, plan preview, scheduled jobs, learned routines, drafts that are never sent, folder search, visible memory use, window context, a suggestion to use a stronger model), each small, switchable and tested.

**Architecture:** Every feature is one new pure module (rules, parsing, storage helpers; no Qt) plus a thin hook in `fairy/window.py` or `fairy/agent.py`, following the pattern of `fairy/titles.py` + `MainWindow.name_chat`. Every feature has a preference `<name>` (`"1"` on / `"0"` off, read with `store.preference`) so it can be switched off without a code change, and every feature that touches the outside world (the cloud, files, the clock) asks first or only reads.

**Tech Stack:** Python 3.12, PySide6, `sqlite3` (FTS5 trigram, stdlib), `uiautomation` (already optional), existing `RequestWorker` / `ChatProvider`. **No new dependency.**

**Spec:** none written; the requirements are the ten-item list the user accepted in chat on 2026-12-06 ("ทำตามทั้งหมด"), restated in the task headers below. Where an item conflicts with an existing design the task says so and picks the smaller change.

## Global Constraints

- Thai-first interface: every user-visible string goes through `fairy/strings.py` (`t("key")`), Thai and English both; no hard-coded Thai in logic modules.
- Keep the user's local config, conversations, original eye artwork, Island and layout. Migrations only add tables or columns (`CREATE TABLE IF NOT EXISTS`, `ALTER ... ADD COLUMN` guarded), never drop or rewrite.
- Nothing is sent to a cloud provider that the chat itself would not send: same profile, same consent (`CLOUD_PROVIDERS`, `--cloud`/consent dialogs). A feature that would send something new asks first.
- Nothing with an outside effect runs without the user's click: no email is sent, no file is changed, no screen control starts from a schedule.
- No new Python dependency. `ruff check .`, `tools\run_tests.py` (all modules) and `-m fairy.desktop_evals` (8/8) stay green after every task.
- A model's own claim of success is never the check (CLAUDE.md): checks read the screen, the file or the database.
- Fairy's 4 GB GPU is shared: a feature that adds a model request does it after the reply is finished and never in parallel with another request; every such request has a time limit and may fail silently to the old behaviour.
- Tests that count model calls (`tests/test_camera_questions.py`) set `auto_title` to `"0"`; every new feature that adds a model call must be off by default in test fixtures the same way.
- Windows files keep their line endings (CRLF); edit with the Edit tool or a script that preserves them.

## Review Focus

Failure modes the tasks' main tests do not cover, most likely first. Each has its test inside the task named.

1. A scheduled job fires while Fairy is mid-answer or the PC was asleep for hours: it must wait for the chat to be idle and run **once**, not once per missed minute (Task 4).
2. A scheduled prompt tries to do something with side effects (screen control, writing files, open apps): it must be refused and noted, not run (Task 5).
3. A folder with a huge or unreadable tree (100k files, no permission, a 1 GB file, a symlink loop) must not freeze the window or fill the disk (Task 8).
4. A drafted message contains a recipient or a link taken from untrusted page text: the draft must show it to the user, and the only action is copy or open the mail app with it pre-filled, never send (Task 7).
5. The final-state check wrongly rejects a correct `done` (evidence is in another language or in a part of the screen the 60-element scan cut): it must push back once, then accept the second `done` (Task 1).

---

## File map

| File | Role | Tasks |
|---|---|---|
| `fairy/agent.py` | final-state check, plan preview hook, routine replay hook | 1, 6, 9 |
| `fairy/context.py` (new) | active window facts as text | 2 |
| `fairy/memory_use.py` (new) | which memories a reply used | 3 |
| `fairy/schedule.py` (new) | parse "every morning 8", due-time rules, job table | 4, 5 |
| `fairy/plans.py` (new) | turn a goal into a 3–6 step preview | 6 |
| `fairy/drafts.py` (new) | detect and parse a draft block, `mailto:` builder | 7 |
| `fairy/folder_index.py` (new) | SQLite FTS5 index of a chosen folder | 8 |
| `fairy/routines.py` (new) | store and replay successful named-click sequences | 9 |
| `fairy/escalate.py` (new) | decide when to suggest a stronger model | 10 |
| `fairy/sources_inline.py` (new) | per-sentence source links, off by default | 11 |
| `fairy/storage.py` | tables `jobs`, `routines`, `folder_index`; helpers | 4, 5, 8, 9 |
| `fairy/window.py` | hooks (one method per feature, like `name_chat`) | all |
| `fairy/strings.py`, `fairy/settings.py` | texts and the switches | all |
| `tests/test_<module>.py` | one test file per new module | all |
| `CHANGELOG.md`, `PROJECT_STATE.md`, `ROADMAP.md` | one entry per task | all |

Order: 1, 2, 3 (small, no new tables) → 4, 5 (jobs) → 6, 7 → 8 → 9 → 10, 11. Each task ends with a green `tools\run_tests.py` and one commit that contains only that task's files.

---

### Task 1: Final-state check for screen tasks (item 1, self-check)

**Why:** the benchmark showed `done` accepted with a wrong display. Today `done` is only doubted at step 0 (`Agent.doubted`). Make every `done` after actions prove itself against the **latest** screen.

**Files:**
- Modify: `fairy/agent.py` (the `kind == "done"` branch in `Agent.loop`, `visible_evidence`)
- Test: `tests/test_agent.py` (new class `FinalCheck`)

**Interfaces:**
- Consumes: `visible_evidence(step, front, elements) -> bool` (existing, `fairy/agent.py`), `Agent.log` (list of done actions), `Agent.doubted` flag (added in this session).
- Produces: `Agent.checked_done: bool` (set after the one pushback); no new public API.

- [ ] **Step 1: Write the failing tests** in `tests/test_agent.py::FinalCheck`:
  `test_done_after_actions_must_quote_text_that_is_on_the_latest_screen` (a fake provider answers `click`, then `done` with `evidence:"Display is 100"` while the screen shows `Display is 60`; assert the agent does **not** return `desktop_agent_done` on the first `done`, and the pushback text names the missing evidence);
  `test_a_second_done_is_accepted` (same, the model repeats `done`; assert `desktop_agent_done`);
  `test_done_with_visible_evidence_is_accepted_at_once` (evidence present; assert no extra model turn);
  `test_done_without_evidence_after_actions_is_pushed_back_once` (evidence missing, "Review Focus 5": a foreign-language evidence also gets exactly one pushback, then accepted).
- [ ] **Step 2: Run them to see them fail:** `.\.venv\Scripts\python.exe -m unittest tests.test_agent.FinalCheck -v`. Expected: 4 FAIL.
- [ ] **Step 3: Implement** in the `done` branch: when `self.log` is non-empty and `not self.checked_done` and not `visible_evidence(step, front, elements)`, set `self.checked_done = True`, append the user message "Your evidence is not on the current screen. Quote the text you see now that shows the goal is done, or continue.", and `continue`. Initialise `self.checked_done = False` in `__init__`. Keep the step-0 rule as is.
- [ ] **Step 4: Run** `tests.test_agent`, then `-m fairy.desktop_evals` (8/8 and `already_visible` metric unchanged).
- [ ] **Step 5: Live check** `python -m fairy.control_bench --provider NVIDIA --model minimaxai/minimax-m3.1-flash --cloud --repeat 2`; Expected ≥ 11/12 and no task slower than 1.3× its previous mean. Record in PROJECT_STATE.md.
- [ ] **Step 6: Docs and commit** (`CHANGELOG`, `PROJECT_STATE`).

### Task 2: Window context ("what am I looking at") (item 9)

**Files:**
- Create: `fairy/context.py`; Test: `tests/test_context.py`
- Modify: `fairy/window.py` (prompt assembly in `send`), `fairy/strings.py`, `fairy/settings.py` (switch `window_context`, default **off**)

**Interfaces:**
- Produces: `context.active_window(library=None) -> Facts | None` where `Facts(title: str, app: str, selected: str)`; `context.as_prompt_line(facts, language) -> str` (empty when nothing is useful); `context.wanted(text: str) -> bool` (true for phrases like "อันนี้", "หน้านี้แปลว่าอะไร", "this one", "what is this", "ตรงนี้" when no attachment is present).
- Consumes: `uiautomation` through `fairy.uia.Internal.library()`; `ctypes.windll.user32.GetForegroundWindow` fallback.

- [ ] **Step 1: Failing tests:** `wanted` true/false table (Thai and English, 10 phrases); `active_window` with a fake library returns title, process name, and the selected text through `TextPattern` when present; the title is cut at 120 chars and the selection at 600; a password edit (`IsPassword`) or a window whose title matches `SECRET` (`fairy.agent.SECRET`) gives `None`; `as_prompt_line` is empty for `None`.
- [ ] **Step 2: Run to fail.** `-m unittest tests.test_context`.
- [ ] **Step 3: Implement** `context.py` (about 70 lines, pure). Never read the selection of Fairy's own windows (`title.startswith("Fairy")`).
- [ ] **Step 4: Hook:** in `MainWindow.send`, when `window_context` is `"1"`, `context.wanted(prompt)` is true, and Fairy is not itself the foreground window, add the line to the model-only part of the prompt (not saved to the chat history, like screen pictures in `screen_ask`). Cloud provider: show the existing consent dialog pattern used by `screen_ask` once per endpoint (`self.screen_consents`).
- [ ] **Step 5: Window test** in `tests/test_desktop.py`: fake foreground window, assert the model receives the line, the history does not, and a cloud profile without consent sends nothing.
- [ ] **Step 6: Docs, commit.**

### Task 3: Show which memories a reply used (item 8)

**Why:** the Memory page already lets the user read, correct and delete (`Storage.update_memory`, `delete_memory`). What is missing is seeing which memories shaped **this** reply.

**Files:**
- Create: `fairy/memory_use.py`; Test: `tests/test_memory_use.py`
- Modify: `fairy/window.py` (after `finalize`, a small line under the reply), `fairy/memory_page.py` (open the page on that memory), `fairy/strings.py`

**Interfaces:**
- Consumes: the list of memory rows the send path already brings forward (read `window.py` where memories are selected for the prompt and keep the ids; **first step is to find that call** and expose `self.turn_memories: list[int]`).
- Produces: `memory_use.line(rows: list[tuple[int, str]], language, limit=3) -> str` (e.g. "ใช้ความจำ: …, … (+2)") and a click target `memory:<id>`.

- [ ] **Step 1: Read** where memories enter the prompt (`grep -n "memories(" fairy/window.py`), note the function and record it in the task's ledger line.
- [ ] **Step 2: Failing tests:** `line` truncation (each memory at 24 chars, at most 3 shown, "+N" for the rest), empty input gives `""`, Thai and English wording.
- [ ] **Step 3: Implement** `line`, keep ids in `self.turn_memories`, show the line under the finished reply only when the list is non-empty and the preference `show_memory_use` is `"1"` (default on).
- [ ] **Step 4: Window test:** with two stored memories matching the question, the finished reply widget carries the line; clicking it selects that memory on the Memory page; with no match there is no line.
- [ ] **Step 5: Docs, commit.**

### Task 4: Scheduler core and reminders (item 4, part 1)

**Files:**
- Create: `fairy/schedule.py`; Test: `tests/test_schedule.py`
- Modify: `fairy/storage.py` (table `jobs`), `fairy/window.py` (a 30 s `QTimer`, `run_due_jobs`), `fairy/strings.py`, `fairy/settings.py` (list and delete jobs)

**Interfaces:**
- Produces:
  - `schedule.parse(text: str, now: datetime) -> Job | None` for "ทุกเช้า 8 โมง", "ทุกวัน 20:30", "พรุ่งนี้ 9 โมง", "in 10 minutes", "ทุกวันจันทร์ 9:00"; `Job(kind: str, text: str, hour: int, minute: int, weekday: int | None, once_at: datetime | None)`.
  - `schedule.next_run(job, after: datetime) -> datetime`.
  - `schedule.due(jobs, last_checked: datetime, now: datetime) -> list[JobRow]` returns each job **at most once** however long the gap ("Review Focus 1").
  - `Storage.add_job(job) -> int`, `Storage.jobs() -> list[JobRow]`, `Storage.mark_job_run(id, when)`, `Storage.delete_job(id)`.
- Table: `jobs(id INTEGER PRIMARY KEY, kind TEXT, text TEXT, hour INT, minute INT, weekday INT, once_at TEXT, last_run TEXT, enabled INT DEFAULT 1)`.

- [ ] **Step 1: Failing tests** (all with an injected `now`): the parse table above in Thai and English (12 cases) including words "เช้า"=8, "เที่ยง"=12, "เย็น"=18, "บ่าย 3"=15; `next_run` across midnight, month end and a weekday; `due` after a 5-hour sleep returns the daily job once; a once-job is disabled after it runs; a job whose time has not come returns nothing.
- [ ] **Step 2: Run to fail.**
- [ ] **Step 3: Implement** `schedule.py` (pure) and the storage helpers (migration: `CREATE TABLE IF NOT EXISTS`).
- [ ] **Step 4: Hook:** `MainWindow.run_due_jobs` runs from the timer, does nothing while `self.worker` is not `None` (retry next tick), and for `kind="remind"` shows `island.say_notice(text)`, plays the reply chime and adds a line to the chat timeline. Start the timer only when at least one job exists.
- [ ] **Step 5: Chat entry:** a message that `schedule.parse` accepts and that starts with "เตือน"/"remind me" is answered locally ("ตั้งเตือนแล้ว: …") through `routing.route` (add a route `schedule`; read `fairy/routing.py` first and follow how `translate` is routed; add the route test there).
- [ ] **Step 6: Window tests:** a due job fires once and shows the notice; while a worker is running it waits; a deleted job never fires; the timer is not running with zero jobs.
- [ ] **Step 7: Docs, commit.**

### Task 5: Scheduled prompts that only read (item 4, part 2)

**Files:** Modify `fairy/schedule.py`, `fairy/window.py`; Test `tests/test_schedule.py`, `tests/test_desktop.py`

**Interfaces:**
- Produces: `Job.kind == "ask"`: the stored text is a question sent through the ordinary chat path with the flag `unattended=True`; `schedule.allowed_when_unattended(route: Route) -> bool` returns true only for the routes `chat`, `web_research`, `summary`, never `desktop`, `code`, `camera`, `minecraft`, `home`.

- [ ] **Step 1: Failing tests:** `allowed_when_unattended` for every route name in `routing.py` (table test, so a new route defaults to **not allowed**); a scheduled "เปิด Notepad" is refused and shows a notice "งานตั้งเวลาทำได้เฉพาะถามตอบและค้นเว็บ" (Review Focus 2).
- [ ] **Step 2: Implement** the gate before the send path and run the question as a normal chat turn, with the answer saved in a conversation titled with the job name, and the Island notice "มีคำตอบใหม่จากงานตั้งเวลา".
- [ ] **Step 3: Cloud rule:** a job on a cloud profile runs only if consent for that endpoint exists already; otherwise it is postponed with a notice, never auto-consenting.
- [ ] **Step 4: Window tests** for both rules and one real-flow test with a fake provider. **Step 5: Docs, commit.**

### Task 6: Plan preview for screen tasks (item 3)

**Files:**
- Create: `fairy/plans.py`; Test: `tests/test_plans.py`
- Modify: `fairy/agent.py` (before the first action), `fairy/window.py` (a small approval card using the existing `show_approval` pattern), `fairy/settings.py` (switch `plan_preview`, default **off**)

**Interfaces:**
- Produces: `plans.wanted(goal: str) -> bool` (true when `MORE_STEPS` matches or the goal has 3+ verbs); `plans.request(goal) -> str`, `plans.parse(text) -> list[str] | None` (3–6 short lines, numbering stripped); `Agent.preview: Callable[[list[str]], Awaitable[bool]] | None` (returns the user's yes/no; `None` means no preview).
- Consumes: `RISKY`, `SECRET` (`fairy.agent`) so a plan containing a risky verb is shown with the warning style.

- [ ] **Step 1: Failing tests:** `parse` strips "1.", "-", "•"; refuses more than 6 or fewer than 2 lines; `wanted` table; an agent with a fake preview that returns `False` stops with outcome `desktop_agent_stuck` and the line "ยกเลิกตามแผน" and **performs no action**; returning `True` continues and the plan text is added to the model's history as "Approved plan".
- [ ] **Step 2: Implement.** One extra model request per accepted plan, made with the agent's own provider, 20 s limit; on failure no preview, the agent just runs (never block work on a failed side request).
- [ ] **Step 3: Window card:** list of steps, buttons "เริ่ม" / "ยกเลิก"; Escape cancels. Test with `QTest`.
- [ ] **Step 4: Benchmark guard:** `control_bench` passes `preview=None` so measurements do not change. **Step 5: Docs, commit.**

### Task 7: Drafts that are never sent (item 6)

**Files:**
- Create: `fairy/drafts.py`; Test: `tests/test_drafts.py`
- Modify: `fairy/window.py` (draft card under a reply), `fairy/persona.py` or the system prompt module (one rule: "for an email or message request, write it inside a ```draft block with `to:` and `subject:` lines")

**Interfaces:**
- Produces: `drafts.parse(reply: str) -> Draft | None` (`Draft(to: str, subject: str, body: str)`); `drafts.mailto(draft) -> str` (percent-encoded, body capped at 1,500 chars, only `https`/`mailto` safe characters); `drafts.warnings(draft) -> list[str]` (recipient not an address, link in body to a host that is not in the user's text).

- [ ] **Step 1: Failing tests:** parse of a well-formed block, a block with no `to:`, two blocks (first wins), body with Thai, `mailto` encoding round trip with `urllib.parse.unquote`, newline handling (`%0D%0A`), a 5,000-char body is cut with a note, header injection (`to:` containing `\n` or `,bcc=`) is rejected (Review Focus 4).
- [ ] **Step 2: Implement.** Buttons on the card: "คัดลอก", "เปิดในโปรแกรมอีเมล" (`QDesktopServices.openUrl(mailto)`), "แก้ไข" (puts the draft into the input box). **There is no send action anywhere**; a test greps `drafts.py` and the card code for `smtp`/`send` to keep it that way.
- [ ] **Step 3: Window test** with a fake reply containing a draft block: card shows, copy puts the body on the clipboard, the mailto URL is the expected one (patch `QDesktopServices.openUrl`).
- [ ] **Step 4: Docs, commit.**

### Task 8: Search a folder by meaning of words (item 7)

**Decision recorded:** keyword/substring search with SQLite FTS5 `trigram` tokenizer, not embeddings (no dependency, no GPU use, works for Thai without word spaces). "By meaning" here means ranked text matches; real semantic search stays on the ROADMAP.

**Files:**
- Create: `fairy/folder_index.py`; Test: `tests/test_folder_index.py`
- Modify: `fairy/storage.py` (virtual table kept in a **separate** file `folder_index.sqlite3` next to the app data so a corrupt index never touches chats), `fairy/window.py` and `fairy/routing.py` (route `folder_search`), settings page entry to choose the folder.

**Interfaces:**
- Produces: `FolderIndex(path: Path)`; `.build(root: Path, *, limit_files=20_000, max_bytes=2_000_000, seconds=120, stop=lambda: False) -> Report(indexed, skipped, reason)`; `.search(query: str, limit=8) -> list[Hit]` with `Hit(path: str, snippet: str, score: float)`; `.forget()`.
- Allowed suffixes: `.txt .md .py .json .csv .html .docx .pdf` (docx/pdf through the existing `fairy/documents.py` readers, whole-file read capped at `max_bytes`).

- [ ] **Step 1: Check FTS5 trigram on this machine:** `python -c "import sqlite3;c=sqlite3.connect(':memory:');c.execute(\"create virtual table t using fts5(x, tokenize='trigram')\")"`. Expected: no error. **Already checked on this machine (SQLite 3.49.1): it works and finds the Thai substring `มาสเต` in `สวัสดีมาสเตอร์`;** keep the `LIKE` fallback only for a machine where it fails.
- [ ] **Step 2: Failing tests** with a temp tree: Thai and English hits, ranking order, a hidden `.git` and `node_modules` folder are skipped, a symlink loop does not hang (Review Focus 3), a file over `max_bytes` is skipped and counted, `limit_files` stops with `reason="limit"`, `stop()` cancels within 1 s, queries shorter than 3 characters return `[]` with a hint, quotes and `NEAR`/`*` characters in the query are escaped (no FTS syntax error).
- [ ] **Step 3: Implement** with `os.scandir` (no recursion into reparse points), read in a worker thread.
- [ ] **Step 4: Window:** "ค้นในโฟลเดอร์ <ชื่อ>" or "search my notes for …" routes locally, shows hits as clickable file paths with snippets; **file contents never go to a cloud model** unless the user then presses "ถามเรื่องนี้" which attaches the chosen hit through the ordinary attachment path and its consent.
- [ ] **Step 5: Docs, commit.**

### Task 9: Learned routines (item 5)

**Files:**
- Create: `fairy/routines.py`; Test: `tests/test_routines.py`
- Modify: `fairy/storage.py` (table `routines`), `fairy/agent.py` (record on `desktop_agent_done`; replay path), `fairy/window.py` ("บันทึกเป็นขั้นตอน" button after a successful screen task, a list in the screen-control settings)

**Interfaces:**
- Produces: `Routine(name: str, goal: str, app: str, steps: list[dict])` where each step is `{"do":"click","names":[...]}`, `{"do":"type","name":"…","text":"…"}`, `{"do":"key","keys":"…"}`, `{"do":"open_app","name":"…"}`; `routines.from_log(actions: list[dict]) -> list[dict] | None` (refuses any sequence that contains an id-only click or a coordinate click, because those do not replay); `routines.replay(agent, routine) -> bool` (runs each step through the same `Agent.act` so every safety check applies, aborts at the first step whose named control is missing).
- Table: `routines(id INTEGER PRIMARY KEY, name TEXT UNIQUE, goal TEXT, app TEXT, steps TEXT, uses INT DEFAULT 0, created TEXT)`.

- [ ] **Step 1: Failing tests:** `from_log` keeps name-based steps and refuses id/coordinate steps; a replay with a fake `act` that raises on the third step stops there and reports "ทำถึงขั้น 2 จาก 4"; a routine containing a `RISKY` or `SECRET` text is not saved; `type` text is stored as given but a text matching `SECRET` is refused; duplicate name asks to overwrite.
- [ ] **Step 2: Implement.** The agent logs each executed step as a dict (extend `Agent.log` entries with `Agent.steps` that keep the raw step; the Thai label list stays for the UI).
- [ ] **Step 3: Replay entry:** saying the routine's name ("ทำขั้นตอน <name>") routes to replay after one confirmation card that lists the steps (reuse the Task 6 card).
- [ ] **Step 4: Live check** with the Calculator task from `control_bench` (record `125 × 8`, replay, read `1,000` from the display through UI Automation). Record result in PROJECT_STATE.md.
- [ ] **Step 5: Docs, commit.**

### Task 10: Suggest a stronger model for hard work (item 10)

**Decision recorded:** suggest only, one click, never automatic, because switching to a cloud model sends the conversation to a third party.

**Files:**
- Create: `fairy/escalate.py`; Test: `tests/test_escalate.py`
- Modify: `fairy/window.py` (a "ลองด้วยโมเดลที่แรงกว่า" chip under a weak reply), `fairy/settings.py` (`escalate_hint`, default on, plus a chosen "stronger" profile)

**Interfaces:**
- Produces: `escalate.weak(reply: str, status: str, seconds: float, tokens_out: int, local: bool) -> str | None` returns a reason key (`"empty"`, `"refused"`, `"timeout"`, `"unsure"`, `"too_long_for_local"`) or `None`; `escalate.target(profiles, current) -> Profile | None` (first profile whose provider is not local and which has a stored credential).
- Consumes: `Storage` usage rows (already recorded per reply), the profile list from settings.

- [ ] **Step 1: Failing tests:** table over reasons (an empty reply, "ขอโทษ ฉันทำไม่ได้", a local reply that ran out of context, a normal reply → `None`); `target` returns `None` with no credential; never returns the current profile.
- [ ] **Step 2: Implement.** The chip re-sends the same prompt on the chosen profile after the existing cloud-consent dialog; the answer is saved as a normal new turn (the weak one stays visible).
- [ ] **Step 3: Window tests:** chip appears only for local profiles and a weak reply; clicking it without consent shows the dialog; refusing sends nothing.
- [ ] **Step 4: Docs, commit.**

### Task 11: Per-sentence source links, optional (item 2)

**Conflict:** `research.py` deliberately strips citation numbers so answers read cleanly and keeps sources apart (`CITATION` regex, line ~745). Replacing that would regress a tested behaviour. The smaller change is an **opt-in** "แสดงที่มาทีละประโยค" switch (default **off**).

**Files:** Create `fairy/sources_inline.py`, Test `tests/test_sources_inline.py`; Modify `fairy/research.py` (call site that applies `CITATION`), `fairy/window.py`.

**Interfaces:**
- Produces: `sources_inline.attach(answer: str, sources: list[tuple[str, str]]) -> str` keeps `[n]` markers that point at a real source index and drops markers beyond `len(sources)`, turning each kept marker into a Markdown link `[n](url)`; code and chart blocks are untouched (same rule as `CITATION`).

- [ ] **Step 1: Failing tests:** valid marker linked; `[7]` with 3 sources removed; `[1,2]` and `[1–3]` expand to separate links; `[10,20]` inside a ```python block untouched; default off leaves today's output byte-identical (regression test copied from the existing `research` test).
- [ ] **Step 2: Implement**, wire behind the preference `inline_sources`. **Step 3: Docs, commit.**

---

## Final review and finish

- [ ] Run `tools\run_tests.py` (all modules), `ruff check .`, `-m fairy.desktop_evals`, and `-m fairy.control_bench ... --repeat 2`; paste the counts into PROJECT_STATE.md.
- [ ] Not verifiable by tests, list as "needs your eyes" in the report: how each new Island notice and card looks at 1366×768 and 1920×1080 with 100% and 150% scaling; whether the Thai wording sounds right; the schedule firing across a real sleep/wake.
- [ ] Update ROADMAP.md with what was left out (semantic embeddings, inline sources on by default, auto model switching) and commit per task, never including the other session's files.

## Self-review

1. **Spec coverage:** items 1→T1, 2→T11, 3→T6, 4→T4+T5, 5→T9, 6→T7, 7→T8, 8→T3 (the page already edits and deletes; the gap is showing use), 9→T2, 10→T10. No gap.
2. **Step scan:** steps name files, signatures and tests; bodies are left to the implementer. T3 Step 1 and T8 Step 1 are deliberate "look first" steps because the call site and FTS5 support are not yet verified.
3. **Type consistency:** `Job`/`JobRow` are used only in T4–T5; the confirmation card built in T6 is reused by T9; `Agent.steps` (T9) extends `Agent.log` without changing it.
4. **Review Focus:** the five items map to tests in T4, T5, T8, T7 and T1.
5. **Proportion:** about 220 lines for ten features; each task is one module and one hook.
