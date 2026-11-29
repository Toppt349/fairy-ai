# Talk While Working, Step 1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** While Fairy works, the user can say its name and then stop, ask for status, pause or resume.

**Architecture:** The voice process stays in `armed` mode during work instead of `paused`. A phrase that follows a wake during work is a "busy command": `voice_ui` matches it with a regex in `routing` and acts on `MainWindow`; it never touches a text box or a model.

**Tech Stack:** Python 3.12, PySide6, unittest, ruff.

**Spec:** `docs/superpowers/specs/2026-11-29-talk-while-working-design.md` (sections 2, 4 and 7). Step 2 gets its own plan after step 1 passes live.

## Global Constraints

- No language-model call and no second model in this step.
- No approval by voice. Nothing is allowed that the user did not click.
- Hearing the name during screen control must not expand the Island, raise a window or take focus; voice text never lands in a text box.
- Stop button, stop hotkey and physical mouse/keyboard takeover keep their behaviour. Push-to-talk keeps its behaviour.
- New user-facing text goes in `fairy/strings.py` as `(Thai, English)`.
- `fairy/voice_worker.py` is expected to stay unchanged.
- The checkout holds other people's uncommitted work (including `fairy/window.py`, `fairy/voice_worker.py`, `README.md`, `PROJECT_STATE.md`). Edit on top of it. Never stash, reset, switch branches, or `git add` a file that carries someone else's changes. Commit only when the user says so; the commit steps below wait for that.

## Review Focus

1. The job ends while the user is giving a command: listening is not cut, the result is handled afterwards (Task 3).
2. The user paused by hand, then calls the name and asks status: the job stays paused (Task 2).
3. "หยุด" while a modal approval dialog is open: the dialog closes as denied (Task 2).
4. The voice process dies or is switched off while the job is held: the job resumes (Task 3).
5. Speech recognition puts spaces inside Thai ("ถึง ไหน แล้ว"), or the sentence only contains a command word ("อย่าเพิ่งหยุด") (Task 1).

---

### Task 1: Busy-command matching

**Files:** Modify `fairy/routing.py` (next to `voice_command`). Test `tests/test_routing.py`.

**Interfaces:** Produces `routing.busy_command(text: str) -> str`, one of `"stop"`, `"status"`, `"pause"`, `"resume"`, `"quiet"`, `"end"`, `""`.

- [ ] **Step 1: Write the failing test**

```python
class BusyCommandTests(unittest.TestCase):
    def test_commands_while_working(self):
        cases = {
            "stop": ("หยุด", "หยุดก่อน", "หยุดทำงาน", "หยุดได้แล้วครับ", "ยกเลิก", "stop", "cancel"),
            "status": ("ถึงไหนแล้ว", "ถึง ไหน แล้ว", "ทำถึงไหนแล้วคะ", "เสร็จหรือยัง", "เสร็จยัง", "ทำอะไรอยู่", "สถานะ", "status"),
            "pause": ("พักก่อน", "หยุดชั่วคราว", "รอก่อน", "pause"),
            "resume": ("ทำต่อ", "ทำต่อเลย", "ต่อได้เลย", "resume", "continue"),
            "quiet": ("หยุดพูด", "เงียบ"),
            "end": ("พอแล้ว", "หยุดฟัง"),
            "": ("อย่าเพิ่งหยุด", "หยุดเพลงให้หน่อย", "เปิดเพลง", "", "หยุด" + "ก" * 60),
        }
        for expected, texts in cases.items():
            for text in texts:
                with self.subTest(text):
                    self.assertEqual(routing.busy_command(text), expected)
```

