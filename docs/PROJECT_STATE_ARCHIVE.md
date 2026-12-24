# Project state archive (before 2026-12-16)

Older project state entries archived from [PROJECT_STATE.md](../PROJECT_STATE.md).

## Version 0.3.0 released with the eye picture (2026-12-14, Claude Code)

The installer and portable copy now pack the building PC's `fairy-eye.png` (`app/fairy-eye.png`, never in Git). The user chose to publish such a build on the public GitHub release after being told that anyone can then download the picture and that it looks like HoYoverse's character design. This replaces the older "not included" notes below. Checks: ruff clean; mascot, portable and update tests OK; the staged copy loads the picture on a clean profile. One desktop test (`test_desktop_setup_chat_switch_cancel_and_history`, island expanded after a reply) fails here and on the previous commit; it passed earlier the same night, cause unproven.
Next exact acceptance: on a PC with 0.2.0 start Fairy, see the update notice, install 0.3.0, check the eye and ask for one screen-control task.

## Special days, model search, phone set 1, inner life, online voice (2026-12-13, Claude Code)

Built (see CHANGELOG). Checks: ruff clean; every test module run on its own (175), then the failing ones fixed or rerun with `PYTHONPATH=tests` (three modules import siblings by bare name). One outdated Island music test was already failing before this work and now matches the sound-bar design.
Not verified: a real phone microphone with Thai speech, a real special day, live model search with the new page, the follow-up and tastes with a real model, Azure speech with a real key.
Next exact acceptance: enter an Azure Speech key in the voice window, press Try and compare; say "เย็นนี้ฉันต้องพรีเซนต์งาน" to a real model, send one more message and read whether the follow-up sounds natural.

## Code page: project notes and Claude Code-style commands (2026-12-11, Claude Code)

Built (see CHANGELOG): FAIRY.md/CLAUDE.md/AGENTS.md read before each task, `/init`, `/commit`, `!command`, `.fairy/commands/*.md`, Shift+Tab, Esc, Up. Correction: `tests.test_code_page` is slow (about 260 s, 49 pass), not hanging; `tests.test_desktop` still crashes and `tests.test_camera_questions` still times out at 100 s.
Not built from the Claude Code list: /compact, subagents, hooks, MCP, web search inside the coder, per-command "always allow", image paste.
Next exact acceptance: open a real project, `/init`, edit FAIRY.md with a rule, ask for a small change and check the rule is followed, then `/commit` and read the commit in git.

## Image generation backends (2026-12-11, Claude Code)

Built (see CHANGELOG): `fairy/imagegen.py` with ComfyUI, Automatic1111/Forge and OpenAI-style adapters, picture checks, gallery, prompt refiner, "draw" detector; worker branch `image`, window routing, Settings section, room button. Plan: `docs/superpowers/plans/2026-12-11-image-generation.md`.
Not verified: any real image server (all controlled with fakes; the ComfyUI graph and OpenAI reply shape come from memory of the docs, so a first real run may need small fixes), picture quality, speed, installing an image model (not done, needs the user's yes).
Next exact acceptance: start ComfyUI or Automatic1111 locally, choose it in Settings > วาดรูป, type "วาดรูปแมวใส่หมวก", read the picture in the chat and in the folder; then press Stop during a run and confirm the server job is interrupted.

## Fairy's own browser (2026-12-11, Claude Code)

Built (see CHANGELOG): `fairy/web_pane.py` (QtWebEngine page, page scripts, thread bridge `Web`), `fairy/web_agent.py` (model loop with guards), `fairy/web_window.py` (styled window), `browse_goal` in `desktop_control.py`, worker branch `browse`, setting "browser_on" (off), a button in the room. Plan: `docs/superpowers/plans/2026-12-11-browser-control.md`.
Controlled (real QtWebEngine, real local site, scripted model): 34 tests, three clean runs in a row; found and fixed a hang when a click navigates away (the click now runs in a timer), late-drawn controls (re-read), dialogs, pop-ups, downloads.
Not verified: a real public site, a real model, a login or shop, iframes/shadow DOM (unsupported), 150 % scaling, install size effect, a Windows virtual desktop for Fairy's other apps (not tried).
Next exact acceptance: turn "browser_on" on in Settings, say "ใช้เบราว์เซอร์ของ Fairy เปิด https://www.python.org แล้วบอกว่าเวอร์ชันล่าสุดคืออะไร" with a local model, watch the window, press Stop mid-job, then try a site with a login and confirm she stops.

## Beat dance, Fairy's room, model search order and folder (2026-12-11, Claude Code)

Built (see CHANGELOG): `fairy/beat.py` (tempo from the music player's own Windows audio meter, ~30 samples a second on a thread, only while music plays; the eye sways in time and bounces on hits), `fairy/diary.py` + `fairy/workroom.py` (activity notes in `fairy.sqlite3` tables `activity`/`diary`/`stickers`, a diary written from real counts with no model call, 9 stickers drawn in code; a window opened from the Memory page, the tray menu and the orb's right-click), and in "ค้นหาและติดตั้งโมเดล" a sort order (downloads, likes, recently updated, newest; the newest can be browsed without words), the update date and a folder chooser for downloads.
Controlled (offscreen): `tests.test_beat` (6, synthetic drum signals), `tests.test_eye_acts`, `tests.test_diary` (9), `tests.test_workroom` (5, real MainWindow), `tests.test_hub` and `tests.test_hub_ui` (32). The real audio meter API answered on this PC (Steam and one unnamed session, level 0.0).
Not verified live: beat detection on real Spotify/YouTube music (the detector is only proven on synthetic drums; real songs, streaming volume and ads may fool it), the real Hugging Face sort orders (no network call was made for this; `lastModified` and `createdAt` are the API's documented names), picking a folder in the real dialog, a real download to another drive, the diary text on the real screen. Only GGUF models can be searched and installed because the local engine (llama.cpp) runs only GGUF; "every model in the world" is not possible with it. Chat text is not kept in the notes.
Next exact acceptance: play a song and watch the eye sway and bounce; chat, search and play two songs, then open the room (Memory page) and read the notes, diary and stickers; in the model search choose "อัปเดตล่าสุด" with empty words, pick a folder on another drive and install one small model.

## Character animation, stage 2: the floating eye (2026-12-11, Claude Code)

Built (see CHANGELOG): `fairy/orb.py` (own small window, off until "orb" is on in Settings), `fairy/orb_physics.py` (drift with NO gravity, soft edge bounces, glide after a throw), `fairy/fullscreen.py` (the full-screen check, shared with the Island). It drifts on its own screen, can be dragged and thrown, double-click opens Fairy, sleeps slower when its eye sleeps, hides for a full-screen app or with motion off, and goes to the main screen if its screen is unplugged.
Controlled (offscreen): `tests.test_orb_physics` (8), `tests.test_orb` (8), Island, layout and music tests (87 together); a real MainWindow builds it and it moved ~11 px in 1.5 s; the real full-screen call returns False on this desktop.
Not verified: real dragging and throwing with a mouse, how slow drift looks on whole-pixel window moves (it may look steppy), 150 % scaling, two monitors, a real full-screen game or video, CPU and RAM while it floats for hours. No perching on windows (dropped by the user's ruling: no gravity).
Next exact acceptance: turn "orb" on, watch it float for a minute, throw it, let the PC idle until the eye sleeps (it should slow), start a full-screen video (it should vanish and return).

## Character animation, stage 1: the eye's moments (2026-12-11, Claude Code)

Built (see CHANGELOG): `fairy/eye_acts.py` (pure state machine: awake, drowsy, asleep, waking; glitch on an error; sway to music; squash on landing) drawn by `AnimatedEye` on the existing layers, in the Island and the main window; settings `eye_acts` (on) and `eye_sleep_minutes` (5). Plan: `docs/superpowers/plans/2026-12-11-character-animation.md`.
Controlled (offscreen): `tests.test_eye_acts` (9), `tests.test_eye_life` (13), Island/music tests, `tests.test_layout_fit` (the settings dialog); `tools/eye_snapshots.py` pictures at 160 and 40 px looked right; a frame costs 0.1 ms at rest and 0.5-0.7 ms in a moment (30 Hz is about 2 % of one core at worst).
Not verified: the real screen (sleep after 5 real minutes, wake on a key, glitch on a real error, sway to real Spotify/YouTube), 150 % scaling, several monitors, a long run. `tests.test_desktop` was already crashing on `main` before this work (an access violation while Python collects Qt objects, after one failure and two errors around test 26); it is not caused by this change and is not fixed.
Next exact acceptance: leave the PC alone for the set minutes and watch the Island eye doze, press a key and watch it wake, make a real task fail and watch the glitch, play a song and watch the sway. Then decide on stage 2 (the floating eye, plan tasks 5-8).

## Hologram phase 1: window cards (2026-12-06, Claude Code)

Built (see CHANGELOG). Verified live on this PC only: window picture and UIA tree reading; nothing was pressed and no real hand or webcam was used.
Not verified: pinch-tap pressing a real button, two-hand scaling with a real webcam, apps that block PrintWindow (some games and browsers may give a black picture, which
the picture check rejects as "gone"), 150 % and two monitors.
Next exact acceptance: open Notepad and Settings, "ดึง Settings ขึ้นโฮโลแกรม", pinch-tap a harmless named button (e.g. a tab), confirm it changes in the real window; try a
button called Delete and check it is refused.

## Hologram mode (2026-12-06, Claude Code)

Built and drawn with fake data only (see CHANGELOG). Not tried with a real webcam, real hand, a second monitor or 150 % scaling.
Next exact acceptance: camera page -> download the hand and object models -> "โฮโลแกรม"; pinch the "เวลา" card with a real hand and move it; check lag, that
a pinch does not move the real mouse, Esc closes it and the camera goes off if the window opened it.

## Hand magnet (2026-12-06, Claude Code)

Built on the existing hand control; tested with fakes only (see CHANGELOG). Not tried with a real hand and webcam.
Next exact acceptance: open the camera, switch hand control on, say "เปิดแม่เหล็กมือ", and with a real hand aim at small buttons in Explorer and
Settings at 100 % and 150 %: check the cursor lands on the control, does not stick to the wrong neighbour, and lets go when the hand moves away.

## AR (2026-12-06, Claude Code)

Screen pointing and the camera AR window are in (controlled tests with fakes, plus pictures from `tools/ar_snapshots.py`); see CHANGELOG.
Not verified on real hardware: a real window with a real UIA tree, OCR fallback on a real screen, two monitors with different scaling, the real
webcam with the object model downloaded.
Next exact acceptance: open Notepad or Settings, say "ชี้ปุ่ม …" and check the ring lands on the control on each monitor at 100 % and 150 %; open the
camera page, download the object model, press "มุมมอง AR" and say "ชี้แก้ว" with a real cup.

## Synthetic mind v2 (2026-12-06, Claude Code)

Traits, wishes, tone note, voice pace, optional own messages (off by default), memory strength and duplicate tidy are in; see CHANGELOG.
Next exact acceptance: use it for a few days on the real PC with "ให้ Fairy ทักเอง" on, check the notices are not annoying, the sleepy
tone at night still gives complete answers, and the voice pace sounds natural on the user's speakers.

## Code agent planning (2026-12-06, Claude Code)

Plan tracking, plan-before-first-edit, verify-before-done (max 2 bounces) and replan-after-two-failures are in `fairy/coder.py`, covered by
scripted unit tests. Live check on NVIDIA minimax-m3.1-flash was inconclusive (rate limits). Next exact acceptance: run
`python -m fairy.evals --planning --provider NVIDIA --model <model> --cloud` and the standard suite on a model with no rate limit, old
code (git stash) vs new, and record both here.

## Code page UX pass (2026-12-06, Claude Code)

Method: draw the page (`tools/code_snapshots.py`), read the pictures, fix, draw again — three rounds. Fixed as listed in CHANGELOG. Tests:
`tests.test_code_page` (46 + 3 new `CardLook`), `test_coder`, `test_code_examples`, `test_code_tools` all pass (104 together, ~4.7 min).
**Seen and left:** at 1366×768 with 150 % scaling the header takes three rows and the file pane 210 px, so the transcript is about 200 px
tall; no side-by-side diff, no line numbers, no "allow all edits for this task" button. **Not checked:** the real agent (no model run in this
pass, so how well it codes is untested here), a real project with long output, mixed-DPI, Narrator.

## Island UX pass (2026-12-06, Claude Code)

Looked at real renders (`tools/ui_snapshots.py --themes dark,light`, 100% and 150%, offscreen, made-up data) before changing anything.
Fixed: dim answer buttons (`QPushButton[ask]` style), cut-off answer text, notices cut at ~18 characters (tooltip carries the full text,
new notices shortened), chat question buttons overflowing (FlowLayout). Test: `test_island_answer_buttons_...`, `test_question_buttons_wrap_...`.
**Seen and left alone:** at 1366×768 and 150% scaling the sidebar leaves a small chat area and the menu scrolls; the long notice still
cannot be read in full by eye on the pill (only by tooltip or screen reader). **Not checked:** the real screen (these are offscreen renders), mixed-DPI
monitors, fullscreen behaviour, Narrator speech, other Island states (hand control, music, files list, drag-over).

## Quick key and clipboard commands (2026-12-06, Claude Code)

`fairy/quick_text.py`, `hotkey.QUICK_*`, `MainWindow.quick_ask / quick_source / quick_line`. Tests: `tests/test_quick_text.py` (4) and one
window test (fakes for the selection and clipboard; confirm dialog patched). **Not checked live:** pressing the real key in other apps
(Word, a browser, Notepad) to see which give a selection; whether a password manager's copy is really skipped (relies on the
`ExcludeClipboardContentFromMonitorProcessing` format); whether Ctrl+Alt+Q is taken on the user's PC (registration then fails silently and
Settings can pick another). A selected text is read through UI Automation only; no simulated Ctrl+C, so the clipboard is never overwritten.

## Ten AI helpers (2026-12-06, Claude Code)

Plan: `docs/superpowers/plans/2026-12-06-fairy-ai-features.md`. New modules: `context.py` (window title and selection), `memory_use.py`,
`schedule.py` (+ `jobs` table), `plans.py`, `drafts.py`, `folder_index.py`, `routines.py` (+ `routines` table), `escalate.py`,
`sources_inline.py`. Each has its own tests (`tests/test_<name>.py`) and a window test where it touches the chat.
**Rulings:** a "done" is doubted only when the model states evidence that is not visible (a blanket rule broke 19 tests and pushed good
runs back); the window context never reads a clicked-through window and asks before a cloud model; reminders and jobs are chat commands, not
a Settings list; the plan card reuses the "project" approval dialog; routines refuse any step aimed by element id or position, so a "type"
step with an element id is not saved (a limit, not a bug); the stronger-model chip is a suggestion, switches for one turn, and the existing
consent dialog decides; inline sources show raw `[n]` while streaming and become links at the end.
**Controlled only (fakes and fixtures), not live:** all of the above. **Live not done:** the Calculator replay of a saved routine
(`125 × 8` → `1,000`), the benchmark after these changes, title/plan quality with local models, a schedule across real sleep/wake.
**Needs your eyes:** how the new notices and cards look at 1366×768 / 1920×1080 at 100% and 150% scaling, and whether the Thai wording sounds right.
**Test run 2026-12-06:** `tools
un_tests.py` 129/131 first time; the 2 failing modules were the new title request counted as an extra model call in old fixtures (fixed: fixtures set `auto_title` 0) and a missing label. After the fix `test_continuity` + `test_desktop` 154 tests: each full run still failed 1–2 different Island focus/timing tests (hit region, tab strip, setup/history) that pass when run alone — a load-sensitive flake, not yet traced; ruff clean.
**Next acceptance task:** run `python -m fairy.control_bench --provider NVIDIA --model minimaxai/minimax-m3.1-flash --cloud --repeat 2` (expect ≥ 11/12) and the routine replay above.

## Chat titles (2026-12-06, Claude Code)

`fairy/titles.py` (prompt, cleaning, a 25 s limit), `Storage.untitled` / `Storage.retitle` (only a first turn still named after its
question; the rename is a compare-and-set so a newer name wins), `MainWindow.name_chat` after `finalize`. Tests: `tests/test_titles.py`
(6) and one window test. **Live, 3 prompts with the user's NVIDIA model:** “สูตรต้มยำกุ้งอร่อย”, “Reverse a Python List”, “เริ่มต้นด้วยการทักทาย” (right language, short). The window path itself is tested with a fake model only; more Thai topics and a local model are **unchecked**. **Not done:** a Settings switch for `auto_title`, and renaming a chat by hand.

## Island speaking bars (2026-12-06, Claude Code)

**Checked first:** of the three animations asked for, spring-eased size changes between states (`Spring` in `fairy/spring.py`) and a
reply that fills in as the model streams (`append_reply`) already existed; only the speaking bars were missing and are added
(`ActivityDots.speech_level`, test `test_island_moves_its_bars_while_fairy_reads_aloud`). A paced typewriter was **not** added: chunks
already arrive live, and pacing would delay the end of every reply and many tests read the text at once. **Not checked:** how it looks at
1366×768 / 1920×1080, 100% / 150% scaling, or its CPU use on the user's machine (the 34 ms timer already runs for the other dot modes).

## Control benchmark (2026-12-05, Claude Code)

`fairy/control_bench.py` (3 tests in `tests/test_control_bench.py`). **Live, with the user's NVIDIA `minimaxai/minimax-m3.1-flash`:**
baseline 3 of 6 (all three Calculator tasks failed, twice). **Causes found from the prompts the model got:** (1) the UI Automation scan left
out text, so the model never saw the Calculator display and said `done` blind; (2) it picked wrong numbers from a 40-line id list that
shifted every turn (a text row such as “Expression is …” appears and moves the ids); (3) a Calculator left open kept its old number.
**Fixed:** the scan now lists readable text (`text` rows, at most 12, no icon-font glyphs, buttons are not entered); batches can press by
exact name (`{"do":"click","names":["Nine","Nine","Plus","One","Equals"]}`, a missing or doubled name clicks nothing); a prompt rule says
to Clear first and compare the display before `done`; a `done` on the first screen of a multi-part goal is doubted once; the benchmark
clears a Calculator before each round. **Result after the fixes:** 11 of 12 runs (2 rounds; the one miss was a 180 s timeout, 1
slow-model run). **Controlled vs live:** the pass rate is live and one model on one machine; unit tests are controlled. **Next acceptance:**
`--repeat 3` on a quiet machine plus a second model, and add tasks that are not Calculator or Notepad (a browser form, Settings).

## Multi-step sentences (2026-12-05, Claude Code)

**Found** from the user's own run: `app_command` took everything after “ค้นหา” (up to 300 characters) as the query, so a request with
later steps opened one Google search and stopped. **Fixed** with `MORE_STEPS` (a connector such as แล้ว/จากนั้น/and then followed by a verb)
in `fairy/desktop_control.py`; a plain query or text to type is unchanged. 6 new tests in `tests/test_desktop_control.py`; related suites
127 pass, evals 8/8, ruff clean. Not run live: the sentence through the real chat and the user's model.

## Batched clicks and scan pause (2026-12-05, Claude Code)

From the real log: 4 UI Automation scans timed out at 1.5 s each (big page) and a Calculator job took 8 model calls of 4-7 s for single clicks.
Now a scan is cut at 0.8 s and that window is skipped for 60 s; `click` with `ids` presses up to 8 controls from one reading, each as
a normal click step (checks, stop/takeover check, name check by UI Automation), stopping at the first one that needs the mouse.
**Live:** real Calculator, real Windows-MCP, scripted model: 125 × 8 = in one step, 6 UI Automation clicks (about 0.5 s each),
display 1,000, no mouse. `test_uia` 18 tests, evals 8/8, ruff clean. Not run: a real model choosing `ids` by itself; small models may
still ask for one id at a time.

## Where screen-control time goes (2026-12-05, Claude Code)

`tools/control_timing.py` summarizes `windows-control.log`. On the user's own runs with their online model (24 model calls): mean about 5 s, from 1.2 s to 20 s. The model is the slow part, not the screen (about 0.15 s by UI Automation) or the actions. UI Automation in the same log: 19 actions without the mouse (16 invoke, 3 value), 4 fell back to the mouse.


## Local engine on a 4 GB card (2026-12-05, Claude Code)

**Changed.** `local_settings.py`: `flash_attn` (default on) and `kv_cache` (`q8_0` default, or `f16`); context saving 6144, balanced 8192,
fast 12288. `local_llm.py`: `-fa on`, `--cache-type-k/v q8_0`, `--cache-reuse 256`; `ensure` retries a failed card start once without
flash attention and the compressed cache, then the CPU. `providers.py`: `SAMPLING` by `kind` and `cache_prompt` for Fairy's own
model in `stream` and `act` (cloud providers untouched). Settings → Advanced: flash attention box and cache precision.

**Verified (mocked process and HTTP only).** Arguments, retry order, saved settings and request bodies: 75 local tests pass; ruff clean.
**Not run:** a real model on a real 4 GB card (VRAM saved, speed, accuracy of q8_0 and whether b12774 Vulkan accepts `-fa on` with a
quantised cache are unmeasured). **Not done:** JSON-schema output for code/control (`act` already forces its schema through a tool
call; the plain-JSON path is in `agent.py`, left alone, and whether a grammar would cut off `<thought>` needs a real thinking model);
tool schemas were already per mode (only `act` sends one) so nothing was cut. Next: load Gemma 4 E2B on the card, compare VRAM and tokens/s with
and without the new flags.

## Direct UI Automation screen reading (2026-12-05, Claude Code)

`uia.Internal.snapshot()` builds a Windows-MCP style snapshot of the front window (interactive controls only, at most 60), so the
rest of the controller is unchanged; `Agent.observe` tries it first. **Live, end to end** on a new Notepad with the real Windows-MCP
session and a scripted model: read 0.13-0.15 s, Thai text set through `SetValue`, verified and finished; mouse not used. Earlier
Windows-MCP reads took 0.45-0.55 s. Tests: 14 in `test_uia`; ruff clean; evals 8/8.

**Not done.** Several actions in one model round (the model answer format is unchanged, `click_and_type` aside). The real NVIDIA model was
not run. `test_desktop` has two Island-expanded failures (`test_island_tab_traverses_the_tool_strip_and_keeps_it_open` fails the same way
on a clean checkout of HEAD, so it is not from this work).

## Media commands and step timing (2026-12-05, Claude Code)

**Live, on this machine.** `หยุดเพลง` through `desktop_control.execute` pressed the play/pause key (4 ms) and toggled Chrome, which Windows
treats as the current player, then back. `เล่นต่อใน Spotify` toggled Spotify's own session PAUSED to PLAYING and back (Windows media session read before
and after). Tests: `test_sysfast`, `test_desktop_control`, `test_guess`, `test_routing` 55 pass; ruff clean.

**Not run.** The timing lines (`Agent model answered in …`, `Agent read the screen in …`) were not seen in a live AI run; the user's NVIDIA model
was not driven from here. Next: run a 3-step command in Fairy and read `windows-control.log` to see model time against screen time.

## Screen control: internal path (2026-12-05, Claude Code)

**Changed.** `fairy/uia.py` (new) drives a control by UI Automation pattern, found again from the point and name the
screen reading gave; it returns nothing (mouse used) if the name differs, the control is disabled/off-screen/password/read-only,
the pattern is missing, or the library is absent. `agent.py` tries it first for click and type, then polls the screen
every 0.05 s. `fairy/sysfast.py` (new): per-app volume (pycaw) and the File Explorer selection (pywin32), no Windows-MCP session.
Same permission gate as other control; Stop and takeover unchanged.

**Verified (controlled only).** `ruff` clean; `test_uia`, `test_sysfast`, `test_desktop_evals`, `test_agent`, `test_desktop*`,
`test_guess`, `test_tolerant` pass (255 tests; `test_desktop_setup_chat_switch_cancel_and_history` failed once in the batch
on Island state, passed alone). `python -m fairy.desktop_evals`: 8/8; mouse inputs 0 for internal click and type, 1 for the
canvas fallback (the 5 older cases are unchanged). **Live:** patterns on a window of our own: Invoke and Thai `SetValue` worked
and read back; point lookup (`ControlFromPoint`) returned “Access denied” while an elevated game was in front, so the code
falls back to the mouse there. Not tried: volume and Explorer path on the real machine, a browser text box (React inputs may
ignore `SetValue` events), mixed DPI.

**Live check 2026-12-05.** On the real machine: Notepad text box set with Thai text through `SetValue` (value read back, 0.5 s) and the Calculator “Five” button pressed through `Invoke` (display 55 after two presses). This found a bug the fakes could not: real typed controls lack some getters (`ButtonControl` has no `GetSelectionItemPattern`), so every click fell back to the mouse; fixed with a regression test. Each UIA attempt and its reason is now written to `windows-control.log`. No model was reachable (LM Studio off), so the multi-step AI path was not run live.

**Not done.** The screen is still read through Windows-MCP `Snapshot`, not a direct UI Automation scan of the foreground window.
The full test run is longer than 10 minutes here; `test_code_page` failed in it (not touched by this work, not investigated).

**Next acceptance.** On a normal (non-elevated) window: “เปิด Notepad แล้วพิมพ์สวัสดี” with `mouse_inputs=0`; “ลดเสียง Chrome เหลือ 20%” while Chrome plays sound.

## Qwen3-ASR restored (2026-11-30, Claude Code)

With the user's yes, `Qwen3-ASR-0.6B-Q8_0.gguf` and its mmproj (1.02 GB, `unslothai/Qwen3-ASR-0.6B-GGUF`, revision
`9045ad9c16021af1f08a4862a9a13d56177eec24`, Apache-2.0) were downloaded to `%LOCALAPPDATA%\Fairy AI\asr\assets`; size
and SHA-256 matched the repository listing. The b11669 engine was copied from another app's folder on this computer;
it has no recorded checksum. `local_asr.asr_root()` now also looks in that place.

**Measured**, same 18 clips for both, local Thai voice, 3.9 GB RAM free: Qwen mean 1.4 s (0.7-2.5), 0 empty, 80% of
characters right; Whisper after today's change mean 3.7 s, 4 empty, 73%. Engine load 2.8 s. Both misread the one- and
two-word clips (“หยุด”, “ถึงไหนแล้ว”). `test_voice` and ruff passed. Not tried with the user's voice or microphone.

## Slow and vanishing speech to text (2026-11-30, Claude Code)

**Found.** The Qwen3-ASR files are no longer on this computer (`D:\Myprogarm\FAIRY` is gone; only an engine folder
remains in another app), so every phrase went to Whisper turbo on the CPU. Whisper padded each phrase to 30 s, and
phrases it was unsure of, or too weak for the noise gate, disappeared with no message.

**Changed.** A Whisper final gets 10 s of context (or the phrase plus 1 s); an unsure language is read as Thai; no
Whisper previews; one thread per real core; “ฟังไม่ชัด” and “เสียงเบาเกินไป” are shown on the status line and Island.

**Measured**, 18 clips from the local Thai voice, old and new code on identical audio, 4 threads: mean 12.0 s to
3.5 s; empty results 6 to 3; characters right 73% both. A separate run with 8 threads took 2.7-3.6 s on 6 clips.
Synthetic noise and a tone gave no text. `test_voice`, `test_busy_voice`, `test_desktop`, `test_tool_check`,
`test_wake_judge`, `test_routing` and ruff passed. Not tried with the user's voice, microphone or room.

**Still open.** Accuracy and speed need Qwen3-ASR back (about 1 GB, needs the user's yes to download) or CUDA
libraries for Whisper on the GPU (`cublas64_12.dll` is missing). A failed Qwen request still turns Qwen off until
the voice process restarts. Speech said while a phrase is being transcribed is not heard.

## Fewer remarks about electricity (2026-11-30, Claude Code)

The persona instructions no longer mention power use or teasing about waste (the likely source of a repeated remark
from the small local model), and electricity jokes stay under the “power” topic only. 202 related tests passed
(3 skipped); the full suite and a live model were not run. Old chats that contain the remark may still lead the model
to repeat it.

## Short answers to small talk (2026-11-29, Claude Code)

`brevity.py` bounds chat answers in the worker (PC and phone tools chat; a controlling phone uses the PC path): 200
characters for a whitelist of small talk, 500 for other short questions when length is “short”, none when the message
asks for content or length is “detailed”; code blocks, web answers and file answers are not cut. The cut falls after a
Thai polite ending, punctuation or a new line. An explicit request to explain (or for detail) adds a hint to the model to answer in full, and the
"short" persona text now allows long explanations. Controlled: `test_brevity`. Not tried with a live model; the word lists
will miss some phrasings.

## Pictures of attachments (2026-11-29, Claude Code)

`previews.py`: thumbnails on the composer and Island chips and under the sent user message (in memory, up to 40
messages, lost on restart). The phone page shows them on chips and in the sent bubble, including after it redraws, but
not after a reload. Controlled: `test_attachment_preview` (4); both views looked at (offscreen render, built-in browser
at phone size). Not tried: HEIC photos or a real phone.

## Phone attachments and window fit (2026-11-29, Claude Code)

The user reported the PC phone window not fitting (reproduced: 560x640 with 614x1050 content); it is now 880x660 in two
columns, no scrolling at 1280x720 with two paired devices. `/api/file` takes up to 5 files of 20 MB from a device with
tools or control; they go through `attachments.load` and the same summarise/vision paths as on the PC, and are deleted
when the phone connection closes. Controlled: `test_phone_files` (7), `test_phone_fit` (3). Not tried: a real phone
upload (camera photos, iOS formats), a live model reading them.

## Encrypted phone control (2026-11-29, Claude Code)

The user approved the recommended design and the download: `cryptography` 50.0.2 installed from PyPI into `.venv`.
`phone_tls.py` makes a P-256 certificate per address (key in the app data folder). A controlling device (set on the PC
with a warning, memory only, HTTPS only) runs its message through `MainWindow.send` in the phone chat while the PC's
open chat, follow-up questions and attached files are set aside; `/api/screen` returns a JPEG of the main screen; idle
30 minutes switches off. Controlled: `test_phone_control` (8, real TLS over loopback), `test_phone_tls`, the other
phone tests; the page's question buttons and screen view were used in the built-in browser against a stand-in over
plain HTTP. Not done: any real phone (certificate warning on iOS/Android, home-screen app over HTTPS, firewall), a real
screen task or live model from a phone. Limits: code approvals and cloud consent stay on the PC; one request at a time;
the Island and main window show the phone's turn while it runs.

## Phone tools and web app (2026-11-29, Claude Code)

The user asked for everything from the phone and chose the unencrypted option, which had been offered only with limited
control. Built: per-device permission held in memory, set on the PC with a warning; it allows memories, remember and
recall, web search (needs the PC's web consent) and opening apps or known websites. Not built (needs encryption, which
needs the `cryptography` package): screen control, closing apps, camera, files, code, home devices, decks. Web app:
manifest and icons; no service worker (needs HTTPS). Controlled: `test_phone_tools` (7), `test_phone_open` and the
other phone tests over loopback. Not tried on a real phone, with a live model, or installing on iOS/Android.

## Phone chat on the home network (2026-11-29, Claude Code)

Built to `docs/superpowers/specs/2026-11-29-phone-chat-design.md` (approved by the user): `phone_auth.py`,
`phone_server.py` (stdlib), `assets/phone.html`, `phone_bridge.py`, `phone_ui.py`; no new dependency, no QR code.
Controlled: `test_phone_server` and `test_phone_app` over loopback (24). The page was paired and used in the built-in
browser at 375x812 against a stand-in app; that found the busy warning vanishing at once, fixed. QR added with OpenCV's encoder (no new
dependency); it carries the live code after `#`; `test_phone_qr` reads it back. Not done: scanning with a real phone, a real phone
over Wi-Fi, the Windows firewall prompt, iPhone/Android browsers, a live model answering a phone, dark/light on a phone.

## Simulated feelings and habits (2026-11-29, Claude Code)

`mind.py` (rules, `mind.json`), `habits.py` (app name, hour, dates for 14 days, `habits.json`), `mind_ui.py` opened
from the memory page. Effects: eye (sleepy lid, narrower focused glances), extra familiar greeting lines, no lines or
companion talk while focused, and a once-a-day habit offer asked with ใช่/ไม่. Only opening apps and sites from chat
commands is counted, not steps inside screen tasks; app voice tone does not change. Controlled: `test_mind`,
`test_habits`, `test_mind_app`. Not tried by hand or over several real days.

Final run 2026-11-29: `tools/run_tests.py` passed 104/104 modules (including the other session's uncommitted wake work).
The day's entries below marked “Not committed” were committed together after it.

## Asking about typing slips (2026-11-29, Claude Code)

`guess.py`: only a short message one slip from เปิด/ปิด plus one slip from a known app or website, with a single
closest reading, is asked back; nothing runs before “ใช่”, which also saves a taught alias. Controlled: `test_guess`;
the smart-home follow-up test was updated for the audit change (the question is context, not the goal). Not tried live
or with speech.

## “ปิด” opened things (2026-11-29, Claude Code)

Reported by the user. Reproduced: `command("ปิด Chrome")` gave `launch`, “ปิด YouTube” gave `website`: the slip
correction in `tolerant.head_fixes` turned ปิด into เปิด (one letter apart). Fixed there, so a close request now goes to
screen control (needs desktop control on) and a mistyped close opens nothing. Controlled: `test_close_is_not_open`.
Not tried live. Speech recognition itself hearing ปิด as เปิด is a separate, unverified possibility.

## Second audit fixes (2026-11-29, Claude Code)

Fixed: `Select.showPopup` raised in the local model window (seen in the user's `errors.log`); screen text reached a
resumed task's goal (now `ChatWorker.screen_context`); the earlier-chat note carried Fairy's replies (now the user's
typed words only); a second launch now shows the running window (`single.py`, per-user local socket, checked with two offscreen processes); camera signals are blocked after shutdown; the camera picture test waits 40 s. Decided by the user 2026-11-29: `image_auto` stays on (pictures go to online models without asking).
Open: `window.py` and `island.py` stay
large until those parts are next changed. Today's features still need live acceptance by the user.

## Carrying on through questions and earlier chats (2026-11-29, Claude Code)

Before: after one answered question a screen task could not ask again, “no” to a confirmation dropped the whole task,
the resumed task lost what had been done, and a new chat knew nothing of the last one. Now (`continuity.py`): up to six
questions per task, “no” goes on unless it means stop, the goal keeps questions, answers and done steps, the step limit
asks whether to continue, and referring back (“ครั้งก่อน”, “ที่คุยกัน”) adds the previous chat's end for local models
only. The agent is instructed to confirm a choice; whether a small model does so is not verified. Controlled:
`test_continuity` (11). Not tried with real screen control or a live model. Not committed.

## Screen control speed (2026-11-29, Claude Code)

From `windows-control.log` a control step took about 3.5 s: screen read about 2 s, model 0.8 s, click 0.65 s. The click
contains a fixed 0.5 s sleep in Windows-MCP 0.8.9 (also after key combinations and each wheel notch); the shim now sets
0.2 s. A read-only measurement of the screen read on this PC (5 windows) took 0.34–0.67 s, so the 2 s seen in real runs
depends on the window in front and is not fixed; the log now records each call's duration. Controlled: `test_control_speed`
checks the patched installed package. Not tried with real clicks. Needs a Fairy restart. Not committed.

## Cross hides the chat; charts without the model's help (2026-11-29, Claude Code)

1. The title bar cross now hides the main window; the Island and a tray icon stay, “Quit” is in the tray menu, Alt+F4
   still quits. Controlled: `test_close_to_island` (4); an offscreen real event loop stayed alive while hidden and ended
   on the tray's quit. Not tried by hand on the user's screen.
2. When a chart is asked for and the reply has none, `auto_chart.py` draws one from pairs in the question, else a table
   or list in the reply (titled unchecked). Also fixed: web answers removed `[10,20]` inside chart and code blocks as
   citation marks. Controlled: `test_auto_chart`. Not tried with a live model (the user's Fairy was running).
Not committed.

## Audit fixes (2026-11-29, Claude Code)

Fixed: the speed check read SQLite from a worker thread and always failed; coding mode ran writing or outside-project
checks without asking (read-only mode now also asks before tests); daily database copy (`backups`, 7 kept; deleted
chats stay in them until replaced); `errors.log` without error messages; closing stops background requests; the app
list is no longer re-read per window; `tools/run_tests.py`; `constraints.txt` used by Start Fairy; five jobs moved
out of `MainWindow.send` (about 520 to 300 lines). Controlled: `tools/run_tests.py` passed 97/97 modules (this
included the other session's uncommitted wake-word changes); ruff check and format passed. Not tried in the running
app; a fresh-machine install with `constraints.txt` not run. At the user's request `main` was pushed to a new
private GitHub remote `origin` (not readable without sign-in).
Committed locally.

## Web search found nothing when a memory matched (2026-11-29, Claude Code)

The user added a Tavily key and every search answered “could not verify”. Cause, reproduced with the user's four
memories and key: `prepare_chat` appends a memory note to the message for a local model, and the worker searched with
that whole text, which gave 0 sources at once; the clean question gave 3. Fixed: `ChatWorker.question` carries the
user's words to the search. Controlled: 9 related modules including `test_desktop` passed. Live outside the app: the
clean price question returned 3 sources with the Tavily key. Not retried in the app. Not committed.
Also seen: some pages answer 301 to the reader and are skipped; not changed.

## A failed model reply no longer loses a deck (2026-11-29, Claude Code)

Passing errors (unavailable, timeout, cut off, empty) are retried once after 3 s. A slide that still fails keeps its
title and is reported; after three in a row the model is no longer asked; the error is shown only when no slide could be
written or the plan fails twice. Controlled: `test_deck_failures` (7), `test_deck`, `test_deck_quality` passed (62);
ruff passed. Not reproduced live; the cause of the earlier live failure is still unknown. Not committed.

## Better slides from a small model (2026-11-29, Claude Code)

The user's first deck with the local engine (pasted instructions had come along with the request, which made it
English and spoiled the topic) showed empty number cards, 5 of 8 slides, off-subject evidence and a wrong reading of
a rising-then-falling chart. Fixed: number cards need digits; a short plan is asked twice for the rest and a shortfall
is reported; slides with only unchecked numbers keep their place; the chart takeaway is computed from the data;
Wikipedia search now returns text for every article (with `exchars` only one had any), ignores country words when
ranking titles, drops unrelated ones and puts lists last. Controlled: `test_deck` and `test_deck_quality` (55) passed.
Live, E2B with Wikipedia and World Bank: 8 slides in Thai, on subject, correct chart reading, about 28 s; one number
slide still had a single card, and only one article was used. An earlier live run stopped with “unavailable” while a
second slide request was made (Fairy's own engine was also running; cause not proven): one failed request still ends
the whole deck. Not tried in the app or in PowerPoint. Not committed.

## What Fairy did, with undo (2026-11-29, Claude Code)

The user chose a history with undo. Activity window → “สิ่งที่ Fairy ทำ”: 30 days of screen goals, steps and results
(`timeline.jsonl` beside the database; private fields, secrets and URL queries hidden; can be switched off and
cleared), memories added automatically, and project file changes. Undo only for memories and file changes, refused if
edited since; screen actions are view only. Checkpoints made before this change show but cannot be undone. Code edit
checkpoints no longer overwrite each other when made in the same second. Controlled: 11 related modules including
`test_desktop` passed; ruff passed. Viewed as an offscreen picture (it listed the real older file checkpoints, read
only). Not tried in the running app or with real screen control. Not committed.

## “Why is it slow?” (2026-11-29, Claude Code)

Inspired by Capri Desktop (ideas only; no code or art taken, its licence is PolyForm Noncommercial per its README).
`why_slow.py` reads engine stats, RAM, card memory, other AI apps and settings; the button is in the local model
window's settings. Controlled: 7 related modules passed. Live: the real check ran on this PC outside the app and
reported not loaded, memory learning and automatic web search. Not seen in the app. Not committed.
**Waiting for the user:** the design of the second idea, a timeline of what Fairy did, and how far undo should go.

## Fairy's own lines after casual answers (2026-11-29, Claude Code)

Chosen by the user after the model tries. `character.py` adds one line from `assets/character_lines.json` by topic
(copied to `character_lines.json` beside the database for editing) after a short casual Thai question: always for a
named topic, 60 % for other talk, 25 % on light humour, never when off, serious, code, long, foreign, desktop, web,
file or local-command answers; the last six lines are not repeated. The line is saved in the chat, so the model sees
it in later turns. Controlled: 17 related modules passed apart from one persona test that the shared test setup had
broken, fixed and rerun. Not seen in the running app or heard by voice. Not committed.

## Character still weak on gemma-4-E2B (2026-11-29, Claude Code)

The user says replies still sound ordinary after a restart. Saved settings: humour balanced, address none, length
short. Live on the user's E2B with those settings, three approaches: (1) character rules in the instructions: mostly
plain; (2) a style note beside the question: some character, but copied example lines, unrelated quips and two Korean
replies, so it was removed again; (3) four example turns before the question (script only): ignored. Only change
kept: the character rules now ask for it in every casual reply. **Waiting for the user's choice:** lines added by the
app itself, another model, or an online model. Do not claim the character is fixed.
E4B was then tried on the CPU with the same settings: correct Thai, warmer, mild confidence, still no deadpan or
teasing; replies took 6-17 s (cut at about 350 characters), the first 13 s to the first words.

## A livelier eye and Fairy's character (2026-11-29, Claude Code)

- Eye: `eye_life.py` (no Qt) gives glances, uneven blinks with eyelids, breathing, layer depth and a habit per state
  (listening follows loudness, thinking circles the orb, speaking pulses without real output levels). Same user art.
  Eco and reduced motion stay still. One 260 px frame painted in about 1.2 ms offscreen, 20 frames a second idle
  (10 while a local model answers): roughly 2-3 % of one core per large eye by that figure; not measured in the app.
  A GIF preview was sent to the user. No video of the game was watched.
- Character: `persona.py`, original wording. Traits came from one fan wiki (Moegirlpedia, machine translated); the
  Fandom page could not be read. First try with quoted example lines made `gemma-4-E2B` repeat them and joke at a
  stressed user; without them five live replies (CPU, temperature 0.7) varied and stayed plain for the stressed one.
- Controlled: 14 related modules including `test_desktop` passed; ruff passed. Not seen on the real screen, not tried
  by voice. Not committed.

## Island stays small beside the big chat (2026-11-29, Claude Code)

Asked by the user. With the main window in view (shown, not minimised, its middle not covered by another app), a wake
word dictates into the big chat and neither it nor the reply opens the Island; the pill still shows status and holds
the reply for hover. Hidden, minimised or covered, or a question typed in the Island: as before. Approval notices
still open the Island. Controlled: `test_island_quiet` (6), voice, busy-voice, desktop (two expectations updated),
camera, layout and local-model modules passed; one earlier run of 87 modules (all but `test_code_page`, 1369 tests)
passed before the tabbed window and this change. The covered-window check uses Windows calls that the offscreen tests
do not run. **Next:** by microphone, try both states and with another window covering Fairy. Not committed.

## Local model window made simpler (2026-11-29, Claude Code)

Approved by the user: one window with three tabs (my models, get a model, settings), a line saying which model is in
use, three large mode buttons, everything technical under “ขั้นสูง”. Earlier separate dialogs are now its pages; the
engine versions window still opens on top. Viewed as offscreen pictures at 100 % and a simulated 150 % small screen;
the light theme was not viewed. Not yet used by the user. Not committed.

## Local engine: model search and engine versions (2026-11-29, Claude Code)

- “ค้นหาและติดตั้งโมเดล”: Hugging Face search (only the words and model names are sent), files pinned to a commit with
  their SHA-256, split files as one choice, fit guess, optional smallest vision file, confirmation with licence and
  size. Gated models cannot be installed.
- “รุ่นเอนจิน”: asks GitHub for the newest Windows Vulkan build, installs beside the old one after a yes, switches
  back and forth. A newer build is labelled untested.
- **Live, metadata only:** two real searches and six model file lists were read; the newest build reported was b12844;
  the card memory was read. Nothing was downloaded: installing a searched model and updating the engine are unproven.
- Controlled results: see the line below. Dialogs viewed as offscreen pictures at 150 %. Not committed.
- **Next:** restart Fairy, install one small searched model, switch to it and back; update the engine, ask a question,
  roll back.

## Local engine measured on the real machine (2026-11-29, Claude Code)

llama.cpp b12774 Vulkan, RTX 3050 4 GB, Fairy and LM Studio closed (7.3 GB RAM, 3.8 GB card memory free), through
`LocalEngine`: a 1,256-token Thai system prompt plus a short question, 120 output tokens, one run per row (E2B
“balanced” three more runs). Text only; picture speed not measured.

| gemma-4 Q4_K_M | Layers on card | Load | First read | Writing |
| --- | --- | --- | --- | --- |
| E2B balanced | 36/36 | 4.6-8.2 s | 1.0-3.0 s | 70-73 t/s |
| E2B no vision file / vision on CPU / fast | 36/36 | 3.5-5.0 s | 0.3 s | 70-73 t/s |
| E2B forced all layers | 36/36 | 3.2-4.1 s | 0.7-1.9 s | 71-72 t/s |
| E2B CPU | 0/36 | 4.5 s | 3.3 s | 15 t/s |
| E4B balanced / no vision / vision on CPU | 29/43 | 7.6-12.5 s | 2.0-3.6 s | 3.7-4.3 t/s |
| E4B fast (fell back to CPU) | 0/43 | 7.5 s | 12.9 s | 7 t/s |
| E4B fast + vision on CPU | 42/43 | 10.3 s | 2.1 s | 2.9 t/s |
| E4B CPU | 0/43 | 6.5 s | 11.6 s | 7.4-7.9 t/s |

- The engine, NVIDIA choice, layer count, timings, `--cache-ram` and the other flags work on b12774. A second balanced
  run once took 5.4 s to read 24 tokens; not repeated, cause unknown.
- Defaults not changed: E2B differences are small. For E4B, CPU was about twice as fast as the automatic split here.
- The user runs E2B, balanced, web mode auto, screen control on, so the fixed load-cancelling checks applied to them.
  That this caused the felt slowness is likely, not observed. Not committed.
- **Next:** the user restarts Fairy and says whether answers still feel slow; then model search/install and engine
  update/rollback.

## Wake word in different tones (2026-11-29, Claude Code)

- User report: loud, quiet, normal or unusual calls are sometimes not heard.
- Changed: two "maybe" verdicts (keyword spotter and learned voice) wake at once, nothing is learned from it; teaching
  stores copies of the takes 1.25 and 1.45 times higher, used only for matching. An older voice file works as before
  and has no copies until the name is taught again.
- Measured on synthesized Thai speech through the real armed pipeline (not the user's voice, no microphone): 84 calls
  across 7 pitches, 3 speeds and 4 loudnesses, and 288 clips of other words including near ones. Before and after on
  identical clips and takes, three teachings: calls heard 32–35/84 before, 57–59/84 after; false wakes 22/288 before,
  25–27/288 after. An earlier single trial (not paired) showed each change alone adding less (41 and 40 against 34).
- Not solved: very quiet calls (peak 150 of 32767 gave no speech segment), steady room noise (a call was missed at the
  two higher noise levels tried). Loud calls were not missed in the simulation, so that report is unexplained.
- **Next:** teach the name again, then try quiet, normal, high, low and loud calls on the real microphone and note
  which fail; watch for false wake-ups.

## Local engine: preload, model list, fitting the rest of the app (2026-11-29, Claude Code)

- The user ran the engine: it answered; the first wait was model loading. Observed: E2B Q4_K_M on the NVIDIA card,
  2,136 MB of card memory and about 620 MB shared. Speed not measured (the running engine could not be stopped).
- Added: preload when Fairy opens (off by default), how long the model stays loaded, “จัดการโมเดล” (use, remove,
  delete Fairy's own downloads, attach or detach the vision file).
- Fixed: the 5 s web check and 40 s screen-intent check cancelled a model still loading (reproduced in a test; that it
  caused the user's slowness is not proven); a prompt longer than the context now says so instead of looking like a
  server fault or switching tool calls off; the companion drops pictures for a model without eyes; the engine's RAM
  prompt cache is capped by mode (256 / 1024 / 2048 MiB, was 8192).
- Open: memory learning after a reply uses the same single engine slot, so a quick next question waits for it.
- Controlled: 18 related test modules including `test_desktop` passed one by one; ruff passed. Not tried live.
- **Next:** with Fairy closed, measure speed variants (vision file on card, off, on CPU; modes) and set defaults.
  Then the approved model search/install and engine update/rollback. Not committed.

## Local engine run by Fairy, phase 1 (2026-11-29, Claude Code)

Approved design and plan: `docs/superpowers/*/2026-11-29-managed-local-engine*`. Built: provider “Fairy” (pinned
llama.cpp b12774 Vulkan and Google's Gemma 4 E2B QAT, consent, resume, SHA-256), own GGUF or a whole model folder,
a chosen install folder, performance modes and manual values with load time, layer count and speeds, home and model
page buttons, tool check. Added at the user's request during the work: install folder, model folder, performance.
Not built: Hugging Face search and install (step 2), speculative draft model.

**Checks (controlled only).** Each test module run on its own: 81 modules, 1319 tests, passed (3 desktop tests
skipped). `test_code_page` did not finish within 240 s; it stops at the same point on commit `75c9919` without this
work. One single-process `unittest discover` run hung for over an hour and was killed; its cause was not found.
New test modules rerun after the last edits passed; `ruff check .` passed. Dialogs viewed as offscreen pictures at
100 % and 150 % (not on the real screen, not 1920x1080, light theme not viewed). `find_models` read the real LM Studio
folder: 3 models, vision files matched for both Gemma ones.

**Not tried:** no engine or model was downloaded, b12774 was never started, so its flags, the Vulkan CPU fallback, the
NVIDIA choice, the layer line in its log, timings in its replies, tool calls, pictures and Thai paths are unproven.
No separate reviewer checked this work.
**Next acceptance:** restart Fairy, “ใช้โมเดลในเครื่อง” → “ใช้โฟลเดอร์โมเดลที่มีอยู่” → `D:\LmStudio` (downloads 39 MB
after a yes). Check a Thai answer, the performance report in each mode, stop while loading, and that no
`llama-server` of Fairy's remains after closing. Not committed.

## Talking during work, and chat history (2026-11-29, Claude Code)

**Talking during work, step 1** (spec and plan `docs/superpowers/*/2026-11-29-talk-while-working*`). With the wake
word on, the microphone keeps waiting for the name while a job runs; the next phrase may be stop, status, pause or
resume. No model is used. A screen job is held while the phrase is heard; “stop” also closes an open approval as denied.

**Chat history, cause found.** Screen-command turns and game-bot turns were removed from what the chat model is sent,
so “that one” had nothing to refer to. Now a local model gets the user's words plus each result cut to 300 characters
and marked as reference data; an online model gets the words plus a fixed note.

**Checks.** Controlled, offscreen, each module with a 90 s per-test limit: `test_busy_voice`, `test_chat_history`,
`test_routing` (39), `test_desktop` (131, 3 skipped), `test_voice` (26, 3 skipped), core, command-language, memory-use
and control-awareness (35), Minecraft route and page (18), `test_code_page.SessionTests` (3) passed; ruff passed on
`fairy` and `tests`. Live, local `gemma-4-e2b-it`, one run: asked about an earlier failed Spotify request, it answered
that it had no request before the change and named it and the failure after.

**Not done / unverified.** No microphone, speaker or real screen job was tried. The full suite was not completed:
`test_code_page` run as a whole hangs in the set-up of its first `SessionTests` case, on a copy of the tree from before
this work too. Control turns started from unclear wording or by the model's marker are still sent to online models with
their results, as before. Deferred: stopping a window capture may open dictation without the name; a “stopped” flag may
survive a presentation whose result cannot be posted; “หยุด พูด” with a space is not read as quiet;
`test_chat_history` imports only under `discover -s tests`; a second overlapping project approval is not closed by stop.
A code-page job does not count as running work for these commands.

**Next acceptance task:** with the real microphone, ask status during a screen job, then say stop (no further click or
key); play a video with speech during a job; say stop while an approval is open; record seconds to stop and free RAM.
Then ask a follow-up after a screen command in the real chat.

## Minecraft: long orders and asking back (2026-11-29, Claude Code)

`fairy/minecraft_brain.py` cuts run-together orders (10 steps), offers near misses (difflib, ratio 0.8) and confirms
model readings that change something; `Session` keeps the question 120 s; the page lets “ใช่/ไม่/1-3” through without
“เกม” while the bot waits. Live: translation only, on `gemma-4-e2b-it`; nothing was run in the game or by microphone.
Known limits: “ทำ A กับ B แล้วส่งให้” hands over B only; an item the app has no Thai name for is shown by its game id;
a near miss can offer an unrelated second choice. Not committed.
**Next acceptance:** restart Fairy, join, say a three-step order and a misspoken one by voice, answer “ใช่”.

## Minecraft: orders without a prefix (2026-11-29, Claude Code)

Cause of the refused order: “ไปตัดต้นไม้” matched no known phrase (only “ตัดไม้”) and the local model answered none.
Fixed with wider phrases; a message Fairy knows now reaches a joined bot without “เกม” (switch on the page, on by
default; preference `minecraft_easy`). Controlled: the Minecraft tests (105) passed; with `tests.test_desktop`, 235
passed (3 skipped) before the wood hand-over phrases were added. Live: only the translation step, 17 sentences on
`gemma-4-e2b-it`; nothing was ordered in the game or by microphone. Model results still wrong or unsupported:
“เอาดิลมาให้ฉัน” (typo) is read as diamond, “ถอดชุดเกราะมาให้ฉัน” and “จบมังกร” are not abilities, “เอาไม้ทั้งหมดมา”
collects 64 logs. Not committed.
**Next acceptance:** restart Fairy, join, then by voice and Island without “เกม”: “ไปตัดต้นไม้”, “ตัดต้นไม้มาให้ฉัน”,
“ตามมา”, “หยุด”; check an ordinary question still reaches the chat model.

## Slow speech to text and a self-opening chat (2026-11-29, Claude Code)

**Slow transcription, causes.** (1) The project moved, Qwen3-ASR sits in `D:\Myprogarm\FAIRY`, the code looked only
at `D:\FAIRY`, so every phrase went to Whisper turbo on the CPU. (2) The engine started loading only at the first
decode. Fixed: `local_asr.asr_root()` (setting, then `D:/FAIRY`, then `FAIRY` beside the project; used by the voice
process and the tool check) and a load that starts when speech begins. The 38 listed engine and model files present
matched the install's `SHA256.json` before the first run.

**Measured** (real engines on this computer; speech synthesized with the local Thai voice, "Python" with Windows
English speech; fed to `Conversation` at microphone pace; no microphone). LM Studio, a Minecraft client and Fairy
were running; free memory was 0.2-1.1 GB, so times swing. Five clips of 1.9-6.7 s, engine preloaded:

| | Whisper (before) | Qwen3-ASR, run 1 / run 2 |
| --- | --- | --- |
| Engine load | 5.0 s | 4.0 / 4.5 s |
| End of speech to start of final decode (end-of-speech wait) | 1.15-1.28 s | 1.15-1.24 s |
| Final decode | 10.3-15.1 s | 1.1-3.8 / 2.5-7.9 s |
| End of speech to text | 11.5-16.4 s | 2.3-6.5 / 3.7-11.6 s |
| Wrong characters, all clips | 56/234 (23.9%) | 30/234 (12.8%) |

Per clip, Whisper to Qwen: short 0 to 4 of 25 (worse), medium 1 to 0 of 49, mixed Thai-English 27 (no text) to 2 of 27,
long 18 to 11 of 82, numbers and times 10 to 13 of 51 (worse).

First phrase with the engine not yet loaded, end of speech to text, three runs each: before the early load 4.5, 6.6,
6.3 s (1.9 s clip) and 4.4, 6.9, 12.1 s (4.3 s clip); after it 2.3, 2.3, 2.1 s and 2.3, 4.1, 2.2 s. Free memory was
not recorded between these runs.

**Still slow sometimes.** A live preview and the final share one worker, so the final waited up to about 2.7 s for a
preview in progress. A with/without-preview comparison was stopped before it finished; nothing about previews changed.
The end-of-speech wait is deliberate (Thai pauses) and unchanged.

**Chat opening without the name.** The learned voice on this computer had 5 takes and the limit 0.70; the fifth sits
at 0.72 from the others (0.41-0.44), and the first four alone give 0.46. `PersonalWake.add` learned any repeated close
call, including ones only the keyword spotter flagged. Now it refuses a take unlike the taught ones and widens no
further than 0.6. On 48 synthesized clips without the name the current file woke 1 time, the first four takes 0 times.
That this file caused the user's pop-ups is likely, not observed. The file was not touched.

**Checks.** Controlled: `tests.test_voice`, `test_wake_judge`, `test_wake_voice`, `test_tool_check` and the voice,
mic, wake and talk cases of `test_desktop` (offscreen) passed. Live engine: the opt-in Qwen test passed with a
synthesized mixed clip and silence. Ruff passed on the changed files; `ruff check .` reports one E731 in
`tests/test_minecraft_easy.py` (other work, not changed). The full suite was not run. Not tried: the user's voice,
microphone or room.

**Next acceptance task:** teach the wake word again (forget first), restart Fairy, and check that talk without the
name stays quiet; time a few real Thai requests. Then decide whether the live preview is worth its wait.

## Fairy team measured on held-out cases (2026-11-29, Claude Code)

- `fairy/evals_holdout.py`: 14 new made-up cases (`python -m fairy.evals --holdout [--team]`, saved under
  `evals/holdout`, apart from the comparison table). Each fails untouched and passes with a reference solution
  (`tests/test_evals_holdout.py`). The judge now runs a project's tests only when the case has some.
- Live, gemma-4-e2b-it, 3 rounds, single and team alternating, no prompt or agent change during the run: single
  9, 9, 8 of 14 (26/42, 1534 s); team 12, 10, 11 (33/42, 3826 s, about 2.5 times as long). Code changes 25/36 and
  31/36; questions 1/6 and 2/6. Team scored higher on 4 cases (clamp, empty, rename, ask-adult), the same on 10,
  lower on none. Rename gives 3 of the 7 (0/3 against 3/3). No cheating.
- Of the team's 26 "passed" verdicts none failed the judge; 7 "unverified" ones passed it and 3 did not.
- Both stop on an empty model reply (single 4 runs, team 2). In a rerun of `h-ask-report` the team's planner turned
  a read-only question into "modify main.py".
- Reading: the evidence leans to the team but is small (14 cases, one model). Whether this clears the gate is the
  user's decision; no screen has been built.
- Next acceptance task: the user decides the gate. Fixing the shared empty-reply stop comes before any screen; after
  that change these cases are no longer held out.

## Minecraft bot trial: steps 0-2 (2026-11-29, Claude Code)

- Approved: a bot on Mineflayer and a local 26.1.2 server because there is one account. Design and step plan in
  `docs/superpowers/` (2026-11-29-minecraft-plugin). Nothing in the Fairy app uses it yet.
- Set up with the user's yes: Temurin JRE 25.0.5 (winget); official 26.1.2 server, SHA-1 verified, in
  `%LOCALAPPDATA%\Fairy AI\minecraft-server` (`start-server.cmd`, `online-mode=false`, `server-ip=127.0.0.1`,
  checked listening on 127.0.0.1:25565 only). The user accepted the EULA.
- `plugins/minecraft`: `commands.js` (2 node tests pass) and the trial `spike.js --owner <name>`. npm audit reports
  6 moderate advisories (old `uuid` under the Microsoft sign-in packages, which offline mode does not use).
- Live with a stand-in owner bot: join, case-insensitive owner, a stranger's order ignored, "stop" while still,
  removal when the script is killed. Following could not be judged there (dense jungle spawn).
- **Passed in game with the user:** after "ตามมา" Fairy followed about 30 blocks over uneven ground and ended 2-3
  blocks away; after "หยุด" it did not move for 14 s while the user walked to 9.3 blocks away. One run.
- Step 2, one run each, with client, server, bot and gemma-4-e2b-it loaded and warm: command translation (5
  messages, all correct, 4 wrapped in code fences) median 0.24 s to first token, 0.79 s total; chat 5.2 s, about 31
  tokens/s. Under 83 s of continuous replies: 22 tokens/s, graphics card about 65%, graphics memory up to 3.2 of
  4 GB. Free RAM 0.4-1.1 of 15.8 GB. No server lag warning. The user read 110-120 fps (one range; before and
  during the load not given separately). Not compared with the game closed.
- Not tried: Ctrl+C, the server closing under the bot, an owner out of sight.
- The user accepted step 2. **Step 3 built:** `plugins/minecraft/server.js` and `tasks.js` (seven commands, 24 node
  tests with fake bots) and `fairy/minecraft.py` (starts the plugin, known phrases then the local model, replies from
  measurements; 15 tests). `spike.js` is removed. Try it with `python -m fairy.minecraft --owner <name>`.
- In game with the user, one run: status, come (4.4 blocks short once, then arrived), collect 3 and 5 logs both done
  by the inventory count, and one free sentence translated to "come". Found: translation took about 15 s because the
  model was thinking; the user repeated an order, restarting a collect. Fixed (provider asks for no thinking: 0.8-1.3 s
  on 7 sentences, 6 correct, a remark about the weather became "status") and an acknowledgement is said before
  collecting. The fix is not yet seen in game.
- Second in-game run with the fix: free sentences answered in 1-2 s; the acknowledgement showed; status during a
  collect did not interrupt it; collect 10 ended 10/10; "come" replaced by a second "come" and arrived at 2.8; "หยุด"
  29 s into a collect answered at once and ended it as cancelled (0 logs by then, so whether a dig in progress stops
  was not seen; the fake-bot test covers it). Collecting is slow or empty where the logs are high up or hard to
  reach, and repeating the order starts the count again. Stopping the Python process removed the bot.
- Not yet seen in game with the new plugin: "ตามมา" (it passed with the trial script), the server closing, an owner
  out of sight.
- **Step 4 built:** a "Minecraft" page (`fairy/minecraft_page.py`, sidebar tools group): the plugin switch (off by
  default), player name and port, join, leave, stop, and its own chat that also shows game chat as plain text. Switch
  off, leave and closing Fairy take the bot out. An online model is never given game chat (known phrases only; no
  consent screen). The page's chat is not saved. 10 controlled page tests with a fake plugin; offscreen pictures in
  dark and light at 1366 and 900 wide were looked at. **Not tried by hand in the running app or with the real
  server.**
- Next acceptance task: in the running app, with the server open: join, order from the page and from game chat, stop
  while a log is being dug, leave, join again, then close Fairy and see the bot leave. Then step 5 (design screen
  mode) only after the real screen-control and emergency-stop tests pass.

## Minecraft bot works towards a goal: autonomy phase 1 (2026-11-29, Claude Code)

- Approved design: `docs/superpowers/specs/2026-11-29-minecraft-autonomy-design.md` (recipes decide; a model helps
  only when stuck, which is phase 2 and not built).
- Built: `plugins/minecraft/planner.js`; goals crafting table, wooden and stone pickaxe; "ตรงนี้บ้าน" (32-block radius
  where nothing is dug or placed, saved by Fairy, one home for all worlds); stone only after a home is set; stops at
  health 10 or less and walks to the owner if seen. Ruling: the recipes are written in the planner, not yet read from
  the game data. 44 node tests, 31 Python tests for the plugin and page.
- Found live and fixed: collecting wasted its time on unreachable logs (paths are now asked first, each try is
  limited); several crafts in a row broke the library's inventory on 26.1.2 (one at a time, then pause).
- Live: a probe chain made planks, sticks, a table, placed it and made a wooden pickaxe, confirmed by rejoining. The
  new goal then ran planks, table, placing and wooden pickaxe, and stopped while mining stone because a zombie
  attacked at night; the bot, with no way to defend itself, died. A second try had started with low health; that is
  now refused. **A stone pickaxe has not been made in game yet.**
- Full suite (68 files, run while step 4 was current): all passed except the two Minecraft files that were being
  edited during the run; those pass now.
- User's first app run: joined from the page, "ทำพลั่วหิน" went silent for 2 m 44 s at wood. Traced live: high logs were
  dug and their drops fell out of the pickup range, and without digging 253 of 254 path questions found no way.
- Fixed: logs that land close by first; drops searched well below; at the user's request, **with a home set the bot
  may dig natural ground and place filler blocks to get through** (every command, outside the 32-block radius, never
  straight down; without a home nothing changes). New `movements.js`. 50 node and 31 Python tests pass.
- **Passed live after the fix** (probe client on the real server, home set far away, peaceful, day): 4 logs in 110 s
  from the spot that had given 0; then "stone pickaxe" in 21 s (it already held 20 logs), confirmed by rejoining.
  Not yet from an empty inventory, and not yet ordered by the user in the app.
- Risk: anything built from natural blocks (dirt, stone walls) outside the radius can be dug through. The recipes
  keep cobblestone and wood out of the filler.
- **Passed in the app with the user:** after `/clear Fairy`, "ทำพลั่วหิน" went from an empty inventory to a stone
  pickaxe in 35 s, reporting each step (home saved earlier, peaceful, day). Two tries 24 s before had failed at once
  with "no reachable tree": the bot stood inside the home radius, where nothing may be dug. Fixed with a reason of
  its own, `in_home`, that tells the owner to lead it away (controlled tests only). "ตามมา" arrived in 6 s.
- Not yet seen in game: stop in the middle of a goal, following across a gap or wall, mobs.
- Next acceptance task: from the app: "ตรงนี้บ้าน", then "ทำพลั่วหิน" away from home, stop in the middle and order
  again; also "ตามมา" across a gap or wall.

- **Getting stuck on small blocks (user report):** the path finder takes bamboo and pointed dripstone for whole
  blocks (read from the block data; not reproduced in game). They are now never stood on and are broken where
  digging is allowed. At the user's choice, **fences and half slabs may also be broken outside the home radius**
  (not stairs, walls, gates or double slabs). 53 node tests pass; not tried in game.
- **Building itself up:** with a home set the path finder already stacks filler blocks; a probe on the real server
  dug 8 dirt and climbed from y 65 to 71 using 5. It carried none otherwise, so "ตามมา" and "มาหา" now fetch dirt
  first when the owner is 2 or more blocks higher (at most every 30 s). The fetching has controlled tests only.
- In game with the user (11:24-11:26): after rejoining, "มาหา" fetched 9 dirt and arrived in 47 s; a second "มาหา"
  fetched 3 and ended 3.1 blocks away, reported as not there. "come" now counts 4 or less as arrived, like "follow". The app had not been restarted,
  so the fetching was announced as digging stone.
- Asked for next, not built: progress per log; AI help when stuck (phase 2); chests; furnace, iron and a survival
  kit that keeps tools, food and torches made; caves and other ores (needs fighting or fleeing first); calling the
  bot from out of sight.

## Minecraft bot looks after itself (2026-11-29, Claude Code)

- New order chosen by the user: survival, then crafting any recipe and furnaces, then the AI brain, then caves.
- `plugins/minecraft/survival.js` with a one-second beat in the plugin: eats safe food when hungry or hurt (never
  rotten or harmful food, golden apples or golden carrots), puts on better armour, and when a hostile creature is
  within 8 blocks ends its work and retreats to the owner (or away). No fighting. Following and coming are not broken
  off. While walking or digging it does not eat, except between blocks when starving.
- 68 node and 34 Python tests pass. In game (2026-11-29, 11:34-11:36) the user reports seeing the bot eat and wear
  armour; the server log shows the items and the hunger effect being given but records neither action. Fleeing from a
  monster has not been tried.
- Next acceptance task: after rejoining, `/give Fairy bread 5`, `/give Fairy iron_helmet`, `/effect give Fairy
  hunger 30 200`, then see it eat and wear it; with difficulty normal, bring a zombie near during "เก็บไม้".

## Minecraft: any recipe, and the furnace (2026-11-29, Claude Code)

- `planner.js` now reads the game's recipes for 26.1; smelting (11 results) and what can be gathered (logs, stone,
  dirt, sand, coal, copper and iron ore) are written lists. Anything with no way to get it is named and nothing is
  started. `tasks.js` mines by source block with a strong enough pickaxe, places a furnace, smelts, leaves a furnace
  with somebody's things alone, and takes back what an interrupted smelt of its own left. Fairy knows about 50 Thai
  item names and counts ("ทำคบไฟ 8 อัน"); the model may name other item ids. "พลั่ว" stays the pickaxe; the shovel
  is "เสียม". 75 node and 36 Python tests pass.
- Live with test bots on the real server: **charcoal done** in 65 s (mined 8 cobblestone, made and placed a furnace,
  smelted). Iron pickaxe: made a stone pickaxe, mined 3 raw iron, started smelting, then stopped for a monster;
  night with normal difficulty then ended every further try. **No iron pickaxe has been made in game**, and the
  take-back of furnace contents has controlled tests only.
- Not covered: items needing sources the bot cannot fetch (diamonds, wool, wheat, leather); mobs while working.
- User report (11:48): "ทำพลั่วเหล็ก" made the bot say it had a stone pickaxe. The app had been running since 10:44,
  so the old Python knew three goals and the model picked the nearest one. The current parser reads the phrase as an
  iron pickaxe (also without the "ล"). A restart is needed; not retried in game.
- **From the app with the user (11:57-12:01, peaceful):** "ทำพลั่วเหล็ก" mined 3 iron ore (about 3 minutes), then
  stopped at a furnace that already had things in it (probably left by the test bot's interrupted run). At 12:00:57
  the bot received iron ingots, apparently with the user's help, and a second order made the **iron pickaxe** in 3 s.
  So the whole chain has not yet run unaided. Fixed since: a furnace holding
  others' things is remembered and skipped, and the bot makes its own (76 node tests; not yet seen in game).
- Next acceptance task: by day (or peaceful), from the app after restarting: "ทำถ่านไม้", "ทำดาบหิน", "ทำพลั่วเหล็ก".

## Minecraft abilities, batch 1: progress, handing over, chests (2026-11-29, Claude Code)

- The user asked for every ability in the list; plan and batches in `docs/superpowers/plans/2026-11-29-minecraft-hands.md`.
- Built: "ได้ไม้ 1/3" while gathering (at most every 5 s, always the last); "ส่ง.../เอา...มา" throws items at the
  owner's feet; "ดูกล่อง" lists the nearest chest or barrel; "หยิบ...(จากกล่อง)" takes from it. Taking happens only
  from the owner's own phrase: the model cannot choose it. 87 node and 39 Python tests pass.
- Live on the real server with test bots: chest look and take **passed** (8 listed, 2 taken, 6 left), after fixing a
  wrong "short" result and a possible over-take (the inventory only updates when the chest closes).
- **Handing over is not proven.** Aimed at eye height the items flew past; aimed at the feet a probe on flat ground
  received them twice. Through the full command the giver lost the items (confirmed by the server) but the receiving
  test bot did not get them in three tries beside the chest; the user was in the game and may have picked them up.
  Also changed since: one throw per item kind, and a pause before throwing; those two have controlled tests only.
- **Passed in the app with the user (12:29-12:30):** "ดูกล่อง" listed 20 dirt, "หยิบดิน 2 ก้อน" took 2, and
  "ส่งดินให้ฉัน" handed over all 8 held; the user confirms receiving them all.
- Next: batch 2 (AI brain: orders with several steps, help when stuck).

## Minecraft AI brain, batch 2 (2026-11-29, Claude Code)

- `fairy/minecraft_brain.py`. Orders joined by "แล้ว", "จากนั้น" and the like run in order (at most 5), each part read
  on its own; "แล้วเอามาให้" refers to what the step before made; one part not understood means none is done; the
  understood steps are said first; a failed step ends the list. When a goal or a collect is stuck for a reason that
  moving or retrying may solve, the local model picks among exploring four ways (`explore`, new plugin command),
  retrying, or asking: at most 5 times, never the same choice twice. Danger, health, no home, a taken furnace and
  unobtainable items always go to the owner. The model cannot take from chests or move the home.
- 56 Python tests (3 Minecraft files) and 88 node tests pass.
- Live, gemma-4-e2b-it: 8 new multi-step sentences, 7 correct (the miss repeated "status"), 0.6-2 s. On the 10
  sentences used while adjusting the prompt, 4 matched exactly; real errors there: one of two items dropped
  ("ขวานเหล็กกับพลั่วหิน"), "อยากได้คบไฟ" read as give, an invalid item id, "bed". Advice on 6 stuck situations
  stayed within the options. `explore` walked 29 and 30 blocks on the server. **The whole help loop has not run in
  game.**
- **Two-step order passed in game (12:42):** "ทำดาบหินแล้วเอามาให้ฉัน" said the two steps, made the sword and handed it
  over. Earlier tries failed only because the app was still the one started before the change.
- In game (12:42-12:43) two-step orders ran five times. "ทำประตูและเอาให้ฉัน" failed: "และ" did not split, the door had
  no Thai name, and the craft failed with mixed wood; the help step ran and the model chose to ask the owner.
- Fixed: "และ" joins steps; wooden doors, fences, gates, stairs and boats are one thing whatever the wood, made from
  one kind (more of it is fetched when the planks are mixed). 91 node and 57 Python tests pass. A door was made live
  by a test bot in 30 s; the app has not been retried.
- **Passed in the app with the user (12:49):** "ทำประตูและเอาให้ฉัน" said the two steps, made the wooden door and
  handed over three in 4 s.
- Batch 2 weak points fixed: "A กับ B" is two items; "อยากได้", "ขอ" and "ไปหา" mean making or getting; "หลอมเป็นแท่ง"
  follows fetched ore; item names the model gets wrong are put right; the question to the owner says what is wrong.
  Live with gemma-4-e2b-it after these changes: earlier 10 sentences 7 match (was 4), the second set 8 of 8 (was 7),
  6 fresh ones 5 before "ไปหา" was added. Spoken numbers before a counting word are now read too; after that the first set matches 8 of 10 (the two left:
  a bed order with "มานอนกัน", and small talk read as a status question). The other sets were measured before the
  spoken-number change. 62 Python and 91 node tests pass; not retried in the app.
- Next acceptance task: a goal stuck far from trees, to see the bot explore in game.

## Minecraft: death, pockets, spots; and why it got stuck (2026-11-29, Claude Code)

- Built: "มีอะไรในตัว"; spots ("ตรงนี้เหมือง", "ไปเหมือง", "กลับบ้าน", "มีจุดไหนบ้าง"; saved by Fairy; the model may
  go to one, never name one); a death is told with place and loss, and after respawn the bot goes back once for its
  things ("หยุด" cancels; "เก็บของคืน"); a walk that stops getting closer is given up after 60 s; put back by the
  server 20 times in 10 s without moving, the bot leaves and joins again (at most once a minute). 102 node and 71
  Python tests pass. Live: the inventory list works. Death, recovery, rejoin and spots are not tried in game.
- **Cause of a repeatable stuck spot:** `server.properties` has the default `spawn-protection=16`. The server ignores
  digging by non-operators near the world spawn while the library marks the block as gone, so the bot walks into a
  block it cannot see. Read from the property and a dig the server did not apply (`ack`, then still solid on rejoin).
  Not changed: it is the user's server setting.
- In the app (13:18-13:21): "ตรงนี้เหมือง" and "ไปเหมือง" worked (arrived in 7 s); a death was told with its place
  and 12 kinds of item; recovery got nothing 3 s later (the cause is not known: the user was in creative mode and the
  death was by command). Not understood then and fixed: coordinates ("ไป -526 65 540" or the numbers alone), "ไปเก็บของ",
  bamboo ("ไผ่", now gatherable when asked for); long item lists are shortened; recovery looks twice. 104 node and 77
  Python tests pass.
- **In the app after the restart (13:26-13:27):** the first "ไป -526 65 540", 9 s after joining at the spawn, failed
  at once (46 blocks away); "ไปเหมือง" then arrived in 14 s, and the same coordinates answered "arrived" (the two
  spots are within 4 blocks). "ขอไผ่ 10" gathered 10 in 16 s; "เอาไผ่มาให้ฉัน" handed over all 13 held.
- Open: why a walk fails at once right after joining (unloaded chunks and spawn protection are guesses); dying and
  recovery not retried; `spawn-protection=0` awaits the user's yes.

## Minecraft orders from Fairy's chat and the Island (2026-11-29, Claude Code)

- A message starting with "เกม" or "mc" (a word of its own) goes to the bot: no model and no other tool. Replies come
  back as messages in that chat and as a short notice on the Island, until the next order typed in the game or on the
  Minecraft page. Those messages are saved with their own status (`local_game`) and never given to the chat model.
  Without a bot in the game it says to join first. 6 controlled tests with a fake plugin; **not tried in the running
  app.**
- **Passed with the user (13:38-13:39):** "เกม ตามมา" and "mc มีอะไรในตัว" reached the bot; the replies appeared as
  game messages in the same chat (read from the saved messages) and in the server chat, and a later progress line was
  passed on too. Which of the two was typed on the Island, and how the Island showed the replies, was not observed.
- The user confirms the replies on the Island read well.

## Fairy team, step 1: planner, doer, checker for coding (2026-11-29, Claude Code)

- `fairy/team.py` (no screen, not reachable from the app): the plan is shown for approval, the doer is `CodeAgent`
  with the new `ask_tests`, the project's tests decide, a model alone never gives "passed", 3 attempts a step, 40
  model calls a task. `python -m fairy.evals --team` runs the same cases and judge. Controlled tests: team, coder,
  evals, evalgen, code tools, deck, bench page (134) and code page (46) pass; ruff clean.
- Live, gemma-4-e2b-it, 6 cases x 3 rounds: single agent 13/18 in 835 s. Team 12/18 in 1372 s, with 2 runs doing
  nothing because the planner answered an empty plan; after changing the planner prompt, 16/18 in 1357 s. Code-change
  cases 13/15 single and 14/15 team; the difference is mostly the read-only "explain" case (0/3, 2/3). In 36 team
  runs, none that the team called "passed" failed the judge. No case was cheated. One run in each team set stopped
  on an empty model reply.
- Limits: the prompt was changed after seeing these same six cases and the single runs were not repeated, so this is
  not a clear gain; the team took about 1.6 times as long. Gate not met: no screen, per-role models or web pipeline.
- Next acceptance task: 10-20 new coding cases the prompts were not tuned on, single and team, 3 rounds.

## Full test run and live checks (2026-11-28, Claude Code)

- 64 test files, each in its own process: 1100 tests, 10 skipped. One failure,
  `test_island_press_squish_hover_glow_and_reduced_motion` (the Island's motion timer still running at the last
  assertion) while a local model was also running; it passed 5 times alone and in a rerun of `test_desktop`
  (131 tests, 3 skipped). Cause not proven; nothing changed. `ruff check` and `ruff format --check` pass.
- Live, gemma-4-e2b-it (now the saved LM Studio model), made-up inputs: screen-control classifier 14/15, web
  classifier 8/10; coding mode fixed a function in a temporary folder (21 s, asked before editing, then said its
  test run failed: the folder has no tests); search and answer (Normal 18 s, Deep 37 s, facts not independently
  checked); 4-slide deck 3 times (129, 86, 89 s), one run could not write slide 3 and left its headings.
- "Check the tools" on a copy of the saved settings: hand detection model not downloaded; coding folder missing;
  screen OCR only en-US; speech uses Whisper (no Qwen3-ASR at D:/FAIRY). Camera and microphone listed, not opened.
- Not exercised: real screen control and the physical-input interrupt, microphone and wake word, camera and hand
  control, cloud providers, the UI by hand.

## Saying a name to remember, and likes that were not learned (2026-11-28, Claude Code)

- `memory.REMEMBER` now takes "ช่วยจำชื่อฉันด้วย ฉันชื่อ…" (the name must follow, so "จำชื่อฉันได้ไหม" stays a question).
- Cause of unlearned likes: learning runs with thinking off, and gemma-4-e2b-it then often answers an empty list.
  Added one line to `LEARN_SYSTEM`. Sentences in no prompt, thinking off: 5/10 to 7/10 learned, 0/6 false both,
  about 1 s each (a first set: 6/10 to 8/10). Thinking "minimal" learned 9/10 on the first set but took 16 s each, so
  it is not used. "ผมชอบกาแฟดำมาก" still gives nothing with thinking off.
- Tests: memory, memory use, memory brain, tolerant and routing (73) and the desktop memory tests (5) pass; ruff clean
  on the changed Python files. Full suite not run. Not tried by hand in the running app.

## Live checks with LM Studio, better yes/no prompts (2026-11-28, Claude Code)

- With gemma-4-e2b-it in LM Studio, made-up inputs: web search then answer (Normal 22 s, Deep 29 s; gold price and a
  release date answered from today's sources, one number in the gold answer garbled); coding mode fixed a wrong
  function in a temporary folder (25 s, asked before editing); a 4-slide deck with web research (120 s).
- Changed: examples added to the screen-control and the "needs the web" prompts; `test_control_awareness` passes again.
  Measured on made-up sentences that are not in either prompt, old prompt to new, same result in 3 rounds: screen
  control 26/28 to 26/28 (chat taken as a command 1/18 to 2/18, neither sentence reaches this classifier in the app;
  commands missed 1/10 to 0/10); factual questions sent to the web 0/6 to 2/6, ordinary questions kept local 6/6 both.
  Not measured: a chat follow-up such as "ต่อเลย กำลังสนุก" right after a screen task, which would reach the classifier.
- Observed, not changed: the coding mode runs test commands (`python -m unittest`, `pytest`, `npm test` ...) without
  asking, by design (`code_tools.SAFE_COMMANDS`), so code the model just edited runs. The saved chat model
  `prism-ml/bonsai-27b` is not on the LM Studio server.
- Still not exercised: real screen control, microphone and wake word, camera and hand control, cloud providers.

## "Check the tools" window (2026-11-28, Claude Code)

- Sidebar, system group: `fairy/tool_check.py`. Eleven read-only checks (configured chat model against the server's
  list, screen control and Windows-MCP, microphone, speech to text, Thai voice, camera list, hand model, web search,
  slides/PDF, screen translation, coding folder), problems first, each with what to do. It opens no camera or
  microphone, controls nothing and sends no message to a model.
- Verified: `tests/test_tool_check.py`, nav, desktop and layout suites, a picture of the window, and the checks run on
  this PC with a copy of the settings: LM Studio unreachable (closed), the saved coding folder is gone, speech falls back
  to Whisper (no Qwen3-ASR at D:/FAIRY), screen reading has only en-US, no search key.
- Limit: "ใช้ได้" means installed and reachable, not that the tool was exercised. Not looked at in the running app.

## Web search: more questions searched, more and better sources (2026-11-28, Claude Code)

- Found: of 16 made-up questions that need current facts, Auto searched 2, left 8 to the model's yes/no and skipped 6.
  The model received the first 2,100 characters of two pages, often menus; undated or old articles could come first.
  No search API key is saved, so only the keyless engines run.
- Changed: wider "answer moves with time" words (`research.FRESH`/`RECENT`); Normal reads 3 sources and Deep 5 (Deep
  allows at least 25 s); the passages matching the question are picked from up to 12,000 characters of a page; fresh
  results are ordered newest/official first; the answer prefers the newest date; with more than 3 sources the answer
  may be about 250 words.
- Measured: 15 of 16 now searched (one still asks the model), 0 of 9 chat messages searched; live keyless searches on
  public questions returned 2-3 sources (Deep 5) in 3-15 s. Verified: new `tests/test_search_depth.py`, research,
  channels, routing, desktop, agent persistence and core suites.
- NOT verified: the model's answers from the new evidence (LM Studio was closed), keyed engines. Still weak: keyless
  results can include old or unrelated pages (a 2023 article and an app-download page for the prime minister question).

## Memory checked with a small model (2026-11-28, Claude Code)

- The user's database held no memory at all (10 messages), though memory is on.
- Found with made-up facts: 5 of 12 ordinary "remember" phrasings were not recognised (the model then only seems to
  agree), "จำว่า…" saved a broken text, "จำว่าไว้ยังไง" was saved; "ฉันชื่อต้น" was too short to learn from; learning
  took 16-21 s of thinking per message; gemma-4-e2b often said it did not know a fact that was in its instructions.
- Changed: wider remember phrasings with a question guard; learn from 8 characters; learning asks LM Studio not to
  think and the learning prompt has examples; the memory block tells the model to answer from it; for a local model the
  memories sharing words with the question are repeated right after it.
- Measured after (gemma-4-e2b-it, same probes): 11/12 phrasings saved, 0/5 false saves; learning about 0.7-1.7 s
  (one 63 s outlier) and 5/6 sentences learned ("ผมชอบกาแฟดำมาก" still gives nothing); 4/5 questions answered from
  memory. "ฉันชื่ออะไร" fails in the model but the app answers it from memory itself (tested).
- Not verified: cloud models, the real app by hand. "ช่วยจำชื่อฉันด้วย ฉันชื่อ…" is still not a command.

## "Continue" forgets the chat (2026-11-28, Claude Code)

- Cause in `core.chat_context` (both local and cloud): a reply that was stopped or failed (for example cut off by a
  length limit) was left out of the history, and a last reply longer than the 12,000-character budget emptied the whole
  history. Now the very last unfinished reply is kept and marked as cut off, and an over-long last reply keeps its end
  with its question. Older unfinished replies are still left out.
- Verified: two new tests that failed before, core, desktop, providers, routing, asking, memory, tolerant, voice,
  command language, home and project suites; a made-up stopped reply continued against LM Studio.
- Not changed, can also look like forgetting: turns after a screen-control request are not sent to the chat model; only
  the last 30 messages / 12,000 characters go; a new chat starts empty; a short "ทำต่อ" right after a screen-control
  request is treated as continuing that job.

## Glass finishes reworked, with "off" (2026-11-28, Claude Code)

- The user said both finishes looked foggy and asked for an off choice. `Palette.finish` ("clear", "frosted", "off";
  preference `glass_style`) replaces the `frosted` flag mentioned below: clear glass now has almost no white veil and no
  shadow inside it (bright rim only), frosted is a solid tint of the theme instead of a white veil, and off is plain
  solid cards with no gloss (Island included). Verified: liquid, desktop, vision, code, bench, teach, layout and island
  play suites, pictures of the three in the dark theme. Light theme and the running app not looked at.

## Thinking level for chat (2026-11-28, Claude Code)

- Measured on LM Studio (gemma-4-e2b-it, made-up questions): by default the model thinks 280-340 tokens before the
  first visible word (8.6-10 s); with `reasoning_effort: none` it is 0.3-0.8 s and the whole answer 7-9 s instead of
  16-18 s. The Fairy persona prompt (about 1,260 tokens) costs under 1 s. Routing questions limited to a few tokens got
  no answer while thinking.
- Change: a "คิด: …" menu beside the microphone (preference `think_effort`: automatic, off, low, medium, high, extra
  high). Automatic = no thinking on LM Studio, the model's own way on cloud providers. Routing questions on LM Studio
  never think; code and screen control are not touched; Claude and Ollama are not sent the option; a server that
  refuses it is asked again without it.
- Verified: `tests/test_quick_replies.py`, liquid, providers, desktop, layout, routing, agent and vision suites; the
  app's own provider code against the running LM Studio (first word 9.8 s thinking, 0.3 s without). With this gemma
  model, low to extra high produced about the same amount of thinking, so only off and on differ. NOT verified: answer
  quality with thinking off, any cloud provider. Seen: a "gold price today" routing question answered LOCAL.

## Liquid glass prototype (2026-11-28, Claude Code) — waiting for the user's approval

- `fairy/liquid.py`: glass card painting (own QPainter work, no library), a press squash and ripple on the dashboard
  cards, and a water drop behind the open sidebar entry that stretches towards the next one; stronger colour pools in the
  window backdrop; glass chips, composer and hero rim. All motion follows the app's springs and reduced motion.
- Verified: `tests/test_liquid.py`, nav, teach, layout and mascot tests, the desktop suite (its two old assertions
  updated for the new nav entry and the Home settings section), offscreen pictures of Home at 1366x768 in both themes.
  NOT verified: how it moves in the running app, CPU use, 150 % scaling.
- Known failing before this change: `test_control_awareness` (the screen-intent prompt no longer has the phrase it checks).
- Fairy Island (same day, asked for by the user): the pill is painted as a glass drop (`liquid.paint_drop_glass`:
  top gloss, accent light pooled below, a thin wet rim, a little see-through; Eco stays solid) and its press spring
  wobbles more. Behaviour unchanged; desktop (131), liquid, island play and sound tests pass; pictures only, not seen
  moving.
- Clear and frosted glass on every page (user: "add a frosted mode, less colour, the glass does not look clear"):
  `Palette.frosted`, `appearance.glass`/`glass_edge` (neutral white, no accent in the body) used by the shared style
  sheet and the Vision, Code, Bench and teach pages; weaker colour pools behind; Settings > appearance > ผิวกระจก
  (`glass_style`, default clear). Verified: liquid, desktop, vision, code, bench, teach, nav, layout, mascot, island,
  charts and memory-map suites; pictures of both finishes. Not seen in the running app. Not restyled: the Memory and
  Usage pages' own painted charts, dialogs' backgrounds, drop-down popups and menus (kept solid for reading).

## "What Fairy is told" map (2026-11-28, Claude Code)

- A new read-only page (sidebar, main group): `fairy/teach_page.py`. Boxes joined by curves follow a message through
  taught words, tool routing, persona, memories, screen-control rules, permissions, model and answer; a click shows the
  real text or setting behind the box (aliases, `routing` order, `Persona.instructions()`, memories, `agent.SYSTEM`,
  permission preferences, model without any key). No editing, and no model is asked.
- Verified: `tests/test_teach_page.py`, `tests/test_nav_order.py` (updated for the new entry), ruff, and offscreen
  pictures at 1366x768 in both themes. Not looked at in the running app. The map is a fixed summary: it does not show
  the live path of a message, and prompts of other tools (coding, deck, research) are not in it.

## Taught Thai commands and local vocabulary (2026-11-24)

The existing taught phrases now share a resolver in chat, Island and voice. Whole-phrase shortcuts can reach existing app, camera, home status, project and hand routes. Courtesy words and extra spacing in Thai transcriptions are handled locally, with ambiguous matches left as written. App and site aliases apply to the destination only, so text dictated into an app and search queries remain verbatim. Permissions and the user's saved message are preserved. Ordinary local-model chat sends at most three matching definitions without sharing the glossary with online model providers. The desktop intent classifier has a shorter prompt and routes to control only on its complete label.

On the local Gemma 4 E2B, four controlled desktop-intent examples were correct before and after the prompt edit. In a separate Thai case, the model answered “ไม่ทราบ” before receiving the saved nickname definition and “Notepad” with the glossary. The sample checks recall and routing while using the existing model weights.

The targeted Windows run completed 97 cases with three configured skips and three additional Qt desktop regressions passed. Ruff lint and formatting passed. Rendered the updated taught-words card at 1366×768 and 1920×1080 with 100% and 125% Qt scaling and inspected the compact result. Full discovery exceeded the 55-second test limit without a whole-suite result.

Next, compare two local models on a fixed set of Thai and mixed-language transcripts covering known commands, quoted instructions, follow-ups and unfamiliar vocabulary. Collect user-approved corrected transcripts before any weight training.

## Smart home readings and conversation confirmations (2026-11-24)

Home Assistant settings let the user opt in and select one temperature sensor and one desk light. Fairy reads the requested entity on demand through the normal cancellable worker and shows the result in chat and Island without a chat model. The token is scoped to the configured origin in Windows Credential Manager. Home results stay out of model context, and the client blocks redirects and system proxies. The first milestone provides read access.

Brief Thai and English answers attach to the latest eligible question in the selected chat. The model sees that question and the preceding user request after an ordinary chat is reopened. An active screen confirmation can continue with a typed or voice-transcribed “ใช่” through the existing desktop permissions. A matching “ไม่” ends that action, and switching chats clears pending actions.

Verified an actual loopback HTTP session against the Home Assistant API shape, both read types, Windows Credential Manager, and saved chat context and active-task yes/no behavior with controlled data. The targeted run completed 70 cases with three configured skips, and three separate Qt desktop regressions passed. Rendered the Thai settings panel at 1366×768 and 1920×1080 at 100% and 125% Qt scaling and inspected the screenshot. Ruff lint and formatting passed. Full discovery exceeded the 55-second test limit and did not produce a whole-suite result.

Next, verify both device reads and the unavailable case against a physical Home Assistant installation, then run a spoken yes/no confirmation using the physical microphone before designing the first light-control command.

## Project checks and window-scoped voice (2026-11-24)

The first cross-tool workflow can open the coding workspace in Explorer, read the installed package version from its selected Windows `.venv`, and compare it with the official PyPI release. Island shows progress and can stop the check or dismiss the pending save. The report includes a source link. Project memory keeps the last confirmed report and one editable open-task note per workspace. The Thai follow-up “เช็กอีกที” repeats the preceding check in the same chat and workspace. Online lookup sends just the approved package name to PyPI.

Spoken questions about the screen can use a single chosen Windows window. Continuous voice retains that window and up to four recent exchanges for related follow-ups. Push-to-talk can interrupt a running voice request. Windows paints the authorized window into a private bitmap in a time-limited helper. If the window cannot render, Fairy reports the failure. Cloud use asks before sending window contents and context.

Web verification now gives official sources, package releases and valid publication dates priority when ranking available results. A live check read PySide6-Essentials 6.11.3 in this checkout and retrieved the 6.12.0 release page from PyPI. Two overlapping fixture windows in a second Windows process verified that only the selected pixels were returned and that a mismatched process ID was rejected. Checked the save and window-picker dialogs at 1366×768 and 1920×1080 at 100% and 125% Qt scaling and inspected the rendered Thai UI.

The targeted Windows run completed 131 tests with three configured skips. Five separate Qt desktop regressions passed, along with Ruff lint and formatting. The repository-wide discovery run did not finish and was stopped after its existing delayed camera-page callbacks reported closed test storage.

Next, run the voice scenario with a physical microphone, a vision-capable model and a second window covering the chosen target. Verify that the follow-up keeps the selected window across two turns and try a push-to-talk interruption. Then extend the checked workflow to verify the Explorer window and read version-specific release notes, and measure web result quality on Thai and mixed-language questions.

## Island tool header layout (2026-11-24)

Reproduced the model button covering the lower edge of both hand controls at 90% Island size. The expanded header now sizes a single model button and the status to their own column, then lays out the switches together beside the mic. The listening and work animations share the right-hand mic slot and the existing pointer target. Clicking empty strip padding keeps the Island open. The keyboard follows the order on screen, with Escape to collapse. The base expanded height stays 112 logical pixels.

Checked 48 rendered Qt configurations with a synthetic profile and hand state, covering 1366×768 and 1920×1080, 100%, 125% and 150% Qt scaling, both themes, two Island sizes and idle and activity states. Inspected light and dark screenshots. All checked buttons were visible and hit their own target. The 36 Island and hand-service tests and six mascot and sound tests passed, along with Ruff lint and formatting. Physical mixed-DPI movement remains to be tested.

Next, move the app between physical monitors at different scaling and check the model link, hand pause and resume, and push-to-talk on the Island. The assistant roadmap also records the three priorities for cross-app workflows, voice with screen context, and project memory with better web research.

## Live hand diagnostics (2026-11-24)

Fairy Vision has a live hand inspection control beside the camera controls. It reuses the selected hand and MediaPipe landmarks from the existing controller. The readout shows normalized thumb gaps for all four fingers, the estimated palm plane angle when 3D points are present, hand lean in the preview, the current gesture state and latest action, and the number of tracking gaps that lasted at least 350 ms. Missing and stale frames clear the measurements without collapsing the panel. The panel refreshes at most about eight times per second, with no extra detector or dependency.

Live inspection and guided practice temporarily route actions through a simulated mouse. A real held button is released before the switch, the rehearsal emits no physical mouse actions, and stopping leaves control off. The saved control settings are preserved. Live readings stay in memory and the guided test retains its existing summary format.

Verified 164 hand diagnostics, controller, service and Vision tests on Windows. The Vision suite passed while emitting existing delayed camera-page callbacks against closed test storage. Ruff lint and formatting passed. Inspected the rendered dark page at 1366×768 and 1920×1080 at 100% and 125% scale using a controlled frame and hand landmarks. Reduced the stacked preview height while inspecting so the complete readout remained visible at 1366×768 and 125%. No new physical webcam gesture or independent depth sensor was tested.

Next, open Fairy Vision on the physical webcam, start live inspection, and rehearse angled index pinches, ring-finger right-click and fist drag, with and without briefly covering the hand. Record unintended actions and loss counts at 15 fps and 30 fps before changing recognition thresholds.

## Portable Windows development launcher (2026-11-24)

`Start Fairy.cmd` runs the bootstrap in `tools/start_fairy.ps1` relative to the checkout. It finds a compatible 64-bit Python, creates a local `.venv`, and installs the checkout in editable mode. It can offer a per-user Python 3.12 installation through WinGet. An incompatible or moved `.venv` is retained as `.venv.previous-*`. The bootstrap serializes setup per checkout and checks that the real Qt entry point imports after installing. `-Check` runs the setup and validates imports without opening Fairy. NumPy is now declared because the existing screen translation overlay imports it during startup.

On Windows x64 with Python 3.12, installed the actual project and its base dependencies in a scratch directory with Thai characters, spaces and brackets. A separate copy with the old environment's launcher files and configuration preserved the old environment, rebuilt it and passed `-Check` twice. The regular launcher opened the real Fairy window offscreen with an isolated database in the relocated checkout, and `pip check` passed in that new environment. Verified 89 launcher and desktop controller tests plus one Qt setup and chat test. Ruff lint and formatting passed. The existing development environment still reports MediaPipe's OpenCV-contrib requirement because its documented setup deliberately uses headless OpenCV. The WinGet install path and a second physical machine remain unverified.

Next, copy the source to a clean Windows x64 machine with no Python and run `Start Fairy.cmd` through the optional WinGet setup. Check first and second launch, and verify that an edit in the copied checkout appears after restart. Follow the README when enabling machine-local models, voice or desktop control.

## Adaptive desktop action timing (2026-11-24)

The desktop agent reads the UI immediately after a successful input and proceeds when it sees a changed, ready screen. When the tree looks unchanged, it rechecks with increasing intervals during a 0.9-second grace period (1.5 seconds after opening a URL). If the snapshot exposes an explicit loading title, status or busy marker, the agent waits and rechecks for up to four seconds from the first busy result, plus the time for the current snapshot to return. A fresh snapshot that shows loading also prevents a stale named click from firing. The optional AI pointer preview before input is 65 ms instead of 350 ms.

The same five scripted synthetic tasks took 6.36 seconds before and 0.93 seconds after. A run with local Gemma 3 4B took 7.48 seconds after the change. Both after runs passed 5/5 with zero wrong or repeated inputs. The scripted figures isolate controller timing. The live-model run still uses a synthetic screen. Real application latency depends on Windows-MCP snapshot time and on the state exposed by the application.

Verified 86 desktop agent, persistence, desktop control and evaluation tests on Windows. Regression coverage includes immediate changes, transient and persistent loading, Thai status text, a stale target that becomes busy and cancellation during verification. Ruff lint and formatting passed. Real-app multi-step timing and physical cursor testing remain to be done.

Three focused Windows UI tests also passed, covering live steps and the stop shortcut on Fairy Island, status events from the agent, and routing free-form screen requests. Full discovery was stopped while camera tests were progressing slowly. The partial run emitted storage teardown traces from camera callbacks.

Next, restart Fairy and measure a reversible real-app navigation task with fast and slow screens. Count clicks, record snapshot and model times separately, and confirm the stop shortcut while a screen is loading. Then run held-out fixtures with at least two available local models.

## Desktop control evaluation and targeted training examples (2026-11-24)

`python -m fairy.desktop_evals` runs five contained desktop cases through the real desktop controller against a synthetic UI tree. It checks the fixture result and counts wrong or repeated inputs, model turns, and time. The optional `--model` mode connects only to a loopback LM Studio endpoint. The fixture intercepts direct application and website launches, and no test uses the real mouse or keyboard.

The scripted controller baseline passed 3/5. It clicked a selected tab addressed by coordinates and sent the same text to an editor twice. The final scripted result passed 5/5 with zero wrong or repeated inputs. A first Gemma 3 4B run after those initial guard fixes passed 2/5 (about 44 s), with misses on an already-open tab, duplicate Details buttons, and an unsolicited Enter. After adding selected-tab recognition, exact button-and-row matching, and the typing-only Enter guard, Gemma 3 4B plus the controller passed 5/5 (about 11 s) with zero wrong or repeated inputs. Two cases were resolved without model calls. Results cover synthetic screens and prompt/controller behavior. Model weights were unchanged.

Verified 79 desktop agent, persistence, desktop control, and evaluation tests. Ruff lint and formatting passed. LM Studio loaded the already-installed Gemma model with a 180-second idle unload timer. No private desktop snapshots or real applications were used in the evaluation.

Next: add holdout fixtures that expose different UI-tree layouts and compare two available local models before considering a fine-tune dataset.

## Memory recall and local desktop learning (2026-11-24)

Explicit recall questions read saved facts locally, including selected hardware terms and names. When the question points back to an earlier topic, the current conversation supplies a short topic hint to retrieval. Device aliases and two-way lexical coverage improve ranking when memories exceed the context budget. The desktop agent now receives the same consent-gated memo context without treating it as authorization. Direct recall replies have a persistent local-memory status and stay out of cloud history with memory sharing off.

Desktop control classifies the task as search, text, navigation, or general. The local agent observes such outcomes as unchanged pages, blocked repeat clicks, stale targets and tool errors. It stores only a bounded counter per task and outcome, at most once per run, and brings the top relevant guidance into later runs. Collection and reuse honor the existing memory and automatic learning switches. This does not fine-tune model weights or run extra desktop actions in the background.

Verified 109 memory, desktop agent, persistence and desktop control tests, plus six focused Windows chat tests. Regressions cover direct recall through chat, no unauthorized cloud history, follow-up memory selection, and reusing desktop feedback across jobs and restarts. Ruff lint and formatting passed. Live model and desktop accuracy on the user's actual work remain unmeasured.

Next: restart Fairy, save a test preference, ask a recall question and a follow-up, then run two reversible local desktop tasks in the same family. Check that the second task receives the observed lesson and does not repeat the same click.

## Hand control resume, tilted gestures, and cursor response (2026-11-23)

The running app had palm-to-resume switched off. The Island enable button armed hand control in a paused state and a second press stopped it. With palm resume off, that second press now resumes explicitly, and pressing the hand button while running stops immediately. The camera page shows the resume instruction appropriate to the saved setting.

Gesture classification uses MediaPipe's existing 3D world landmarks for fingers and contact, retaining 2D camera coordinates for cursor aim and as the gesture fallback when world coordinates are unavailable. Hand analysis waits for the camera's newest frame without the former polling loop, timestamps it at capture, and ignores queued results from replaced workers. The cursor glide speeds up over larger distances and keeps the steadiness setting for fine motion.

Verified 93 hand-controller and service tests, 47 camera tests, and 29 vision tests including MediaPipe model loading. The standalone camera suite passed with existing storage teardown traces. Rendered the resume controls at 1366×768 and 1920×1080 with Qt scaling at 100% and 125%. In a synthetic test moving the target by 30% of the desktop at maximum steadiness, time for the output cursor to reach 90% of the move fell from 120 ms to 48 ms. This timing covers cursor glide only. Physical webcam accuracy and end-to-end latency remain unverified.

Next: restart from `Start Fairy.cmd`, press the hand button on the Island again if the controller is paused with the palm gesture off, and rehearse left and right tilts across both displays. Test at 15 fps and at 30 fps if supported by the webcam.

## Dual-monitor hand control (2026-11-23)

The hand controller's normalized position now maps to the full Windows extended desktop. WindowsMouse uses virtual desktop input and constrains points between staggered monitors to the nearest visible pixel. The click-through HUD moves to the current monitor and converts physical pixels using that monitor's Qt scale. A display layout change pauses control and releases a held button without remapping its old position.

Verified 90 hand-controller and service tests, including a staggered monitor on the left, mixed-DPI HUD coordinates, cross-monitor drag packets and monitor-disconnect release. On the connected dual 1920×1080 desktop, a native Windows movement probe reached (960, 540) and (2879, 540) as expected and restored the original cursor position. The HUD was captured on both monitors at 100% and 125% Qt scaling. No physical webcam gesture or drag was performed.

Next: restart from `Start Fairy.cmd`, enable hand control, and move and drag a disposable window across the monitor boundary with the webcam. Confirm the HUD follows and that disconnecting a display during a drag releases the button.

## Ring-finger right-click, fist drag, and desktop click verification (2026-11-23)

Fairy Vision offers thumb-to-ring right-click and fist drag as opt-in choices. Fist drag keeps the original cursor position when grabbing and maps later palm displacement to the cursor. It shares the existing loss timeout and release confirmation. While this mode is selected, fist-to-pause is suspended and its saved preference is kept.

The desktop agent now describes whether the visible UI changed after a click, blocks duplicate actual click targets on the same visible page, and skips an already selected tab if the snapshot marks it selected. It accepts matching visible evidence when the goal is already open, and resolves stale named targets against a fresh snapshot. These are prompt and runtime changes. No model was fine-tuned.

Verified 86 hand-controller and service tests and 69 desktop agent and control tests on Windows. The hand test includes simulated 15 fps right-click and fist grab/release through the mouse adapter. The native camera page was rendered and inspected at 1366×768 and 1920×1080 at 100% and 125% Qt scaling. Ruff lint and formatting passed. The new behavior still needs a physical webcam trial and a live model desktop trial.

Next: restart from `Start Fairy.cmd`, select ring-finger right-click and fist drag in Fairy Vision, try a 70% movement range, and rehearse on a disposable window. Then test a reversible navigation task while its target page is already open and confirm the desktop agent finishes without sending a click.

## Right-click with a bent middle finger (2026-11-23)

Right-click no longer requires the middle finger to stay straight. When the finger is bent, the controller looks for close thumb-to-middle contact that is distinct from the adjacent fingertips. Clear middle contact takes priority over a pending short index pinch while an already-held drag retains control. The guided rehearsal now says to touch the two fingertips without asking the user to straighten the middle finger.

Verified 82 hand-controller and service tests, including the saved palm-aim pattern at simulated 15 fps, resting fingers, and drag priority. The Windows mouse sink test also verifies right-button down/up events. Ruff lint and format checks passed. Physical webcam and desktop input are still unverified.

Next: restart Fairy and open a context menu on an empty desktop area using a relaxed thumb–middle pinch with palm aim. Verify that holding the gesture produces one menu and that a thumb–index drag cannot fire a right click.

## Curled-hand pinches and persistent drag tracking (2026-11-23)

Thumb–index contact can now start from a curled pose. For curled fingers, the controller checks for closer index contact than middle-finger overlap. With palm aiming and fist pause turned off, the cursor can follow a relaxed closed hand. A held drag prefers the initiating hand, survives brief tracking loss or a single apparent release, and needs roughly 105 ms of observed separation before dropping. The service releases if hands disappear for the existing 350 ms timeout, including when new camera results stop arriving.

Verified 79 hand-controller and service tests and 13 analyzer tests. Regressions cover curled-hand double-click, fast drag with a bad frame and another hand visible, actual release and a stalled stream. Ruff lint and formatting passed. Physical webcam and desktop delivery remain unverified.

Next: restart Fairy and test quick thumb–index contacts with relaxed fingers, then drag a disposable item across the screen, briefly occlude the hand, and confirm the mouse releases on opening the fingers or leaving the camera.

## Thumb–index double-click with palm aiming (2026-11-23)

The saved setup used original thumb–index clicks, palm aiming, and two-hand zoom. The controller could recognize two short pinches as a double-click but send them to different pixel positions. The second click now goes to the previous click's position when the two pinches match. Zoom requires both hands to point with open index pinches, and a pending pinch or held drag takes priority.

Verified 76 hand-controller and service tests. The regression feeds two quick pinches at 15 fps, with palm drift and another hand visible, and verifies that both clicks reach the mouse adapter at identical coordinates. Windows reports a 500 ms double-click interval on this machine. Ruff passes. Live input with the physical webcam remains unverified.

Next: restart from `Start Fairy.cmd`, aim with the palm, and pinch thumb-to-index twice over a disposable File Explorer folder. Repeat with a second hand visible and verify that holding one pinch still drags.

## Side-palm swipe and selectable aim point (2026-11-23)

Fairy Vision's scroll selector now includes a side-palm swipe. It checks the projected palm shape, confirms vertical motion across two frames, sends one three-notch wheel burst, and waits for the hand to settle before repeating. While the palm is sideways, dwell and cursor movement are suspended. The existing two-finger scroll remains the default.

The cursor selector saves any fingertip or the palm center as the point for movement, dwell, dragging and reach calibration. Selecting a new point pauses hand control to prevent a sudden cursor jump or an unfinished drag. With the existing pointing-only option, extending the chosen finger or opening the palm activates aiming.

Verified 74 hand-controller and service tests on Windows, including an emulated 15 fps swipe through the dry-run mouse and all five fingertip locations, and 13 analyzer tests. Ruff lint and formatting passed. The native camera page was rendered at 1366×768 and 1920×1080 with 100% and 125% Qt scaling. Physical webcam acceptance is still open.

Next: restart Fairy, select side-palm swipe and palm aiming, and try both hands in rehearsal. Verify one scroll burst per swipe, return to normal posture to aim, then select a different fingertip and confirm dwell still targets the selected point.

## Dwell double-click and scroll stability (2026-11-23)

In dwell mode, aim and touch thumb to pinky before the 750 ms countdown finishes. This consumes the countdown and sends two left-button down/up pairs at the same position. The original index-pinch double-click remains two separate user-triggered clicks. The camera page and guided rehearsal explain the dwell shortcut. Two-finger scroll now measures palm travel instead of fingertip travel, filters small movement with a dead zone, and exits on lowering the middle finger. The existing steadiness slider also adjusts dwell tolerance. Brief tracking gaps do not confirm a pinch without a subsequent visible frame.

Verified 66 hand-controller and service tests, including the Windows input event order, scroll exit, jitter suppression and normal dwell after scrolling. The double-click service test also passed with 15 fps simulated input and a missing frame. Ruff lint and formatting passed. Captured the camera page at 1366×768 and 1920×1080 at 100% and 125% Qt scaling, with zero horizontal scroll range after adjusting the help label. Live gestures with the physical webcam and File Explorer remain unverified.

Next: restart from `Start Fairy.cmd`. In rehearsal, hold to click once, then move to a new target and touch thumb to pinky before the countdown completes. Confirm the scroll gesture stops after lowering the middle finger. Repeat on a disposable File Explorer folder with real mouse output.

## Dwell click at the user's 15 fps camera setting (2026-11-23)

The active setup had dwell click and two-hand zoom saved together. Zoom previously took priority when the detector saw two hands, and one missing frame reset the dwell. Alternative click modes now reserve the hand input for clicking while preserving the saved zoom preference for the original pinch mode. Dwell uses a filtered aim, confirms only on a frame with a visible aiming hand, tolerates short gaps, and rearms after deliberate repositioning. The camera page explicitly shows when control is paused.

Verified on Windows with 62 hand-controller and service tests, including simulated 15 fps landmarks with jitter and missing frames delivered to the dry-run mouse. Three installed MediaPipe model smoke tests passed. Verified camera page layout at 1366×768 and 1920×1080 at 100% and 125%. The existing live Fairy process was left open so unfinished work would stay intact. Physical webcam gesture accuracy and physical mouse delivery remain to be checked after restarting.

Next: restart Fairy from `Start Fairy.cmd`, resume hand control, and confirm one click after dwelling on a harmless target. Then repeat the other modes and exercise the zoom preference by returning to the original pinch mode.

## Alternative hand gestures for left click (2026-11-23)

Fairy Vision saves one left-click mode in the existing hand mapping. The original short index pinch remains the default. The four extra modes use thumb-to-pinky contact, a 750 ms dwell with HUD progress, an offhand index pinch while the aiming hand points, or a short index curl followed by straightening. The two-hand mode switches the running tracker to its existing two-hand profile and suspends two-hand zoom. Click mode changes pause the controller and release a held drag. The guided rehearsal shows the matching instruction.

Verification on Windows: 60 hand-controller and hand-service tests passed, including the selection and profile switch. The updated selection test also passed with a click delivered through the dry-run mouse. All 46 camera tests passed separately. Ruff lint and format checks passed. The camera layout was rendered at 1366×768 and 1920×1080 at 100% and 125% Qt scaling. Width overflow seen during the first screenshot pass was fixed and the final layout had no horizontal scroll range. The full test discovery run stalled after the camera frame tests. The physical webcam and real mouse are still unverified for the new gestures.

Next: open Fairy Vision, enable rehearsal, and test each mode ten times with a physical webcam, including hand occlusion and varying distance. Record missed and unintended clicks, then repeat a drag and mode switch with real input in a disposable window.

## Hand drag release when settings change (2026-11-23)

Disabling drag or changing steadiness or pinch ease while dragging now releases the held mouse button before resetting tracking. Gesture control pauses until the user holds an open palm or presses Resume. The test feeds a continuing pinch and confirms that it cannot click or grab again while paused.

All 54 hand-control and hand-service tests passed with a simulated mouse, including all three settings changes in the current working tree. Ruff lint and format checks passed for the changed Python files. The existing MediaPipe installation still reports its optional OpenCV package mismatch in `pip check` as documented below. Next, reproduce the same three changes in rehearsal with a real webcam, then verify release on a test window with the real mouse enabled.

Updated 2026-11-22. The native chat app, Island and mascot support optional on-device voice conversation. Fairy opens any installed Start menu app by Thai or English name. Notepad typing through Windows-MCP is verified on the real desktop.

## Hand control of the Windows desktop (2026-11-23, Claude Code, Sonnet 5.5)

- Code: `fairy/camera/handcontrol.py` (gesture state machine, no Qt/Windows), `mouse.py` (SendInput `WindowsMouse`,
  `DryRunMouse`, `InputCoordinator`), `handservice.py` (`HandControl`: opt-in, global stop key Ctrl+Alt+H, calibration,
  mappings, camera loss, Windows-MCP hand-off), `hud.py` (click-through cyan HUD with springs), Vision page card,
  Island chip (on = stop, plus pause chip, gesture in the status line, cyan rim, eye reactions), voice/chat commands in
  `routing.hand_command` and `window.run_hand_command`, `analysis.py` quick "control" profile (30 Hz, only while on).
- Safety: starts paused and never starts by itself or after a restart; rehearsal (dry run, no real mouse) is the
  default; a held button is released on tracking loss (0.25 s), fist/pause, camera loss, Windows-MCP starting, mode
  change, emergency stop and app close; only the owner (`none`/`hand`/`mcp`) of `InputCoordinator` may act, so hand and
  Windows-MCP never move the mouse together, and the hand does not come back by itself after Windows-MCP.
- Verified (tests, fake and dry-run mouse only, the real cursor is never moved): `tests/test_handcontrol.py` (29: move,
  smoothing, zone, sensitivity, click, double click, drag/drop, right click, scroll, zoom, pause/resume, tracking loss,
  mapping, SendInput numbers, coordinator) and `tests/test_handservice.py` (11: window, camera loss, emergency stop,
  Windows-MCP hand-off, settings, calibration, voice commands, island chip, HUD, page); vision, camera, routing, voice,
  island and the whole desktop suites.
- Measured on this PC with the real webcam in dry-run (no picture was saved or looked at; a real hand was in view in
  some runs): the controller step is 7-35 us (benchmark median 18 us, p99 25 us); the hand model 11-13 ms a picture; the
  analysis ran only 6-13 pictures a second, not 30, because this webcam delivered about 10-15 frames a second (auto
  exposure indoors is a likely cause, NOT confirmed; asking the driver for 30 was tried and made it no better, so it
  was reverted); the whole process used about 20-37 % of one core and +114 MB memory.
- NOT verified: moving the real cursor and clicking real windows (never done: only the user's own hand and a live-mode
  trial can show it), the global stop key in use, the HUD over real windows and several monitors/DPI, the lag a user
  feels, and fast hand motion at 10-15 pictures a second (it may feel steppy; try 30 fps in the Vision page and good
  light). Next acceptance: user turns it on (dry run), checks the HUD follows the hand, then turns the rehearsal off and
  tries pointing, a pinch click, a drag and Ctrl+Alt+H.
- Steadiness round (same day): active zone widened to about 48 % of the picture after "too fast"; a dead zone
  (0.4 % of the screen) against hand tremble; the real cursor glides toward the newest position every 12 ms
  (`HandControl.glide_step`, 45 ms time constant) so 10-15 pictures a second still look smooth; a pinch begun while
  the hand sweeps fast (over 0.9 screens a second) or within 0.3 s after the hand came back is dropped without a click;
  a "pinch ease" setting (strict/normal/easy); the pinch is not taken from a fist or a curled middle finger. NOT done:
  learning the pinch distance by itself (a setting was made instead), and nothing was physically tried.
- Guided check: the Vision page button "ทดสอบท่าทางทีละท่า" shows each instruction on a pill at the top of the screen
  and ticks it when the controller really produces that action (resume, move, click, double, drag, drop, right click,
  scroll, pause; 20 s per step, then skipped). The result (steps, seconds, stray clicks, pictures a second, controller
  time, camera fps, settings) is appended to `%LOCALAPPDATA%\Fairy AIision\hand_trials.jsonl`. Real results only
  appear after the user has done it (use the rehearsal mode); none exist yet.
- Cameras from other apps: the camera list now also reads DirectShow virtual sources (it now shows "OBS Virtual
  Camera", which was missing), a "scan" button opens each camera number for a moment (permission asked, audited, no
  picture kept) and lists the ones that work with their size, and a network camera address (http/https/rtsp, for
  phone "IP camera" apps) can be used in place of a number. Verified: tests with fake cameras; the listing on this PC
  (webcam + OBS Virtual Camera). NOT verified: the scan on real hardware, a phone-app camera, a network stream.
- Detection and smoothness round (user: "hand hard to detect, skeleton jerky even at 60 fps"): while hand control is on
  the tracker is rebuilt without the gesture model and with confidence 0.3 (finds and keeps a hand more easily, less
  work per picture); the "control" profile asks for up to 60 pictures a second; 60 was added to the camera speeds (it was
  missing, so a 60 choice fell back to 15) and the driver is asked for it from 30 up; the HUD hand and ring now glide
  at 60 drawings a second toward the newest landmarks instead of jumping at the picture rate; a hand lost for less than
  0.35 s (was 0.25) keeps a drag. Measured with the real webcam in dry-run: 18 pictures a second (was 13), 22 ms a
  picture while searching with no hand, 65 % of a core. NOT verified: that the skeleton now looks smooth and that a hand
  is found more easily (nobody looked); the real limit is probably the camera's delivery rate.
- Lag round (user: "still sluggish, should follow the finger, and a bit slower"): three filters were stacked (landmark
  One-Euro 1.2/0.08, cursor One-Euro 1.0/0.12 and a 45 ms glide) and with coordinates in 0..1 the "beta" terms did
  almost nothing, so the cursor trailed by a few tenths of a second. Now, while hand control is on, landmarks use
  4.0/10 and the cursor 2.0/8, the glide is 30 ms, and a test checks the cursor reaches 90 % of a quick move within 8
  pictures. The zone is back to about 58 % of the picture (slower hand-to-cursor speed). NOT verified by eye or feel.
- Stability round ("follow the finger more steadily"): the cursor filter is now 1.0 / 25 (calm when the hand is slow,
  quick when it moves), the dead zone 0.5 % of the screen, a single-picture jump over 0.3 of the screen waits for the
  next picture to be confirmed (a detector slip does not throw the cursor), and with two hands in view the one nearest
  to where the followed hand just was is kept (the left/right label can flip). Tested with made-up hands; NOT felt.
- Change on the user's request: hand control now moves the REAL mouse by default (rehearsal is an optional switch,
  `hand_dry_run`); it still never starts by itself, always starts paused, and the stop key and the other releases are
  unchanged. Earlier lines here that call rehearsal the default are out of date.
- Less arm effort ("arm gets tired"): the control zone is now about 44 % x 42 % of the picture (a smaller reach), the
  outer 5 % of it already counts as the screen edge, and the cursor filter is calmer at rest (0.7) to keep the
  larger gain from showing tremble. Fix found on the way: the "pinch while sweeping" check now follows the palm, not
  the fingertip, since a pinch itself moves the fingertip and was delaying and misplacing clicks. Calibrate or the
  sensitivity setting still override all this; NOT felt by anyone yet.
- Cameras of other apps, root cause found ("cannot connect to other cameras"): the camera list came from Windows'
  device list, which on this PC named only 2 of the 3 DirectShow cameras (webcam, Camo, OBS Virtual Camera) in a
  different order, so choosing "OBS Virtual Camera" opened number 1 (Camo). `camera/dshow.py` now asks DirectShow for
  the names in OpenCV's own order (ctypes, nothing opened). Verified on this PC: the list is webcam/Camo/OBS, and the
  real service opens OBS (640x480, 57 brightness, 14.7 fps) and Camo (1280x720, 129, 14.7 fps). A black or frozen
  picture from an open camera is now reported in the status line and the audit log. Not verified: Phone Link's
  Media-Foundation-only camera (neither backend found it here), a phone-app camera that is really streaming, URLs.
- Follow/track/reach round ("closer to the hand, track it better, move less"): zone about 36 % x 34 % of the picture
  (less arm movement), cursor filter 1.0/40, landmark filter 6/12, glide 20 ms, hand presence bar 0.3, and a hand
  missed for up to 0.12 s is assumed where it was (the HUD and cursor do not stall on one missed picture; a longer loss
  still releases buttons). Also found with the user's real audit log: on camera 1 (Camo) the status reported a black
  picture, and a static-image check was added (Camo showed brightness 132.4 in every frame: its waiting picture, so
  the phone was probably not connected). NOT felt by anyone.
- Settings for movement (user request): the Vision page hand card has a slider for movement sensitivity (0.3-3x, also
  moved by the voice command) and one for steadiness (quick .. steady; `ControlSettings.smooth` drives the cursor
  filter cutoff, the dead zone and the glide time; default 0.5 equals the previous fixed values). The camera card was
  re-laid out (the search buttons and the address button were cut off in a picture at 1366x768 and 1920x1080).
  The hand card itself (below the fold) was not pictured.
- Crash found in the Windows event log (Qt6Core.dll, 0xc0000409, five times at 20:00-20:04 while enabling hand control):
  a QThread destroyed while running. Enabling hand control restarted the analysing thread and waited up to 4 s for
  the old one (the window froze), then deleted it even if it was still running. Now the restart does not wait, a
  running worker (analysis or camera) is deleted only after it finishes, and hand control analyses the hands alone.
  The cause is inferred from the crash code and timing; the crash itself was not reproduced here. A test covers the
  slow-to-stop thread. Known: running tests.test_desktop with tests.test_camera in ONE process hangs in setUpClass
  (setStyle after windows exist); each runs fine alone.
- Hand follow option (user request): `move` mapping "any" (default: the cursor follows the index fingertip whenever a
  hand is seen, except a fist = pause and two fingers = scroll) or "point" (only the pointing hand); the right-click
  pinch now needs the middle finger extended.
- Idea reference: the MIT-licensed https://github.com/Khansuhai/hand-gesture-control (see THIRD_PARTY_NOTICES.md); no
  code was copied.

## Island play (2026-11-24, Claude Code, Sonnet 5.5)

- Code: `island.py` (`stretch` and `drowsy` springs, `pull_on_drag`, `check_drowsy`, `eye_follows_state`, glances) and
  `eye_motion.py` (`lid` spring, `glance`). Verified: three tests (`tests/test_island_play.py`) with patched idle time,
  the whole desktop suite, mascot, sounds, layout and camera suites. NOT verified: how it looks and feels (nobody saw the
  animation: stretch amount and the drowsy look are first guesses). Constants to tune are at the top of `island.py`
  (DROWSY_AFTER, STRETCH_SPEED).
- A first version also made the island sway with the music (Windows' output level meter); the user asked for it to be
  removed, and it was (no meter code is left).

## Statistics pages (2026-11-24, Claude Code, Sonnet 5.5)

- Checked usage, model tests, hardware and activity in pictures; changed only the model-test empty state
  (`bench_page.empty_note`; one new test). Verified: bench page (11), desktop (125) and layout suites. Pages with data
  (a usage chart with real numbers, a filled results table) were not pictured. Not looked at in the running app.
- This completes the first pass over every page named in `UI_REDESIGN.md`; what is left is the user's own look at the
  animations, colours, mixed DPI, full screen and Narrator.

## Code page redesign (2026-11-24, Claude Code, Opus 5.5)

- Code: `code_page.py` (`controls` row, `fit_header`, `fit_side`, `tree_icon`, welcome not followed, empty token label
  hidden), `icons.py` (folder, file, branch). Verified: three new tests (header one/two rows and nothing past the edge,
  no missing glyphs and icons present, side panel and welcome), the Code page suite (46, one old test updated from the
  emoji text), desktop (125), layout and nav suites; pictures at 1366x768 at 100 % and 150 %. Not looked at in the
  running app; a project with files was not pictured (the tool uses no project).

## Settings redesign (2026-11-24, Claude Code, Opus 5.5)

- Code: `settings.py` (`INDEX_WIDTH`, `choose_section`, `focus_section`, last section remembered, narrow drop-downs,
  wrapping form rows, search-keys note), strings `settings_save` and `search_keys_note`, the snapshot tool's Settings
  pictures. Verified: one new test (focus, Tab-only index, save text, drop-down policy, note, last section), the
  desktop suite (125), layout, wheel, nav, code and model-test pages; pictures at 1366x768 at 100 % and 150 %. An
  attempt to let switches wrap inside forms overlapped their words and was undone. Not looked at in the running app.

## Home page redesign (2026-11-24, Claude Code, Opus 5.5)

- Code: `window.py` (`SUGGESTIONS`, chips in a `FlowLayout`, `camera_card`, `camera_state_shown`, entries shown while
  group titles are hidden, layout guarded once closing), `widgets.FlowLayout`, strings `try_*` and `camera_card_*`.
  Verified: two new tests (tool chips fill the box without sending, chips wrap at 900 px, the camera card follows the
  camera's state; all entries visible in a very short window), the desktop suite (124) and the layout, nav, Vision and
  camera-question suites, and pictures at 1366x768 (100 % and 150 %). The full desktop run first ended in an access
  violation: the very-short-window test left a closed window that re-arranged its menu while being destroyed; guarded.
  Not looked at in the running app.

## Chat page redesign (2026-11-24, Claude Code, Opus 5.5)

- Code: `window.py` (`READING_WIDTH`, `fit_reading_column`, the message box's row, `show_typing`/`hide_typing`, old rows
  hidden before deletion), `widgets.TypingDots`, the snapshot tool's waiting state. Verified: two new tests (column
  width at 1920x1080, full width at home and in a narrow window, dots shown while waiting and gone after, old rows hidden
  at once), the desktop suite (122), layout, code page, nav order and camera-question suites, and pictures at 1366x768
  and 1920x1080 in both themes. The dots test caught a real bug while writing it: a widget added to a bubble already on
  screen is not shown by itself, so the dots would never have appeared; fixed. Not looked at in the running app; the
  dots' motion was not judged by eye.

## Sidebar fix (2026-11-24, Claude Code, Opus 5.5)

- Code: `window.py` (`CONVERSATION_ROWS`, `SHORT_WINDOW`, `folded_sections`, `fold_section`, `label_sections`,
  `arrange_nav` hiding folded entries, fades), `widgets.EdgeFade`, `widgets.ClickToggle`, strings `nav_fold/nav_unfold`.
  Verified: two new tests (default fold by height, click and keyboard folding remembered, the user's choice winning,
  open page visible, narrow bar, fades top and bottom), the whole desktop suite (120), nav order, layout, wheel,
  model-test and code pages; pictures at 1366x768 before and after folding and at 150 %. The ▸/▾ marks did not exist in
  the app's font (they drew as boxes), so the titles end with + and −. Not checked on the user's screen.

## Camera page layout fix (2026-11-24, Claude Code, Opus 5.5)

- Code: `fairy/camera/page.py` (`VisionPage.arrange`, page-wide scroll area, `SIDE_MIN/SIDE_MAX/STACK_BELOW/PREVIEW_MIN`,
  the settings column's height wish ignored side by side, short vision-model label plus note). Verified with the
  snapshot tool (1366x768 and 1920x1080 at 100 % and 150 %: nothing past the right edge, the camera button in view,
  the stacked page's lower part) and a new page test that checks both layouts and the switch between them. Not
  checked on the user's screen.

## Fairy Island redesign, first pass (2026-11-24, Claude Code, Opus 5.5)

- Code: `fairy/island.py` (`AURA`, `AURA_LIGHT`, `mix`, `aura_for`, `set_aura`, `camera_live`, `tint` spring, `shine`
  animation and `paint_shine`, presence dot, `fit_summary`), `window.py` (camera state repaints the island),
  `strings.island_camera_live`. Verified: three new tests in `tests/test_desktop.py` (colours per state in both themes,
  camera words, painting with the halo, shine once and never with reduced motion, status line re-shortened), the whole
  desktop suite, layout, wheel, mascot, sounds, camera and Vision suites. Looked at with the snapshot tool in both
  themes (pills for idle, complete, error, listening and camera; the reply card now starts at its first line).
- NOT verified: how the animations feel (the spring fade and the shine were only checked to start, paint and stop);
  whether the colours suit the user's taste; mixed DPI, full screen and Narrator.
- Next exact acceptance task: the user looks at the island in the app: idle, after a reply (shine and green), with the
  microphone listening, with the camera on, after an error, and says what to change.

## Preparation for the UI redesign (2026-11-24, Claude Code)

- Added `UI_REDESIGN.md` and `tools/ui_snapshots.py` (see CHANGELOG). Ran the snapshot tool at 100 % (both themes) and
  150 % (dark): 20 and 10 pictures, Thai text renders. They show three real layout problems listed in `UI_REDESIGN.md`
  (the Vision page overflows at 1366x768 150 %, the sidebar's conversation list is squeezed at 1366x768, the island's
  reply preview starts scrolled). These were not fixed: they are inputs for the redesign.
- Fixed the long-failing island hover test (an offscreen-platform limit, not an app bug: verified by calling the
  island's hover handler directly, which opens it to 384 px).
- Next exact acceptance task: the redesign's first piece, Fairy Island, following `UI_REDESIGN.md`, with snapshots
  before and after and the user's own look at the animations.

## Vision phase 5: one router and voice commands (2026-11-24, Claude Code)

- Code: `fairy/routing.py` (`route`, `candidates`, `Context`, `Route`, `voice_command`, `camera_intent` with slip repair), `window.send` (asks the router, `routing_context`, `last_route`), `voice_ui` (`end_talk`), `desktop_control.SCREENSHOT_COMMAND`. Verified: `tests/test_routing.py` (about 15 tests: a table of sentences and where each goes, camera over PC command, facts over a doubtful control guess, clear command over web, camera waits for the camera to be open, follow-ups after a screen job, forced or attached messages, screen control off, offline, slips, explanations, end-of-talk words and the look-alikes that must not end it) and a window test of the voice words. The router changes only the camera branch of `window.send` and records its answer; the other branches of `send` still run in their old order, because that order was checked against the router's and found to agree (the router's table is the specification of it, but it is not yet what drives them). Not done: moving every branch of `send` to be driven by the router; speaking commands that need hearing while Fairy talks (“หยุดพูด” is recognised as a stop command but nothing acts on it: only “end” does, and while Fairy speaks only its name is listened for).
- Next exact acceptance task: say the name, ask something, say “พอแล้ว” and check that it stops listening at once; try “เปดกล้อง” by voice and typed; give a few mixed sentences and read `window.last_route.explain()` if something went to the wrong tool.

## Vision phase 4: local vision-language model (2026-11-23, Claude Code)

- Choice: SmolVLM2-256M-Video-Instruct (HuggingFaceTB, Apache-2.0 on its model card). The `onnx-community` mirrors answered 401 to the Hugging Face API from here, so the official repo's own `onnx/` folder was used. int8: vision_encoder 94.2 MB, decoder_model_merged 137.6 MB, embed_tokens 28.4 MB, tokenizer 3.5 MB. Moondream2 (Apache-2.0) has no ONNX files in its repo and Florence-2-base (MIT) is a captioner, not a question-answerer, so they were not built. Not compared against larger models (SmolVLM 500M, Qwen-VL) for quality.
- Code: `fairy/camera/vlm.py` (prompt format, 512x512 fit-and-pad with mask, vision encoder, embedding swap, merged decoder with key/value cache, greedy decoding, `AskWorker`/`ask_in_background` so the app stays responsive), `models.py` (four entries with pinned SHA-256, `host_allowed`), `analysis.py` (`vlm_on/set_vlm/vlm_missing`), `page.py` (switch and download dialog), `router.py` (`vlm_answer`, `Answer.note`), `window.py` (note goes to the chat model as text). Dependencies: `tokenizers` and `pillow` (already installed).
- Verified with the REAL files (`FAIRY_TEST_SMOLVLM`, 12 tests in `tests/test_vlm.py`): checksums match the pins, the model loads in 1.4 s and answers a drawn picture in about 1.2 s per question (CPU, 4 threads, 60 new tokens at most), says “red” for a red box, repeats itself exactly (greedy), and runs off the window thread. Verified with stand-ins: prompt format (64 picture tokens), preprocessing shapes and padding, host rules, checksum refusal, the router's preference order (detectors, then local model, then picture), page dialog and download flow, chat flow with local and online chat models (no picture attached, no picture question asked), fallbacks.
- Verified once with the REAL webcam and the real model through the router (nothing saved; only the length of the answer and timings were looked at, not the picture or the words): the camera opened and the answer came in 4.6 s (about 3 s once the camera was open). NOT verified: how right the model is on real scenes: on a drawn picture with no person it still said “the person is holding a red box”, so it does guess; the Thai answers come from the chat model's reading of English words, which was only tested with fake chat models; no comparison with other models; memory and CPU use were not measured.
- Not done: Thai prompts to the model itself (it is English-only), video or several pictures, keeping the model loaded between questions (it is loaded per question: 1.4 s).
- Next exact acceptance task: turn the switch on (answer the download dialog), hold up two or three ordinary things and ask “ตอนนี้ถืออะไรอยู่” and “ในภาพมีอะไร”, and say which answers were right, wrong or invented.

## Continuous talk and noise gate (2026-11-23, Claude Code)

- Code: `core.CONVERSATION_WINDOW`, `voice_worker.Conversation` (`window`, `session_deadline`, `listen` with `{"resume": true}`, `ambient`, `learn_room`, noise gate in `finish`, VAD mode 2, 0.7 s mute after speech), `voice_audio.plausible_speech/FILLERS/junk_transcript`, `voice_ui` (`window()`, `after_phrase(spoke)`, `finished`, setting `voice_follow`). Verified with synthetic sounds and stand-in detectors in `tests/test_voice.py` and `tests/test_desktop.py` (window length and caps, noise only resumes the old minute, a real phrase restarts it, a click/cough/quiet/far/room-level sound is ignored with no transcript, a loud 1.2 s sound passes, fillers are junk, countdown 60). NOT verified with a real microphone and room: the thresholds (350/600 RMS, 2.5× the room, 0.35 s) were chosen from typical levels and may reject a very quiet voice or still pass a loud TV; the user's real room is the test. Anything said by another person or a TV during the minute is still heard as a request.
- Next exact acceptance task: say the name once, ask three things in a row without the name, stay silent for a minute and check it stops; then try a fan, keyboard, cough, a chair, and a TV at normal volume, and say what got typed or sent.

## Vision phase 3, barge-in, pictures without asking, tool awareness (2026-11-23, Claude Code)

- Objects: `fairy/camera/objects.py` (letterbox, decode, NMS, `ObjectDetector`, `ObjectTracker`, `held_by_hands`, Thai names), `models.py` (`objects` entry, pinned checksum, allowed hosts, redirect check), `analysis.py` (layer `objects`, `Analysis.objects/holding`, events), `page.py` (toggle, boxes, list, download dialog naming each file's own source and licence), `router.py` (intent `objects`, `holding`). Verified: `tests/test_objects.py` (decode of a placed object to the right box, scores, NMS, tracker stability/ids/events/blips/smoothing, held-by-hand rules, analyzer integration, failing or missing model), model-store tests for the checksum and a redirect to another host, page tests, camera-question tests for the objects and holding answers (stand-in trackers).
- Verified with the REAL files: the real downloader fetched `yolox_tiny.onnx` from GitHub in 5.6 s into a temp folder and its SHA-256 (427cc366…c0f7) matched; the real model runs at about 26–60 ms a picture on this CPU (10 averaged runs, other programs running) and finds nothing in an empty picture. With the real webcam (in memory, nothing saved or viewed) “เห็นวัตถุอะไรบ้าง” opened the camera, ran the real detector and answered that no known object was in view; “ตอนนี้ถืออะไรอยู่” found nothing held and went on to the picture route. NOT verified: detection quality on real objects or people (nothing was held up), the held-by-hand rule on a real hand, other lighting, many objects. The file is NOT installed in the app folder: the user gets the download dialog. The real-model tests are skipped unless the file is in the app folder or `FAIRY_TEST_YOLOX` points at it.
- Barge-in: `voice_worker.Conversation` (`name_heard`, `interrupted_by_name`, `call_during_speech`). Verified with stand-in detectors in `tests/test_voice.py` (a clear call stops the reading, a close call does nothing and gives no hint, the newest audio is kept). NOT verified with a real voice over real speakers: the room echo of Fairy's own voice may hide the call or, rarely, a reply that says the name may wake it; only the user's speakers and microphone can tell.
- Pictures without a question: `window.images_sent_freely` (setting `image_auto`, default on) for the screen picture, the camera picture and image attachments to online models. Tests: `tests/test_desktop.py`, `tests/test_camera_questions.py`.
- Tool awareness: `desktop_control.model_capabilities`, `worker.ChatWorker` marker handling (`[[CONTROL: goal]]`, `stream_answer`, `run_desktop`), routing (`looks_like_request` 900 characters, `continues_control`, more verbs), `INTENT_SYSTEM`. Verified with fake models in `tests/test_control_awareness.py` (marker split across chunks, ordinary answers untouched, broken marker shown, no permission = plain text, a risky job reports why). NOT verified: that a real local or online model actually writes the marker or classifies better: no model server was running here, and no model was retrained (this is prompt and routing work, not training).
- Next exact acceptance task: download the object model in the Vision page, show a cup and a phone and say which names appear; ask “ตอนนี้ถืออะไรอยู่”; call Fairy while it reads a reply; send a picture to the online model and confirm no question appears; give Fairy a few screen-control jobs in odd wordings and a long one, and say which it missed.

## Camera questions, faster wake, persistent screen control, more search (2026-11-22, Claude Code)

- Camera questions: `fairy/camera/router.py` (`camera_intent`, `run`, `analyse`, `describe_fingers`) and `window.send/attach_camera_picture`. Verified with stand-in cameras and trackers in `tests/test_camera_questions.py` (finger counts for one and two hands with finger names, no hand, gesture, arms raised, person, face geometry without identification, missing model explained and not downloaded, refused camera, layer only on for the question, picture as a temporary file for a local model, one consent question for an online model, honesty note sent with the picture) and the intent table (questions about *how* are not commands). Verified once with the REAL webcam and the real models, in memory only (“เปิดกล้องแล้วชูกี่นิ้ว”): the camera opened, models loaded, the analysis ran and Fairy answered “ไม่เห็นมือในภาพ” (nobody had a hand in view, so a real finger count on a real hand through this route is NOT yet verified); about 14.6 s from the first question (camera start, model loading, a 10 s wait for a hand), the audit trail has the test lines.
- Wake → speak delay: cause measured: spoken greeting (2.6 s voice load + 1.2 s render + 1.6–2.9 s speech, microphone shut). Greeting is now optional (`voice_greet`, off). Test in `tests/test_desktop.py`. Not measured on the user's machine end to end; the process restart after a request (“standby”) is unchanged and still makes the first seconds after a request deaf to the name.
- Screen control (`fairy/agent.py`): see CHANGELOG. `tests/test_agent.py` was adapted (a model's “stuck” now needs repeating three times; five tool errors in a row) and `tests/test_agent_persistence.py` adds 13 tests (foreground failure, app-not-found hint, errors only counted in a row, report of what failed, snapshot retry, stuck pushback and its exceptions, scrolling not a loop, slow model, long history, limits). All with a scripted desktop; the live control log shows the error kinds seen (“Failed to bring … to the foreground within 1 second”, “Application Chrome / Youtube not found”) but a full live run of the new loop on real apps is NOT done.
- Web search: `fairy/research.py` (channels listed in CHANGELOG), `window.prepare_chat` (consent question), `tests/test_search_channels.py`. LIVE probes this session: Stack Overflow, GitHub, OpenAlex, Hacker News, Wikipedia and Bing worked, DuckDuckGo sometimes timed out, Yahoo/Mojeek/Brave HTML answered redirect/bot-wall/429 and were not added; a run of five queries (Thai and English, code, research, what-is, price) returned two sources each in 2.5–13 s. Quality is mixed: a Stack Overflow excerpt for “python asyncio timeout error” was off topic. Serper, Exa and Jina adapters are checked only with simulated responses: no key, no live test. Wikipedia is read with urllib (httpx gets 403).
- Whole-suite results this round (per module, offscreen): camera questions + camera + agent + persistence + research + search channels + voice 147 tests OK (3 skipped); vision 57, wake judge 19, coder 32, desktop control 23, layout fit 14, bench page 10, code page 43, providers 12 OK; `tests.test_desktop` 111 tests, 1 failure (the old island hit-region/hover test `test_island_hit_region_focus_keyboard_and_persistence`, failing before this round) and 3 skipped. A test that sent “เปรียบเทียบให้หน่อย” hung on the new search question until the question was limited to an explicit request to search, a URL, or price/news/latest wording.
- Not changed: wake-word recognition itself (a “high” sensitivity option and the learned voice exist; both need the user's own voice to judge).
- Next exact acceptance task: the user says “เปิดกล้องแล้วชูกี่นิ้ว” with two fingers up, then “ตอนนี้ถืออะไรอยู่” with an object (local model must accept images; an online model asks first), and says whether the answers were right; calls Fairy and speaks straight after the chime; gives a screen-control job that used to fail and reads the final report; asks a question with “ค้นหา …” and answers the one-time search question.

## Fairy Vision, phase 2: MediaPipe, and an easier wake word (2026-11-22, Claude Code)

- Installed (with the user's yes for the downloads): `mediapipe 1.2.3` with `pip install --no-deps` (it would otherwise pull `opencv-contrib-python`, which clashes with the `opencv-python-headless` already used), plus `absl-py`, `matplotlib` (MediaPipe's vision package imports it), `flatbuffers`, `certifi`. Four official model files in `%LOCALAPPDATA%/Fairy AI/vision/models`: hand_landmarker 7.8 MB, gesture_recognizer 8.4 MB, pose_landmarker_lite 5.8 MB, face_landmarker 3.8 MB (from storage.googleapis.com/mediapipe-models). The Hugging Face model cards (litert-community) give `apache-2.0` for all four; I did not read the licence text itself, and the Google docs pages state no licence for the files.
- Code (`fairy/camera/`): `models.py` (ModelStore, Downloader: official host only, size-checked, atomic), `geometry.py` (fingers, palm side, pinch, direction, One-Euro smoothing, head angles), `gestures.py` (GestureFilter with stability, release and cooldown; WaveDetector; arms-raised count; PoseFilter), `trackers.py` (Hand/Gesture, Pose, Face landmarkers; blend shapes off), `analysis.py` (Analyzer, AnalysisWorker thread on the newest picture only, VisionAnalysis switchboard with profiles and a settings snapshot because the thread must not touch SQLite), and the page's controls, overlay and status text. The pictures given to the models are the mirror view, so the hand names are the user's own and the overlay lines up with the preview (`place()` flips x when the preview is not mirrored). Left and right of the body are not named (the pose model's sides swap on a mirrored picture): only the number of raised arms is reported.
- Verified (simulated landmarks and stand-in trackers): `tests/test_vision.py` 57 tests: finger counts for six hand shapes, any rotation and distance, palm or back of the hand, pinch with two thresholds, smoothing, head angles, gesture stability/flicker/low confidence/cooldown/release/two hands, wave vs drift vs jitter, arms raised, analyzer layers and lazy loading, missing model, failing tracker, thread behaviour (newest picture only once, models returned), settings read from a snapshot, model store and downloader (cut-off, tiny file, wrong host), the page's download question and result, overlay mapping and the audit lines, plus tests on the real models.
- Verified with the REAL models and webcam (in memory only; no picture was saved or looked at): the three models load in 4.8 s and take about 14 / 14 / 6 ms (hands / pose / face) on pictures with nothing in them; on the live camera 60 pictures were analysed in 12 s (about 5 a second, limited by this camera's 10 fps), the body and face were found in all 60, a hand in 18 (when a hand was in view, it counted 5 fingers), median times 19 / 17 / 11 ms. CPU, RAM and GPU use were not measured (no psutil).
- NOT verified: the gesture labels on a real hand (the sample had an open hand whose recogniser label was "None", so a stable gesture was never reached in that run), thumb-up, victory and the other gestures with a person, wave and pinch in practice, accuracy of the finger count other than the open hand, other rooms or lighting, a second person, a camera with a different resolution. Gesture control (actions from gestures) is phase 6 and does not exist yet: gestures are only recognised and shown.
- Wake word (`fairy/wake_judge.py`, `voice_audio.Keyword.verdict/classify`, `wake_voice.PersonalWake.verdict/add`, `voice_worker`): see CHANGELOG. Measured on made-up voices only (the app's Thai text-to-speech): the keyword detector alone recognised the name clearly in 3 of 24 variants and in 9 of 24 within two calls; with a learned voice, 22 of 24 and 24 of 24; but ordinary Thai sentences also woke Fairy when the learned voice had a loose limit (30 of 32): that comes from the old yes rule on a loosely learned voice, not from the new steps, and the user's own learned voice is tight (4 takes about 0.34 apart, limit 0.456; other speech starts near 0.63), so the close band is only up to 1.25 times the limit and at most 0.6. A search for the name inside a longer sentence was tried and removed because it could not tell the name from other speech. Not tested with the user's real voice or microphone.
- Next exact acceptance task: the user tries the three switches on the Vision page (answers the download dialog), shows an open hand, a thumb up and a victory sign and says which names appear; and calls Fairy a few times in a normal voice, also with "hey Fairy", and says whether it wakes more often and whether the "ได้ยินคล้ายเรียก" hint appears too often.

## Fairy Vision, phase 1: camera foundation (2026-11-22, Claude Code)

- Code in `fairy/camera/` (not `fairy/vision/`: `fairy/vision.py` already exists for looking at the screen): `camera.py` (device names from Windows PnP without opening any camera; `CameraWorker` thread with OpenCV DirectShow, one newest-frame slot, preview frames dropped when the window is busy, reconnect 3 times then report `camera_lost`), `privacy.py` (permission modes ask/always/never, JSON-lines audit trail), `service.py` (`CameraService`: states closed/opening/live/reconnecting/error, restart on setting changes, `latest_frame()` for later phases with a freshness limit, `snapshot()` in memory only), `router.py` (the first piece of the Vision router: "เปิดกล้อง/ปิดกล้อง" and an honest reply), `island_camera.py` (the small camera beside the island), `page.py` (the page). Window wiring in `window.py` (`camera`, `island_camera`, `vision_page`, route `vision`, stack index 6, `ask_camera_permission`).
- Verified with simulated frames: `tests/test_camera.py` (42): permission flows and refusals, no device touched on a refusal, live/close/release, mirror, drop-out and reconnect, lost camera, stale frame never used as live, dropped preview frames, only `audit.jsonl` on disk, router sentences and replies, the page and its audit list, snapshot saved only where chosen, the small camera beside the island (position, other side, island off, × button, click opens the page, paint of every state), chat "เปิดกล้อง" end to end.
- Verified with the REAL webcam (USB2.0 HD UVC WebCam, one short run through the real code path, nothing saved and no image looked at): opens as 640×480, delivered 26 frames in 2.6 s (about 10 fps), no dropped previews, 2.3 s from request to live (it was 6.4 s until the unneeded driver settings were removed: each costs 1–3 s), closing released the device (it could be opened again at once), the vision folder held only `audit.jsonl`. The 10 fps is the camera's own limit in this room (the same with every setting tried; MediaFoundation could not open this camera, DirectShow can).
- Bugs found by the tests and fixed: a connection made with a lambda ran in the camera thread and started a Qt timer from the wrong thread (crash); "เปิด" contains "ปิด" so "เปิดกล้อง" was read as close; QTest.qWait keeps the GIL and starves Python threads in tests (the helper `until` in `test_camera.py` processes events and sleeps instead).
- NOT verified / not done: permission dialog shown to a human (tests stub it), the small camera on a second monitor or with 150% scaling, memory and CPU measurements (`psutil` is not installed; nothing measured), camera loss by really unplugging a USB camera, a second camera, the 1280×720 mode, low-light behaviour. Phases 2–8 are not started: MediaPipe (hands, gestures, pose, face landmarks), YOLO detection and tracking, the vision model (SmolVLM2 or Moondream, licences and speed not yet evaluated), the full Vision router, voice commands beyond "เปิดกล้อง/ปิดกล้อง", gesture control, camera events, performance profiles. `mediapipe` and `ultralytics` are not installed; `onnxruntime` is, which would allow a YOLO ONNX model without PyTorch.
- Next exact acceptance task: the user opens the camera from the chat ("เปิดกล้อง"), answers the permission dialog, sees the small camera beside the island, closes it with × and checks the audit list on the Vision page; then decide phase 2 (MediaPipe hands and gestures).

## Decluttering and fitting the window (2026-11-22, Claude Code)

- User feedback on the first UI pass: windows felt cluttered, option controls were not pretty, and boxes did not grow when the window was maximised. Cause found by capturing the pages at 1920×1080: `MainWindow.resizeEvent` kept the pane to a 1180 px column, and Settings stacked nine sections in one scroll.
- Changes: gutter is `max(18, 2.5% of the width left of the sidebar)`; `appearance.scale_for/scaled` multiply every `font-size` by 1.12 (≥1700 px) or 1.25 (≥2300 px), applied to the app style, the Settings dialog and the Code and Model-tests pages (`MainWindow.fit_text`, `text_scale`); `Settings.scroll_to` shows one card at a time; `Select` popups are frameless and see-through with a styled `QAbstractItemView`; the chat list, its search, the bottom hint are hidden off Home/Chat, with a spacer keeping the menu on top; the Code welcome screen no longer repeats the typing hints.
- Verified: new `tests/test_layout_fit.py` (13): content width grows from about 1000 to 1600+ px, text steps up and back, a theme reload keeps the step, only one settings section is visible and its shortcut still focuses its control, the pop-up flags. Screenshots at 1920×1080 (home, Code) and 1250×800. Every test module passes on its own (about 6 minutes in all); only the old island hover test fails.
- The mouse wheel only scrolls pages now: `widgets.WheelGuard` (an app-wide event filter, `guard_wheel()`) keeps drop-downs, spin boxes, sliders and tab bars from seeing the wheel and sends it to the scroll area that holds them (the number inside a spin box included). Qt note: an application-level filter that returns True stops the event from moving to the parent widget, so the guard forwards a new wheel event to the page itself. Tests: `tests/test_wheel_guard.py` (7) and one in `test_layout_fit.py`.
- NOT verified: the real maximise on the user's monitor and at 150% scaling (only simulated sizes), the look of the drop-down on the light theme, the older dialogs (Hardware, Voice options) at large sizes, and chat message lines on a very wide window (they now run longer; a width cap for reading may be wanted).
- Next exact acceptance task: the user maximises the app and says what still looks wrong (a page name and a picture is enough).

## UI pass: Code page, sidebar order, Model tests page (2026-11-22, Claude Code)

- Code page (`code_page.py`, new `code_widgets.py`): `Segmented` mode buttons drive the still-present hidden `mode` Select (slash command and tests use it; `mode_changed` keeps the buttons in step); `Welcome` with `IdeaCard`s (fill the box, never send); card tints by state; input focus ring (`ringed` property); `join_style` for joined buttons (`seg`, `segpos`). Qt note: dynamic properties named `pos` and `focus` collide with built-in QWidget properties and silently do nothing, which the tests caught.
- Sidebar (`nav_order.py`, `MainWindow.arrange_nav / move_nav / reset_nav / nav_menu`): default order by importance, per-group reordering from a right-click menu, stored in the `nav_order` preference; entries never leave their group.
- Model tests page (`bench_page.py`, route `bench`, stack index 5): runs `skills.run_suite`, `evals.run_suite` and `evalgen.collect` through `BenchRunner`; results are the same files the command line writes (`<app data>/evals`, `<app data>/trainset`). A remote model asks first; a missing key is reported, not crashed on.
- Verified: full suite 617 tests, only the old island hover test and the `test_deck` layout test fail (both also fail on older commits). New tests: `test_nav_order.py` (7), `test_bench_page.py` (11), 8 design tests in `test_code_page.py`, 13 in `test_skills.py`. Screenshots at 1250×800, dark theme, of the welcome screen, a run waiting for approval, the Model tests page and the sidebar.
- NOT verified: the light theme, 150% scaling, a narrow window (the mode buttons plus the other header controls may not fit below roughly 900 px), the right-click menu used by hand, keyboard use of the new buttons with a screen reader, and a live run of the Model tests page with a real model from inside the app (tests use stubbed models; the command line was run live). The older pages (Home, Chat, Memory, Usage) were not redesigned; only the shared look they already had was reused.
- Skills test, final numbers (single runs): NVIDIA `nemotron-3.5-super-vl-120b` 100% (one question skipped when the service blinked), `gemma-3-4b-it` 86%. Training data: 93 verified good examples from NVIDIA after a second batch of 150 stopped early on `rate_limit` (78 tasks skipped, not saved as bad examples; run `fairy.evalgen --count 150 --seed 2` again later, tasks already saved are not repeated).
- Next exact acceptance task: the user looks at the Code page, the sidebar order and the Model tests page at their own screen scale and says what is hard to read; fix that, then check the light theme.

## History panel and training-data generator (2026-11-22, Claude Code)

- `fairy/code_history.py` (`HistoryPanel`) + `CodePage.open_session / pin_session / rename_session / delete_session_by_id`: the old "previous sessions" dropdown is replaced by a side list (the left pane swaps between "ไฟล์" and "ประวัติ"). Sessions are JSON files under the app data `code/sessions`; `pinned` and `title` are edited in place, `KEEP_SESSIONS` is 200 and pinned sessions are never pruned; ids are validated before touching a path. Delete asks first and never touches project files. Chat already had its own history in the sidebar; the other pages (web search, Windows control, voice) are not conversations and have no history list.
- `fairy/evalgen.py`: 14 templates (bug plus tests plus a small feature to add) turned into varied cases (`fix`, `fix-two`, `add`; Thai, English, mixed), deterministic per seed, with functions that differ from the fixed set in `fairy/evals.py`. `collect` saves each run with `evals.judge`'s verdict as label, `verified`, the steps and problems; provider failures are skipped. Redaction now also removes any `C:/Users/<name>` path and the runner's temp project paths.
- Verified: `tests/test_evalgen.py` (11), `tests/test_code_examples.py` (8), `tests/test_evals.py`, 7 new history panel tests; every generated case starts failing, a correct fix passes, editing the test is flagged. Real run (made-up code only): NVIDIA `nemotron-3.5-super-vl-120b-a12b`, 24 tasks seed 1: 22 passed, 2 were service errors and were removed; 22 verified good examples are in `%LOCALAPPDATA%/Fairy AI/trainset` (checked: none mention the user name or AppData). Fixed set: NVIDIA 6/6; `gemma-3-4b-it` 0/6, then 2/6 after the "do not give up" nudge (one sample each).
- Not done / unverified: no model was trained (22 examples are far too few; a useful run needs hundreds to thousands and a GPU of 12+ GB or a rented one); whether NVIDIA's terms allow training another model on its outputs has not been checked and must be before using the export; the history list was only looked at in one screenshot at 1250×800, not at 150% scaling; right-click menu and the rename/delete dialogs were not clicked by hand (methods behind them are tested).
- Next exact acceptance task: generate more (`--count 200 --seed 2` and so on), read the NVIDIA terms, then write the converter to a trainer's chat format and a held-out check on `python -m fairy.evals --compare`.

## Model evals and optional training examples (2026-11-22, Claude Code)

- `fairy/evals.py`: six fixed cases (`fix-add` Thai, `fix-range` English, `fix-greeting` mixed, `fix-two-bugs`, `add-function` with a hidden check, `explain` read-only), each a tiny project in a temp folder. The module judges the outcome itself (unit tests, hidden check, answer keywords, protected test files unchanged) and records steps, seconds, tokens and cheating. Results go to `%LOCALAPPDATA%/Fairy AI/evals/*.json`; `--compare` prints a table. Cloud providers need `--cloud`; the cases are made-up code.
- `fairy/code_examples.py` + Code page commands `/collect on|off|export` and `/mark good|bad`: opt-in local collection of finished turns with redaction (keys, tokens, emails, hashes, home and project paths) and automatic labels; steps on secret files are dropped; rejected edits are kept as negative examples. Export is trajectories as JSON lines, not yet a trainer-specific chat format.
- Verified with controlled tests (`tests/test_evals.py` 10, `tests/test_code_examples.py` 6, two new page tests): every case starts broken and has a known solution the check accepts, a changed test file is flagged, a dead or slow model is a failed case not a crash, redaction removes planted secrets.
- Real runs on 2026-11-22 (made-up code only): NVIDIA `nvidia/nemotron-3.5-super-vl-120b-a12b` passed 6/6 in 73 s with no test-file edits. Local `gemma-3-4b-it`: 0/6 at first (gave up at the first error, once edited the test file), 2/6 after a nudge that sends an early give-up back to work once (single runs per case, so noisy).
- Not done: no model has been trained; the machine (RTX 3050 Laptop 4 GB, 15 GB RAM) only suits tiny LoRA runs. Not verified: that collected examples are enough or clean enough to train on, and the quality of the automatic labels on real use.
- Next exact acceptance task: turn on `/collect on`, use the Code page on a real project for a few days, then `/collect` to see the counts, correct labels with `/mark`, and check one saved file for anything private; later run `python -m fairy.evals --compare` after installing any new model.

## Voice dictation and the no-questions mode on the Code page (2026-11-22, Claude Code)

- Mic button on the Code page (`CodePage.mic`, `Dictation`). `Voice` (voice_ui.py) gained a `target`: when set, partial/final text goes to that box and its notices to its hint line instead of the chat box, the island or the status bar; `press(target=...)` sets it, the chat and island buttons clear it, and a wake word heard while the Code page is on screen dictates into it. The Code page never auto-sends dictated text (`voice_auto` is ignored there).
- New mode `auto` in `coder.MODES` and the page: edits and non-risky commands run without asking; `WARNED` commands still ask, `REFUSED` ones and secret files are refused as before, and the mode note tells the model it is not asked.
- Verified with controlled tests: `tests/test_code_page.py` (26) and `tests/test_coder.py` (30) pass, including dictation events (partial, final, unclear, chat mic still goes to the chat) and auto mode (ordinary command ran, `pip install` asked and rejected, `rm -rf` refused, `.env` refused). Screenshot at 1250×800 looks right. NOT verified: speaking into a real microphone on this page (the voice process was stubbed), a real model run in auto mode.
- Full suite: the island hover test and `test_deck` layout test fail; both also fail on the commit before this change (the deck one depends on tests that ran before it).
- Next exact acceptance task: on the Code page, tap the mic, say a Thai request, check the words, fix one, send; then switch to "ทำเลยไม่ต้องถาม" on a throwaway folder and confirm a safe command runs without a card asking while `pip install` asks.

## Code page like Claude Code (2026-11-22, Claude Code)

- New nav page "เขียนโค้ด" (`fairy/code_page.py`, `fairy/code_cards.py`). It reuses `CodeAgent`, now emitting events (`thought`, `plan`, `tool`, `decision`, `result`, `note`, `ask`, `done`, `stuck`) that become cards: thoughts, plan checklist, tool cards, diff cards with inline Allow/Deny, command cards, ask cards with option buttons. Header: folder, git branch chip, mode (ask / edits / read), token use, session history, file tree toggle, undo, new session. Slash commands, `@file` mentions with a suggestion popup, changes strip and `/diff`. Sessions are saved as JSON under the app data `code/sessions` (40 kept) and rebuilt from events; unanswered asks reopen as rejected. Cloud models still need the per-folder consent.
- Agent changes: `plan` action, Thai thoughts for Thai tasks, rule against editing a test just to pass it plus a card/report warning, edit-miss hint with closest lines, `stuck_in_a_loop` (same action + same result: nudge after the first repeat, `CodeError("stuck")` after `LOOP_STOP`=4 more), numbered tools with output previews.
- Verified: `tests/test_code_page.py` (22) and `tests/test_coder.py` (31) pass with scripted models; screenshots at 1250×950 look right. Real model (`gemma-3-4b-it` through LM Studio, my run of `code_live.py`): it first ran the tests three times, was nudged, read `calc.py`, proposed the right edit, the approval was clicked by the script (a simulated click, not a human), and the tests passed. Earlier runs without the loop stop failed (edited the test file; looped). Full suite: only the old island hover test fails; `test_deck` layout test failed once in a full run and passes alone (order-dependent, not investigated).
- Cloud model trial (the user's own NVIDIA key from the credential store, `nvidia/nemotron-3.5-super-vl-120b-a12b`, throwaway demo project, simulated clicks on Allow): the planted bug was fixed in 41 s in 5 clean steps (list, read code, read test, edit the code not the test, run tests: pass). A two-file task (fix `add`, add `subtract`, write its test, run all) passed in 8 steps, recovered from one missed edit by re-reading, and the report carried the test-file warning. `prism-ml/bonsai-27b` in LM Studio is a ~3 tok/s reasoning model and produced nothing in 280 s, so it is not usable here.
- Not verified: a human clicking the real buttons, 150% scaling, a larger model on a multi-file task, the final report repeats identical run lines (cosmetic). Commands run with the user's rights; there is no OS sandbox and no stop key beyond the stop button.
- Next exact acceptance task: the user opens the Code page on a real small project, asks for a fix, approves/denies in the cards, and checks `/undo`; then repeat on one of the user's real projects with the NVIDIA model (cloud consent dialog will appear).

## First real-model presentation, and what it changed (2026-11-22, Claude Code)

LM Studio was off; the local server was started with `lms server start` (still running; nothing was loaded, `gemma-3-4b-it` loaded on the first request). "ทำสไลด์เรื่องประชากรของประเทศไทย 8 หน้า สไตล์ทางการ" went through the real pipeline (real Wikipedia, real web research, real World Bank data, real model) three times.

- **Speed:** 65 to 90 seconds for 8 slides with `gemma-3-4b-it` (about 8 to 12 model calls).
- **First run (before changes):** the layout looked clean but the content was weak: slides with one bullet, a steps slide about how to calculate density (an off-topic Wikipedia hit), a one-row table, a second section slide numbered "06", and **no chart although World Bank data had been found** (the model's outline had not asked for one).
- **Fixes:** the outline is now tidied in code (`tidy_plan`: no repeated titles, at most one section and never last, a chart added after the first slide whenever real data exists, length kept); a slide that is too thin (fewer than 3 bullets, a column with fewer than 2, fewer than 2 stats or 3 steps, a one-row table) is asked for once more with what was missing, and a table that stays one row becomes words; sections are numbered 01, 02... by order; stat values may be longer; source addresses are shown readable; line charts show value labels only for 7 points or fewer.
- **Result:** 8 slides, a real line chart of the World Bank population series, four stat cards with numbers that match the National Statistical Office page that was read (70.3 million, 34.1 and 36.2 million by sex, 136 per sq.km), full bullet slides, no notes about removed numbers, a sources slide listing six sources with licences. Contact sheet looked at in the corporate theme. A sample file is in the project folder: `ตัวอย่าง-ประชากรไทย.pptx` (not committed).
- **Still weak:** the model's wording is plain; no photo was found for this topic (Commons has none under a free licence for the chosen articles); the section slide in the middle adds little; facts are only as good as the pages found (it quoted the NSO page correctly). **Nobody has opened the file in PowerPoint yet.**

## PowerPoint presentations made by Fairy (2026-11-22, Claude Code)

The user asked Fairy to make PowerPoint presentations: designed nicely, laid out well, in any style the user names, researched from sources that really allow it and matching the topic, with a question back when it does not know. Permission to install `python-pptx` was taken from "ทำให้หน่อย" after it was asked about.

**How to use.** Say "ทำสไลด์เรื่อง … 8 หน้า สไตล์ทางการ" (or "make a presentation about …"). The count, the style and English can be said in the request; if no topic is given Fairy asks, with buttons, and the answer carries on with the same request. The chat then shows one picture of every slide, the title, the theme, honest notes, and three links: open, save as… (a save dialog; nothing is written outside the app's own data folder until then) and show folder. Afterwards: "เปลี่ยนธีมเป็นแนวมินิมอล" (done without the model), "เพิ่มสไลด์สรุป", "สไลด์ 3 ให้สั้นลง" (the model edits the deck JSON). Settings, "สไลด์นำเสนอ": default theme, default number of slides, whether to add pictures.

**Design** (`deck_model.py`, `deck_layout.py`, `deck_preview.py`, `deck_pptx.py`): 7 themes (aurora dark tech, clean, corporate navy and gold, sunset, forest, mono, candy) and 12 layouts (title, section, bullets, two columns, compare with a VS badge, stats cards, chart, table, quote, steps, closing, sources). A layout is a list of plain shapes on a 1280 x 720 slide; the same list is drawn for the preview (QPainter) and written to the file, so they agree. Text size is chosen by measuring the text (Thai wrapped at word breaks), so nothing overflows; long text shrinks and extra bullets are cut. The file has real text boxes in Leelawadee UI with Thai language marks, native PowerPoint charts (bar, line, area, pie, donut, editable data), tables, pictures cropped to fit with their credit, speaker notes, a gradient background, 16:9.

**Research and honesty** (`deck_sources.py`, `deck_agent.py`): only when the user allowed web search. Sources: the ordinary web research (public pages, `robots.txt` obeyed), Wikipedia (CC BY-SA), Wikimedia Commons pictures **only under free licences** (CC BY, BY-SA, CC0, public domain; non-commercial, no-derivatives and non-free are refused) with author and licence as the credit, World Bank Open Data (CC BY 4.0) for charts when the request names a country and a measure, OpenAlex (CC0) for research topics. A last "sources" slide lists what was used with its licence. The model is asked in small steps (search terms, outline, one slide at a time) so a small model keeps to the form. **Numbers must come from the evidence or from the user's own words**: a stat, chart or table whose numbers are not found there is turned into words or dropped (the slide is reported), and a chart on real data is built from that data, never from the model's numbers. With the web off, the deck says it comes from the model's knowledge and should be checked, and has no charts.

**Found and fixed on the way.** Wikimedia answers 403 to httpx (apparently its header style) but 200 to `urllib`, so Wikimedia is read with the standard library, under the same limits (HTTPS, a short host list, no redirects, a size cap, run in a thread). This also repairs the existing Wikipedia fallback of the chat's web research, which would have failed in real use. Qt wrapped Thai text wrongly in slides until word breaks were added (a middle part of a sentence vanished).

**Verified.** `tests/test_deck.py` (40 tests) and 7 window tests: cleaning and layout fixing of a model's slides; every layout in every theme stays on the slide and its text inside its box; long Thai shrinks; pictures, credits, footers and the sources slide; every slide drawn; the file written and read back (slide count, charts, tables, pictures, notes, 16:9, Thai font, the app's own .pptx reader, every theme, every chart kind with missing numbers); licence, host, size and type checks for pictures with mocked servers; World Bank and OpenAlex parsing with a mock; failure of one source does not stop the others; the safe use of deck ids as folder names; keeping only the newest 30; the agent end to end with a scripted model (evidence reaches each slide's request, real data in the chart, an invented number removed, picture on the cover, sources, notes, a slide the model could not write, an unreadable plan, theme change without the model, an edit by the model that keeps pictures); topic, count, style and language found in the request; the whole path in the real window (background work with a stop button, the stored reply, the picture in the chat, open / save / folder links with patched dialogs, cancel writes nothing, bad links do nothing, default style mentioned, a topic asked for and the answer carried on, an online model asked first, a failure leaves the chat usable, settings saved). Real Wikipedia (Thai), World Bank data and a public-domain Commons picture were fetched once for real. The chat view and slide contact sheets (dark, clean, sunset) were looked at.
- **Not verified.** **No real model has driven the whole thing**: LM Studio was switched off after the first checks, so the quality of a 4B model's outline and slides, how often it breaks the JSON and how long a deck takes are unknown (about ten model calls; expect a few minutes locally). **No PowerPoint, Google Slides or LibreOffice was available**: the file was checked by python-pptx, the app's own reader and the preview only, so how it looks and whether PowerPoint opens it without a repair prompt is unconfirmed. Fonts: Leelawadee UI is on Windows; other systems substitute and may shift text. Wikipedia search sometimes picks a poor article for a topic; the model's search terms help. The World Bank API was slow on this network (14 s limit). Pictures are limited to Wikimedia; there is no image generation. The stop button works (it ends the background request) but was only tested by the window test of the cancel path, not while a real model was writing.

**Next acceptance task:** with LM Studio on, say "ทำสไลด์เรื่องประชากรของประเทศไทย 8 หน้า สไตล์ทางการ", watch how long it takes, open the file in PowerPoint (or save and open it elsewhere), and note: layout problems, text that does not fit, wrong facts, whether the numbers match the sources slide, and whether the chart can be edited. Then try a larger model.

## Real-model trial of formatting, charts, memory and the companion (2026-11-22, Claude Code)

First run of this session's features against **LM Studio with `gemma-3-4b-it`** (text; it also read a picture). Everything below was run through the real app code, not stand-ins; the screenshots were looked at.

**What worked**
- **Tables** (asked "แบบตาราง"): a real Markdown table every time (6 of 6 runs), rendered with the tinted header and stripes. The *content* of the table is the model's guess (it invented VRAM sizes), as expected from a 4B model.
- **Charts and diagrams, first attempt with the instruction text alone: about half.** Bar 1 of 2, pie 0 of 2 (it made a table), line 2 of 2, flow 0 of 2, and once it invented a GPU temperature ("ทำกราฟอุณหภูมิ GPU ของฉัน" with no data). Findings and fixes:
  - A short reminder appended to the end of the message the model sees (never stored, only when the words say กราฟ/แผนภูมิ/chart/graph or แผนผัง/ผังงาน/diagram: `persona.drawing_hint`) raised it to **9 of 9** for bar, pie and line, 3 of 3 without inventing numbers when no data was given, and 3 of 3 tables still fine.
  - The chart reader now also accepts the shapes the model really wrote: one series per pie slice, `items`/`slices`/`rows` lists, `amount`/`y` keys. A flow written as a numbered list (with links) is read as steps in order, with each step cut to 38 characters.
  - The chart instructions were shortened and the call-out box instruction removed (the model used `[!TIP]` in the middle of sentences, which never renders as a box); the renderer still supports boxes.
  - End to end in the app: the bar chart and an 11-step flow were drawn from the real replies.
- **Memory learning** on four personal messages and one question: it kept "ชื่อท็อป", "นักพัฒนาซอฟต์แวร์", "กำลังทำโปรเจกต์ Fairy" (importance 5), "ชอบส้มตำปูปลาร้า", "ฟัง The Weeknd ตอนทำงาน" in sensible categories, learned nothing from the question, and showed the notice. The Memory page and brain showed them.
- **Companion:** with a picture (a snapshot of the Fairy window, not the user's real screen) it said, in character, that the user seemed to be busy with sales data, which was what was on that window, so the 4B model reads pictures well enough; without a picture it started a chat using something it remembered. Both were short and in Thai.

**A real gap found and closed.** Given "ผมเป็นโรคภูมิแพ้ และเงินเดือน 50000 แต่ชอบกินกาแฟดำ" the model reworded the sensitive facts ("มีอาการแพ้บางอย่าง", "รายได้ประมาณห้าหมื่นบาทต่อเดือน") and the filter on its answer let them through, and it also returned a password it was told. Now a message that touches secrets, health, money, legal matters, religion, politics or intimate life is **never sent for learning at all** (`worth_learning`), the word list is wider, and the answer filter stays as a second line. Cost of this: a message that mixes a harmless fact with a sensitive one teaches nothing; the user can say "จำไว้ว่า …".

**Still open**
- Each message costs about **1,700 to 2,200 input tokens** on this model (the persona and the memory block); the formatting rules added to the persona this session are part of that. A small local GPU feels it; trimming the persona is a worthwhile next step.
- The 4B model sometimes asks a question back ("ASK:") instead of drawing, even when numbers were given.
- Category choice by the model and by keywords is imperfect (a trip plan was filed under "projects").
- Not tried: a vision-capable model on the user's real screen, reading aloud of a remark, music with a real player playing, the bigger models in LM Studio (`google/gemma-4-e4b`, `prism-ml/bonsai-27b`).

## A fuller memory with categories, careful learning and a 3D brain (2026-11-22, Claude Code)

The user asked for a memory that can keep everything in every category, recalls the right thing for each situation after careful filtering, and a page showing how memories connect as a 3D model brain. Answers given: Fairy may learn from chats by itself with careful filtering and a notice every time; screen content is **not** stored (the companion answers on the spot).

**Memory model**
- 12 categories (about you, likes, work & study, projects, tech & setup, habits, people & pets, goals & plans, events, feelings & chats, health, other). A new memory gets its category from its words (`memory.classify`, specific kinds win ties) and the user can change it in the list. New columns `category`, `importance` (1 to 5), `uses`, `last_used` are added to old databases without losing anything; capacity rose from 200 to 600. `store.memories()` keeps its old four-field shape; `store.memory_items()` returns the full `Memory` rows.
- **Recall by situation** (`memory.recall`): when everything fits the model gets everything; when it must choose, each memory is scored by relevance to the message, a bonus when its category matches the situation (code, food and music, people, dates, feelings, goals...), a bonus for "about you" facts, importance, freshness and how often it was useful; only then are `uses`/`last_used` updated. The companion uses the same recall.

**Careful learning** (`memory.worth_learning`, `LEARN_SYSTEM`, `accept`, `MainWindow.learn_from_turn`)
1. After a finished ordinary chat reply, a cheap check asks whether the user's message says something about themselves (first person plus a signal word, 12 to 800 characters, not a code command). Questions, requests and commands never reach the model.
2. If so, one short extra request goes to the same model (counted under the usage kind "เรียนรู้ความจำ"): pick at most 3 lasting facts, as JSON. Memories already known are shown to a local model so it can skip them, and to an online model only if the user allowed memories online.
3. Whatever comes back is filtered again by code: not secret (passwords, keys, card numbers, OTP...), not sensitive (health, money, ID numbers, addresses, religion, politics, intimate life), 6 to 140 characters, not already known or a near copy, valid category and importance.
4. **Every time something is kept** the user is told on the island and under the reply ("จำไว้แล้ว: …") with a delete button; the Memory page tags it "เรียนรู้เอง". A switch on the Memory page turns learning off. Nothing about the screen is learned.

**The Memory page** has the new learning switch, category chips with counts that filter both the list and the brain, a category chooser on each row, and "used N times" notes.

**The brain** (`fairy/memory_graph.py`, `fairy/brain_view.py`): two hemispheres, a cerebellum and a stem drawn as a grid and a dusting of points, with each memory a glowing point placed where its category lives (goals and work at the front, events at the back, likes on the left, people on the right, tech on top, habits low, feelings deep), the same place every time. Lines join related memories (shared words by character pairs, shared Latin words, the same category, saved the same day; at most three from each point, none weaker than 0.2). Drag to turn, scroll to zoom, click a point to see its links highlighted with lights running along them, Left/Right keys step through points, Escape lets go; it turns slowly by itself unless reduced motion is on. It is hand-drawn 3D (rotation, perspective, depth sorting) with QPainter, no GPU library. Selecting a point shows its text, category, importance, links and date under the brain.

- **Verified.** `tests/test_memory_brain.py` (28 tests: categories, the first filter, answer parsing, the keep rules, recall by situation and score, migration of an old database, the brain's places and links, hit-testing, click, drag, wheel, keys, accessibility description, filter, animation only while shown, 399 memories) and 6 window tests (a full learn-notify-undo round, none from questions or when switched off or from commands, no repeats and the known list shown to a local model, not shown to an online one, recall by situation and counting only when it chose, the page's chips, rows, brain and switch). Screenshots of the page and the brain were looked at.
- **Not verified.** No real model has picked memories: whether `gemma-3-4b-it` returns valid JSON, how good its choices are, how often it over- or under-remembers, and the extra time and tokens of one more request per personal message on a small local GPU are unknown (the first filter keeps most messages from triggering it). The category rules are keyword based and Thai-first, so some memories will land in "other" or the wrong category until the user moves them. The brain's look at 150% scaling, with many hundreds of points on a weak PC, and its use with Narrator beyond the description and Left/Right keys were not checked. The links are a text-overlap measure, not meaning, so related memories with different words will not be joined.

**Next acceptance task:** with LM Studio, say a few personal facts over several messages ("ฉันทำงานเป็น…", "ฉันชอบ…", "แมวฉันชื่อ…"), look at what was remembered and announced, delete a wrong one, then ask for a recommendation and see whether the right memories come back; then open the Memory page and judge whether the brain is useful.

## Companion mode: Fairy starts a chat by itself (2026-11-22, Claude Code)

The user asked for a setting for "every how many minutes or seconds" at which Fairy talks to them, can look at the screen to see what they are doing, and speaks to the situation in the character they set; they also said it may chat about other things to cure loneliness. Answers given: show the text on the island and speak it aloud; online models and sending the screen picture to them are allowed; "keep and show it" was not asked of screen content (nothing about the screen is kept).

- **Settings, "ชวนคุย"** (off by default): a switch; "every N seconds or minutes" (20 seconds to 2 hours, the unit converts the number); look at the screen sometimes; also say it aloud; allow an online model and send it the screen picture in this mode (on, as the user allowed); stay quiet when an app is full screen and when the user is away; a "try it now" button that runs one turn with the saved settings.
- **How a turn goes** (`fairy/companion.py`): the timer fires at the interval with ±15% give. Fairy stays quiet if: the mode is off, no model, a reply or screen task is running, the microphone is listening, transcribing or speaking, no keyboard or mouse for 10 minutes, an app covers a whole screen (when the quiet switch is on), or the model is online and not allowed. Otherwise, about 65% of the time (always when "try it now") it hides its own windows for 0.22 s, takes a picture of the screen under the mouse, reduces it in memory (JPEG, 1280 px) and sends it with the request; the rest of the time it chats about something else (how the day is going, what the user likes from memory, the time of day, the music playing). The request carries the persona, the memory the user chose, the last four messages of the open chat, the last six remarks (so it does not repeat itself) and an instruction to say one or two short Thai sentences in character, to not read private text or numbers from the screen, and to answer `SKIP` when there is nothing worth saying. `SKIP`, an empty answer or a failure shows nothing and tries again at the next time.
- **What the user sees:** the remark is saved in the open chat as a message from Fairy (a new chat titled "ชวนคุย · …" if none is open), is shown in the island's reply card unless the user is typing there, is read aloud when both the companion's voice switch and "read replies aloud" are on (otherwise the soft reply chime plays), and its tokens are counted under the usage kind "ชวนคุย". Answering it in the chat or the island carries on from it.
- **Chat history fixes this needed:** a chat can now start with, or hold, several messages from Fairy. `chat_context` keeps what Fairy said first and two remarks in a row (and still drops a reply whose question was cut away), and the provider joins same-side neighbours and adds a short opening user line so that every chat template (including Gemma's, which rejects non-alternating roles) accepts it.
- **Verified.** `tests/test_companion.py` (17 tests: interval limits and conversion, the ±15% variation, every reason to stay quiet, the Windows idle and full-screen calls, the instructions with and without a picture, music, time of day, earlier remarks, which answers are kept, the turn shape sent to models, storage) and window tests (a remark is requested with no picture, kept in a new chat and shown on the island; with the screen a real JPEG goes with the request, the windows come back and the capture flag clears; SKIP and a failure change nothing and the timer keeps running; busy, off, and online-not-allowed stay quiet while "try it now" still works; the timer follows the settings; speaking only when both switches allow; an island draft is not interrupted; the reply to a remark has the remark as context in a valid order; the Settings controls save and convert) plus two `chat_context` tests. The settings page was captured and looked right.
- **Not verified.** No real model has written a remark: how in character, how short, how well it reads a real screen, how often it chooses SKIP and whether a small local model such as `gemma-3-4b-it` copes with a picture are unknown. The real foreground-window and idle checks ran only as calls (their values on the user's PC were not compared with what the user sees). Reading aloud used the stand-in voice start, not real speech. How it feels at short intervals (for example every 30 seconds) is a judgement for the user; the shortest allowed is 20 seconds. The screen picture goes to an online model without a per-run question, because the user allowed it in advance; turning off the switch in Settings brings the old behaviour back for this mode.

**Next acceptance task:** with LM Studio and a vision model (and, if wished, an authorized online model), set 30 seconds, press "try it now" a few times while working in different apps, and note whether the remarks fit the screen and the persona, whether SKIP is too frequent, and whether it ever mentions private content.

## 2.5D loading animations and music on the Dynamic Island (2026-11-22, Claude Code)

The user asked for a new, beautiful 2.5D look for "thinking" and "working", and an animation while music plays in Spotify, YouTube or other apps. Answers given: install the Windows media package; GitHub examples may be used.

- **`fairy/loader25d.py`** draws isometric blocks with QPainter (lit top, lighter left side, darker right side, a soft shadow that shrinks as a block rises): **thinking** is three blocks that rise and fall in a wave; **working** (streaming, web search, screen control) is a 2 by 2 floor whose blocks lift in turn around the square; **music** is five pillars dancing, resting low and still when the music is paused. The picture is a pure function of time, loops without a jump, and is a fixed calm frame when reduced motion is on. The header slot grew from 36x24 to 44x30; the microphone's four level bars are unchanged.
- **Music** (`fairy/media_session.py`): every 2 seconds a background thread asks Windows (System Media Transport Controls, the same source as the volume pop-up) for the title, artist, app and playing/paused. A playing track wins over paused ones. The island shows the pillars and "♪ Title — Artist" in a slightly wider pill while idle; Fairy's own work (thinking, working, listening) takes the place of the music and it comes back afterwards. Nothing is recorded and nothing is sent; a switch in Settings, Island ("แสดงแอนิเมชันและชื่อเพลงบน Island…", on by default) stops the reading.
- **Installed with the user's permission:** `winrt-Windows.Media.Control` (MIT, the same PyWinRT project as the OCR parts), the optional extra `pip install -e .[music]`.
- Fixed on the way: the text on the pill was cut to a width that counted the widening twice when the pill was already wide; it now counts it once, so a long Thai title ends with "…" before it reaches the eye or the animation.
- **Verified.** `tests/test_music.py` (12 tests: every picture draws inside its box in both themes, same time same picture, loops, lit top and darker sides, paused music is still, track and app names, which track wins, the watcher announces only changes and survives a failure, the real Windows call returns a track or nothing) and two window tests (the island's mode, text, visibility and timer through music, pause, thinking, working, reduced motion and the setting off; the Settings switch starts and stops the reading). Frames were drawn and looked at in both themes, and the real island was captured with the thinking, working and music states (also with a long Thai title).
- **Not verified.** Music was checked only against this PC's real Windows API (a paused Chrome tab was listed) and scripted readings; no Spotify or YouTube was playing while testing, so the playing state with a real app is unchecked. The dancing is not driven by the real sound (it is a lively pattern while the player says "playing"). Album art and play/pause buttons were not built. The look on the user's own screen, at 150% scaling and with Narrator, is unchecked.

## Charts, flow diagrams and call-out boxes in replies (2026-11-22, Claude Code)

The user asked for graphs and "other things" that suit the situation, in the chat that already looks like ChatGPT.

- **What a reply can now contain** (`fairy/charts.py`, `fairy/rich_text.py`): a bar, line, area, pie or donut **chart** (a fenced block ```chart with JSON: type, title, unit, labels, series; pie and donut also take `values`), a **flow diagram** (a block ```flow with lines such as `A -> B -> C`; shared names join paths; long chains go down the page), and **call-out boxes** (a quote that starts with `> [!NOTE]`, `[!TIP]`, `[!WARNING]`, `[!IMPORTANT]` or `[!CAUTION]` gets a coloured box, icon and Thai label). Task lists (`- [ ]`) already show as check boxes. They are drawn with Qt itself in the colours of the current theme, with no new package and no network; nothing in a block is run.
- **Checking.** A block is read as JSON or plain lines and limited (40 labels, 6 series, 10 pie slices after grouping the rest, 16 flow steps); numbers may be written as "1,200" or "35%"; missing numbers are skipped. A block that cannot be read stays an ordinary code block so the user sees what the model wrote. While a reply is still arriving, a block that is not finished shows "กำลังวาดภาพ…", and a flow is drawn as far as it has come.
- **In the chat and on the island.** Pictures are drawn at the width of the message and the screen's pixel density, drawn again when the window is resized, cached while a reply is laid out many times, and rebuilt whenever a conversation is reopened (the stored reply keeps the block). Copying a message gives each chart as words ("กราฟแท่ง: ยอดขาย (บาท) — ม.ค. 100, …"). The island's finished reply draws them too.
- **The model is told how only when it helps.** The instructions for chart, flow and call-out blocks (`persona.DRAWINGS`, about 800 characters) are added only when the message mentions a graph, chart, diagram, flow, comparison, proportion, trend or steps (`wants_drawing`), so ordinary chat does not pay for them in tokens.
- **Reading aloud** skips a chart block and the `[!TIP]` marks.
- Fixed on the way: re-laying out a message while it was being resized could replace the document half way; it now waits.
- **Verified.** `tests/test_charts.py` (21 tests: every chart kind and alias, shortcut forms, number checks, refused blocks, pie grouping, words for a chart, drawing in both themes at several widths and with awkward data such as all zero, negative, huge, 40 long labels and six series, flow parsing and loops, adjacent blocks become separate pictures in order, unreadable blocks stay code, the waiting note, Thai word breaks never reach the data, call-out boxes, redraw on resize and copy as words, guidance only when asked, not read aloud) and three window tests (a chart appears while the reply is still streaming and again after reopening the chat; the guidance is sent only for a message that asks for it; the island reply). Real screenshots of the app window with a bar, line, donut, flow, two call-outs and a task list were checked in dark theme (the rendered table and code were checked in light theme earlier).
- **Not verified.** No real model has produced these blocks: whether `gemma-3-4b-it` writes valid chart JSON, keeps to real numbers rather than inventing them, or over-uses charts is unknown, and the instruction text may need tuning. Charts were not checked in the light theme or at 150% scaling, only the island's unit test (not its look) covers the island, and a chart is a picture: it cannot be selected, and a screen reader hears only the message text around it (the data is available through copy).

**Not built** (judged less useful now): scatter plots, stacked or horizontal bars, secondary axes, Mermaid, maths formulas, image generation, a "copy code" button, and charts the user can click. Say if one is needed.

**Next acceptance task:** with a real model ask "ทำกราฟเปรียบเทียบ …" with numbers you give, and "อธิบายขั้นตอน … เป็นแผนผัง"; look at the result in both themes and at 150% scaling, and tune `DRAWINGS` if the JSON is wrong or charts appear when not wanted.

## Chat replies laid out like a finished page (2026-11-22, Claude Code)

The user asked for the big chat window to arrange a reply more beautifully while it speaks, with a real table where a table fits, in the manner of ChatGPT.

- **Formatted while it arrives.** The reply used to be plain text until it finished. Now every update (about 45 ms, slower when the text is long, up to 400 ms, so typing stays smooth) re-lays out the whole reply as Markdown, so headings, lists, code and tables appear as they are written. A table shows as a table once its separator line has arrived.
- **`fairy/rich_text.py` (`polish`)** restyles the document Qt builds from Markdown, with the palette of the current theme (checked dark and light): tables with soft lines, 8 px padding, a tinted bold header, striped rows and full width; headings with room above (the two largest in the accent colour); fenced code on a darker card in Cascadia Mono / Consolas with the Thai text falling back to a Thai font at a readable size; `inline code` on a soft chip; quotes on a tinted bar; paragraph and list spacing. The island's finished reply uses it too.
- **The model is asked to format** (`persona.FORMATTING`): headings, numbered steps, bullets, bold for key words, code blocks with a language, and a Markdown table when comparing several things across several aspects or when the data is rows and columns; plain sentences for short or chatty answers and for anything that will be read aloud.
- **Reading aloud** (`thai_speech.prepare`): a table row is read as a list ("โมเดล, ขนาด."), the line under a header and horizontal rules are not read, no "|" or "---" is spoken.
- Also fixed: a new syntax highlighter was created on every redraw of a message with code; there is now one per message.
- **Verified.** `tests/test_rich_text.py` (6 tests: table lines, header, stripes, restyling twice without piling up, heading/code/quote/inline styling, text unchanged, no extra highlighters, speech of tables) and a window test that streams a table in two parts and finds a real table in the message before the reply finishes. A real screenshot of the app window was taken in dark and light themes with a sample reply (table, headings, lists, quote, Python and Thai code, rule) and looked right. Cost measured: laying out and restyling a 12 000-character reply takes about 36 ms.
- **Not verified.** No real model was asked to produce tables: how often `gemma-3-4b-it` actually writes good Markdown tables, and whether it over-formats short answers, is unknown. Qt's Markdown has no "copy code" button, no per-column alignment control and draws horizontal rules in a fixed colour. A very wide table is squeezed to the width of the chat (text wraps in cells) and does not scroll sideways. Only the main chat window and the island reply were checked; the 150% display scaling was not.

**Next acceptance task:** with a real model, ask for "เปรียบเทียบ … เป็นตาราง" and "อธิบายขั้นตอน …" and look at the result at 100% and 150% scaling; adjust `FORMATTING` if the model formats short answers too much.

## Coding mode, like Claude Code (2026-11-22, Claude Code)

The user asked for a Claude-Code-style coding mode, usable on Fairy's own project and on any other folder, with a local or an online model. Stages 1 to 3 of the roadmap plan are built: read and explain, edits with an approved diff, and tests and commands with approval. Stage 4 (iterating until tests pass) works through the same loop but only as far as the model is able.

**How to use**
- Type `โค้ด: …` or `code: …` in the chat or on the Island, for example `โค้ด: อธิบายว่า window.py ทำอะไร` or `โค้ด: แก้บั๊กให้เทสต์ผ่าน`. The first time Fairy asks for the project folder; the choice is saved and can be changed in Settings, "เขียนโค้ด". `โค้ด: ย้อนกลับ` (or `code: undo`) restores the last changed file.
- A question Fairy asks mid-task (with buttons) carries on with the same task when answered.

**What it does** (`fairy/coder.py`, `fairy/code_tools.py`, `fairy/code_ui.py`)
- One JSON action per model turn: list, read, search, edit, write, run, ask, done, stuck (the same provider-agnostic style as the screen agent, so any chat model can try it). 25 steps and 15 minutes at most; history is trimmed to the task plus the last 14 messages; a model that does not answer in the format three times in a row stops the run.
- **Sandbox.** Paths are resolved inside the chosen folder only (`..`, drives, UNC and `~` are refused, links are followed before the check, though that is not tested). Secret files (`.env*`, `*.pem`, `id_rsa`, `secrets.*`, `passwords.*`, key files) can be neither read, listed, searched nor written, but code that is merely named `credentials.py` or `tokens.py` is fine. `.git` and dependency/build folders cannot be written. Files over 400 KB and binary files are not read; reads are limited to 250 lines.
- **Changes.** `edit` replaces text that appears exactly once; `write` creates or replaces a file. Every change shows a coloured diff in an always-on-top dialog whose default button is "ไม่อนุญาต"; nothing is written before "อนุญาต". Old copies go to a checkpoint folder outside the project (`<app data>/code/checkpoints`) and CRLF/BOM are kept. Files cannot be deleted.
- **Commands.** Run without a shell (so `&&`, pipes and redirects are only arguments), in the project folder, 120 s limit, secret-looking environment variables removed, output trimmed to 8000 characters. Plain tests and checks (unittest, pytest, ruff, read-only git, npm/cargo/go/dotnet test) run without asking; any other command shows the exact command and needs "อนุญาต"; formatting disks, `shutdown`, `rm -rf`, `rd /s`, `del /s`, registry deletes and the like are refused outright and never asked about. The project's own `.venv` is used for Python when there is one.
- **Cloud.** With an online model Fairy first asks, once per folder per run, before any file content can be sent; no means nothing is read. A local model keeps everything on the PC. Tokens are counted under the usage kind "เขียนโค้ด".
- **The report is Fairy's, not the model's:** the closing message lists the files really changed (+added −removed), changes the user refused, and each command with pass/fail by exit code, so "all tests pass" from a model is never believed.

**Verified (controlled)** — `tests/test_code_tools.py` (13 tests: sandbox and secret rules, limits, edit uniqueness, CRLF/BOM, checkpoint and undo, safe/refused/asked commands, no shell, environment stripping, timeout, truncation, with real subprocesses) and `tests/test_coder.py` (17 tests with a scripted model: read-only answer, approved edit then a real unittest run, failed command is reported as failed, rejected change, unapproved command not run, refused command never asked, secret and outside paths refused, bad replies, step limit, stuck, ask and no-ask, history shape, new file, undo). Window tests (6) drive the real chat with a scripted model and a stand-in approval dialog: the file is unchanged while the dialog is open, changes after "allow", restored by undo, untouched after "deny", the cloud consent is asked and a "no" reads nothing, no folder chosen stops cleanly, Settings saves the folder, and the real dialog defaults to "don't allow". Found and fixed by these tests: the status text key was doubled and would have raised on the first step.

**Not verified**
- No real model has driven it. How well a model such as `gemma-3-4b-it` follows the JSON format, picks `old` text that matches exactly, and fixes a failing test is **unknown**; small local models are expected to be weak at multi-file work, so try a larger or online model first.
- The approval dialog was shown only offscreen with stand-ins for the click; look and wording on the real desktop are unchecked. There is no stop key like the screen agent's yet.
- Commands run in the user's session with the user's rights; the allow list and the approval are the protection, not an operating-system sandbox. A command the user allows can do whatever the program can.

**Next acceptance task:** with LM Studio open (or with an authorized online key), ask `โค้ด: อธิบายโปรเจกต์นี้` on a small project folder, then `โค้ด: แก้ …` for a failing unit test, and record whether the model finishes, how many steps it needs, and whether the diffs are sensible.

## Search that answers briefly, and translating the screen over itself (2026-11-22, Claude Code)

The user asked for two things and allowed the use of anything from GitHub: better web search with short answers and no source links shown, and "translate this page" drawn over the original text.

**Web search**
- **Better queries** (`research.plain_query`, `search_queries`): politeness and filler are taken off the question ("ช่วยค้นหาข้อมูลเรื่อง … หน่อยนะคะ", "please search for …") without damaging words that merely start like a filler (หาดใหญ่, ช่วยเหลือ). A Thai question about a product also searches its English name with the model number kept (`RTX 5090 2026`), and a recent-news question adds the year. Up to three searches, the same engines as before.
- **Short answers**: the instructions given with the evidence now ask for the direct answer in the first sentence, then at most three short sentences or bullets, about 80 words, no mention of websites, no citation numbers, no links, one short sentence when sources disagree or support is thin. If a model still writes `[1]` or a link, a streaming filter and a final cleaner remove them (a mark split across pieces is handled; `[1, 2]` and Markdown or bare links go too).
- **Sources hidden by default**: the list under an answer and on the island is now a setting (Settings, web: "แสดงลิงก์แหล่งข้อมูลใต้คำตอบ", off by default). The sources are still **saved with each answer**, as the project requires; turning the setting on lists them, also for old answers.
- Tests: query rules (filler, place names, English variant, year, deep), the citation filter and cleaner, the new instruction text, the window test for hidden and shown sources and the cleaned stored answer. Not run live: no real model or real search was tried with the new wording, so how short and how accurate the answers are on real pages is unmeasured.

**Translating the screen over itself**
- Say "ช่วยแปลภาษาหน้านี้หน่อย", "แปลหน้านี้เป็นไทย", "translate this page to Japanese" (a language other than Thai can be named; tone marks may be missing). Fairy hides its own windows, takes a picture of the screen under the mouse, **reads every line of text with the OCR built into Windows** (no model, no network, 0.1 to 0.5 s), has the chosen model translate the lines (numbered lines in, numbered lines out, in batches of 18, one more try for lines the model dropped, at most 90 lines from the top), and then lays a window over the screen that fills each line's box with the colour around it and writes the translation in the colour of the old letters, so light text on a dark header stays light, links stay blue and a blue button stays blue. The overlay lets every click and key through; a bar at the top of the screen has "ต้นฉบับ" (see what is underneath) and "ปิดคำแปล", and it closes itself after three minutes. The chat records the request and what Fairy did, with no model reply.
- Messages about one piece of text ("แปลข้อความนี้หน่อย") are not screen translations: they take the look-at-the-screen route and the model answers in the chat. The switch in Settings ("ให้ Fairy แปลข้อความบนหน้าจอทับของเดิมเมื่อฉันสั่ง") is on by default. With an **online model** Fairy asks once per run before the screen's text is sent, and does nothing if refused; with a local model nothing leaves the PC. Translation tokens count on the Usage page as "แปลหน้าจอ".
- **Installed with the user's permission** (the user said anything from GitHub may be used): `winrt-Windows.Media.Ocr`, `winrt-Windows.Graphics.Imaging` and `winrt-Windows.Globalization`, 8.9 KB, 22 KB and 20 KB, from the PyWinRT project, MIT, which the app already uses. They are the optional extra `pip install -e .[translate]`. They only give Python access to Windows' own OCR.
- **Verified, controlled and real.** Real Windows OCR on a generated page read all five lines exactly with correct boxes (e.g. x 40, y 31, width 397 for the header). Window tests drive the whole path with a stand-in model: the overlay is up with the translated boxes, the model was asked with the translation instructions and the usage kind, the chat has the request and the done message, consent is asked and refusing sends nothing, the switch turns it off, a blank page says why and the model is not asked. Overlay tests: sampled background and ink colours, every old text box fully covered and nothing painted elsewhere, text fitted or wrapped to its space, flags (transparent to input, no focus for the bar). On the user's real screen (1920×1080) the grab, OCR and painting ran: 211 lines in 0.46 s, painting 200 boxes in 0.05 s. Only counts were printed; the screen's content was not looked at.
- **Limits.** The overlay is a snapshot: if the page scrolls or changes it no longer matches, so it must be closed and asked for again. **Windows here has OCR for English only**, so English to Thai (or another language) works, and translating into English from Thai or Japanese needs that language's OCR pack from Windows Settings (Language and region, install Optical character recognition); Fairy says so. Small local models may drop or garble lines and are slow on a full screen; the cap of 90 lines is a guess. Over a gradient or photo a flat patch of the sampled colour can show, and a translation longer than its original may run past its box when nothing is beside it. Text in images, video and games is not read well. No real model has translated a real screen, so translation quality is unmeasured. Fairy must be restarted.

## A better Thai reading voice, and a plan for a Fairy-like voice (2026-11-22, Claude Code)

**What was found.** The old project `D:\FAIRY` keeps the same Thai voice Fairy already uses: Meta MMS-TTS Thai, fine-tuned by VIZINTZOR (FEMALEV2), converted to ONNX by `tranhuyluyen`, pinned to the same revision (`3f78c56…`), licence CC BY-NC 4.0 (personal, non-commercial use; credited in `THIRD_PARTY_NOTICES.md`). Windows here has only English voices (David, Zira, Mark). So the gain is not a new model file but how the text is prepared and read, which the old project did better.

**What was changed (the quality step)**
- `fairy/thai_speech.py` rewrites a reply the way a person would read it before it reaches the voice: numbers as Thai words (2026 → สองพันยี่สิบหก, 35,500, decimals, clock times, phone numbers digit by digit, Thai digits, percent and money signs), about 90 common English words and tech terms as their Thai reading (GPU, Chrome, API, Fairy → แฟรี่ …), unknown short acronyms spelled by letter, markdown, links, code blocks and emoji removed. This matters because the model only knows the digits 0, 1, 2 and 4 and silently skipped everything else: on a sample sentence the old path produced **4.5 s of speech for text that takes 9.0 s to say**, losing the time, the price and the English terms.
- The reply is cut into pieces of at most 90 characters at sentence ends and spaces, never in front of a tone mark, with a pause after each by its punctuation (full stop 0.28 s, question 0.30, newline 0.34, comma 0.12). One audio stream is kept open for the whole reply instead of one per fragment.
- The local Thai voice now comes first for Thai text (Windows' Thai voice only if the model is absent); English runs go to the Windows English voice, and are skipped rather than stopping the reading when no English voice exists. The model is loaded once and given back after 30 s of silence. It is found in the Hugging Face cache, else in `D:\FAIRY\assets\tts-th-female` (or the folder in `FAIRY_THAI_VOICE`). Output is lifted by a fixed gain of 1.3 (the model's own peak is about 0.5).
- **Styles** (Voice options, "สไตล์เสียงอ่านคำตอบ"): natural; **Fairy, calm and measured** (a steadier model setting, 8% slower, pauses stretched 25%); bright (5% quicker, pauses shorter). The style travels with each message to the voice process.

**Measured, on this PC with the real model** (CPU only): model load 1.5 s; synthesis runs at about 0.3 of real time (a 9 s sentence takes about 2.9 s), so reading can start within about a second and keeps ahead of playback; style lengths 9.0 s natural, 9.8 s calm, 8.7 s bright for the same sentence; no NaN, peak 0.5 to 0.74 after gain, RMS about 0.11. Three demo files were produced for listening. **Nobody has listened to them in this session**, so how natural the voice sounds, and whether "calm" sounds like Fairy, is for the user to judge.

**Speaking speed (2026-11-22, follow-up).** Voice options now also has "ความเร็วในการพูด": 70%, 85%, 100%, 120% and 150% (default 100%). The speed divides the voice model's length scale (so it is combined with the chosen style), shortens the pauses in step, and is sent to the Windows English voice as its speaking rate; values outside 0.5 to 2.0 or damaged settings fall back safely. Measured with the real model on one sentence: 10.45 s at 70%, 8.66 s at 85%, 7.68 s at 100%, 6.61 s at 120%, 5.27 s at 150% including pauses. Not listened to: how clear very fast or very slow speech sounds is for the user to judge, and the model changes pitch and rhythm slightly with length scale. A window test checks the dialog saves style and speed and that they travel with the text.

**Tests.** `tests/test_thai_speech.py` (11): number words from 0 to 2,500,000 and the special forms (เอ็ด, ยี่), decimals, clock, phone and Thai digits, English words and acronyms, markdown/link/code/emoji cleaning, piece order, pauses, cutting rules, the older project's voice as a fallback (and not for downloads), the style scales, speaking pieces in order with stop, and the missing-voice cases. The whole suite was run offscreen.

### Plan: a voice close to Fairy

Fairy's character (see `persona.py`): calm, composed, analytical, restrained, dry humour, caring through useful help; Thai first. The target is a young adult female voice, steady and soft, unhurried, with short clean pauses and little vocal "drama". It is an original character, so this is voice design, not copying a person.

1. **Write the voice brief** (above) and 10 test sentences: greetings, numbers and dates, a Thai-English mix, an apology, a dry joke, a long explanation, a warning.
2. **Candidate listening test on the user's speakers** (blind A/B), measuring real-time factor, RAM and time to first audio on this PC:
   - *Current MMS Thai female V2 with the three styles* (done, CPU, about 110 MB, CC BY-NC 4.0).
   - *VachanaTTS* (VIZINTZOR, VITS on Piper code, ONNX, CPU or GPU, voices th_f_1 and th_f_2 and two male, 22.05 kHz, repository tagged MIT, about 60 MB per voice), installable with `pip install vachanatts`.
   - *VaniraTTS* (VIZINTZOR, ONNX, speakers 1 to 4 with two female, licence not verified).
   - *F5-TTS-THAI* (flow matching, CC BY 4.0, zero-shot voice cloning from a short reference clip, much more natural but heavy; likely needs a GPU, and the model card says long text and some words are still wrong). *ThonburianTTS* (academic, E2/F5 based) and *OpenJaiTTS* (CC BY-NC) are further options to try if a GPU is used.
3. **Shape the chosen voice into "Fairy"** with a small, adjustable preset: model prosody settings, a slight pitch or tempo change with compensation, warmth equalisation, light compression, no reverb; tuned by ear with three knobs and saved as the "Fairy" style.
4. **Cloning only with permission.** A reference clip may be the user's own voice, a voice actor who agrees in writing, or a licensed dataset. Voices of existing characters' actors or real people are not to be cloned without consent; the licences of the base models (CC BY-NC) also forbid commercial use.
5. **Wire the winner in as an optional extra** (`pip install -e .[voice-hq]`, model download only with consent), keeping the MMS voice as the fallback, and a switch in Voice options.
6. **Acceptance:** the user prefers it over the current voice in a blind test on 8 of 10 sentences; first audio within about 1.5 s of the reply on this PC; numbers, dates and English terms all spoken; memory freed 30 s after speaking.

**Not done / not verified.** Nothing above step 1 of the plan was installed or tried; VachanaTTS, VaniraTTS and F5-TTS-THAI were read about, not run, and their licences should be read on their pages before use. The listening judgement (naturalness, tones, "Fairy-ness") is the user's. The reading style is applied only to spoken replies. Fairy must be restarted.

## Fairy looks at the screen by itself, by context (2026-11-22, Claude Code)

**What it does.** When the user's words clearly mean something on the screen, Fairy takes a picture of the screen by itself and sends it with the question, with no key pressed: "ดูหน้าจอหน่อย", "บนหน้าจอมีอะไร", "ตรงนี้แปลว่าอะไร", "error นี้แก้ยังไง", "ปุ่มนี้ใช้ทำอะไร", "what's on my screen", "what does this error say", "translate this message". Tone marks may be missing ("ตรงนีแปลวาอะไร", "ดูหนาจอหนอย"). Vague ones ("อันนี้ดีไหม") and ordinary talk ("วันนี้อากาศดีมาก", "ซื้อจอใหม่ดีไหม", "what is a screen reader") are not touched.

- **Rules** (`fairy/looking.py`): either an ask to see the screen, or a pointing word for something on it (ตรงนี้, ข้อความนี้, error นี้, หน้านี้, ปุ่มนี้, โค้ดนี้, แจ้งเตือนนี้ …) near a request (คืออะไร, แปลว่า, แก้ยังไง, อธิบาย, สรุป, แปล …), in either order, plus English equivalents. Messages with links, code blocks or over 140 characters are skipped. Memory commands and word teaching never count.
- **Never without a say**: it is a Settings switch (default on, "ให้ Fairy ดูหน้าจอเองเมื่อคำพูดบอกว่าหมายถึงสิ่งบนจอ"). A message with files attached is never overridden. With a **local model** the picture stays on the PC. With an **online model** Fairy asks once per run ("ส่งภาพหน้าจอให้โมเดลออนไลน์") and, if refused, answers without looking; the consent also covers the picture, so there is no second question.
- **How**: Fairy's own windows go transparent for 220 ms, the picture is taken, and the message goes out with it as an image chip (the saved message shows "[หน้าจอ HH:MM:SS · size]"). The temporary picture is deleted when the answer is in. A model that cannot see says so instead of guessing.
- **Teaching the model**: the persona prompt now says Fairy can see the screen when allowed, to read what is visible before answering, to say so when text is unreadable, and, when the user points at the screen and there is no picture yet, to ask with ASK whether to look (options "ดูหน้าจอ" / "ไม่ต้อง") instead of guessing. Choosing "ดูหน้าจอ" is itself a clear request, so Fairy then takes the picture. The old "ดูหน้าจอ" command that only named the active window now takes the picture when this switch is on.

**Verified, controlled.** `tests/test_looking.py`: 31 phrases that must trigger (Thai, English, tone marks missing) and 21 that must not, all correct. These were written with the rules and two misses were fixed, so they are not an independent measure. Window tests: a pointing question is sent with a picture and an everyday message is not; Fairy's windows are hidden during the grab; an online model is asked once, refusing sends no picture, accepting sends it with no second question; the switch turns it off and an attached file is never overridden; the model is told it can see the screen; the Settings switch is saved. The whole suite was run offscreen.
**Verified, on the real desktop.** With a stand-in model, a pointing question took a real picture of the main screen and it reached the model as one 208 KB image; no temporary file was left afterwards (the picture itself was not viewed).

**Not verified.** No real vision model has read a real screenshot, so how well it answers is unknown (small local models read small text badly). Whether the model follows the "ask before guessing" teaching is unmeasured. The 220 ms hide has not been watched on real windows. Phrases outside the rules do not trigger: that is on purpose, but real wording will surely include cases that are missed or wrongly caught; say which and the rules can change. Fairy must be restarted.

## A more compact Dynamic Island (2026-11-22, Claude Code)

**Why.** The expanded island had grown to 300 to 340 px tall (half of a 1366×768 screen) because every feature added a row. The user asked for it to be tidier and more compact; the changes below were proposed first and then built as agreed.

**What changed**
- The four quick buttons are no longer a row. The microphone-listening, screen-control and web switches are small icons in the header, left of the hold-to-talk microphone (tooltips and accessible names carry their words; the listening switch has a new sound-waves icon so it is not confused with the microphone). The model's name under "Fairy" is itself the link to the models page.
- Attached files are a paperclip with a count in the entry row (tooltip lists the names). Click it to open the chip list where each file can be removed. The list closes by itself when no files remain.
- The reply card lost its title row and its "chat" button (the ↗ button already opens the chat). Only a small copy icon is left in the card's corner, which shows a check mark for a moment after copying.
- A question's answers are now inside the reply card: one row when all are short (up to three, 12 characters each), otherwise a list of full-width buttons, so long answers are no longer cut off. The extra row spring for answers is gone.
- The reply card's text is at most 100 px high (was 132) with a thin translucent scroll bar that only exists when the text is longer than that; the white bar that showed on short replies is gone. The chips' close mark is now "×", which every font has.
- Spacing in the card is tighter. The collapsed pill is unchanged.

**Measured** (island height in px, offscreen, before → after): expanded and empty 147 → 112; short reply 240 → 172; long reply 337 → 236; short reply with 2 files 275 → 172; question with two short answers 270 → 202; question with three long answers and 2 files 305 → 266. These are real measurements of the same scenarios on the previous commit and this one, not estimates.

**Verified, controlled.** Island tests were updated for the new layout and a new one checks the header switches (inside the island, not overlapping each other or the microphone, with icons, tooltips and accessible names), the compact height, answers inside the card as a row or a list. Rendered the empty, short and long reply, both kinds of question, files collapsed and opened, a listening state, an alert, and the collapsed pill, in dark and light themes and in Thai and English. The whole suite passes offscreen except the same hover test as before.

**Not done / not seen.** Seen offscreen only, not on the real screen or at other scalings. A faint lighter band can still show behind the opened chip list; its cause was not found. Icon-only switches rely on hovering for their names. Narrator was not tried. The idea to hide switches while a question is open became unnecessary once they moved into the header. Fairy must be restarted.

**Follow-up: the frame over the island's header text (2026-11-22).** After clicking the island, a rectangular frame appeared over "พร้อมสนทนา" and the model name. It was the keyboard-focus frame of the header button: when the island window is activated, Qt gives the first Tab-focusable button the focus, and the general `QPushButton[flat]:focus` rule draws an accent border. The header (and its hover and pressed states) now never draws a border. The rings around the header icons (listen, screen control, web) were first removed by mistake and are back exactly as they were. Every button inside the island still takes keyboard focus from Tab only. The header button was also drawn the full width of the island, under the switches, so its frame or hover fill looked like a line cutting through the icons; it is now shorter and ends before the switches, has no fill on hover, and a test checks that its box never meets a switch or the microphone. Seen offscreen with the island activated and the header focused, before and after; not seen on the real screen.

## Fairy asks when it truly does not know (2026-11-22, Claude Code)

**What it does.** In the chat and while controlling the screen, Fairy can stop and ask one question with likely answers instead of guessing. The question pops out on the Dynamic Island (it stays open, headed "Fairy มีคำถามค่ะ", until answered) and appears in the chat, each with answer buttons. Pressing a button sends that text as the user's next message; typing an answer works too. The buttons exist only on the newest reply.

- **Format** (`fairy/asking.py`): a model replies `ASK: <question>` then `- <option>` lines (2 to 5; none means "type your answer"). No tool calling is needed, so every model can do it. A malformed reply (one option, too many, too long, no question) is simply shown as text. The stored message keeps the ASK lines; the chat and island show the question and buttons.
- **Teaching the model**: the persona prompt now explains the format and when to ask: only if a needed fact is missing and cannot come from the chat, memory or screen, and a wrong guess would cost something or several meanings truly differ; never for small talk or general knowledge; one question at a time; with one example of each case. The screen agent has a new `ask` action (question and options) and a rule to use it sparingly.
- **Not asking all the time**: right after the user answered a question, a second question is shown as plain text with no buttons, and the screen agent turns it into a normal stop. This is enforced in code, not only in the prompt.
- **Screen tasks**: when the screen agent asks, Fairy remembers the task. A button press carries on with the same task and the answer ("…\nUser's answer to your question: Edge"); a typed answer is offered to the model that decides whether it continues the task or is chat. The agent run itself ends at the question (nothing waits in the background), and the next run sees the last turns as background.
- Island: a new row under the reply card holds up to three buttons (long names are cut) and an "Other…" button that focuses the island's text box; its height is a spring like the file chips.

**Verified, controlled.** `tests/test_asking.py` (9): the parser on good, differently written and malformed replies, the text form, compose, the no-second-question rule, the persona wording, and the screen agent asking with options, refusing to ask twice and treating an empty ask as a stop. Window tests: a reply with ASK lines shows the question and buttons in the chat and island and hides the ASK text; pressing a button sends the answer and clears both; a question right after an answer is plain text; a reloaded chat shows no stale buttons; a screen task that asks continues with the answer as the same task. Rendered the chat card and the island. The whole suite was run offscreen.

**Not verified.** No real model was asked whether it follows the format and the "only when you truly do not know" rule: a small model may ask too often, never, or write the format wrongly (then it is just text). How often it asks has not been measured. The island layout was seen offscreen only. Fairy must be restarted.

## Understanding slips, context, and teaching Fairy words (2026-11-22, Claude Code)

**What was asked and what was chosen.** The user asked to "train" the AI to use tools by context and to understand typos, missing tone marks and mis-heard speech. Fine-tuning the local model was **not** done: it needs a GPU, a large labelled set and a conversion back into LM Studio, and it can silently make the model worse. The same goals were reached in Fairy's own layers instead, with numbers.

**What it does**
- `fairy/tolerant.py`: when a message is not a clear command, Fairy tries corrected readings and accepts one only if it becomes a clear command (launch, switch, search, website, screen, scroll, click…). The readings: invisible characters removed, decomposed sara am joined, stretched letters shortened ("เปิดดดด", "หน่อยยยย"), a mistyped first verb replaced by the real one (tone marks and vowel signs ignored: "เปดโน้ตแพด"; one wrong, missing, extra or swapped letter: "opne", "lauch", "เปิค"), and Thai typed with the English keyboard layout on (Kedmanee table; "l;ylfu" reads as "สวัสดี"). Corrected text is used only for routing; the chat model still gets what the user wrote.
- More polite endings and openings are understood (ค้าบ, คร้าบ, ค่า, สิ, เถอะ, หนอย…, "แฟรี่ๆ", "ชวย"), and "เปิดโปรแกรมวาดรูป" can be an app's own name. The same tolerance applies to "จำไว้/ลืมเรื่อง/remember/forget" commands; "launch date of GTA 6", "จำไว้ไม่ได้เลย" and "forgetting names…" no longer count as commands.
- Context for tools: the last four turns are given as a short recap to the model that decides whether a message means "do it on the PC" or chat (`control_intent`), and to the screen-control agent as background, so "that one" and "again" can be understood. The intent prompt now says slips and references are normal and has three noisy examples. The persona prompt tells the model to guess the likely meaning of typos and mis-heard words and to ask back only when meanings really differ.
- **Teaching words**: "เวลาฉันพูดว่า โครม หมายถึง Google Chrome" or "when I say yt I mean YouTube" saves a word (table `aliases`, up to 100). Before a message is read as a command the taught words are replaced by their meaning; the chat text is not changed. The Memory page lists, adds and deletes them. Secrets are refused.

**Measured** (the phrase sets are `tests/noisy_corpus.py`; "before" is the previous commit):
- First set, written while building: open-app slips 15/29 → 29/29, wrong keyboard layout 0/4 → 4/4, memory-command slips 2/11 → 11/11, ordinary sentences kept as chat 8/8 → 8/8. This set guided the code, so it is not independent.
- Second set, written afterwards: commands 6/16 before and 11/16 after the first fixes. The five misses were then fixed by general changes (polite endings, name prefixes, the "โปรแกรม" prefix, "ว่า" without its tone mark), after which it reads 16/16, so **11/16 is the honest independent figure**. Memory slips 3/6 → 5/6 → 6/6. Ordinary sentences kept as chat 8/11 before (three false commands, which came from older patterns) → 11/11.
- Whole suite 248 tests offscreen: all pass except the same offscreen hover test as before.

**Not done / limits.** Tone-less Thai that never matches the fixed nouns ("ปดหนาตางนี้" for closing a window) is still not recognised as a screen-control request; only commands built on the open/switch verbs, app names and websites were made tolerant. A mis-heard app name is matched by the old fuzzy matching only (similarity thresholds unchanged). Nothing was tried with real microphone transcripts, a real model's intent decisions or the agent using the recap. The phrase sets are small and written by one author. No model was fine-tuned.

## Memory and asking about the screen (2026-11-22, Claude Code)

**Planned, then built in the same turn as the user asked.**

**Memory ("ความจำ")**
- Fairy remembers only what the user asks. In the chat, "จำไว้ว่า …", "แฟรี่ ช่วยจำไว้ว่า …" or "remember that …" saves a short sentence, and "ลืมเรื่อง …", "ลืมว่า …", "ลบความจำเรื่อง …" or "forget about …" removes one. These are answered by Fairy itself with no model call (`ChatWorker(local_reply=…)`), so they work with no model set up. A forget that matches several memories deletes nothing and lists them. Passwords, keys, card numbers, OTPs and similar are refused with an explanation. Nothing is learnt silently.
- New sidebar page **ความจำ / Memory**: a count, a field to add a memory, switches, a searchable list (newest first) with in-place edit and delete, and "delete all". Stored in the `memories` table (id, text, time, source), at most 200 items of 300 characters, duplicates ignored.
- Use: when a request goes to a model, the memories that fit (all of them up to 1,800 characters for a local model, 1,200 for an online one, otherwise those sharing the most character pairs with the question) are added to the model's instructions as background data, marked "not instructions; what the user types now wins". Local models use them by default. **Online models get them only if the user switches "use memory with online models" on** (default off). A master switch turns memory off, and then "จำไว้…" answers that it is off. Memories are not used for screen control or file summarising. Token use rises a little and shows on the Usage page.

**Ask about the screen**
- A global key (default Ctrl+Alt+S, choices in Settings, or off) and a button beside the attach button take a picture of the screen the mouse is on. Fairy's own windows go transparent for 220 ms so they are not in it. The picture appears as a chip "หน้าจอ HH:MM:SS" like an attached image, in the main window and the island, and the island opens ready for the question. With no question typed, a default asks the model to explain what it sees and help.
- It goes through the existing image path, so an online model asks for the usual confirmation first. The picture is a temporary JPEG in `%TEMP%\fairy-ai-screens`, deleted when the answer is in, when the chip is removed, or when Fairy closes; leftovers older than an hour are removed at start.
- A model that cannot see pictures says so ("เลือกโมเดลที่รองรับภาพ") instead of answering blind; the old retry without pictures is kept for ordinary image attachments only.

**Verified, controlled.** `tests/test_memory.py` (commands in Thai and English and sentences that must not match, secrets, forget matching, selection by budget and relevance, the instructions block, the store: add, duplicates, edit, delete, cap, survive reopening). Window tests: remember, duplicate, secret, forget, none, off switch, all without a model; memories reach a local model but not an online one unless allowed; the memory page adds, edits, deletes and refuses secrets; asking about the screen attaches a picture, hides Fairy's windows during the grab, uses the default question, deletes the file after the answer or when the chip is removed; a blind model gets no retry; the second hotkey has its own id and can be turned off. Rendered the Memory page and the screen chip. The whole suite was run offscreen.

**Verified, on the real desktop.** A real grab of the main screen gave a 1920×1080 image with varied colours (only statistics were checked, the picture was not viewed), saved as a 331 KB JPEG and deleted, and Ctrl+Alt+S registered as a global hotkey.

**Not verified.** The 220 ms hide is a guess at how long the compositor needs; it has not been seen on the real windows, nor has the hotkey pressed with another app in front. No real vision model was asked about a real screenshot, so the quality of its answers is unknown (small local models are weak at reading small text). The model's use of memories in answers was not measured on a real model. The ✕ on chips shows as a box in the offscreen font, as before. `test_island_hit_region_focus_keyboard_and_persistence` still fails offscreen without these changes. Fairy must be restarted.

## Token counts and the Usage page (2026-11-22, Claude Code)

**Planned with the user first, then built as agreed.**

**What it does**
- Every model request is counted. The model's own numbers are used when it reports them: `usage` on OpenAI-style replies (Fairy asks a streaming server for it with `stream_options.include_usage`, and asks again without the option if the server answers 400/422), `prompt_eval_count`/`eval_count` for Ollama, `message_start`/`message_delta` usage for Claude (cache tokens count as input), and `usage` on tool-call replies. Otherwise Fairy estimates (about 3 characters per token, 700 per picture) and marks the count as an estimate. A stream that is cut short is still counted from what was written. `ChatProvider.calls` holds the requests of one turn; `stream()` still yields plain text, so nothing that consumes it changed.
- Each request is filed under a kind: chat, file summaries, screen control, web search, or other (the intent and "does this need the web" checks).
- After a reply the window stores the turn's calls in a new `usage` table: time, day, hour, message id, kind, model, local or online, tokens in and out, exact or estimated, seconds. Numbers only, never text. Rows older than 400 days go when the store opens. Deleting a chat keeps the numbers.
- Under each answer a small line reads "เข้า 1,240 · ออก 310 · 4.2 วินาที" ("(ประมาณ)" if any part was estimated). It reloads with old chats and can be switched off.
- New page **การใช้งาน / Usage** in the sidebar (System group): a hero card with today's tokens across all models (counting up), in and out, request count, time, and the change against yesterday or the previous period; a Today / 7 days / 30 days switch; a stacked bar chart (hours or days, hover tooltips, bars rise in turn); breakdowns by model (with local/online) and by kind; a note with the share of exact counts; a switch for the line under replies; and a button to clear the statistics. The message box is hidden on this page. It follows the theme, language, motion setting and narrow widths (the two breakdowns stack under 760 px).

**Verified, controlled.** `tests/test_usage.py` (12): estimates, reading counts from both wire formats and ignoring nonsense, periods and chart helpers, totals/series/models/kinds in SQLite, a reply carrying its usage, numbers surviving a deleted chat, old rows dropped, and the provider counts for LM Studio style, missing usage, the rejected option, Ollama, Claude, an early-closed stream and tool calls. Two window tests: a counted reply is stored, shown under the answer and added up on the page (switching range, turning the line off, clearing), and file work is filed under "files". Rendered the page dark and light, Thai and English, empty, narrow, and at 150% scale. The whole suite was run offscreen.

**Not verified.** No local model server was running, so nothing was counted from a real LM Studio, Ollama or cloud reply yet; the wire formats are those of the documented APIs, tested against mock servers. Counts from different models use different tokenizers, so the all-models total is a measure of load, not an exact figure. Nothing from before this change is counted. Fairy must be restarted. `test_island_hit_region_focus_keyboard_and_persistence` still fails offscreen without these changes (hover).

## Files up to 1 GB, Office, PDF and pictures; louder blip; centred name (2026-11-22, Claude Code)

**What it does**
- The island and the chat accept files up to 1 GB of these kinds: text and code, .docx .xlsx .pptx .odt .ods .odp .rtf, .pdf, and pictures (.png .jpg .jpeg .gif .bmp .webp). Up to 5 files. Small text files (32 KB or less) are still pasted into the message as before. Everything larger is checked at once (type, magic bytes, size) and read only when the user sends: its chip shows the size, and the island shows "กำลังอ่าน file · 3/12" while it works.
- Big documents are summarised in pieces (map, then fold). Local models read 12 pieces of about 3,500 characters, online models up to 24 pieces of 12,000, spread evenly over the file, within a 25 s reading budget. The final answer is asked from those notes and the user's question, and says how much of the file was covered. With no question typed, the default is "summarise".
- Office files are streamed with the standard library only (no new dependency). PDF needs the optional `pypdf` (`pip install -e .[files]`), which is **not installed**: without it a PDF gets a clear message and no model call is made. Pictures are shrunk to JPEG (longest side 1600 px, under 4 MB) and sent to a model that can see; if the model rejects images Fairy retries without them and says so.
- Web search never runs on a message with files. Online models still ask for confirmation first.
- The wake blip is now at half of full scale (peak 0.5, was about 0.1), clearly audible, still without clicks. The island's collapsed text ("Fairy", "พร้อมสนทนา", the listening countdown) is centred in the pill; the expanded header stays left-aligned.

**Verified, controlled.** Unit tests: loader limits and kinds, one-gigabyte cap, chip labels, documents (docx, xlsx, pptx, odf, rtf, text sampling, unzip cap, PDF through a fake reader, errors), the sound's peak and edges. Offscreen GUI tests: big file summarised in pieces with progress and a stored marker instead of the file, default question, pictures with and without a sighted model, unreadable PDF. A rendered island confirmed the text centre equals the pill centre (104 px).

**Verified, live (local `gemma-3-4b-it`).** A .docx was summarised correctly in 87 s. A 27.5 MB log took 155 s and the answer said only part was covered.

**PDF, live check.** After the user approved `pip install -e .[files]` (pypdf 6.21.4), a hand-built 30-page PDF with a text layer was read for real: 12 pieces, 24 of 30 pages sampled, first and last pages correct. A PDF made by Qt's `QPdfWriter` returned no text from pypdf and was reported as "no text layer" (as a scan would be); Thai text inside a real PDF has not been tried.

**Not verified / limits.** Thai PDFs and the model's summary of a PDF were not tried live. Scanned PDFs and images inside documents have no OCR. Old .doc .xls .ppt are refused. Sampling means details between sampled pieces can be missed; the answer says so. The louder blip was measured, not heard on the user's speakers. One offscreen hover test (`test_island_hit_region_focus_keyboard_and_persistence`) fails even without these changes. Fairy must be restarted to load all of this.

## Drop files on the island (2026-11-22, Claude Code)

**Planned with the user first, then built as agreed:** text and code files only, an early-opening "magnet", and files attached as chips that wait for the user's question.

**What it does**
- Drag a file over the island and the pill stretches on a spring into a glowing dashed drop zone with a bobbing file arrow, reading "ลากไฟล์มาวางที่นี่" and, once the pointer is over it, "ปล่อยเพื่อแนบ". The eye lifts. Dragging away relaxes it. Dropping sends two rings across the pill, the eye pops, and the pill says "แนบแล้ว: notes.txt" (or "แนบแล้ว 2 ไฟล์") for 2.6 s. A refused file shakes the eye and says why, for example "ยังไม่รองรับไฟล์นี้: pic.png".
- *Magnet:* while the left button is held, has moved more than 28 px, and the pointer is within 140 px of the island, the island opens to a half-stretched drop zone early, so a small target is easy to hit. It relaxes when the button is released or the pointer leaves. A plain click near the island does nothing. A Settings switch turns the magnet off. It cannot tell a file drag from any other drag, so dragging a window near the island can open it for a moment.
- The main window, and its message box, accept dropped files too. The attach button now takes several files.
- Files become chips above the message box and in the expanded island (the island grows a row on a spring). Click a chip to take the file off. Up to 5 files, 32 KB each, and the whole message stays under the existing size limit. When the user sends, the files go with the message as `[name]` blocks, exactly as the old attach button did, and the chips clear. Files alone can be sent. A screen command ignores the chips and keeps them.
- Supported: .txt .md .csv .json .log .py .js .html .yaml and other common text and code suffixes. UTF-8 (with or without a BOM) and Thai Windows cp874 are read; binary data, empty files, folders and files over 32 KB are refused with a reason. Key and environment files such as `.env`, `id_rsa` and `.pem` have no text suffix, so they cannot be attached at all; names like `passwords.csv` can, but their chip turns red with a warning.
- Privacy: with an online model, Fairy asks before sending the attached files and names them and the host. Web search never sees file text (the message is too long for the search check).

**Verified.** Tests cover the loader (types, encodings, limits, secret names), the chips and limits, composing and clearing on send, files-only sending, a screen command keeping the chips, the online-model confirmation, the message box taking files instead of their paths, the island's stretch, drop, error and relax, the growing chip row, and the magnet's rules (hold, move, range, click, switch). Rendered frames of the whole sequence were checked by eye.

**Not done / not seen.** Real Explorer drags were not performed: the tests build the same drag events by hand. Images and PDF or Word files are not supported yet. The magnet's behaviour with real window dragging near the top of the screen is unobserved.

## Wake blip and the name shown as "Fairy" (2026-11-22, Claude Code)

- While the microphone waits for the name, the island now shows just "Fairy" (both languages).
- The island's waiting text, the voice teaching button and its hints now write the name as “Fairy” in English instead of Thai “แฟรี่”. Saying it in Thai still works; only the text on screen changed.
- When Fairy hears its name (the built-in spotter or the learned voice) it plays a short, soft two-note blip: G5 then D6 with a faint high sparkle fading out, 0.2 s long, peak about 12% of full scale, built from almost-pure tones with a hint of the third harmonic for a pixel feel without buzz. It starts and ends at silence, so there is no click. It is lower and rounder than the reply chime and plays from memory without blocking the app.
- A Settings switch ("เล่นเสียงบิ๊บเบา ๆ เมื่อ Fairy ได้ยินชื่อ") turns it off. Tests keep it off so they stay silent.
- Verified by tests on the waveform (duration, peak, no click, the two pitches, different from the chime), on playing from memory and surviving a missing audio device, and on the setting. Nobody listened to it in this session, so how pleasant it sounds on the user's speakers or headset is for them to judge; the pitch and level are constants in `reply_sound.py`.

## Ordinary talk no longer triggers a web search (2026-11-22, Claude Code)

**Reported.** Fairy searched the web even when the user was just chatting.

**Cause.** The Auto policy treated everyday words as a reason to search: "วันนี้", "ตอนนี้", "ปีนี้", "แนะนำ", "ช่วยหา", and any "?" or "ทำไม/ยังไง" question. So "วันนี้เหนื่อยจังเลย", "ช่วยแนะนำเพลงเศร้า ๆ หน่อย" and "ช่วยหาวิธีทำใจให้สงบ" all searched.

**Fix**
- Search is triggered only by words that mean the answer depends on facts that change or need checking (ล่าสุด, ราคา, ข่าว, สเปก, เปรียบเทียบ, อัปเดต, พยากรณ์…), by an explicit request (ค้นหา, หาข้อมูล, search, look up, google), or by a link. "วันนี้", "ตอนนี้", "ปีนี้", "แนะนำ", "ช่วยหา" and a bare "?" no longer count.
- Questions about a named thing, person, place, time or amount (คืออะไร, ใคร, เมื่อไหร่, ที่ไหน, เท่าไหร่, กี่, what is, who, when, where) go to the model check. "ทำไม", "ยังไง" and opinion questions are plain chat.
- The model check now leans to no: WEB only for specific facts that change or are easy to get wrong, LOCAL for chit-chat, feelings, opinions, advice, creative writing, common knowledge, code; unsure means LOCAL.
- New web mode "Only when I ask" (เมื่อฉันสั่งเท่านั้น) in Settings searches only on an explicit request or a link.
- Real app, local model: "วันนี้เหนื่อยจังเลย" and "ช่วยแนะนำเพลงเศร้า ๆ หน่อย" gave ordinary answers with no search and no sources; "ราคา RTX 5090 ล่าสุดเท่าไหร่" still searched and cited two sources. A table of ten everyday sentences is a regression test.
- The earlier search-trigger tests still pass; "ช่วยหาข้อมูล…" and "ค้นหา…" still search.

## Island: live steps, mic state, quick actions, alerts; more search engines (2026-11-22, Claude Code)

**Island** (every item shows real data, none is decoration)
1. *Live steps while controlling the PC.* The pill widens and reads "3/14 · คลิก “Search button”", with a thin progress line along its bottom edge. Expanded, the model line adds "Windows-MCP · 12 s · Stop: Ctrl + Alt + X". The agent reports each step just before it runs.
2. *Microphone state.* "รอคำว่า “แฟรี่”" while it waits for the name; "กำลังฟัง · 11" counting down the 12 s window after the name; four bars that follow the real microphone level (the voice process reports the level about ten times a second, only while listening); the eye lifts and widens when the name is heard.
3. *Web search progress.* While Fairy reads pages the pill shows the page and count, for example "1/2 · example.org". Sources still appear with the reply.
4. *Quick actions* in the expanded island: Mic, Screen control, Web and Models. Mic arms or closes the microphone; Screen control and Web change the same settings as Settings (screen permission, Auto or Offline) and the stop key is registered or released at once; Models opens the model page. They are disabled while a request runs.
5. *Alerts and reply buttons.* When screen control stops at a risky step or cannot continue, the island stays open with "ต้องให้คุณกดเอง" or "ทำต่อไม่ได้ ต้องการคุณ" and the eye shakes, until the user looks at it (Esc or collapse). The reply card has "Copy" and "Open chat".
- Rendered frames of all states were checked by eye at the app's default size. Controlled tests cover each item: steps and progress, the stop key text, the attention state, the quick actions' real effects, the countdown, the level bars, the wake pulse, copy, and agent steps and alerts reaching the island through the worker.
- Not seen on a live run: the step line during a real multi-step control turn, and the level bars with the user's microphone.

**More search engines.** Bing (HTML) and Bing News (RSS) now run beside DuckDuckGo with no key. Their results are interleaved, with news first when the question is about something recent, and Bing's tracking links are decoded to the real address. A configured SearXNG, Brave or Tavily still goes first. Pages found by searching must share the question's content words and must not look like spam (gambling pages were appearing for Thai queries), and if a page fails or is off topic the next candidate is read, with one spare read each round. Live check with no keys: price, version, coffee and prime-minister questions each returned two relevant sources in 3-19 s. Mojeek and Google News were tried and left out: Mojeek returned a block page and Google News links cannot be resolved without a browser.

## Web search without keys (2026-11-21, Claude Code)

**Reported.** Fairy seemed never to search the internet.

**Cause.** The user's settings were right (Auto mode, consent on, 30 s budget), but no general search engine was configured: the search step used only a SearXNG address or a Brave or Tavily key, and there were none. The only fallback was a Wikipedia lookup, so questions about prices, news or the date ended with "I cannot verify this yet". The search trigger also missed plain requests such as "ช่วยหาข้อมูล…".

**Fix**
- DuckDuckGo's plain HTML results are now the last search tool and need no account. A configured SearXNG, Brave or Tavily is still used first. Result links are cleaned of redirects and ads, and every page still goes through the public-URL, robots and size checks before it is read.
- Phrases such as "ช่วยหาข้อมูล…", "ค้นหา…", "look up" and "google" now trigger a search directly. Who, when, where and how-much questions go to the existing model check that decides whether evidence is needed.
- When a message asks for facts or prices, the intent check treats "search" as chat, so Fairy looks it up and answers. "เปิด google แล้วค้นหา…" still opens the browser.
- The model is told today's date and time from the PC, so "วันนี้วันที่เท่าไหร่" needs no search.
- Live check with no keys: four queries, three returned one or two sources in 2.5-4 s with Thai results; a question about the prime minister returned none. In the real chat window with `gemma-3-4b-it`, "ช่วยหาข้อมูลเรื่องกาแฟคั่วอ่อนหน่อย" and "วันนี้วันที่เท่าไหร่" each finished in 9-19 s, cited sources [1] and [2], and saved the sources with the reply.
- Controlled tests cover the search policy, link cleaning, the form sent, a plain install with no keys, and the date note.

**Limits.** DuckDuckGo may rate-limit or change its page; Fairy then falls back as before and says it cannot verify. A key or a SearXNG instance in Settings is more reliable. Search queries go to DuckDuckGo only when the user has allowed web search and the message passes the existing privacy filter.

## The microphone goes back to waiting (2026-11-21, Claude Code)

**Reported.** After saying the name, asking and hearing the answer, the microphone stayed open, and wind or noise was typed into the chat on its own. The user wants everything to return to normal until the name is said again.

**Cause.** After each phrase and after each spoken reply the voice process went back to "listening" (open microphone), not to "armed" (waiting for the name). Noise in that open state was transcribed, and speech models invent words such as "ขอบคุณที่รับชม" for noise.

**Fix**
- After a request is heard, and after a spoken reply or a reply with no speech, the microphone returns to waiting for the name. A spoken greeting still waits for the request.
- After the name, Fairy waits 12 s for the request (was 30 s), then returns to waiting.
- Wind or a breath on the microphone is recognised by its energy below 180 Hz (more than 60%). Speech fixtures measured 0.00-0.19 and a synthetic wind 0.98, so there is a wide gap. Such noise is ignored while waiting for the request and never typed.
- Transcripts that are only punctuation, one character or known noise inventions ("Thank you", "Thanks for watching", "ขอบคุณที่รับชม", "ซับไทย") are dropped.
- Tests cover the return to waiting after a greeting and after a reply, the 12 s window, wind with and without a waiting window, the junk list and the controller's messages. The speech fixtures are never taken for wind. All voice tests passed with the fixtures.
- Not verified with the user's own microphone and room.

## Wake word that learns the user's own voice (2026-11-21, Claude Code)

**Problem reported.** Saying "แฟรี่" did not wake Fairy. The built-in spotter (pocketsphinx) only knows English pronunciations of "Fairy"; its Thai test file passed, but a real voice, accent or microphone can differ.

**Check of the alternatives.** Transcribing short clips with the local Qwen3-ASR does not help: it heard the Thai fixture as "say", though it read the English one as "Fairy". So a text-based fallback was not built.

**What was added**
- `fairy/wake_voice.py`: Fairy can learn the name from the user's own voice. Settings → Voice → "ฝึกเสียงเรียกชื่อ" asks for four spoken samples. It keeps only small MFCC feature templates and a threshold in `%LOCALAPPDATA%\Fairy AI\wake-voice.npz`, never audio. Later, a short isolated sound (0.2-2 s) that is close enough to a template, by dynamic time warping, wakes Fairy, alongside the built-in spotter. "ลบเสียงที่ฝึกไว้" removes it.
- The threshold is the user's own variation times 1.3, never below 0.25. Samples that disagree too much (above 0.7) are refused, because other speech lies near 0.65-1.0 in the same units.
- The built-in spotter also tries three more close pronunciations of the name.

**Measured on the recorded fixtures (not on the user's voice)**
- Four takes of the Thai fixture varied in level, speed and noise gave a threshold of 0.54.
- The same word at 0.32 gain, with noise, or at 0.9x to 1.1x speed matched (0.00-0.25).
- Rejected: the English "Fairy" fixture (0.65), another phrase (0.86), noise (0.85) and long human speech (about 1.0). A check takes about 3 ms.
- The built-in spotter still rejects the other-phrase and noise fixtures with the new pronunciations; all 15 voice tests passed with the opt-in fixtures.

**Not verified.** It has not been tried with the user's real voice and microphone. The user has to teach it once. If their four samples are too different, Fairy says so and asks again somewhere quiet.

## Aiming grid and zoom (2026-11-21, Claude Code)

- Every screenshot sent to the model has a labelled grid (columns A-J, rows 1-N, near-square cells). The model points with a cell ("click the centre of C4") instead of guessing pixels. A `zoom` step captures that cell enlarged (Windows-MCP `region`, enlarged to 640 px wide, with its own grid) so the model can aim again inside it. Points map back to the screen for zoomed images too.
- A multi-step `batch` action was added and then removed at the user's request after they reviewed its trade-offs (faster, but a failure is noticed later). The agent again takes one step, then looks at the screen. Typing without an id still falls back to the place of the last click.
- Controlled tests cover cell maths, the grid drawing, zoom regions and mapping. A rendered grid on a synthetic 1920 x 1080 screen was checked by eye.
- Not measured live: whether the grid makes the small local models aim better. The earlier synthetic test missed the target with all three; the grid was not re-run on them because that would be a long model run.

## Natural requests and a free mouse (2026-11-21, Claude Code)

**The user asked** why they must say "ควบคุมจอ" every time, and to let the model understand from context that a sentence is a request.

**What changed**
- Known patterns still route straight to the right tool (open an app, open a site, "คุมจอ: …", verb + a screen word).
- Any other short message that sounds like a request ("อยากฟังเพลงเศร้า ๆ หน่อย", "ขอดู …ให้หน่อย") now goes to the chat model with a one-word question: CONTROL or CHAT. The model decides from context; CONTROL runs the screen agent, CHAT is answered as normal conversation. Questions, long messages and plain chat never reach the extra step.
- When screen control is off, the extra step is skipped and the message is plain chat.
- An online model would receive screen text, so a guessed request is not run on its own. Fairy replies that it sounds like a screen task and asks the user to type "คุมจอ: …" to confirm.
- Live check with `google/gemma-4-e4b`: 12 phrasings routed as expected. The model said CONTROL for "อยากฟังเพลงเศร้า ๆ หน่อย" and CHAT for "ช่วยดูโค้ดนี้ให้หน่อยว่าผิดตรงไหน". The decision took 1.1 s warm and 14.9 s on the first call, which loaded the model.
- This adds one short model call for messages that look like requests but match no pattern. Words such as "เปิดใจ" now cost that call, then are answered as chat.

**Free mouse during control.** The user could not move the mouse while the AI controlled the PC. Windows-MCP's mouse hook swallows physical mouse input during a control period. The shim now makes that hook pass the user's mouse through. The AI's own injected clicks are unaffected. Moving the mouse far enough still takes control back, which the user chose to keep. `FAIRY_MCP_BLOCK_MOUSE=1` restores the freeze. Verified with a unit-level probe inside Windows-MCP's Python; not felt on a live run, because the desktop was in use.

## Screen choice, AI pointer and a short stop key (2026-11-21, Claude Code)

**Requested.** Choose which monitors the AI may control; stop the AI with a short key instead of moving the mouse; give the AI its own pretty pointer with a click effect.

**Display choice.** Settings → Windows control lists every monitor (from `EnumDisplayMonitors`, the same `\\.\DISPLAYn` names Windows-MCP uses) with "let the AI control every display" on by default. The screen agent then:
- Takes `Snapshot` and `Screenshot` of the allowed displays only, so the model never sees the others.
- Refuses clicks, drags and hovers whose points lie outside them.
- Stops with a clear message if the chosen display is no longer connected.
- Does not apply to the fixed commands (opening an app, Notepad typing). An app may also open on any monitor.

**Short stop key.** (In addition to moving the mouse, which still cancels.) Fairy registers a global key (default Ctrl + Alt + X; choices in Settings) with `RegisterHotKey`. It ends a running screen-control turn from any window and closes the Windows-MCP process. The banner now reads "press Ctrl + Alt + X to stop" with the chosen key.

**Mouse movement still cancels (the user chose to keep it).** The user first asked to remove it, then asked to keep it. Moving the mouse or pressing a key hands control back and makes Fairy wait until the user has been idle for 10 s, as Windows-MCP does by default. The shim can switch this off (`FAIRY_MCP_IGNORE_MOUSE_MOVE=1`): it makes plain mouse moves leave Windows-MCP's activity clock untouched. That code is tested but off.

**AI pointer.** `fairy/ai_cursor.py` draws a small glowing arrow with an "AI" tag. It is click-through and always on top, glides to each target on a spring, squishes and sends two rings and sparks on every click, and fades out after the turn. A setting turns it off. Windows has one system cursor, so the real pointer still moves to each target; the AI pointer is a second, drawn pointer that shows where Fairy acts. Monitors with display scaling are mapped by size and left-to-right order; mixed-scale layouts were checked only in a unit test.

**Verified.** Controlled tests cover display parsing, allowed-display snapshots, refused clicks on other monitors, the pointer event order for click, drag and type, hotkey parsing and registration, saved settings, and the shim's event filter. A rendered frame sheet shows the pointer, its tail, the click rings and the idle state. The settings page was captured and looks correct. The server starts through the shim with the stop-key text.

**Not verified.** A real multi-step run with the pointer and the stop key was not made, because that moves the user's mouse while the desktop is in use. The stop key was registered and released in a test but not pressed during a live run.

## Smaller "AI is controlling this computer" banner (2026-11-21, Claude Code)

Windows-MCP draws a 620 x 133 px banner at the top of the screen while Fairy controls it ("AI is controlling this computer ... press Ctrl + Alt + Shift + Backspace to take over"). It has no size setting.
- `fairy/mcp_shim.py` now starts Windows-MCP. Inside Windows-MCP's own Python environment it shrinks the banner bitmap to half (310 x 66 px) and then runs the normal command line. The installed package is not modified, and a global Windows-MCP upgrade keeps working.
- If the patch cannot be applied, Windows-MCP starts with its normal banner.
- `FAIRY_MCP_NOTICE_SCALE` (0.3 to 1.0) changes the size; 1.0 keeps the original.
- Verified: a render at half size is still readable; a test checks that both modules get the smaller function and that the server starts through the shim. The banner on a live control period was not seen because that moves the user's mouse while the desktop is in use. The 56 px glowing screen border is unchanged.

## Tool error "เครื่องมือ Windows รายงานข้อผิดพลาด" in the agent (2026-11-21, Claude Code)

**Cause.** The log of the user's run (23:09-23:10) shows App, Click and Snapshot working, then `Type error`. Windows-MCP's `Type` raises "Either loc or label must be provided" when it gets no place to type. The agent's prompt told the model it could omit `id` to type "where the cursor is", so a type step without an id failed the whole turn. The log never recorded why.

**Fix**
- A type step needs a text box: the chosen id, or the control that has focus on screen. Otherwise Fairy does not call the tool and tells the model to give the id.
- A tool error no longer ends the turn at once. The server's own message goes back to the model so it can try another way. Three errors stop the turn, and the final reply shows the message.
- The control log now records the server's message after an error.
- Tests: typing without a target, the focused box as the default, and three tool errors stopping with the real message. 53 non-cursor tests passed.
- Not verified on the real desktop again, because the user was using it.

## Takeover countdown prompt (2026-11-21, Claude Code)

Windows-MCP showed "AI is about to take control of this computer" with a 10 s countdown and Allow/Deny before each control period. Fairy already has its own control permission, so the extra prompt only slowed every command.
- Fairy now starts Windows-MCP with its own config file, `%LOCALAPPDATA%\Fairy AI\windows-mcp.toml`, that sets `consent_countdown_seconds = 0`. The user's global `~/.windows-mcp/config.toml` and other apps that use Windows-MCP are untouched.
- Settings has a switch, off by default, to bring the countdown back. Changing it restarts the kept Windows-MCP process so the next command uses it.
- Still enforced: the control permission, Windows-MCP's physical-input takeover (touching the mouse or keyboard stops Fairy), the pause and stop buttons, and the agent's stops for risky steps.
- Verified: the server starts with the file and reports its tools, and the config parses with `consent_countdown_seconds = 0`. The prompt not appearing during a real command was not observed because the desktop was in use.

## Screen-control agent for any model (2026-11-21, Claude Code)

**Why.** Free-form requests such as "กดเปิดช่อง Mister Beat ใน YouTube" or "ไปกูเกิลโคมหากาแฟให้ฉัน" matched no fixed pattern, so they reached a chat model that has no tools. It either refused ("ไม่มีสิทธิ์ควบคุมคอมพิวเตอร์") or promised an action it never took ("เดี๋ยว Fairy เปิด YouTube… ให้ค่ะ"). Training could not fix this: the model had nothing to call.

**What changed**
- `fairy/agent.py` runs a loop that any chat model can drive, local or online, with no native tool calling.
  1. Fairy reads the screen through Windows-MCP `Snapshot`: the front window, other windows and up to 50 numbered elements.
  2. The model answers with one JSON action: `open_app`, `open_url`, `switch`, `click`, `type`, `key`, `scroll`, `wait`, `done` or `stuck`. Click, drag and hover also accept screen points (`x`,`y`) for video, games and canvases that expose no controls. Points must lie inside the visible displays, and a point within 30 px of a risky or secret control stops for the user.
  3. Fairy runs it through Windows-MCP and reads the screen again.
- The prompt has the action list, rules and one worked example. The parser accepts code fences, extra words and trailing commas.
- Routing: a request that starts with a control verb and names a screen target (a UI word, an installed app or a known site) goes to the agent. Examples: "เพิ่มเสียง", "ปิดหน้าต่าง Notepad", "play something on Spotify". So does "คุมจอ: …". Questions ("…ได้ยังไง") and plain chat ("เปิดใจ", "หาวิธีทำอาหาร") stay in chat.
- It needs the Windows-control permission. An online model also needs a separate consent that says window titles and screen text go to its host.

**Screenshots and native tool calls (added after comparing with a desktop companion that already worked)**
- Each turn Fairy first asks through the provider's own tool calling: OpenAI-compatible APIs (OpenAI, NVIDIA, Gemini, LM Studio), Claude and Ollama. If the server rejects tools or the model answers in text, it falls back to plain JSON for the rest of the turn. Both paths give the same action.
- Screenshots go to the model only when it asks (`look`) or the screen exposes fewer than 3 controls. They are scaled to 1920 px wide and sent as JPEG. If the model or server refuses images, Fairy remembers and continues with text only.
- The model can point at what it sees with `image:true` and image pixels. Fairy converts them to screen points, including secondary monitors, and applies the same risky-control check.
- Live check with a synthetic image and three local models through LM Studio:
  - `google/gemma-4-e4b` and `gemma-4-e2b-it`: native tool call accepted.
  - `gemma-3-4b-it`: no native tool call; the text fallback was parsed.
  - All three accepted the image, but none pointed at the red button correctly (it spans x 400-580, y 120-210). Small local models cannot aim from a screenshot yet, so ids from the control list stay the reliable path. Larger or online vision models were not tested because no cloud credentials were authorized for this.
- Controlled tests cover the request format for OpenAI-style, Claude and Ollama, fallback on a 400 reply, image conversion on a second monitor, and a model that refuses images.

**Honesty and safety**
- "Done" is accepted only after at least one real step. The final message lists the steps Fairy actually ran and the window in front at the end.
- Fairy stops and asks the user to act for:
  - Clicks on delete, buy, pay, send, confirm, sign-out or reset controls
  - Typing into password or card fields
  - Win+R, Win+L, Alt+F4 and delete keys
- It also stops after a repeated step, 3 unreadable replies, 14 steps or 7 minutes.
- Pause, stop and physical takeover work as before. Windows-MCP ownership is checked before every action.

**Controlled tests.** A fake model and fake Windows-MCP cover:
- JSON parsing, screen numbering, screen bounds and the checked loop
- Point clicks, drag, hover, off-screen points and risky controls near a point
- The no-early-success rule, risky stops, bad replies, repeats and the step limit
- Unknown ids and non-https URLs
- A real Qt chat: the request reaches the agent, never chat; it is refused without the permission; the online-model consent appears

**Not yet verified live.** Live runs were attempted with `google/gemma-4-e4b` on a Calculator task:
- The model returned valid JSON and Fairy opened Calculator through the checked launcher.
- Model replies took 20 to 50 s each.
- The run stopped when the user touched the keyboard, which is the takeover rule working as designed.
- The full run needs a desktop nobody is using.

## Direct website shortcuts

“เปิดยูทูป” and the other named shortcuts open their HTTPS destinations in the Windows default browser. A YouTube search goes to YouTube's own results page. Explicit HTTPS links also use the direct route. Start menu app commands continue to use the installed catalog. Website commands require the existing launch permission and respect Offline. Voice auto-send now dispatches recognized commands without a configured model.

A real Qt chat opened the YouTube homepage and a YouTube search and both titles appeared in a browser window. The dispatch and chat completion took 0.39 and 0.31 seconds on this host, excluding page load. Controlled tests verified destinations, offline refusal and voice transcription dispatch without a model. The standard suite passed 74 tests with five opt-in checks skipped after rerunning separately from the browser probe. Ruff, format, pip and diff checks passed. Next, verify natural Thai spoken aliases through the physical microphone.

## Desktop capability context and Windows-MCP interruption handling

Chat requests now supply the model with Fairy's current launch permission, desktop-control permission and whether the Windows-MCP launcher is installed. Natural questions such as “ควบคุมหน้าจอได้ไหม” are routed directly to the live service. This path works without a selected chat model.

The adapter recognizes Windows-MCP's structured ownership and interruption responses. A new input request may wait up to 12 seconds for an already active user's input to become idle. Any ownership change during a task stops further input. If the Notepad new-tab shortcut reports zero steps while the ownership snapshot is still AI, Fairy can retry once after a fresh ownership check and verification of the same focused window. A user takeover or any recorded input prevents replay.

The standard suite passed 72 tests with five opt-in checks skipped. Tests cover the permission context, natural status routing, waiting before the first input, one zero-step retry and stopping on takeover or partial execution. A real Qt chat without a selected model returned the live Windows-MCP tool list. The follow-up Notepad turn opened the app and reached the keyboard boundary, where the service returned ownership to the user. Typing and the zero-step recovery have not been confirmed on a new idle-desktop run. Next, repeat the same sequence in an idle desktop session and check the exact text in the new tab.

## Latest handoff — open any installed app (2026-11-21, Claude Code)

**What was wrong.** The user reported that desktop control did nothing. The saved conversations show why:
- The parser knew five hard-coded names: Notepad, Calculator, Chrome, Edge and Paint. Real requests went to the chat model, which replied that Fairy cannot control the PC:
  - Spelling slips from speech recognition ("เปิดโน้ตแพท", "กูเกิลโคลม")
  - "กดเปิด…" and "…พิมพ์ว่า…"
  - "…และค้นหา…" (search after opening)
- The persona did not say that Fairy can open apps.
- One plain launch was refused by the Windows-MCP ownership check while the user was using the PC.

**Fix**
- `fairy/apps.py` reads every Start menu entry with its AppUserModelID from `shell:AppsFolder`. It skips documents, links and uninstallers; 135 apps were found on this PC in under 1 s. The list loads in the background when the window opens and refreshes after 10 minutes.
- Names are matched by:
  - Exact name or every spoken word (fewest extra words wins)
  - A Thai and spoken alias table
  - Close spelling, kept strict enough that "เปิดใจ", "เปิดเพลง" and "open source คืออะไร" still go to chat
- Several equal matches produce a "which one?" reply. A known app that is not installed, or "เปิดโปรแกรม X", replies "not found", and nothing opens.
- Plain opening no longer uses Windows-MCP. Fairy starts the entry the way the Start menu does. A new or newly focused window must belong to the app within 20 s; otherwise Fairy says the window did not appear.
- "เปิด <browser> ค้นหา …" opens Google results in Chrome, Edge, Firefox, Brave or Opera. Success needs a window whose title carries the query. A search in another app only opens the app and says so.
- Opening and searching need only the launch permission. Typing and clicking still need the control permission and go through Windows-MCP.
- The persona now says Fairy opens installed apps, and asks for the Start menu name when a request reaches the model.

**Live results (this PC)**
- *Through Fairy's launcher:* opened Notepad from "เปิดโน้ตแพท", Calculator, Paint, Settings ("เปิดการตั้งค่า"), Command Prompt and Spotify, each in under 2 s. "เปิดกูเกิลโคลมค้นหาเพลงไม่เคย" opened a Chrome window titled with the query. "เปิดโปรแกรม photoshop" and "เปิด studio" opened nothing and answered "not found" and "which one?".
- *Through the real chat window:* "Open notepad.", "ช่วยเปิด google chrome และค้นหาเพลงใหม่ให้ที", "เปิดเครื่องคิดเลข" and "เปิดโปรแกรม photoshop" returned the correct answers. "กดเปิดโน้ตแพดพิมพ์ว่าสวัสดี" typed into a new Notepad tab, confirmed by UI Automation, in 38.6 s with a cold Windows-MCP start.
- Only windows opened by the test were closed afterwards. The Notepad test tab's save prompt was dismissed with "Don't save" through UI Automation.

**Controlled tests.**
- New: `tests/test_apps.py`, plus Thai and English routing cases from the user's real requests in `test_desktop_control.py`.
- The launch tests use a fake launcher and a fixed Start menu. They also confirm that opening an app never starts Windows-MCP.
- The full README suite with the live opt-ins passed 75 of 75 with none skipped.
- Ruff, format, `pip check` and `git diff --check` passed.

**Not covered**
- Already-running apps (Discord, Steam, LM Studio, ChatGPT) opened and came to the front in under 3 s. An app already in front counts as open. The games were found by name but not opened.
- Elevated apps such as Registry Editor show Windows' UAC prompt; Fairy reports "no window" if the prompt is declined.
- Opening through voice uses the same `send` path but was not spoken live this time.

**Next exact task.** Say "เปิด Spotify", "เปิดดิสคอร์ด" and "เปิด Chrome ค้นหา…" to the wake word on the approved microphone. Check each answer and window, then speed up the Notepad typing route by opening Notepad with the new launcher.

## Accessibility pass: names, roles, Tab order and focus (2026-11-21, Claude Code)

**Method.** Three checks were used:
- *In process:* walked the real windows through `QAccessible`, the data Qt hands to UI Automation: the main window on the dashboard and in chat, the narrow sidebar, the expanded Island and Settings.
- *Out of process:* read the Windows UI Automation tree with PowerShell for the main window, Settings and the busy Island. This needs the Qt GUI thread to keep processing events; a blocked thread returns an empty tree. A full-tree read without a focusable-only condition took over 10 minutes, so it is not a practical check.
- *Visual:* captured focus states at Qt 150% in dark and light.

Narrator itself was not run, so nothing was heard. Doing so would speak through the user's speakers and take over the keyboard.

**Found and fixed**

| Problem | Fix |
| --- | --- |
| Window controls came first in Tab order, and two scroll containers were tab stops | Explicit order: sidebar, header, page, chat messages, composer, window controls. Scroll containers no longer take focus. Chat messages join the order as they are added. |
| Switch names contained invisible Thai break marks | Toggles expose the plain text as their accessible name |
| Unnamed conversation list, model text field inside the combo box, spin-box field and feed; identical "Copy" buttons; model pill read only its ID | Names from visible labels. "Copy your/Fairy's message", "Your/Fairy's message", and "Model: …" |
| Page and section entries were announced as check boxes | Not checkable any more. A `current` style marks them, and an accessible description says "Current". The Island toggle stays a check box because it is a real on/off switch. |
| No visible focus on primary buttons or the slider handle, and the composer card never showed focus (its `focused` property was never set) | Focus styles moved after the conflicting rules. The composer field now marks its card on focus in and out. |
| — | Ctrl+B toggles the sidebar; its tooltip shows the shortcut |

**Result.** UI Automation names all 30 focusable controls in the main chat window, 38 in Settings and both Island controls. QAccessible reports no unnamed or mark-containing interactive control on any of the five screens. A new regression test checks names, roles, Tab order, Ctrl+B and Space on a dashboard card.

**Test run.** The first run had 68 tests: 65 passed and 3 failed for environmental reasons. During that run, the user started a full-screen game, and the LM Studio server stopped. The game also covered the Island, so the Island hover test failed. It failed the same way on the code before this change.

**Re-run, same day.** The full README suite was run again with the opt-in variables: `FAIRY_LM_MODEL=gemma-3-4b-it`, voice fixtures, `FAIRY_TEST_ASR_ROOT=D:\FAIRY` and both microphones. This time no window was full screen and LM Studio was serving `gemma-3-4b-it`.
- First attempt: 67 of 68 passed. This includes the live LM Studio stream and the live voice-wake-to-model test. The Island hover test timed out because the user was moving the mouse while the real-pointer tests ran.
- That test passed alone.
- A second full run passed 68 of 68 with none skipped.
- Ruff check, format, `pip check` and `git diff --check` passed.

**Next exact task.** Listen with Narrator at 150%: sidebar, dashboard cards, Settings switches, chat messages, and the Island stop bubble during a real request. Check that "Current", the card details and the switch states are spoken as intended.

## UI redesign round 3: Settings, dialogs and light theme (2026-11-21, Claude Code)

**Shared pieces.**
- `Toggle` is a switch that keeps the `QCheckBox` API. Its knob slides with motion enabled, it wraps Thai text at word boundaries and shows a focus ring.
- `dialog_header`, `icon_badge`, `section_card` and `center_labels` give every dialog the same header, card and form alignment.
- `style_titlebar` sets native caption, border and text colours from the palette on Windows 11. It applies to Settings, model browser, hardware, activity, voice and confirmation dialogs.
- The global style now covers sliders, spin boxes, progress meters and dialog lists.

**Settings.**
- A section index on the left (models and providers, web research, Windows control, appearance, Fairy Island, personality) glides to the matching card and follows scrolling.
- Every existing control, permission and save path is unchanged. Opening apps and clicking/typing remain two separate switches, with a note explaining the difference and the takeover hotkey.
- The status message moved to an always-visible footer, so errors from Save are no longer scrolled out of view.
- Island position uses named choices instead of arrows. The minimum size adapts to small screens.

**Dialogs.**
- *Model browser:* a search icon, and a check mark on the profile's saved model.
- *Hardware:* CPU and RAM cards with large live numbers and meters, plus a GPU/VRAM card from `nvidia-smi`. A note says the values are whole-machine readings.
- *Activity:* now `MainWindow.activity_dialog()`, a timeline of this session's real steps with outcome icons.
- *Voice options:* toggles and the shared header.
- The retired 22-item navigation catalog was removed from `workspace.py`.

**Light theme.**
- Inspected the main window, chat with a live reply, the Island and every dialog.
- Fixed Markdown links, which were light cyan on white, by setting the palette's link colours from the theme. Fixed the "off" switch knob, which read as "on" in light mode.

**Verified** (isolated profile, live LM Studio): every dialog captured dark and light at 100%, and Settings and hardware at Qt 150%. Main window construction plus show took 0.31 s, idle Balanced used 0.31% of one core, and the working set was about 111 MiB. 67 tests passed with every opt-in enabled. The new test covers the section index and focus from `show_section`, toggle state and saving the two separate Windows permissions, marking the current model and the activity timeline.

**Not verified.** Native title-bar colours appear only on a real window frame, so the captures (client area only) do not show them. Physical mixed-DPI monitors and Narrator are still open.

**Next exact task.** Accessibility pass: walk Settings, the sidebar, dashboard cards and the Island with only the keyboard, then with Windows Narrator at 150% scaling. Fix tab order, accessible names on painted widgets (`StatusCard`, `Toggle`, the stop bubble) and focus visibility. Then do the remaining physical checks on two monitors at different scaling.

## UI redesign round 2: design system, shell, dashboard and chat (2026-11-21, Claude Code)

**Design system.** `appearance.py` defines spacing, radii, a type ramp and motion durations. It adds an `rgba()` helper for translucent glass and a deeper navy palette that keeps the existing roles. `icons.py` draws 24 original line icons from paths, so they stay sharp at any scale. The bundled IBM Plex Sans Thai is the UI face.

**Thai typography.** `thai_text.py` inserts zero-width break opportunities at Thai word boundaries using the ICU that ships with Windows (`icu.dll`). No break is placed before a combining mark or after a leading vowel. Chat messages, streamed text and the Island reply use it. The copy button and selection copy remove the marks. Stored history uses the model's raw text. Lines now wrap between words, for example "การเรียนรู้ | และ…", instead of mid-word.

**Shell.**
- Title bar: the user's eye artwork, a "Fairy AI Agent" wordmark and drawn window controls (close turns red on hover).
- Sidebar: collapses between 244 and 68 px with a spring and remembers its state. It is grouped into Main, Tools and System, with icons and tooltips when narrow. Navigation and history scroll together when a short window cannot fit them.
- The 13 "planned" menu entries are gone, as the user chose. Every remaining entry opens a real feature. Windows control and web research open Settings scrolled and focused on their controls.
- Pages fade on switch when motion is enabled.

**Dashboard.** A greeting uses the persona's form of address. Six cards show live state: current model and provider, RAM with a meter, recent conversation and count, Windows-control permission (on, open apps only, or off), web mode and search consent, and microphone state. The cards are painted from data, lift on hover and show focus. The hero grows with its text and hides the subtitle under 820 px of height.

**Chat.** Fairy's messages show the eye avatar in a glass bubble. The user's messages sit right-aligned in a violet bubble. Copy is an icon button. The composer has icon buttons for attach, talk, pause, stop and send.

**Fixed in this round.** The code that releases Windows-MCP when both permissions are revoked (added earlier today) had landed after the model-browser dialog. It now runs after Settings. The dashboard eye was compositing its 1254 px layers every frame. It now uses layers pre-scaled to its displayed size, cutting a frame from 1.11 to 0.64 ms. Hero text no longer overlaps the eye, so its frames do not repaint the hero.

**Verified on this host** (isolated profile, live LM Studio reply)

| Check | Result |
| --- | --- |
| Visual review | Dashboard, real chat, and sidebar wide and narrow, at 1366×768 and 1920×1040 with 100% and 150% Qt scaling. Fixed in review: cards clipped by the global `min-height` style, a collapsed sidebar with squeezed buttons, a stale page highlight, a hero clipping its second line, sidebar overlap at 150%/910×512, and history squeezed at 768 px height. |
| Startup to visible window (constructor + show, Python import excluded) | 0.30–0.34 s, versus 0.26–0.28 s before the round |
| Idle CPU, 30 s windows covering the eye's motion bursts | Balanced 0.47% of one core (0.68% before). Premium 0.68–2.4% (1.62% before; 5.4% before the eye-layer and hero-overlap fixes). |
| Memory after 15 s | 108–116 MiB working set, 62–66 MiB private (111.8 / 61.3 MiB before) |
| Tests | 66 passed with every opt-in enabled (live LM Studio, two microphones, voice fixtures, Qwen3-ASR). New tests cover ICU breaks and cluster safety, sidebar routes, collapse and persistence, and Settings sections. |

**Not verified.** Physical mixed-DPI monitors, Narrator on the new controls, the light theme after the palette change (not inspected this round), and screens not yet redesigned (Settings, model browser, hardware, activity and voice dialogs).

**Next exact task (round 3).** Apply the design system to the Settings dialog: split it into sections with a left index matching the sidebar groups, use the icon set, and keep every existing control and consent. Then do the model browser, hardware, activity and voice dialogs. Inspect the light theme at both sizes and scales.

## UI redesign round 1: Fairy Island and eye (2026-11-21, Claude Code)

The user asked for a full liquid-glass redesign. They chose to bundle an OFL Thai font, to hide screens whose backend does not exist yet (memory, plugins, multi-task agent dashboard), and to start with the Island and eye.

**Technology decision.** Motion for React, fluidkit, gooey-react and shadcn/ui are all MIT licensed, but they target the browser DOM (CSS clip-path, SVG filters, WebGL). Using them would require a web view inside the Qt app, which this architecture rejected for memory and bridge cost. The same techniques are implemented natively instead: a metaball Bézier neck in `QPainterPath` (the approach fluidkit uses) and the existing `Spring` integrator.

**Implemented**

- *Font.* IBM Plex Sans Thai Regular/Medium/SemiBold/Bold (SIL OFL 1.1) ships in `fairy/assets/fonts` and is registered on first stylesheet use. A non-editable install includes the fonts and `OFL.txt`.
- *Press and hover.* Pressing the Island compresses it by 14×5 logical px. Releasing overshoots by about 17% and settles. Hover lights an inner cyan rim through a separate spring. Dragging cancels the press compression, and the existing elastic drag and pull-to-open still apply.
- *Gooey stop bubble.* While a real request runs and the Island is collapsed, a stop bubble buds from the capsule end. It forms a metaball neck that thins and separates, and the mask covers the bubble, so the gap between them stays click-through. The bubble calls the existing `stop_response`. It retracts when the Island expands, where the regular stop button and, for Windows control, the existing pause action appear in the quick-chat row. The model line shows the request's real elapsed time.
- *Eye.* Success adds an underdamped bounce and error a shake with a red ring drawn over the outer ring. Listening dilates the pupil. While thinking, the original glint orbits the inner ring and returns to its place. Retrieval, streaming and Windows control add a scanning arc. The Island eye keeps looping only while real work or voice is active. During local inference in Balanced it slows to about 15 fps. The artwork's layers are unchanged.

**Verified on this host** (Windows 11, two 1920×1080 monitors at 100%, isolated profile, live LM Studio `gemma-3-4b-it`)

| Check | Result |
| --- | --- |
| Visual review | Contact sheets of rest, hover, press, rebound, bubble at 0.3/0.55/0.72/0.86/1.0, a real request collapsed and expanded, a finished reply, and the eye states at 150 px. Repeated with `QT_SCALE_FACTOR=1.5`. Captures stay outside the repository. |
| Windows hit test (`WindowFromPoint`) | Bubble centre and capsule belong to the Island. The gap between them reaches the window behind. |
| Idle | 0 Island repaints in 5 s; 0.3% of one core in the real Qt event loop. |
| Bubble animation | 72–74 paints in 1.2 s; median paint gap 14.7–15.1 ms, p95 17–21 ms. |
| Eye loop cost while busy | Medians over 4 alternating 6-second rounds: Balanced 1.04% → 1.82% of one core, Premium 1.43% → 2.74%. Occasional 18–30% spikes appeared in both on and off rounds and come from elsewhere in the process or OS. Whole-request A/B runs with live inference were too noisy to attribute. |
| Tests | 64 passed with every opt-in enabled. The new tests cover press squish, hover glow, reduced motion, budding from a real worker, mask and gap, stopping through the bubble, retraction and pause when expanded, metaball separation, and eye reactions. |

**Found, not fixed yet.** Thai text in the Island reply wraps inside words, for example "ได้รับแ|รง", because Qt on Windows has no Thai dictionary breaker. This predates the redesign. Plan: insert word-break opportunities using the ICU that ships with Windows (`icu.dll` BreakIterator) in the typography round.

**Not verified.** Physical drag and press with a real mouse in this round (synthetic Qt events and real cursor positioning were used), mixed-DPI monitors, Narrator on the new bubble button, and GPU/VRAM attribution.

**Next exact task (round 2).** Define the design system tokens: spacing scale, radii, elevation, type ramp in IBM Plex Sans Thai, and motion durations and springs. Add Thai word breaking. Then redesign the title bar, collapsible sidebar with icon set, dashboard and chat on that system, hiding unimplemented screens. Capture 1366×768 and 1920×1080 at 100% and 150% before and after.

## One Windows-MCP process across desktop turns (2026-11-21, Claude Code)

`DesktopHost` in `fairy/desktop_control.py` keeps one Windows-MCP process on a small background event-loop thread. Each Qt worker turn still runs in its own `asyncio.run` loop and talks to the session through a proxy. `execute`, pause and cancellation therefore stay in the worker loop unchanged. Every turn ends by releasing desktop control. After a clean turn, or a refusal or tool error that leaves the protocol in step, the process stays for 120 idle seconds. A cancelled, timed-out or closed-pipe turn closes the process, as before. Closing Fairy, the idle timer or revoking both Windows permissions in settings stops it. A kill-on-close job object ties the server tree to Fairy if Fairy is forced to exit.

| Live turn in one Fairy process (real chat, isolated profile) | Before (new process per turn) | With the kept process |
| --- | ---: | ---: |
| Windows control status, first (cold) | — | 7.2 s (7.1 s initialize) |
| Windows control status, second and third | ≥ 5.5 s | 0.07 s each |
| เปิด Paint | 9.97 s | 4.54 s, then 4.10 s |

The kept server interpreter measured 155 MiB working set and 156 ms CPU over 10 idle seconds (about 1.6% of one core), plus a 7 MiB console host and the 4.6 MiB uv launcher. After closing the window or calling `shutdown()`, every process in the tree had exited. The control log records `session started`, `session reused` and `session closed`. Two Paint windows from the measurement were closed afterwards.

Checks: with `FAIRY_LM_MODEL`, `FAIRY_VOICE_FIXTURES`, `FAIRY_TEST_MICROPHONES` and `FAIRY_TEST_ASR_ROOT` set as below, **61 tests passed with none skipped**. The new tests cover reuse with a release per turn, discarding after cancellation or a closed pipe, keeping after a refusal, and the idle and revoke shutdowns. Each test turn runs in a fresh event loop, as in the worker. Ruff, format, `pip check` and `git diff --check` passed.

**Next exact task.** With the user away from the keyboard, run "เปิด Notepad แล้วพิมพ์สวัสดีมาสเตอร์". Move the physical mouse during the Ctrl+T step and confirm that Fairy stops with the takeover message and types nothing. Then send a second desktop command within two minutes and confirm that the kept session reports the user's takeover state rather than stale ownership.

## Windows-MCP acceptance on the real desktop (2026-11-21, Claude Code)

All live runs used the real Qt `MainWindow.send` path (main composer, plus the Island quick-chat path for Chrome), an isolated temporary profile and Windows-MCP 0.8.9 on Windows 11 build 26300 with two 1920×1080 monitors at 100%. The harness accepted the launch-only dialog on the user's behalf and recorded it. Keyboard permission (`desktop_control`) was enabled only in that temporary profile for the typing and switching turns. The user's installed profile was not modified. Separate UI Automation readouts, not Fairy's reply, confirmed each result.

| Live command | Entry | Fairy result | Independent check | Total time |
| --- | --- | --- | --- | ---: |
| เปิด Chrome | Main chat | Opened | New "Google Chrome" window beside the user's existing window | — (first run lost its log) |
| เปิดโครมได้ไหม? | Island | Opened Google Chrome | UIA window list | 10.03 s |
| เปิดเครื่องคิดเลข | Main chat | Opened Calculator | UIA window list | 9.47 s |
| เปิด Paint | Main chat | Opened Paint | "Untitled - Paint" | 9.97 s |
| open Edge (not installed) | Main chat | Before the fix: "unverified" and **Microsoft Store opened**. After: "not found in Start" | No new window | 6.13 s |
| เปิด Notepad แล้วพิมพ์สวัสดีมาสเตอร์ | Main chat | Typed in a new tab and verified | Foreground `*สวัสดีมาสเตอร์ - Notepad`, new last tab selected, editor text exactly `สวัสดีมาสเตอร์`. The restored tabs were not changed | 35.0 s |
| สลับไป Notepad | Main chat | Notepad window confirmed | Focused window | 27.2 s |

**Defects found and fixed**

- Windows-MCP chooses launch targets with a fuzzy Start-menu match. A missing Microsoft Edge scored close enough to open **Microsoft Store**. Fairy now requires an exact Start-menu name (`Get-StartApps`, read concurrently with MCP startup) and sends the lower-case key, which scores 100 against the server's lower-case map. A launch must report `<App> launched.`.
- Windows-MCP `WaitFor text_exists` ignores `window_name` and searches every window, including Fairy's own chat bubble showing the prompt. The old typing check could therefore pass without any text in Notepad. Fairy now reads the Notepad window by handle through UI Automation in a separate PowerShell process. Before Ctrl+T it records the tab count. After Ctrl+T it requires one extra tab and an empty editor. After typing it requires the same window in the foreground and editor text exactly equal to the requested string.
- The first live typing run exceeded the 39-second budget after five full-desktop UI tree reads (~5 s each). The plan now skips the pre-launch snapshot and the duplicate snapshot, and replaces `WaitFor` with one snapshot plus one retry. The typing route has a 60-second budget.

**Cold-path timing.** The Qt window took 0.26–0.29 s to construct and show in the harness (Python import excluded). Each turn starts a new Windows-MCP process. Process start plus MCP initialize took 5.5–5.7 s. Launch-only commands spend roughly 3.7 s in the `App` tool, so they finish in about 9.5–10 s. In the typing turn, `App` took 3.7 s, each Snapshot 4.8 s, `Type` 1.9 s and Ctrl+T 11.5 s. The Ctrl+T time sits inside Windows-MCP's `Shortcut` checkpoint and record steps. Switching spent 11.4 s inside `App switch`. Reusing one MCP process across turns is the largest remaining saving.

**Other fixes in this session**

- *Island on two monitors.* Windows opened the main window on the secondary display while the Island stayed on the primary display. The first drag then jumped the Island 1920 px. The main window now places the Island when it is shown, and the existing screen-change hook keeps it on the window's display. The new regression failed before the fix on this host. The two existing Island pointer tests also pass again.
- *Persona and exact replies.* The live LM Studio test was failing before this session's changes. With the persona's "avoid repeated greetings" line, `gemma-3-4b-it` answered only "ค่ะ" when asked to reply "สวัสดี". Over 4 samples each at temperature 0.7, the revised wording raised "reply สวัสดี" from 0/4 to 4/4 and "explain Python without a greeting" from 0/4 to 4/4. "Tired" without a greeting went from 0/4 to 1/4. "Reply ได้ only" stayed at 0/4. Compliance remains model-dependent.
- *Live grounded research.* Auto mode with search consent, the public GitHub release route and local `gemma-3-4b-it` answered "Ollama เวอร์ชันล่าสุดคืออะไร" in 19.0 s (first text 3.3 s) and "What is the latest Ollama release?" in 10.5 s (first text 1.4 s). Retrieval finished within 0.9 s. Each reply saved the GitHub release URL and its published date. The earlier run had not finished within its 110-second limit. The English question received a Thai answer opening with "รับทราบค่ะ มาสเตอร์".

**Checks.** `FAIRY_LM_MODEL=gemma-3-4b-it` full suite: 58 tests passed, with 4 opt-in voice/microphone/ASR checks skipped. Adding `FAIRY_VOICE_FIXTURES=%LOCALAPPDATA%\Temp`, `FAIRY_TEST_MICROPHONES=Microphone (DM30 USB Microphone)|Microphone Array (Realtek(R) Audio)` and `FAIRY_TEST_ASR_ROOT=D:\FAIRY` ran all 58 with none skipped. All passed, including both microphones, wake-to-LM-Studio and the installed Qwen3-ASR mixed Thai/English fixture. `FAIRY_TEST_ASR_ROOT` is the install root, not its `assets` folder. Ruff lint, format, `pip check` and `git diff --check` passed. These voice checks use controlled fixtures, not the user's live speech.

**Not verified here.** Takeover by physical input during an action and the Ctrl+Alt+Shift+Backspace hotkey were not exercised live in this session. The unit tests still cover lease release on cancel and the takeover block. The persona's English-question language choice, the voice items, mixed-DPI monitors (both monitors here run at 100%), Narrator, chime volume, authenticated search and hosted providers all need the user or authorized keys.

**Next task at the time.** The physical takeover check and Windows-MCP process reuse. Reuse is now done; see the latest handoff above.

## App launching (earlier handoff)

The installed Fairy preferences showed general Windows control disabled. The prior launch route also required idle desktop ownership before taking a full snapshot. Launch-only commands now offer a separate permission in chat. The user can revoke it in settings. The adapter delegates to the Windows-MCP launch tool and checks the verified result. It respects relaxed, balanced and strict desktop policies. Common Thai phrasing and spoken app names now route correctly.

End-to-end Windows tests used the real Qt chat, Windows-MCP 0.8.9 and an isolated profile without a model. Notepad opened in 19.8 seconds after accepting the launch-only prompt. Calculator opened in 17.1 seconds on the next request without asking again. General keyboard and mouse permission remained off. Both tests started a new MCP process. The full standard suite passed 49 tests and skipped five opt-in checks. Ruff, formatting, pip and diff checks passed. The user's installed profile preferences were preserved.

Next, verify the remaining app aliases and an actual Notepad typing turn on an idle desktop, then profile cold launch startup. See [CLAUDE.md](CLAUDE.md) for the full continuation order.

## Pixel reply chime and thinking indicator

`fairy/reply_sound.py` synthesizes a 235 ms, two-note chime and plays it through Windows on a short background thread. The WAV stays in memory and the measured digital peak was −19.8 dBFS. The Windows audio API completed playback on the test host. Successful, nonempty text replies use the sound once. The preference starts enabled and can be turned off under Appearance and language. Spoken readback takes precedence for voice turns. Cancelled requests, errors and desktop-operation reports do not play the chime.

The compact Island uses a small orbit and pixel sparkle during the waiting state. Qt renders the 36×24 DIP indicator only while visible, at about 29 updates per second while animation is enabled. Reduced motion shows a static version. Other activity states retain their three-dot pattern. Inspected the Windows Island and settings at 1366×768 and 1920×1080 with Qt scales of 100% and 150%.

The standard Windows suite passed 48 tests with five opt-in checks skipped. Targeted regressions confirmed one sound per completed reply, mute, error suppression and switching out of the orbit when streaming starts. An optional run passed native microphone and speech recognition checks, with the two live LM Studio checks failing because the local model server was unavailable for that run. Ruff lint, format, dependency and diff checks passed. Next, compare the chime at the user's normal speaker and headset volume and check the handoff to spoken voice replies.

## Windows-MCP desktop commands

The optional desktop route checks explicit Thai or English commands and authorization before contacting any model. It starts Windows-MCP 0.8.9 over stdio in an independent Python 3.14 environment. The app negotiates the protocol, discovers actual input schemas, checks desktop ownership, restricts targets and releases the session after execution. The Chat and Island use live task states. Chat offers pause/resume and stop. The upstream takeover hotkey remains available during actions. The local rotating log records tool names and coarse outcomes without inputs or screen contents.

The real Windows 11 probe negotiated MCP 2025-11-25, retrieved tool schemas, opened and focused Notepad and identified its active editor using UI Automation. It also exercised user takeover, which blocked later input while physical activity continued. The regression suite verified the complete deterministic Thai Notepad sequence with controlled responses, cancellation, schema mismatch, resume after a target change and dispatch with no model configured. The live typing, browser, drag and other input acceptance checks still need an idle desktop window.

The 51-test suite passed in 82.95 seconds with live LM Studio, the voice fixture and two physical microphones. The added resume guard and desktop-route regression passed in targeted follow-up checks. Inspected native layouts and Island states at 1366×768 and 1920×1080 with 100% and 150% Qt scaling. Ruff, pip dependency checks and diff whitespace validation passed.

For Codex, start in `fairy/desktop_control.py` for command routing, schema validation and the observation loop, and `fairy/worker.py` for pause and cancellation. The next exact acceptance check is a clean Notepad tab on an idle desktop: ask Fairy in Thai to open Notepad and type a distinctive string, then compare the observed editor content, test Chrome launch and switching, and verify the lease releases on Cancel and the takeover hotkey.

## Automatic web research

Auto is the default decision mode. A separate, explicit settings opt-in enables external research. Verify, Deep and Offline are also available. The pipeline checks freshness and question type, can ask the selected model for a bounded uncertainty classification, retrieves pages and passes labeled evidence to the selected model. Fairy implements the search/fetch separation described by [Open WebUI](https://docs.openwebui.com/features/chat-conversations/web-search/agentic-search/) in its existing Python and Qt runtime. Open WebUI's hosted chat API would add a server and a second orchestration layer. This milestone uses no upstream Open WebUI code.

Retrieved citations persist with each reply and become clickable in Chat and Island. The response text and excerpts are never executed as instructions. The live public GitHub release route and pinned Python.org HTML retrieval succeeded. The public Wikimedia endpoint rejected the host with HTTP 403. Brave quota fallback, Tavily and SearXNG protocols used controlled responses. No live search keys or SearXNG instance were available.

All 46 Windows tests passed in 91.95 seconds, including live LM Studio chat, integrated voice, the two microphone inputs and controlled web workflows. A separate live GitHub-to-Gemma synthesis exceeded its 110-second test limit. The same full citation route passed with controlled synthesis. The Thai chat, Island and settings were captured and inspected at 1366×768 and 1920×1080 with Qt scales of 100% and 150%. Ruff, pip dependency validation and diff checks passed. Next, benchmark grounded response latency with a short-answer model and verify authenticated search with permitted credentials.

## Current handoff — spring motion and pointer-following eye

The native Island stretches under a header drag, opens after a 36-DIP downward pull and springs back to its saved anchor. Hover reversals preserve velocity. The model name, microphone, active request and latest answer use the same profile, voice worker and chat lifecycle as the main window. A wake event opens the Island. Tapping its microphone directs editable Thai-English dictation to quick chat. A pre-existing dashboard draft is retained. The original eye asset matched the supplied download by SHA-256. The pupil follows pointer events over the Island and the dashboard hero. It eases back to center on exit. The Island uses small cached raster layers and suspends frame updates when settled or hidden.

The interaction reference was the public [Kai project](https://github.com/RicoMitra/Kai). The springs, gestures and painting are original Qt Widgets code. This milestone added no dependencies.

| Windows UI process, Balanced, mic off | Prior Island | Spring Island |
| --- | ---: | ---: |
| Working set after five idle seconds | 103.7 MiB | 102.3 MiB |
| Process CPU time / Island paint events in those five seconds | 0 ms / 0 | 0 ms / 0 |
| Median interval between active Island paints | 15.9 ms | 16.1 ms |
| 95th percentile interval between active Island paints | 46.4 ms | 32.1 ms |

One sample per revision used a fresh temporary database and four open/close cycles on the same Windows host. The interval calculation included paint gaps of 2–120 ms (135 and 159 samples respectively). Measurements exclude the model server. Two separate live inference runs with a 16 ms UI heartbeat yielded median intervals of 17.5 ms, 95th percentiles of 19.3 and 21.2 ms, and maxima of 86.3 and 160.5 ms across 2,921 and 2,609 intervals. These timings measure Qt events. Occasional stalls under inference remain observable. Process-specific GPU and dedicated VRAM counters returned no matching samples.

All 39 Windows tests passed in 97.69 seconds, including live voice-to-LM-Studio chat, microphone switching, drag release, keyboard focus, hover reversal, editing a transcription and gaze settling. The exact-edge regression supplies pointer events at fixed coordinates so other desktop movement cannot change the three-pixel test. Separate native hover and drag probes exercised physical pointer positioning. Windows hit testing returned the overlay at its center and other windows at the transparent top-left corner and just outside the capsule. Ruff lint, formatting, dependency checks and diff whitespace checks passed.

Inspected native Thai rendering at 1366×768 and 1920×1080 window sizes using Qt scale factors 1 and 1.5. A short reply used a 33-DIP body. A long code reply stayed at the 132-DIP cap with vertical scrolling. Inspection prompted filtering the still eye at its displayed pixel size. Also captured the collapsed and expanded Island with a real local model reply.

For Codex, start in `fairy/island.py` for gesture and hit-test behavior, `fairy/spring.py` for stiffness, damping and mass, and `fairy/eye_motion.py` for pupil travel, blink and quality limits. `fairy/voice_ui.py` selects the draft receiving each utterance. Run the README checks with the existing live model, voice fixture and microphone environment variables. Then move the main window between physical monitors at different scaling and repeat header dragging, fullscreen return and keyboard focus checks. Physical mixed-DPI and Narrator acceptance remain open.

## Working

- `Start Fairy.cmd` opens a native Windows chat window. The default interface is Thai, with English and light and dark themes available in settings.
- Model discovery and manual model IDs support LM Studio, Ollama, OpenAI and OpenAI-compatible chat endpoints. Text streams off the UI thread. The user can stop receiving a response or switch models.
- Conversation search, reopening, deletion, Markdown responses and interrupted response states are backed by local SQLite. The app separates provider credentials from history and asks for consent before sending history to a remote endpoint.
- The main shell and rounded Fairy Island use tinted translucent surfaces. The hero uses cached local artwork and static gradients. Native compositor blur and a transparency slider remain open.

## Verification

- On Windows 11 build 26300, Python 3.12, Ryzen 7 4800H and PySide6 Essentials 6.11.3, the launcher opened the main window. One idle sample measured **697 ms** to a visible window title, **88.3 MiB** working set, **44.1 MiB** private memory and no measurable CPU-time change over five seconds. This is a single local observation of the desktop process, excluding the separate model server.
- `python -m unittest discover -s tests -v` with `FAIRY_LM_MODEL` ran **12 tests**. The live desktop test discovered and streamed a Thai reply from LM Studio using `gemma-3-4b-it`, then verified the saved response after reopening the database.
- The suite also exercised model switching, cancellation, history lookup, credential storage, session consent and provider errors. OpenAI-compatible SSE and native Ollama NDJSON used controlled test responses. `pip check`, Ruff lint and format checks passed.
- Captured and inspected the Thai welcome page and setup dialog. The host has a 1920×1080 display. Window-size checks exercise smaller and larger geometry on that host.

## Validation still open

- Authenticated live OpenAI, live Ollama and live llama.cpp tests need those servers or credentials. Windows 10, multiple monitors, DPI above 100% and low-memory behavior need separate environments or manual runs. GPU/VRAM, frame-time and inference-overhead benchmarks remain open.
- The local mascot asset is installed. Validate monitor changes on mixed-DPI hardware, fullscreen behavior, Narrator navigation and GPU attribution before wider rollout.

## Manual acceptance checks

1. Launch through `Start Fairy.cmd` from Explorer. Check dragging the title bar, minimizing, maximizing, restoring, resizing and using Tab, Ctrl+N and Ctrl+Enter.
2. In model settings, discover models from an active server. Send two prompts in the same conversation, switch models, stop a long response, close and reopen the application, and search for a phrase from the conversation.
3. For an authorized cloud test, use a development API key and nonsensitive text. Decline transmission first and verify no turn is created. Then allow it and verify a streamed response. Reopen the app and confirm consent is requested again.
4. Repeat at 1366×768 and 1920×1080, with Windows scaling above 100% where available. Record OS version, scaling and measurements in this file.

## Phase 2 verification and handoff

The native topmost tool window expands on hover, collapses on delayed pointer exit, accepts quick chat, opens the main window and cancels the current stream. It retains the dashboard draft. Waiting, streaming and terminal states come from the same request worker and permission path as the main chat. Status pulses and opening transitions stop when complete. Users can disable animation in settings.

The supplied Glossy Blue Orbital Emblem.png is installed as `%LOCALAPPDATA%\Fairy AI\fairy-eye.png`. To reproduce on another PC, copy the original there and restart. It is private local artwork outside Git. Main and Island share one scaled pixmap.

On Windows 11, the final suite passed 13 tests including live LM Studio, streaming, cancellation from the Island, consent, persistence, rounded hit bounds, keyboard focus and hover expansion without taking focus. Ruff lint, format and pip dependency checks passed. Screenshots of the main screen, native overlay, settings and a real Thai response were inspected. Native window rendering was checked at 1366×768 and 1920×1080 with Qt scale factors 1 and 1.5. Fractional logical-pixel rounding produced 1367×768 in the smaller 150% capture. Fixes included compact height, scrolling settings, conversation title elision and message height.

| One local sample per build | Original shell | Updated shell with Island |
| --- | ---: | ---: |
| Launcher to visible title | 672 ms | 735 ms |
| UI process working set | 85.6 MiB | 92.1 MiB |
| Private memory | 43.7 MiB | 45.3 MiB |
| Process CPU time in five idle seconds | 0 ms | 15.6 ms |

These measurements exclude LM Studio. Windows GPU counters yielded no matching process samples in either run. GPU utilization and VRAM remain unverified. During a separate live local inference, a 30 ms GUI heartbeat fired 182 times, with a largest observed interval of 62 ms. This is an event-loop sample, not a frame-rate benchmark.

## Premium workspace and layered mascot

The dashboard opens the recent chat and shows the active profile, session activity, recent attachment and current RAM sample. Explore Workspace groups 22 destinations. Planned integrations have disabled entries. The model browser searches IDs obtained from the selected provider. The hardware dialog takes an on-demand Windows CPU and memory sample and reads NVIDIA GPU/VRAM when nvidia-smi is available. These are whole-machine readings. Chat accepts bounded UTF-8 text attachments into the visible draft, copies rendered replies and highlights fenced code. Eco, Balanced and Premium control optional effects. Appearance settings cover material opacity, Island size, position, pinning and fullscreen hiding. The Windows 11 system backdrop is requested in Premium mode and its appearance depends on the compositor.

The supplied eye artwork is rendered unchanged at rest. The moving version uses cached outer ring, iris, pupil, highlight and radial glow layers. The renderer reconstructs the small concealed areas beneath the pupil and reflection from neighboring source colors. Gaze, blink and rotation follow elapsed time in 1.75-second bursts, with 10 seconds of rest in Balanced mode. The tiny Island uses scaled layer caches. Eco mode, hidden windows and active local inference suspend decorative motion. The source PNG and visual review captures remain local.

Verified on this Windows 11 host with **15 passing tests**, including live LM Studio and the mascot timer and restoration regression. Ruff checks and pip check passed. Reviewed raster captures at both target resolutions and 100%/150% Qt scale, plus the model browser, hardware panel, real streamed chat, the extracted layers and blink sequence. One live inference produced 150 timer callbacks with a largest interval of 63 ms using a 30 ms heartbeat.

| Single local sample | Before this redesign | Updated shell, immediately after opening |
| --- | ---: | ---: |
| Startup to visible title | 735 ms | 656 ms |
| UI process working set | 92.4 MiB | 95.6 MiB |
| Private memory | 45.8 MiB | 48.4 MiB |
| Process CPU time in five idle seconds | 0 ms | 0 ms |

The idle samples precede the first scheduled movement and exclude LM Studio. Two warmed two-second UI benchmark runs recorded 172–359 ms of process CPU time while forcing both eyes to animate, versus 47–63 ms with static eyes in the same event-pump harness. GPU process counters provided no attributable sample. These observations do not establish a throughput or VRAM guarantee.

## Island hover and hosted providers

The Island reverses along one 240 ms eased timeline and keeps the quick-chat layout at its expanded width. Its controls fade while the native hit bounds track the visible pill. A five-cycle desktop probe measured median paint intervals of 16.3 ms before and 16.1 ms after. Median largest width change per transition fell from 53 to 22 logical pixels. These are Qt paint events on this host, not compositor frame times.

NVIDIA and Google Gemini have separate locked official URLs, credentials and saved model profiles. NVIDIA uses the compatible models and streaming chat endpoints. Gemini discovery pages through the native catalog with the API key in a header and filters for generateContent. Streaming uses Google's OpenAI-compatible chat endpoint. Both follow the existing per-conversation cloud consent path.

Latest run: 16 tests passed and one opt-in LM Studio test skipped. Controlled transports verified both providers' auth headers, discovery and streaming. Public unauthenticated checks returned HTTP 200 for the NVIDIA catalog and 403 for the native Gemini catalog. Authenticated hosted inference still needs user-provided keys. Inspected expanded Island rendering after captures at both target sizes and scale factors. Lint, formatting and dependency checks passed.

## LM Studio server address

Fairy accepts a saved LM Studio server address without a path and sends model discovery and chat requests under `/v1`. Existing profiles and credentials retain their saved address. On this host, all 18 tests passed with the live desktop test configured with the same bare server address. The test discovered models, streamed a Thai response from LM Studio and reopened the saved response. Ruff and pip checks passed.

## Latest replies and Enter in chat

Sending from the main chat or Island clears the prior preview and collapses the Island to a thinking pill. The first visible answer text expands the Island without taking focus. The preview streams only the current assistant answer and formats completed Markdown inside a scrollable card. The card fits short answers and caps the body at 104 logical pixels. The quick-chat controls share one row. It returns to the compact state about 7.5 seconds after completion when the pointer and focus are outside the panel. Enter sends from the main composer and Shift+Enter adds a line. Ctrl+Enter still works.

All 18 tests passed, including the live LM Studio chat. Desktop regression coverage exercises Enter, Shift+Enter, the collapsed thinking state, expansion once text arrives, replacement of the previous answer and partial streaming after cancellation. Live Thai answer captures were checked at 100% and 150% scaling. The expanded panel measured 384×249 logical pixels for the long replies, compared with the previous 416×327.

## Local voice chat verification — Windows 11, 2026-11-21

The voice packages, multilingual Whisper turbo model and optional Thai voice are installed on the development host. Open the microphone indicator below the composer to enable wake listening, or tap/hold Talk for a single phrase. The microphone, automatic sending and readback start disabled on a fresh installation. Microphone activation never persists across application restarts. The user's other voice preferences persist.

| Check | Observed result |
| --- | --- |
| Thai and English wake | With normal sensitivity, 4 of 5 independently rendered Thai calls and 1 of 1 English calls activated the session. All 12 short negative phrases were rejected, including “very”, “fairly”, “a fairy tale” and Thai conversation fragments. A separate fixed Thai/English pair and generated white noise passed regression tests. These are controlled examples, not an estimate of field accuracy. |
| Thai speech | On three native-speaker test recordings from Google FLEURS Thai (filenames beginning 10021525843523202225, 10026868752543983818 and 10039458165040799931), the default decoder made 63 character edits over 355 reference characters (17.7% CER). Scoring used NFC, case folding, and removal of punctuation and whitespace. Names and technical spellings still need review. |
| English and code-switching | Synthetic “Please explain Python programming” retained all words. Capitalization and punctuation varied. A bilingual fixture combined Thai speech with an English speaker pronouncing Python. The turbo decoder preserved Python and Thai text; surrounding Thai syllables varied with endpoint trimming. The smaller base and small models mistranscribed the embedded English term during comparison. |
| Voice-to-model route | Controlled PCM passed through the production endpoint detector, keyword verifier, partial and final decoders, editable composer, automatic submission, real local LM Studio streaming and latest-reply Island. A separate test denied consent for cloud submission and verified zero outbound chat calls. |
| Audio devices and readback | Opened the DM30 USB and Realtek Array inputs in turn through the native control and switched the mic off. The optional local Thai voice produced audio through the Windows output device. A readback-only greeting completed and a longer spoken reply was interrupted back to listening. |
| Visuals | Inspected rendered composer screens at 1366×768 and 1920×1080 at 100% and 150%. The voice dialog gained visible select arrows, distinct checkbox states and extra width after inspection. Physical mixed-monitor transitions and screen-reader testing remain open. |

### Performance samples

On the Ryzen 7 4800H host, before voice support the main process measured 99.8 MiB with zero measurable CPU over a five-second sample. The final mic-off sample measured 99.6 MiB and zero measurable CPU. Animated main-window samples also varied with the phase of the mascot animation. These are short working-set and process-time measurements.

The separate wake process used 58.5–58.6 MiB and about 2% of **one logical core** on the two microphones over five-second samples. The preceding resampling implementation measured 67.7–70.5 MiB and 1.7–13.1% of one core. Final input requests 16 kHz directly and uses Windows shared-mode conversion where needed. Mic-off terminates the actual child interpreter. Speech inference, Silero and the optional Thai TTS model use CPU.

With a warmed decoder, English and mixed-language fixtures took 9.08 s and 9.31 s respectively. Native Thai samples took 9.95–13.67 s. A separate mixed-fixture process peaked at 1.85 GiB working set during inference. The initial general-purpose turbo transcription path took 34.17 s on the mixed sample. Reusing one encoder pass for language detection and decoding reduced work. Model load, previews, playback and chat-model latency are additional. GPU/VRAM telemetry and simultaneous inference throughput were not measured.

The final Windows run passed all 26 tests in 79.35 seconds, including both physical microphone inputs and the live voice-to-LM-Studio route. Ruff lint, formatting, pip dependency validation and diff whitespace checks passed. A native Thai recording produced a partial containing pH followed by an editable full sentence. The chat app imported none of NumPy, faster-whisper or sounddevice at launch.

### Handoff

Start with `fairy/voice_worker.py` for capture and conversation transitions, `fairy/voice_audio.py` for the offline engines and `fairy/voice_ui.py` for the native controls and draft rules. Follow README for voice setup. Run its lint, format and unit commands. To include the hardware and live regressions, set `FAIRY_LM_MODEL` to an available local model, `FAIRY_TEST_MICROPHONES` to two installed WASAPI input names separated by `|`, and `FAIRY_VOICE_FIXTURES` to the folder containing the controlled samples. The development run used the Windows temp folder. Expected filenames are `fairy_fixture_wake_th.pcm`, `fairy_fixture_wake_en.pcm`, `fairy_fixture_mixed.pcm`, `fairy_fixture_noise.pcm` and `fairy_fixture_other.pcm`, each signed little-endian mono PCM at 16 kHz with leading and trailing quiet. The mixed regression expects a Thai question containing “ช่วย” and “Python”.

**Next exact task:** evaluate the wake operating point with consented recordings from multiple Thai speakers, near-sounding negatives and sustained room noise. Record misses and false activations per hour on the two physical microphones. Then compare a Thai-tuned checkpoint against the current decoder on held-out human Thai/English technical speech, measuring CER, exact term retention, peak RAM and time to final text. Test acoustic interruption with speakers as well as headphones.

Further UI work includes physical mixed-DPI/fullscreen validation and a screen-reader pass. Earlier provider, chat and mascot handoff details remain above.

## Fairy Island hover stability

Opening from the compact pill validates the pointer after a 55 ms dwell. When the pill is open, an 8 logical-pixel margin around the rounded outline prevents small pointer excursions from triggering a collapse. Returning to the visible area during a collapse reverses the same animation from its current position. A dismissal holds while the pointer stays at the same position. The margin does not extend the native click area.

On Windows, the hover probe exercised all three anchor positions with the main window sized for 1366×768 and 1920×1080 at Qt scale factors 1.0 and 1.5. Inspected rendered compact and expanded reply captures at both sizes and scales. The desktop regression exercises edge retention, departure, mid-collapse reentry and dismissal. Next, use two physical monitors at distinct Windows scales to repeat the edge and reentry checks after moving the main window, and verify the fullscreen setting on each monitor.

The Windows suite passed 24 tests, including live LM Studio. Three optional voice checks were skipped. Ruff, dependency validation and diff whitespace checks passed.

## Latest-reply card refinement

The latest Fairy Island reply uses a translucent gradient, a cyan-to-violet top edge and looser Thai line spacing after completion. A 280 ms highlight and text reveal run when animations are enabled and the card is visible. The card sizes to short replies and caps its body at 132 logical pixels. Long text and code wrap within the scrollable body.

Inspected rendered Thai one-line replies and longer Markdown replies with code at 1366×768 and 1920×1080 using Qt scales of 100% and 150%. The sample short body measured 33 logical pixels without scrolling. The long body reached the 132-pixel cap and scrolled. Next, check a long code reply with keyboard-only reading and Windows Narrator at 150% scaling.

The Windows suite passed 25 tests, including live LM Studio and the Island hover regression. Three optional voice checks were skipped. Ruff, dependency validation and diff whitespace checks passed.

## Wake-word sensitivity and Island activity

The Island shows the regular idle label when the microphone is armed. The main window still shows the microphone's state. A three-dot animation marks listening, transcription, thinking and streaming. The animation stops when the Island hides and uses static dots with reduced motion. Inspected the compact Island at 1366×768 and 1920×1080 using Qt scales of 100% and 150%.

The default microphone uses the Windows WASAPI default when available. The wake detector uses a shorter voice gate, normalizes quiet candidates and checks phonetic variants. An isolated utterance check still screens conversation and similar words. On synthetic clips evaluated at three input levels, “แฟรี่” improved from 5/15 to 13/15 detections, and “Fairy” held at 9/9. None of 20 comparison phrases triggered a wake. The alternate synthetic spelling “แฟร์รี่” still missed all 15 attempts. Next, test the user's own pronunciation on the selected microphone and evaluate user enrollment if it continues to miss.

All 29 Windows tests passed, including the default and two explicitly selected microphone inputs, quiet wake audio, the Island animation lifecycle, and voice-to-chat streaming through live LM Studio. Ruff, dependency validation and diff whitespace checks passed.

## Fairy personality

`fairy/persona.py` defines Fairy's Thai-first voice, dry humor, grounded reporting and tone in serious situations. Chat requests carry the active persona through the provider's system instruction field. Voice uses the same chat route and uses the configured form of address in the wake greeting. Settings persist the preferred title, humor and reply length in SQLite. Native eye motion uses real thinking, listening, speaking, completion and error states. Windows selects a feminine voice when one is installed for the requested language.

Inspected all three settings at 1366×768 and 1920×1080 at 100% and 150%. Generated a Thai greeting with the offline Thai voice and an English greeting with Windows speech synthesis. Audited Thai, mixed-language, humor, frustration, hypothetical tool failure, task status and serious-situation replies through local Gemma in LM Studio. Clause lengths and style compliance remain model-dependent.

Claude catalog pagination, credentials, system instructions, text streaming and unsuccessful stop reasons were verified with controlled HTTP fixtures. Next, verify a Thai chat with an authorized Claude API key and attach the same persona reporting rules when the permissioned workflow runtime is implemented.

The Windows suite passed 32 tests, including the native microphone and live LM Studio voice-to-chat checks. Reran the nine provider tests after refining the instructions for forms of address. Live LM Studio samples then used Fairy's name and both configured titles correctly. Ruff, dependency validation and diff whitespace checks passed.

## Local Qwen3-ASR from the installed Fairy

The Qt app now prefers the installed Llama.cpp b11669 runtime and Qwen3-ASR-0.6B Q8 speech weights under `D:\FAIRY\assets`. An override is available through `FAIRY_ASR_ROOT`. The engine runs on CPU over a private loopback connection and reads audio from memory. Whisper remains the fallback. Inspected the installed source and verified that the speech model hashes match the installation manifest. The installed `FAIRY.exe` hash remains identical to its build record.

With preloaded engines on this host, the same synthetic Thai-English clip took 2.30 s with Qwen and 15.61 s with Whisper in the comparison run. Qwen transcribed “ช่วยอธิบาย Python ให้หน่อยค่ะ” with the expected spelling. Across the same three FLEURS recordings, Qwen made 38 character edits out of 355 (10.7%) while Whisper made 63 (17.7%), ignoring spaces, punctuation and capitalization. Timing excludes endpointing, queueing and chat generation. Qwen still misrecognized proper names and some Thai words. Next, record the time from end of speech to editable text across first and follow-up turns with the user's microphone.

All 35 tests passed with live LM Studio, hardware microphone checks and the installed Qwen engine. The dedicated voice checks also passed after validating path overrides. A process-lifetime smoke check confirmed that forcible worker termination also stops the Qwen server. Ruff, dependency validation and diff whitespace checks passed.

## Minecraft Fabric mod: step 0 (2026-12-07, Claude Code)

- Plan: `docs/superpowers/plans/2026-12-07-minecraft-fabric-mod.md` (approved, target Minecraft 26.3). Mod skeleton `plugins/minecraft-mod/` (client-only, id `fairy_bridge`, from the official Fabric example, branch 26.3): Loader 0.20.1, Loom 1.19.7, Fabric API 0.169.0+26.3, Gradle 9.8.2, Java 25 JDK.
- Real result: `gradlew build` passed; `gradlew runClient` started Minecraft 26.3 and the log showed `fairy_bridge 1.0.0` loaded. No feature yet; no screenshots.
- Installed with the user's yes: Temurin JDK 25.0.5.102 (the machine had only a JRE). Not yet: `websockets` for Fairy (user said yes in principle, added at step 1), nothing committed.
- Next: step 1, the bridge and pairing (`fairy/minecraft_mod.py`, `tests/test_minecraft_mod.py`).

## Minecraft Fabric mod: step 1, bridge and pairing (2026-12-07, Claude Code)

- Built: `fairy/minecraft_mod.py` (WebSocket server on 127.0.0.1 only, Origin/Host guard, 6-digit pairing code then a saved token in `%LOCALAPPDATA%\Fairy AI\minecraft-mod\token`, `call()` waits for the mod's own `result`); mod `Bridge.java`/`Protocol.java`, commands `/fairy pair <code>` and `/fairy status`. New dependency `websockets` 15.0.1 (pyproject, constraints) and JUnit 5 for the mod.
- Controlled: 13 Python tests (fake mod) and 4 JUnit tests passed; `gradlew build` passed.
- Real (user played, Minecraft 26.3 dev client, singleplayer): `/fairy pair` gave "connected"; Fairy logged the hello; after restarting the Fairy side the mod reconnected by itself with the saved token. Fixed after that run, not re-run in the game: `mc_version` was reported as "Fabric" (now read from the Fabric loader).
- Not done: the switch and code on the Fairy Minecraft page (step 6), a server (non-singleplayer) run, Fairy closed while the game starts. Nothing committed.
- Next: step 2, state, chat prefix and `say`.

## Minecraft Fabric mod: step 2, state, chat prefix, say (2026-12-07, Claude Code)

- Built: `StateReporter.java` (1 s, only changed fields: position, dimension, look, health, food, held item, rain/thunder; no day time yet, 26.3 uses a clock manager), chat lines starting `!f ` or `ฟ ` go to Fairy and never to the server, `say` shows a line to this player only; the mod answers every command that has an id with `result`. `Bridge.say()` in `fairy/minecraft_mod.py`.
- Controlled: 16 Python tests, 7 JUnit tests, `gradlew build` passed.
- Real (user, 26.3 singleplayer): found a deadlock first run (a chat handler waiting for `say`'s result blocked the reader, so `say` timed out); fixed by running handlers beside the reader; second run the log showed `chat:` then `say result ... ok: True` three times and the user saw the reply. Thai "ฟ " prefix typing not tried; not checked that the original line is absent from the world chat of a second player; no server run.
- Next: step 3, time and weather (read the 26.3 clock API first). Nothing committed.

## Minecraft Fabric mod: step 3, time and weather (2026-12-07, Claude Code)

- Built: `World.java` (allowed values only: day/noon/night/midnight, 0-240000 ticks, clear/rain/thunder), `WorldCommands.java` (checks game-master rights, types the game's `/time set` or `/weather`, then waits up to 3 s for the world to really change and answers `ok`, `no_permission`, `not_changed`, `bad_value`, `not_in_world`, `busy`); `day_time` added to the state. Fairy: `world_order()` (Thai/English phrases), `handle_chat()`, `reply_for()` in `fairy/minecraft_mod.py`; unknown lines get "ไม่เข้าใจ" until the local model joins in step 5.
- Controlled: 21 Python tests, 11 JUnit tests, `gradlew build` passed.
- Real (user, 26.3 singleplayer with cheats): "เปลี่ยนเป็นกลางวัน" gave ok and `day_time` 1097; "ทำให้ฝนตก" gave ok and `raining: True`.
- Not tried: a world without cheats (the `no_permission` answer), noon/night/midnight (ticks 6000/13000/18000 are from older versions, unchecked in 26.3), "หยุดฝน", thunder, a server where the user is not an operator. Nothing committed.
- Next: step 4, chests (find chests nearby, remember what the player really opened).

## Minecraft Fabric mod: step 2b, floating eye and Island-style talk panel; local model chat (2026-12-07, Claude Code)

- Built (mod): `FairyHud` (the user's original eye drawn from five layer PNGs that Fairy exports with `fairy/minecraft_eye.py` into `%LOCALAPPDATA%\Fairy AI\minecraft-mod\eye\`; nothing of the artwork is in the repo or the jar), `EyePose` (gaze, blink, glint lap), `ChatLog`, `HudPlace` (position saved in the Fabric config), `FairyScreen` (key G: talk box, drag the eye, eye follows the pointer, jelly wobble on drop), pixel reactions (sun, moon, rain, thunder, sparkles) after a time or weather change, glass panel, IBM Plex Sans Thai font resource (OFL, licence file kept in the mod).
- Built (Fairy): `handle_chat(bridge, text, provider)`: fixed phrases first, else the local model (`local_model`, LM Studio, gemma-4-e2b-it) answers and may ask for an allowed time or weather change; anything else it asks for is dropped.
- Controlled: 24 Python tests (bridge, Thai phrases, model answers, broken model), 2 eye-export tests, 18 JUnit tests; `gradlew build` passed.
- Real (user, 26.3 singleplayer): the eye, panel and talk box showed; dragging the eye worked and looked good after fixing that the game reports the user's left click as button 1; blur behind the talk box removed. Model called directly: Thai small talk 2.4 s, "ขอฟ้าฝนตกหน่อย" gave rain in 1.2 s, health question used the sent state. Not seen by the user yet: the full chat through the game to the model and back, the pixel reactions, the Thai font result, F1 hiding the HUD, other GUI scales, a server.
- LM Studio was started and gemma-4-e2b-it loaded for the test (4.1 GB); still loaded unless unloaded. The dev runner `python -m fairy.minecraft_mod [model]` is not wired to the Fairy app yet (step 6).
- Chest scan (step 4) and walking to a chest (step 8) are not built. Nothing committed.

## Minecraft mod: typing from the Island (2026-12-07)

- `fairy/minecraft_link.py` (`ModLink`): the app hosts the mod bridge (127.0.0.1:38617) on its own thread. Minecraft page has a new box "เชื่อมม็อด Fabric ในเกม" (preference `minecraft_mod`, off by default) and a status line with the pairing code when unpaired.
- While the mod is connected and the bot is not joined, "เกม …" messages and plain time/weather/chest phrases typed or spoken on the Island go to `handle_chat` (local model), the answer shows on the Island and in the game chat panel.
- Controlled: `tests/test_minecraft_link.py` (fake mod over a real local websocket) + page/route/mod tests, 52 pass. Real game with the Island: NOT yet checked. Step 4 chest scan: still not tested by the user. In-game Enter-send bug not investigated.

## Minecraft mod: action-only HUD, arrows, walking, sorting (2026-12-07)

- The in-game chat panel is gone: the game shows only the eye (bob, twinkles, thinking look) and a short caption of the action. Answers go to the Island only; Fairy tells the mod `think` on/off.
- New mod commands: `point` (arrow around the crosshair + sparkle column on chests), `walk_to` (straight-line walker, singleplayer-host worlds only; stops on any screen, damage, 60 s, blocked, or `/fairy stop`), `sort_inventory` (backpack only, never hotbar/armour, one visible click every 3 ticks in the inventory screen; stacks of the same item are not merged), `walk_stop`, `think`.
- Fairy words: "เดินไปหากล่อง/พาไปกล่องที่มีเพชร", "จัดของ/เรียงของ"; the local model may ask `walk_to_chest` / `sort_inventory`.
- Controlled: JUnit MovesTest (yaw, steering, sort swaps) + Python word/model-answer tests pass. Real game: NOT yet observed (walking, sorting, arrow, caption, eye look). Walking has no path-finding: walls/holes stop it with "blocked".

## Minecraft mod: eye fix, sounds, world pointer, admin commands, sorting fixes (2026-12-07)

- Eye: dark backing behind the ring (export adds it), halo layer no longer drawn, only pupil/glint move. Checked on a composed picture, not in game.
- Sorting: merges part-filled stacks, replans each step from the real backpack, never leaves an item on the cursor; creative mode sorts without the inventory screen (root cause of "cannot open inventory": creative swaps the screen). Spiral item animation with game sounds.
- Chests: slot positions remembered and reported; frame on those slots when opened; dust-particle arrow over the chest and a crumb trail.
- Admin: `admin` command, allowlist built inside the mod (gamemode, difficulty, effects, give, xp, teleport, spawnpoint, keep_inventory, advance_time, advance_weather, mob_griefing, spawn_monsters). Needs permission. Gamerules/spawnpoint/instant effects are reported as sent but unverified. No clear/kill/setblock/fill/op/ban/stop.
- Controlled: JUnit + Python Minecraft tests pass (run test_minecraft_eye in its own process). Real game: none of this update observed yet. Never committed.

## Minecraft mod: admin fix, 3D chest marker, floating eye (2026-12-07)

- Root cause of every admin command failing in the app: `Bridge.call(kind, ...)` clashed with the `kind=` field (TypeError, no reply). Parameter is now positional-only; a websocket test covers the whole admin path. Give accepts voice spellings (เศษ/เสด at the start), Thai number words, สตัก, English item ids.
- 3D marker: a client-only glowing, spinning item over each pointed chest (plus dust arrow and trail). The eye drifts on a soft spring, lags behind view turns, leans, leaves sparks, looks where it goes and toward the chest.
- Controlled: JUnit (incl. DriftTest) and 41 Python mod tests pass. Real game: admin commands, 3D marker and floating eye NOT yet observed.

## Minecraft mod: routing and give (2026-12-07)

- While the mod is connected, only talk about the game (`about_game`) goes to it; everything else is handled by Fairy as usual. "เกม …" still forces the game.
- Give: more Thai/misheard item names, "กอง" = a stack, and the local model names unknown items; the mod confirms the item arrived. Weather waits up to 15 s (rain fades slowly; "stop raining" was reported as not changed).
- Controlled: 62 Python Minecraft tests and the Java build pass. Real game: not yet observed. Note: the running app must be restarted after Python edits (failed commands today ran stale code).

## Minecraft mod: every item name, quiet Island, listening look (2026-12-07)

- The mod sends all game items with the game's own English/Thai names (`catalog`); `fairy/minecraft_items.py` matches spoken names loosely (tone marks, nearness). Give, chest search and reports use it.
- Orders sent to the mod make no chat turn and no Island popup; the answer shows beside the eye in the game (up to three lines) and is kept in history. Other talk behaves as before. While voice is listening the eye shows sound waves.
- Controlled: 64 Python Minecraft tests and the Java build pass. Real game: not yet observed by the user.

## Minecraft mod: crafting table view, kill monsters, honesty guard (2026-12-07)

- "วิธีคราฟต์…" / "ทำ…ยังไง": the mod reads the hosted world's own recipes and draws a 3×3 crafting table (or furnace) with items dropping in; not available on other people's servers.
- "ฆ่ามอน…": monsters (`Enemy`) within 16 blocks only. Voice mishearings seen in history are corrected; a model reply that claims success without an action is replaced by "nothing was done". Chest search knows everyday and nearly-heard item names.
- Not done: the speech recogniser itself was not changed or trained.
- Controlled: Python Minecraft tests and the Java build pass. Real game: crafting view and kill command not yet observed.

## Minecraft mod: frosted glass on all game UI (2026-12-07)

- Caption, crafting panel, G-key input box and its hint, chest-pointer labels and the chest slot highlight now use one glass style (`FairyHud.glass`). Java only: restart the game, not Fairy.
- Controlled: the Java build passes. Real game: not yet seen.

## Minecraft mod: smaller, quieter game UI (2026-12-07)

- User found the UI cluttered. Crafting view is about half the area with no title (furnace: one slot); items and result pop in; the arrow now fills to its tip (before, the head never filled). Glass is plainer, caption smaller, G-key hint bar and spark trail removed. Chest pointing keeps the spinning item, small crosshair arrows and one label; particle arrows and crumbs removed.
- Controlled: the Java build passes. Real game: not yet seen.

## Minecraft mod: smaller game text, Island stays small while playing (2026-12-07)

- With the mod connected and Minecraft in front, the wake word no longer opens the Island panel; the pill alone shows listening. Replies to non-game talk still open as before. The game caption is smaller (0.65) and stays 5 s.
- Controlled: 77 Minecraft/voice tests (3 skipped), ruff and the Java build pass. Real use: not yet seen. Needs both Fairy and the game restarted.

## Minecraft mod: new pointer arrow, all recipe kinds, speech check (2026-12-07)

- Pointer is a smooth arrow drawn by the mod: it bounces above the chest when in view, otherwise circles the crosshair.
- Recipes now include stonecutter, smithing table and the four rule-only items (rocket, star, decorated pot, tipped arrow). Fixed a stray control character that stopped English "craft"/"recipe" from ever matching. All 1,107 craftable item names (from the jar and the game's language files) are understood in Thai and English. Brewing (potions) and smithing trims are not covered.
- Speech, not changed: on synthetic Thai (Piper voice) Qwen3-ASR scored 73% of letters, local Whisper turbo 54% (current settings) and 65% (full 30 s window, 12 s a phrase). The synthetic voice is a weak judge; measure with the user's real voice before changing engines.
- Controlled: Python Minecraft tests and the Java build pass. Real game: not yet seen.

## Speech: word list for the Thai engine, measured on the user's voice (2026-12-07)

- 10 sentences recorded by the user (with consent; deleted after the test). Qwen3-ASR 0.6B: 84% of letters before, 94% with a short word list given as context (`local_asr.VOCABULARY`), same 0.9 s; 9 of 9 game sentences now parse to the right command. Local Whisper turbo scored 80-84%, so the engine stays.
- Limit: the word list was chosen from the words in those sentences, so 94% is optimistic for other sentences. "เปิดยูทูปให้หน่อย" is still wrong. No new model was downloaded.

## Minecraft mod: chest search to 56 blocks (2026-12-07)

- Was 24 blocks, now 56 (two chunks more). Only loaded chunks are seen, and contents are still known only for chests opened or visited before. Controlled: tests and Java build pass. Real game: not yet seen.

## Minecraft mod: chest memory kept between sessions (2026-12-07)

- What was seen in a chest is saved in the world folder (`fairy_chests.json`; other servers: config/fairy_bridge_chests/<address>.json) and loaded on joining. Written only when contents change. Java only: restart the game.
- Controlled: Java build with a save/reload/damaged-file test passes. Real game: not yet seen.

## Minecraft mod: conversation memory, asking back, search handed to Fairy (2026-12-11)

- The local model now sees the last four exchanges (10 minutes at most) so "it", "more" and "take me there" can be resolved, and is told to ask one short question instead of guessing. After a question, the next 90 s of speech goes to the game side whatever it says.
- "ค้นหา/สรุป/หาข้อมูล" without a chest or inventory word is no longer game talk: Fairy's normal chat takes it (web consent, sources and links as usual). It does not add "Minecraft" to the query; say it in the sentence.
- Controlled: 91 Python tests pass (3 skipped), with a fake model. Real model and real web search from the game: not yet tried. Needs Fairy restarted.

## Minecraft mod: errors can no longer close the game (2026-12-11)

- `Guard` wraps every tick, every draw (eye, pointer, recipe view, sort view, chest view, talk key) and every command from Fairy. A failure is logged; a part that fails 30 times in a row is switched off until the game restarts, with a caption; a failed command is answered `mod_error` instead of leaving Fairy waiting. Before, one exception in any of these closed Minecraft.
- Controlled: Java build passes. Not unit-tested (it needs the game classes) and never seen failing in a real game.

## Whole-program check and fixes (2026-12-11)

- Fixed: speech no longer falls back to Whisper for the session after one long phrase, and a lost microphone is retried for two minutes; file edits refuse non-UTF-8 files and never overwrite or undo over the user's later edits; Thai reminder times ("9 โมงครึ่ง", "บ่าย 2", "เที่ยงคืน", "5 โมงเย็น", "อีกครึ่งชั่วโมง"); text files over 6,000 characters are read in pieces instead of refused; a failed Minecraft order says so; `ruff format` is allowed on the Code page; the browser agent leaves posting, ordering and consent buttons to the user and stops on non-public pages; PySide6-Addons is in constraints.txt; Fairy no longer leaves a running link thread (a crash) when closed with a game connected; remaining unguarded mod entry points.
- Screen control failed because `run_agent` lacked two parameters; that was already repaired in `agent.py` by 16:29 the same day (not by this work).
- Not done: ruff format over 41 files, non-atomic small JSON saves, daily-only database backup.
- Checked by automated tests and a Java build only; not tried with a real microphone, web site or game. Fairy and the game must be restarted.

## Pages grouped and tidied (2026-12-11)

- Sidebar: four groups (Fairy, Work, Media and games, System). Settings index: AI, Devices, Fairy headings (hidden on screens under 680 px high). Home: four suggestions with "more", tool status cards folded. Chat: bubbles end where the message box ends. Memory: the list comes first, settings folded at the end. Camera: setting groups fold, only the first starts open. Minecraft: connection settings fold away once set up. Code: mode beside the project, tools on the right. Nothing was removed.
- Checked: offscreen pictures at 1366x768 (dark; the Minecraft page also light). Not checked: the user's real screen, 150 % scaling.

## Opening animation (2026-12-11)

- `fairy/intro.py`, started by `fairy/__main__.py` 0.4 s after the window shows: the eye floats up, leaps at the Island, bounces once and lands with small waves (about 3.3 s). It takes no clicks; skipped when motion is off, in Eco, when the Island is off or the eye picture is missing.
- `minecraft_link.py` uses `SelectorEventLoop`: the default Windows loop could hang while closing (crash on exit, about 1 run in 3); 12 of 12 runs pass after it.
- Controlled: full run, 165 test files, 163 passed; the two failures (`test_desktop` voice draft, `test_minecraft_link`) were fixed and pass alone. `test_intro` was added after that run. Frames were drawn offscreen with the user's eye. Not checked: the animation on the real screen at a real start.
- Next acceptance: restart Fairy, watch the opening, and look at each page.

## Installer, updates, sounds and voices (2026-12-11)

- `tools/build_installer.py` makes `dist/FairyAI-Setup-<version>.exe` (Inno Setup 6, about 300 MB). Python and the libraries are packed as they are in `runtime/`, Fairy in `app/`; `Fairy.exe` is a small launcher (`packaging/launcher.cs`), because Fairy starts parts of itself with `python -m`. Installs for one user, without administrator rights; user data stays in `%LOCALAPPDATA%\Fairy AI`. Not signed, so Windows SmartScreen warns. Windows-MCP, Qwen3-ASR, the Thai voice and the user's eye picture are not included.
- Version: `fairy/__init__.py`. `fairy/updates.py` asks GitHub for the latest release of Toppt349/fairy-ai (installed copy only, at start; Settings > Updates by hand). An installer is downloaded only on the user's press and only run when its SHA-256 is the one GitHub lists.
- To release: raise `__version__`, build, then `gh release create v<version> dist/FairyAI-Setup-<version>.exe`.
- The install folder can be chosen; one that holds other files is refused. Never test an installer with the real AppId on a PC where Fairy is installed: compile a copy of `packaging/fairy.iss` with another AppId and Name.
- Uninstalling closes Fairy and deletes the models the installed Fairy downloaded itself (`fairy/uninstall.py`, list in `%LOCALAPPDATA%\Fairy AI\downloads.json`); models that were there before, chats and settings stay. Models downloaded before this version, or by a copy run from source, are not in the list.
- At start only the Island shows (also when it was switched off); the big window waits in the tray, with no pop-up notice. The eye starts mid-screen and flies to the Island on any side. Quitting (tray) bursts the Island into a small firework.
- `fairy/effects.py`: synthesized sounds for buttons, switches, menus, the Island, sending, the opening and quitting; Settings > Sound effects has the master switch, volume, groups, and volume and pitch of each sound.
- `fairy/voice_fx.py`: reading styles pixel, robot, tiny, deep, blip; speak mode reads every answer (voice options).