- [ ] **Step 2:** Run `.\.venv\Scripts\python.exe -m unittest tests.test_routing -v`. Expected: FAIL, no attribute `busy_command`.
- [ ] **Step 3: Implement.** First return `{"end": "end", "stop": "quiet"}` for a `voice_command` hit. Otherwise limit to 40 characters, remove all whitespace between Thai characters, and `fullmatch` one pattern per command with the same optional lead-in (`ok|โอเค`) and polite tail (`ครับ|ค่ะ|คะ|นะ|เลย|please`, punctuation) style as `STOP_TALK`.
- [ ] **Step 4:** Same command. Expected: PASS, including the old `voice_command` tests.
- [ ] **Step 5:** Commit `fairy/routing.py tests/test_routing.py` (on the user's yes).

### Task 2: Status, hold and stop in the window

**Files:** Modify `fairy/window.py` (`show_approval`, `stop_response`, `pause_desktop`, `deck_step`, `deck_finished`), `fairy/strings.py`. Create `tests/test_busy_voice.py`.

**Interfaces — produces, all on `MainWindow`:**
- `busy() -> bool`: `worker`, `deck_worker` or `voice_window_worker` is not None.
- `status_report() -> str`
- `hold_desktop() -> None`: if a desktop job is running and not paused, pause it and set `self.desktop_held`.
- `release_desktop() -> None`: resume only if `desktop_held` and still paused; always clear the flag.
- `set_desktop_paused(paused: bool) -> bool`: explicit pause/resume; clears `desktop_held`; False when there is no desktop job.
- `self.approval_dialog: Approval | None`, `self.deck_progress: str`

**`status_report` content**, joined with " · ", taken only from program state:
1. nothing busy → `t("voice_busy_nothing")` and nothing else
2. `worker.pending is not None` → `status_approval`
3. paused and not `desktop_held` → `status_paused`
4. what is running: `island.live` if set; else, for a deck, `deck_progress`; for a window capture, `t("look_taking")`; else `t(island.state)`
5. `island.step` `(n, total)` with `total > 0` → `status_step`
6. worker with a valid `island.task_clock` → `status_elapsed`

**Strings** (key: Thai / English):
- `voice_busy_stopped`: หยุดแล้วค่ะ / Stopped.
- `voice_busy_nothing`: ตอนนี้ไม่มีงานที่ทำอยู่ค่ะ / Nothing is running now.
- `voice_busy_only`: ตอนนี้กำลังทำงานอยู่ สั่งได้แค่ หยุด ถึงไหนแล้ว พักก่อน หรือ ทำต่อ ค่ะ / I am working. You can say stop, status, pause or resume.
- `voice_busy_paused`: พักไว้แล้วค่ะ พูดว่า ทำต่อ เมื่อพร้อม / Paused. Say resume when ready.
- `voice_busy_resumed`: ทำต่อแล้วค่ะ / Resumed.
- `voice_busy_no_pause`: งานนี้พักไม่ได้ค่ะ สั่งหยุดได้อย่างเดียว / This job cannot pause; you can only stop it.
- `status_approval`: กำลังรอคุณกดอนุญาตบนหน้าจอค่ะ / Waiting for you to allow it on screen.
- `status_paused`: พักอยู่ค่ะ / Paused.
- `status_step`: ขั้นที่ {n} จาก {total} / step {n} of {total}
- `status_elapsed`: ทำมาแล้ว {seconds} วินาที / {seconds}s so far

- [ ] **Step 1: Write the failing tests.** Fixture: the `setUp` and `window()` of `DesktopTests` in `tests/test_desktop.py` (silent preferences, temp storage). `fake_worker(desktop=True)` is a `Mock` with `desktop`, `desktop_paused=False`, `pending=None`, and `toggle_desktop_pause` flipping `desktop_paused`; set `window.worker = None` in cleanup.
  - `test_status_comes_from_program_state`: with `island.set_progress("คลิกปุ่มบันทึก", 3, 12)` the report contains that text and `t("status_step", n=3, total=12)`; with `pending` set it contains `t("status_approval")`; with nothing busy it equals `t("voice_busy_nothing")`.
  - `test_hold_resumes_only_what_it_paused`: hold → paused True; release → False. Then `set_desktop_paused(True)`, hold, release → still True.
  - `test_pause_button_takes_over_a_hold`: hold, `pause_desktop()` (resumes), `pause_desktop()` (pauses), release → still True.
  - `test_stop_closes_a_modal_approval_as_denied`: schedule `window.stop_response` with `QTimer.singleShot(50, ...)`, call `window.show_approval("command", "t", "d", False)`; it returns, `worker.answer_approval.call_args` is `call(False)`, `approval_dialog` is None.
- [ ] **Step 2:** Run `.\.venv\Scripts\python.exe -m unittest tests.test_busy_voice -v`. Expected: FAIL on missing methods.
- [ ] **Step 3: Implement.** `show_approval` keeps the dialog in `approval_dialog` on both paths and clears it when it finishes; `stop_response` cancels the workers first, then rejects that dialog. `deck_step` stores its status line in `deck_progress`; `deck_finished` clears it.
- [ ] **Step 4:** Same command. Expected: PASS.
- [ ] **Step 5:** Commit (on the user's yes; `window.py` carries other work, so ask how to split).

### Task 3: Listening during work

**Files:** Modify `fairy/voice_ui.py` (`start`, `stop`, `ended`, `handle_event`, `submitted`, `finished`). Test `tests/test_busy_voice.py`.

**Interfaces:** Consumes Task 1 and Task 2. Produces `Voice.commanding: bool`, `Voice.command_timer` (single-shot `QTimer`), `Voice.run_command(text: str)`, `Voice.end_command()`, `Voice.reply(text: str)`.

**Behaviour**
- `start` and `submitted` never send `"pause"`. During work an armed microphone gets `"arm"`; `submitted` writes nothing while `commanding`.
- `wake` while `armed` and `main.busy()`: chime if enabled, eye reaction, `commanding = True`, `main.hold_desktop()`, start the timer at 8000 ms. No greeting, no TTS, no Island expand, no draft.
- While `commanding`: `begin` restarts the timer at 40000 ms; `partial` is ignored; `final` goes to `run_command`; `standby` is ignored; `notice`/`error` and timer expiry call `end_command` (expiry also writes `"arm"`). `state`, `level` and calibration work as now.
- Not `commanding` but `worker` or `voice_window_worker` busy: `wake/begin/partial/final` stay dropped as today. Deck-only dictation without a wake stays as today.
- `run_command`:

| `busy_command` | action |
|---|---|
| `stop` | if busy: `main.stop_response()`, and the reply `voice_busy_stopped` replaces the job's own spoken result; else reply `voice_busy_nothing` |
| `status` | reply `main.status_report()` (compose before releasing the hold) |
| `pause` / `resume` | `main.set_desktop_paused(True/False)`; reply `voice_busy_paused`/`_resumed`, or `voice_busy_no_pause` |
| `quiet`, `end` | write `"arm"`, no reply, the job continues |
| `""` with text | reply `voice_busy_only` |
| empty text | show `voice_busy_only` as text only, write `"arm"` |

- `reply(text)`: `say(text)`, `main.island.say_notice(text)`, then `speak_reply` with `speech(text)` when `voice_tts` is on, else `"arm"`.
- `end_command`: stop the timer, `commanding = False`, `main.release_desktop()`.
- `finished`: while `commanding`, set `finish_due` and return, keeping `voice_turn` and `turn_result`. `run_command`/expiry call `finished()` afterwards when `finish_due` and `main.worker` is None; in that case the job's result wins over the command's spoken reply (show the reply as text). After a `stop` whose job has not ended yet, `finished` writes nothing that would cut the "stopped" speech, and clears `voice_turn`/`turn_result`.
- `stop` and `ended` call `end_command` and clear `finish_due`.

- [ ] **Step 1: Write the failing tests** (same fixture; `voice.process, voice.armed = object(), True`; `patch.object(voice, "write")`):
  - `test_work_never_pauses_the_microphone`: after `voice.submitted(True)` the call is `call("arm")`.
  - `test_name_during_screen_control_holds_without_opening_anything`: after `wake`: worker paused, `commanding` True, `island.expanded` False, no write call.
  - `test_status_answers_and_the_job_goes_on`: wake, `begin`, `final "ถึงไหนแล้ว"`: worker not paused, `cancel` not called, `window.input` and `island.entry` empty, status text equals the report.
  - `test_stop_cancels`: `final "หยุด"` → `worker.cancel` called once, status `voice_busy_stopped`.
  - `test_other_words_or_silence_resume_the_job`: `"เปิดเพลง"` and `""` → not paused, not cancelled, `window.send` not called.
  - `test_timeout_resumes`: wake, emit `command_timer.timeout` → not paused, write `"arm"`.
  - `test_job_ending_mid_command_is_handled_afterwards`: wake, set `window.worker = None`, `voice.finished()` → no write; `final "ถึงไหนแล้ว"` → `finished` completes, `finish_due` False.
  - `test_voice_switched_off_mid_command_resumes`: wake, `voice.ended(Mock())` with `voice.process` set to that mock → not paused, `commanding` False.
  - `test_without_a_wake_speech_during_work_is_still_dropped`: `begin`, `final "หยุด"` → `cancel` not called.
- [ ] **Step 2:** Run `.\.venv\Scripts\python.exe -m unittest tests.test_busy_voice -v`. Expected: FAIL.
- [ ] **Step 3: Implement** the behaviour above in `fairy/voice_ui.py`.
- [ ] **Step 4:** Run `.\.venv\Scripts\python.exe -m unittest tests.test_busy_voice tests.test_voice tests.test_routing tests.test_desktop tests.test_code_page -v`. Expected: PASS apart from failures already present before this change (record them from a run before Step 3).
- [ ] **Step 5:** Commit (on the user's yes).

### Task 4: Docs and live acceptance

**Files:** Modify `README.md`, `ARCHITECTURE.md` (the line saying recognition pauses during the model response), `PROJECT_STATE.md`, `CHANGELOG.md`, `ROADMAP.md`, the spec's status line.

- [ ] **Step 1:** Run the README checks (`ruff check .`, `ruff format --check .`, full unittest). Record real results, separating old failures.
- [ ] **Step 2:** Live, with the user's microphone and their yes before Fairy controls the screen: start a screen job; ask "ถึงไหนแล้ว" (job goes on); say "หยุด" (no further click or key in the log); play a video with speech during a job (no stop); call the name while an approval is open and say "หยุด". Record seconds from end of speech to stop, lowest free RAM, and anything not tried.
- [ ] **Step 3:** Update the docs with what was verified and the next task (step 2, after the LM Studio two-request measurement in spec section 5).
- [ ] **Step 4:** Commit (on the user's yes).
