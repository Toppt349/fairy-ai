# Changelog

## 0.5.8

The four tips rotate inside a stationary rim. The upper lid and iris move in sequence. Fairy Island settings include 59 offline previews. Fairy responds differently to praise and thanks and avoids adding jokes to corrections. The known simulated checkers resume issue remains open.

125 targeted tests passed across 12 modules. All 524 staged app files matched the tracked sources. The packaged Python runtime loaded 0.5.8 and the eye artwork. Chrome played the staged offline gallery. No in-place install was performed on the development machine.

## Context-sensitive Fairy personality

Refined Fairy’s dry humor, calibrated confidence and response to mistakes. Added Thai comparison lines and linked learned warmth, playfulness and curiosity to contextual guidance. Kept attached text out of the user reaction cue.

121 tests passed across 10 focused modules, including Qt integration. Ruff passed on the modified Python files. Repository-wide checks still report 18 lint findings and 305 files needing formatting. Live model responses and a new installer were outside this test run.

## Fairy eye and motion gallery

Added the rotating four-point crown, a curved upper lid, a staggered bounce and the original white glint. Added 59 offline motion previews in Fairy Island settings and a public gallery on GitHub Pages.

86 focused tests passed. Qt on Windows rendered at 26, 42, 160 and 320 px. Chrome loaded 59 previews locally and verified playback on the published site. The full suite was stopped after a board resume error (desktop_game_silent). Repository-wide Ruff reported 18 existing lint findings and 305 files needing formatting.

## Guided website presentation

Added a four-chapter presentation with playback controls, simulated commands, an interactive shopping cart code example, local and cloud comparison and a Windows setup guide. Updated the README preview.

Four static tests, scoped Ruff and JavaScript syntax checks passed. Chrome verified CRT centering at seven widths from 320 to 1920 pixels, autoplay through all four chapters, manual controls and demo interactions. Mobile checks used emulation.

## Interactive Fairy eye

Added blinks, idle glances, touch and keyboard greetings, subtle sparkles, a chapter navigator, moving orbit highlights and model labels. Pause and reduced motion apply to the new effects.

Three site tests, scoped Ruff and JavaScript syntax checks passed. Chrome checked six responsive widths, touch emulation, mouse tracking, pause and reduced motion. One 120-frame synthetic scroll comparison at 1280 x 800 measured 9 then 4 frames over 25 ms. This is a local sample, not a device guarantee.

## Fairy AI website

Added a Thai scrolling presentation with pointer and scroll tracking, a pause control, reduced motion support, model comparisons and direct Windows downloads. Includes the existing IBM Plex Sans Thai fonts and OFL license.

Two static site tests, scoped Ruff and Node syntax checks passed. Chrome checks covered six viewports from 320 to 1920 pixels, motion controls, pointer interaction and model switching. GitHub Pages deployment succeeded. Live Chrome verified assets, navigation and the cloud explanation.

## 0.5.7 released

Published [Fairy AI 0.5.7](https://github.com/Toppt349/fairy-ai/releases/tag/v0.5.7) for Windows x64 with the chat, coding, voice and control changes below. The --public installer build leaves out local eye artwork.

Release checks covered 25 modules. In 24 completed modules, 448 tests passed and three audio tests were skipped. The additional test_boards module was stopped after 157 seconds while stalled on draughts resume. Six packaged-runtime UI checks passed and all 353 staged application files matched source. Release-specific Ruff checks passed. Repository-wide checks reported 18 lint issues and 305 files needing formatting.

## GitHub workspace update

This update includes chat and coding model selection, thinking and speech controls, local inference recovery, voice input and chess improvements.

All 63 changed Python files compiled. All 49 tests in test_code_speed, test_chess_resume, test_chess_engine and test_elevenlabs_voice passed. The full Windows suite is pending.

## Model picker styling

Added an outlined model button, rounded model menu, visible section labels, icons and a highlighted check mark to both composers.

Four focused native Windows tests passed, including small and wide layouts. Three installed offscreen tests passed. Both theme previews, scoped Ruff and launcher check passed. Next, verify a long model library at 150% Windows scaling.

## Quick model switching in chat

Chat now offers the coding model menu next to thinking level. Both menus list local models and one saved model per configured provider. The controls wrap onto a separate row in narrow chat windows. Switching keeps drafts and does not send a message.

Passed 90 tests across test_code_page, test_layout_fit and test_ux_polish. Two installed Windows tests verified local and saved profile switching with model loading mocked, plus layout at 800x600, 900x600, 1366x768 and 1920x1080. Launcher check passed. Next, confirm an actual local inference after switching from a configured provider.

## Read completed answers aloud

Added Thai and English read-aloud and stop controls for completed replies, including history. Uses configured speech and existing online consent settings. Removes Thai display-only breaks before speech.

Passed 134 tests across test_code_page, test_busy_voice, test_chat_history and test_voice. Three installed Windows tests used a mocked speech launch. Verified installed offscreen chat layouts at 800x600, 1366x768 and 1920x1080. Next, listen to a long Thai reply with the configured voice and verify stop on the physical audio device.

## Thinking popup focus recovery

Installed dismissal on focus changes and cancellation of interrupted drags without overwriting the saved level. Five focused tests passed on both native Windows and offscreen Qt. Verified four installed-app cases switching to a second Qt window and selecting again in chat and coding with and without a drag. Scoped Ruff and launcher check passed. Next, test Alt+Tab to an external application on a mixed-DPI desktop.

## Thinking popup corners

Hid the reused action menu that painted a square under the top-left corner. Installed the fix. Three focused Windows tests, scoped Ruff and launcher checks passed. Installed Qt offscreen captures verified all four corners in both themes at 800x600, 1366x768 and 1920x1080. Next, check the popup across monitors with different DPI settings.

## Animated thinking slider

Added five numbered thinking levels with Thai and English labels, a separate Automatic choice, drag and keyboard controls, themed animation and reduced motion support. Dragging saves the level on release.

Windows verification passed 83 tests across test_liquid, test_code_design and test_code_page. Three focused tests also passed against the installed app with controlled data. Launcher environment check passed. Next, verify popup positioning across two monitors with different DPI settings and confirm reasoning changes with a live model.

## Coding workspace, composer and speed

Added Standard, Fast (default) and Turbo independently of reasoning effort. Fast and Turbo read attached files concurrently, shorten older search results and raise local engine priority during generation. Turbo can try n-gram drafting for supported GPU models over 8 GiB with startup fallback. Both use the coding cache budget. Estimated streaming rates are replaced by reported counts when available. Added a growing composer with file and permission menus, a model picker and round send/stop controls.

183 tests passed across six modules in targeted runs, including separate normal and constrained memory cases. Installed checks passed 14/14 offscreen and four additional engine tests passed. On the Windows desktop 13/14 passed with a two-pixel mismatch in the Dynamic Island position check. Start Fairy -Check and scoped lint passed with the existing duplicate voice key excluded. Next compare Standard, Fast and Turbo on identical tasks with the selected 35B model while the engine is idle.

## Coding task duration and continuation

Added task duration in Settings > Tools > Coding. Active coding jobs carry their history into the next batch and retry interrupted model responses up to twice. Unchanged ranges already delivered to the model can be skipped. Old time and step failures have a resume button. Stop, permissions, per-command limits and loop guards remain active.

148 tests passed across test_code_page, test_settings_page, test_coder and test_code_design. 11 installed tests and Start Fairy -Check passed. Next run a local model against a disposable project for more than 15 real minutes and verify cancellation after batch rollover.

## Coding workspace and compact approvals

Added project switching, searchable project files, native multi-select (three attachments per message), quoted paths and quick resume. Wrapped long commands and diffs, separated warning and action rows and added a revocable Full Access option on inline coding approvals. It allows subsequent edits and commands including risky ones. Blocked commands, read-only mode and cloud consent remain enforced.

122 tests passed across test_code_page, test_code_design, test_coder and test_liquid. After extending wrapping to long chat text, 10 installed Qt tests passed, including the 800 px overflow regression. Start Fairy -Check passed. Next verify Full Access revocation during a live multi-step local model task at 150% display scale.

## Code page thinking selector

The code page shares the six thinking choices with chat. It locks the selector during a task and refreshes it when shown. 68 tests across three modules passed. Two installed Qt tests, scoped Ruff and Start Fairy -Check passed. Next verify switching levels between live coding tasks with the selected model.

## Manual thinking level

Code tasks read the saved effort. Local search, code and file answers now honor manual budgets when space permits. Manual native chat skips the duplicate planning pass. Automatic low-latency paths and cutoff recovery stay bounded. Eight focused test modules passed, plus scoped Ruff and Start Fairy -Check. Next compare latency across all four budgets on identical long Thai prompts.

## Local search answer recovery

Shorten long local search extracts while retaining source labels and the question. Disable hidden thinking for evidence answers. Avoid duplicating overlapping text when continuing a cut answer. 71 tests in four modules, scoped Ruff and Start Fairy -Check passed. Next verify a long Thai evidence response under the live model.

## Adaptive GPU use

Added optional CUDA with Vulkan fallback, split GGUF size accounting, pressure-aware offload margins, context, cache and idle handling. Kept the user's selected model. Verified 211 tests in eight modules. Next test sustained gaming load.

## Local coding response recovery

Local code requests reserve estimated answer space, disable hidden thinking and retry one truncated action before tool execution. Preserve the original task on context pressure. Filtered responses are not retried. All 141 tests across five related modules passed, plus scoped Ruff and Start Fairy -Check. Next compare with a live Qwen4 coding session on a disposable four-file fixture.

## Local model startup compatibility

Unsupported tokenizer or model architecture now stops futile device retries and reports llama.cpp incompatibility in Thai and English. Generic startup errors no longer assume RAM pressure. All 93 tests across five local engine and provider modules passed, as did Start Fairy -Check. Existing duplicate voice_barge_in key in strings.py remains a Ruff F601 finding. Next measure time to first token with a full local chat prompt.

## Open discussion

Fairy now welcomes sensitive topics, avoids moralizing and distinguishes questions from permission to act. Provider restrictions and desktop permissions remain unchanged. All 43 targeted tests passed. Next evaluate nonjudgmental responses to synthetic personal questions in a fresh local chat.

## Restored locked Japanese voice

Rolled back the recent high-vowel compression for listening tests, keeping the existing vowel filter, deterministic noise and CUDA. Updated regression ranges to retain the original inflection. Six voice test modules passed. Next compare the five-minute phrase by ear in live mode before further EQ changes.

## Short high vowels

Japanese soft preset now uses 10 ms pitch updates with an upper-register soft knee. Added a 100 ms high-vowel regression. Six voice test modules passed. Next listen to the short and extended five-minute samples for Thai vowel clarity.

## Consistent soft Japanese speech

Soft Japanese uses reproducible F5 initial noise and a separate cache key. Retry the same speaker once on synthesis failure and report failure instead of switching to a different speaker. Six voice test modules passed. Next verify Thai intonation through live speaker playback with mixed questions and statements.

## Optional CUDA reference voice

Added opt-in local CUDA reference synthesis with per-step cancellation, timeout, and automatic same-input DirectML replay after worker failure. Six voice modules ran 132 tests with 129 passes and three skips. Scoped Ruff checks and Start Fairy -Check passed. Next verify the matched clips by ear and measure playback underruns with a long Thai reply on physical speakers while the live mic is active.

## Continuous local speech

Soft Japanese speech joins available short sentences within 90 characters, caps added pauses at 120 ms and prefetches compatible live chunks while playing. Six voice test modules passed with three skips.

## Stable local reference speech

Soft Japanese reference voice now reduces sustained high notes and retains selected speed across moods. Kept all 20 synthesis steps. Cache up to 12 short phrases per reference engine in memory. Prefer Thai polite endings before hard splits and add pronunciations for four app names. Four voice test modules passed.

## Restored reference voice quality

Restored the exact earlier 20-step renderer and normal sentence grouping after feedback about the accelerated voice. Kept preloading and the 180-second idle window. Three voice modules passed. Installed Japanese soft preset at speed 1.0 rendered Fairy-jp-restored.wav in 2.73 s after preload with all 20 model indices verified. Next compare that sample by ear with Fairy-jp-fast-start.wav.

## Local speech response latency

Selected reference voices now preload alongside the live microphone or during reply generation for read-aloud, with a 180-second model idle timeout. The first live sentence can start at an eight-character boundary. For the recognized F5 timestep table, eight grouped Euler updates cover the full schedule. Other tables retain 20 steps. Playback speed stays at 1.0.
Eight workspace modules passed with three fixture skips. Focused checks covered cancellation, streaming and unknown schedules. Three installed Qt checks passed. The installed DirectML benchmark alternated 20 and 8 steps for the same Thai phrase, at median 2.335 s and 1.016 s to first non-silent output buffer, respectively. Initial model load was 4.78 s. Audio output was mocked. Local ASR heard the final question particle as a statement in one replay. Next check response onset and Thai endings through physical speakers during live interruption.

## Japanese voice vowel softening

The 250 Hz Japanese preset now reduces prominent upper resonances during voiced sounds. The 2.6-4 kHz band fell by 4.2-8.3 dB in four measured windows of the same clip. Both voice test modules and the launcher check passed. Installed ASR replay of the new vowel phrase matched. Next compare Fairy-jp-soft.wav and Fairy-jp-250.wav by ear.

## Softer Japanese voice

Set the Japanese preset to 250 Hz with softer treble and adjusted phrase duration at speed 1.0. Installed preview median fell from 269.7 to 252.6 Hz. Both voice test modules and launcher check passed. Next compare Fairy-jp-250.wav with Fairy-jp-265.wav by ear during playback.

## Japanese voice pitch adjustment

The selected Japanese preset now targets 265 Hz at 1.0 speed, down from 273 Hz. Both voice test modules and the launcher check passed. The installed runtime rendered Fairy-jp-265.wav. Next compare the same phrase in Fairy-jp-ready.wav and Fairy-jp-265.wav by ear.

## Fairy ZZZ digital Japanese tone

Selected reference_jp_digital for local Thai speech. It targets 278 Hz, shortens pauses, and adds chorus, 64 Hz modulation and soft saturation. Three focused modules passed. Installed Qt selection passed at 1000x700, 1366x768 and 1920x1080. Local ASR recovered both preview phrases. Next compare Fairy-JP-Digital.wav with the Japanese clip by ear during live playback.

## Fairy ZZZ Thai tone presets

Added local Japanese, English and Chinese tone choices using pitch, pacing and brightness over the existing Thai voice. All three preview files transcribed back to the same Thai sentence. Four test modules passed and installed Qt selection passed at 1000x700, 1366x768 and 1920x1080. Next compare the three previews by ear and choose the preferred tone for longer replies.

## Fairy ZZZ local reference voice

Voice settings offer Fairy ZZZ when the local reference assets exist. The separate profile uses a 24 kHz mono WAV and matching reference.txt in the user data voice-reference directory. Adapter 1 was tested on this laptop. Cancel is checked between diffusion iterations. Local Natural is the fallback. Selected the reference style and disabled online TTS. Five workspace modules had 91 passes and three skips. Installed settings passed at three window sizes. Two synthesized Thai phrases took nine seconds including first load and five seconds warm. Next compare the generated WAV with the source by ear and test interruption during playback.

## Dynamic Island automatic collapse

Visible expanded cards now check pointer position even when opened remotely. An open live microphone and mouse-focused switches allow automatic collapse. Keyboard tab navigation and active entry drafts retain focus. Four island test modules passed. Final keyboard and live-mic regressions passed in both runtimes. Next check hover and leave on the physical monitor during a live session.

## Dynamic Island live microphone switch

The expanded live island has a separate Thai/English microphone switch. Muting gates local recognition and Gemini microphone upload while playback and screen tasks continue. The microphone device can remain open. Four focused test modules passed with three fixture skips, plus the pending-transcript regression and two installed UI checks at 90/100/125 percent scale. Next verify input mute and resume with a physical mic during playback.

## 2026-12-31 - Continuous local voice and Windows drags

Fixed local speech loss between adjacent live requests, including a final transcript received while a screen capture prevents sending. Preserved initial consonants before detected speech and protected stop and pause. Fixed a missing streaming speech import in the workspace. Added checks for both drag endpoints, smaller increments for long ordinary drags, and recovery from isolated stale targets in longer tasks.

23 focused workspace modules had 388 passes and 3 skips. Installed runtime had 86 passes and 2 skips, including a Qt dialog check at 1000x700, 1366x768 and 1920x1080. Skips require separate PCM fixtures. Synthetic Thai calculator and stop requests produced two ordered finals on installed local ASR. No live clicks or microphone recording. Next verify a two-request interruption with a physical mic.

## 2026-12-31 - Chess outside Roblox

Separated RoChess contrast handling from other chess boards. Fixed unnecessary scrolling on fully visible web boards and an ambiguous bishop/knight reading. Added textured-board resume and outline disagreement tests. No changes to mouse input.

94 focused workspace tests passed (84 across four modules and 10 board tests), 27 installed tests passed. Read-only Chess.com replay matched 64/64 squares with three legal replies in both runtimes. Next verify an accepted move on Chess.com against a bot and a long diagonal in RoChess practice. No live moves tested.

## 2026-12-30: Mid-game chess automatic color & orientation self-correction (workspace)

- Fixed: when joining a chess game mid-way without specifying White/Black, `sit_down()` now retries `resume.find()` in the flipped orientation if the initial brightness guess (`reader.light`) fails (`fairy/freefall/games.py`).
- Fixed: if the first mid-game move attempt on an unsure color has no effect on the board, `Game.moves()` automatically flips to the opposite color (`-self.me`) and continues playing instead of getting stuck, and locks the true color immediately when an opponent move is observed (`fairy/freefall/games.py`).
- Tests: added `test_midgame_first_move_flips_side_automatically_when_unsure` and `test_midgame_resume_find_retries_flipped_orientation` in `tests/test_chess_resume.py`.

## RoChess long drags
Adjust drag steps to travel distance and measured pointer acceleration. Correct while holding the piece, without a second drag. 80 workspace and 24 installed tests passed. Next check corner releases in live practice after relaunch.

## RoChess first-turn assistance
When an opening pawn stays selected with exactly its two advance markers, confirm the selection and press just the destination once. 88 workspace and 45 installed tests passed. Next verify this recovery during practice after relaunch.

## Stronger local chess search
Added Stockfish 19 over UCI with a pinned executable digest and built-in fallback. Existing fast openings remain. 86 workspace tests and 7 installed checks passed. Four short engine matches favoured Stockfish 4–0. Next verify consecutive bot replies after relaunch.

## RoChess single drag
Removed retry clicks, added cursor feedback and moved the pointer off the board before reading it. Fairy verified d4 and the Vortex bot reply Nf6 on a real board. Passed 79 workspace and 69 installed tests. Next verify spoken continuation over multiple turns after relaunch.

## RoChess drag first
Added hover, hold, drag and release for Roblox chess, preserving cancellation. Check for delayed moves before retrying clicks. 67 installed tests passed. Next verify Fairy's own input and the following turn on a practice board.

## Thai voice orders for chess
Route spoken “เล่นหมากลุก” and common filler words to chess. Keep typed drafts separate and send once on final speech in Control with auto-send. 84 workspace tests passed plus two installed-runtime checks. Next verify microphone to RoChess interaction on a live practice board.

## RoChess on Windows
Fixed misread white pieces on pale squares. Detect Game Aborted even after the popup closes. Space out Roblox chess pointer events and verify board changes. Installed tests passed 68/68. Next verify actual click acceptance in a live practice game.

## 2026-12-30: Compact Dynamic Island Replies & Choice Questions (workspace)

- Changed: reduced Dynamic Island `REPLY_MAX_HEIGHT` (`162 → 118`) so long replies stay compact and scrollable (`fairy/island.py`).
- Fixed: multiple-choice question cards (`scene == "question"`) now cap the question headline at 120 chars, strip raw `* **markdown**` from `question.note`, and clamp the note preview to 2 compact lines (`first_rows`) so the Island never balloons down the screen (`fairy/island.py`).
- Tests: added `test_long_question_note_stays_compact_and_strips_markdown` in `tests/test_island_scenes.py`.

## 2026-12-30: Streaming ElevenLabs TTS, mic barge-in self-cut, and false wake-word fixes (workspace)

- Faster: upgraded ElevenLabs TTS (`fairy/online_voice.py`, `fairy/voice_worker.py`) to stream `/stream?output_format=pcm_24000` over a persistent keep-alive `httpx.Client` (sequential, race-free), `ELEVENLABS_FIRST_PIECE = 220`, `next_text()` queue draining on a single open `OutputStream`, and `eleven_v3` default + automatic `language_code="th"` for Thai.
- Fixed: Fairy no longer cuts off mid-reply when the microphone is ON — added opt-in `voice_barge_in` toggle in Voice Options (OFF by default) and bypassed all mic interruption checks (`barge_in` + `interrupted_by_name`/`name_heard`) during `mode == "speaking"` when `not allow_barge_in`; restored `duplex_enabled()` gating on `Voice.stream_delta()` so normal replies speak as one unbroken message (`fairy/voice_worker.py`, `fairy/voice_ui.py`, `fairy/strings.py`).
- Fixed: false wake-word activations on room noise or unrelated speech — tightened PocketSphinx KWS thresholds (`1e-18` / `1e-23` / `1e-28`), raised minimum wake signal floors, filtered rumble/noise/sub-ambient audio in `armed` mode, and prevented `classify()` from returning `"yes"` on empty or unrelated single-word verifier output (`fairy/voice_audio.py`, `fairy/voice_worker.py`, `fairy/wake_voice.py`).

## 2026-12-30: Optional ElevenLabs TTS voice (workspace)

- New: optional ElevenLabs online TTS provider alongside Microsoft Azure Speech and local offline voices (`fairy/online_voice.py`, `fairy/voice_worker.py`, `fairy/voice_ui.py`, `fairy/strings.py`).
- New: Voice Options now includes an online voice provider selector (Microsoft Azure Speech vs ElevenLabs) with Voice ID, editable Model ID (`eleven_flash_v2_5` default, `eleven_multilingual_v2` suggested), masked API key stored strictly in Windows Credential Manager with a Delete key button, and a "ลองเสียง" ("Test voice") button.
- Security & privacy: requires explicit cloud consent (`main.confirm`) before sending text to ElevenLabs, strictly blocks cloud TTS when `web_mode == "offline"`, validates Voice ID / Model ID, and omits API keys from SQLite, pipes, and errors.

## 2026-12-30: Local Live Co-Pilot send & voice stall fix (workspace)

- Preserved: turning ON "ผู้ช่วยสด" (Live Co-Pilot) with `desktop_control=1` stays in Control mode (`control_only = True`), separate from plain Chat mode (`fairy/window_tools.py`).
- Fixed: manually typing a chat message and clicking Send while "ผู้ช่วยสด" (Live Control) is active no longer gets refused; it switches Live Co-Pilot to Chat mode and sends immediately while keeping screen-control commands working (`fairy/window.py`).
- Fixed: `partial` speech in Live Control no longer overwrites/erases the user's chat input draft, and spoken phrases classified as non-orders by `loose.order` now show a clear notice (`live_control_not_order`) instead of vanishing silently (`fairy/voice_ui.py`, `fairy/strings.py`).
- Fixed: live voice screen questions routed through `look_at_voice_window` / `finish_voice_window` are no longer dropped when `island.entry` is empty, and aborted/failed live captures cleanly release `voice.pending` and listening state (`fairy/window.py`).
- Fixed: `Voice.send_live` resets `voice.pending` on refusal, active chat workers ignore Fairy's own spoken echo, and turning "ผู้ช่วยสด" OFF clears any stuck capture worker/flags (`voice_window_worker`, `capturing`, `voice.pending`, `voice.loosely`, `pending_steer`) so sending recovers without restarting Fairy (`fairy/voice_ui.py`, `fairy/window_tools.py`).

## Installed chess fix

Recognise a unique first White move with either orientation. Take Black when joining after that move unless a saved side or explicit colour takes precedence. Handle spaced Thai opponent-first commands and route “เล่นต่อ” to an unfinished recent chess game before media playback. Installed runtime passed 24 selected tests. Next check speech and clicks against a site computer after relaunch.

## Workspace • Resume standard chess

Fixed hollow queens being read as empty squares and “อีกฝ่าย” being mistaken for another round. Added a local position checkpoint and separate playing colour and board orientation. “เล่นหมากรุกต่อจากเดิม อีกฝ่ายเดินก่อน” requests Black on the existing board. 22 selected tests passed. Next verify a resumed game against a website's computer.

## 2026-12-30: Version 0.5.6

- Fixed: after one game of tic-tac-toe, chess or draughts, "เล่นอีกรอบ", "เริ่มเล่นเลย" and "เล่นเกมนี้ให้จบ" play the game in front by its rules, instead of stopping unsure.
- New: chess, draughts and tic-tac-toe on more sites: Fairy passes the start page ("Play", the level), finds boards that light up squares, and knows draughts sites with looser rules.
- New: when a chess or draughts site asks for the computer opponent first, Fairy takes the easy one. "เล่นหมากรุกอีกรอบ" starts a new game, and "เล่นเชส" means chess.
- Changed: when an online provider refuses the API key during screen control, Fairy says so.
- Fixed: in a live session with Gemini, a game or a quiz ended after one press. The whole order is now handed over, and screen control goes on until the end.
- New: Settings > "เก็บภาพทุกขั้นไว้ตรวจ" keeps, for each step of screen control, the picture with a red circle where it pressed, the picture afterwards and a line of JSON. Off by default, on this PC only, the last 10 jobs, and no pictures while Windows reports a box for a password or a card.
- New: "บอกแผน ไม่แตะเครื่อง" tells up to 15 steps of a chain instead of one, always keeps those pictures, and says which step has no control on this screen.
- New: where moving the mouse is allowed during control, pushing it into a corner of the screen stops the job.
- Fixed: opening and closing the same panel again and again was not noticed. It is warned of the second time round and then stopped.
- Changed: after a press Fairy waits up to one second while a large part of the screen still changes (0.35 s before; "เร็ว" keeps that). A switch lets it aim without the button names from Windows.
- Fixed: once another program had used the graphics card, the model on this PC stayed slow until it was closed: one look at the screen took 6.5 s instead of 2.5. Fairy notices and loads it again when nobody has asked anything for 8 seconds.
- Faster: every question to a model, on this PC or online, begins about a quarter of a second sooner.
- Fixed: screen control moved to a button or a video again and again without pressing it. A name longer than 60 characters, or with quotation marks, was written in two ways and never matched. A control that cannot be pressed twice is no longer chosen again.
- Changed: Fairy's character is bolder, after the assistant of the game: she reports like a system, is openly proud, teases warmly, guards her place a little and takes words literally now and then. Her own added lines are rewritten and call you as set (มาสเตอร์, เจ้านาย, your own name, or "คุณ"). An edited `character_lines.json` is kept; an untouched one is brought up to date.

## 2026-12-28: Version 0.5.5

- New: screen control goes on until a game, a quiz or a story is over: "เล่นเกมนี้ให้จบไปเลย", "กดอันนี้ให้จบ", "ตอบคำถามให้หมด", "กดถัดไปจนจบ". It presses start, answers, goes to the next page or level, waits for loading, tries again after a wrong answer and closes a box in the way. "จบแล้ว" is only said with the words on the screen that show it.
- New: in a quiz it types short answers and ticks several right ones. What follows the end is done after it: "เล่นเกมนี้ให้จบแล้วปิดแท็บนี้". The button that hands the answers in is still left to you.
- Fixed: a quiz was called finished on a loading page, before "See results" or under a cookie box, and a finished one could be begun again.
- Fixed: 'กด “title | channel”' was refused as a risky press, and a right press on a video was called unconfirmed after a long wait. "กดคีย์ ctrl+w" and "กด Ctrl + T" work like "ปิดแท็บนี้" and "เปิดแท็บใหม่".
- New: Fairy has a life of her own on the closed Dynamic Island. She looks after the pointer anywhere on the screen and now and then plays a small scene in her own character: juggles her glint, rolls into the wall, gets a visit from a butterfly, peeks from the corners, yawns and falls asleep, looks at the sky of the hour, and greets you when you are back. It stops at once when you type, come to the Island, or she has work. Settings > Appearance has the switch and a button that shows the scenes one by one.
- New: Settings > AI models opens on "หน้าที่": choose the AI for each job (chat, looking at the screen, hearing, reading aloud) and see which one is really used and what is missing. "ใช้ค่าที่แนะนำสำหรับเครื่องนี้" fills it in and never switches an online service on or off.
- Changed: screen control asks one question about what Fairy may do. Permissions given before stay as they were.
- Changed: a downloaded model no longer takes over the chat. Fields and Thai labels are no longer cut in a small window.
- New: uninstalling a model closes Fairy's engines, removes the model and its vision file, and tells the space given back. A file still in use is never called deleted; it stays in the list with "ลบส่วนที่เหลือ".
- New: the question before deleting shows files, size, jobs and the model that takes over. Reading voice, old engines and unfinished downloads can be removed under "AI อื่นในเครื่อง".
- Changed: removing Fairy asks before deleting the models she downloaded; the default keeps them.
- New: "ผู้ช่วยสด" under "เพิ่มเติม" on the Dynamic Island. While it is on, its stop is the first switch. The closed Island shows when Gemini Live listens, and Fairy says when this PC's microphone is used instead.
- Fixed: Fairy no longer stops, or holds a running job, because the microphone hears her own voice. A person speaking over her still stops her, and an order to stop always counts.
- Changed: the Code page is redesigned: a clear first page with recent projects, modes explained in the message box, a one-row header, a side panel that closes.
- Changed: finished turns on the Code page fold; failures stay in view and offer "ลองอีกครั้ง", which never sends by itself.
- New: review changes on the Code page file by file and undo a single file; files edited since are left alone.
- Fixed: a reopened code session shows its real mode, and undone changes stay undone.
- Fixed: screen control gave up when its final check took longer than 8 seconds; it now waits up to 30.
- Fixed: screen control goes on when Windows does not confirm a press (never pressed twice), when a dialog of the same program opens, and after one failed model answer or picture.
- Changed: screen control presses the right button beside a risky one; the risky one stays refused. It reads the button names again when a look gave none.
- Fixed: on the Code page, "ทำเองอัตโนมัติ" could delete files outside the project without asking. It now asks about every path outside the project and about code written into a command (`python -c`, `node -e`). Scripts inside the project still run without a question.
- Fixed: the Code page could not run `npm` and similar tools on Windows. Installing with them, and `npx`, asks first.
- Fixed: stopping a job on the Code page, and its time limit, now end the running command and every program it started at once.
- Fixed: Fairy could not be closed while another program used the port of the Minecraft link.
- Fixed: screen control stops before "โพสต์", "เผยแพร่", "ตอบกลับ", "ไม่บันทึก" and "ปิดเครื่อง", as it did before Post and Publish, and now also before "Don't save", "Discard" and "Shut down".
- New: the chat uses the tools of other programs (MCP servers) that you switched on, one per message and only after a yes in a window that names the tool. Switching a server on tests it. `npx`, Windows folders and long answers now work.
- Fixed: a reminder for a date whose hour is over is set for next year, not for a week later. A date in a past year is refused in words, and a reminder in another year shows its year.
- Removed: the folder `fairy-3d` with the 3D model from 0.5.2. The program never used it; its scripts stay in the Git history.

## 2026-12-27: Version 0.5.4

- Fixed: Fairy could close by herself after hand control was switched on (only in 0.5.3).

## 2026-12-27: Version 0.5.3

- Fixed: one damaged line in the camera's own log kept Fairy's window from opening at all. The log is now read as far as it goes.
- Fixed: the ring for "...อยู่ตรงไหน" sometimes stood around the wrong thing ("ปิดเสียง" circled Close) or beside the button. Chat, guide and Gemini Live now look for the real button first. When no button has that name, Fairy circles the likely one and says so.
- Fixed: while unsure, screen control pressed the nearest thing ("Start" opened Settings, "1440p" went to full screen, an order for a video opened a PowerPoint file). Now it presses only when sure, or when a menu leads there. Otherwise it says which button was nearest.
- New: a button that only the picture shows, as in games, is found by its English label. "กดตัว K" presses the key.
- Fixed: the first answer after starting Fairy, opened from the Island while the chat was in view, showed one line only.
- Changed: the open Dynamic Island is lower and says more. What needs your OK is the headline, and the button to allow it is red when the risk is high. The next question can be written right under an answer, which shows two more lines. Four switches stand in view, the others under "เพิ่มเติม"; "ฟังเสียง" is now "รอเรียกชื่อ" and "เสียงพูด" is "เสียงตอบ". Thinking takes one row, screen control one row of buttons, and short answers to a question stand side by side.
- Changed: the speed of each step of screen control moved from the Island to the settings, under the speed of looking at the screen.
- Fixed: in a long chat Fairy forgot what she herself had said earlier. A question about something said before ("ที่พักที่แนะนำไปตอนแรกชื่ออะไร") now finds that part of the chat and brings it to the model. "สรุปที่เราคุยกันมา" covers the whole chat.
- New: with a model on this PC, a question about another chat ("แชทที่แล้ว…", "ที่เธอแนะนำไว้…") finds the exchange that fits, Fairy's answer included. Another chat is never sent to an online model.
- Fixed: "อันนั้น" always meant the last thing said. Named with it ("ที่พักอันนั้น"), it is now the exchange about that thing.
- Fixed: a question about something said in a chat was sometimes looked up on the web.
- New: with thinking set to automatic, a model on this PC first works out questions with conditions, choices, causes or puzzles by themselves ("กำลังคิดโจทย์…"), then answers from that. Before, its thinking went into tone and wording. "คิดให้ดีก่อนตอบ" does this even with thinking off.
- Changed: summaries put what matters first, say it once, keep to the number of points asked for, use the last agreement when people changed their minds, and guess no names.
- Fixed: a long text with numbers in it, sent to be summed up, was taken for arithmetic, which cost up to half a minute.
- Fixed: small models ended their answers by reciting how Fairy is described, or used her inner rules as headings.
- New: a helper for screen control that works wholly on this PC. Say what you want, such as "อยากดูว่าเมื่อวานดูอะไรไปบ้าง", and a small local model finds the button that is meant. Choose the model under "ตัวช่วยคุมจอในเครื่อง" in the settings; automatic is the smallest Gemma 4.
- Changed: Control mode also takes requests that name no button ("กลับไปหน้าหลัก"). When the helper is not sure, nothing is pressed and Fairy says so.
- New, in Control mode: "เปิดวิดีโอแรกในแท็บใหม่", "กด “ชื่อลิงก์” ในแท็บใหม่" or "คลิกกลางที่ลิงก์นี้" presses the middle mouse button, so it opens in a new tab behind the page. Fairy counts the browser's tabs to see that it worked. "วิดีโอนี้" is the one under the mouse; with none there, the page opens in a second tab.
- Fixed, in Control mode: "กดหยุดเพลงก่อน" pressed Pause and Play in turn, eight times. Fairy sees that Pause became Play and stops.
- New, in Control mode: "กดเล่นคลิปวิดีโอที่สอง" counts the videos on the page as people read them, up to the 99th that is in view. Before, "...ใน YouTube" pressed the link "YouTube", and the pointing model took the third for the second.
- Fixed: "เปิด YouTube ใน Chrome แล้วค้นหา ... และกดเล่น" lost the search and pressed Play on the page that was open. It plays the first video for those words, in the browser that is named. "...แล้วกดเล่นวิดีโอที่สอง" searches, then presses the second one.
- Fixed: "เปิด YouTube แท็บใหม่" and "เปิดแท็บใหม่ YouTube" pressed a button called YouTube. Only "ในแท็บใหม่" was understood.
- New, in Control mode: "ปิดแท็บ YouTube", "ลบแท็บที่ 2 ทิ้ง" closes the tab with that name or number. When several fit, Fairy closes none and lists them.
- Changed: "กดแท็บใหม่", "เปิดหน้าแท็บใหม่", "เปิดแท็บใหม่ใน Chrome", "ลบแท็บนี้ทิ้ง" and the like are understood at once, with no model. "เปิดแท็บใหม่แล้วเข้า YouTube" opens it in one new tab.
- Fixed: orders for browser tabs typed in Fairy's own window did not reach the browser. Fairy now brings the browser forward first.
- Fixed: with a chat open, the window still grew down through the taskbar when it came back from full size or its corner was pulled.
- Faster, in Control mode: orders of several steps with the model on this PC. Three named buttons took 14 s and now take 1.5 s; one button took 3 s and now takes less than one. After a press Fairy goes on as soon as the screen changes, and asks the model only when nothing changed.
- New, in Control mode: orders in everyday words, such as "ไปหน้า Profile แล้วเข้า Settings แล้วเลือก Archive", are split into steps on this PC in about a second. Before, Fairy often pressed the right button and then went on to wrong ones.
- Changed: "กดปุ่มที่ใช้พิมพ์เอกสาร" or "กดปุ่มสีแดง" ends after the right press.
- Changed: while Fairy controls the screen, her model goes before other programs. With a busy processor its answers come about three times sooner.
- Changed, in Gemini Live: an order in Control mode is sent on after half a second of silence, and a resting model wakes while you are still speaking.
- Changed: the online helper for screen control thinks less and answers sooner, or is given up after 12 seconds.
- Changed: chats in Control mode keep the order as their name.
- Fixed: a press that changed nothing could end an order of several steps.
- Changed: after "แฟรี่" or "Fairy", what you say is sent as soon as you finish; no Enter. Words already typed stay in the box. With the microphone button you still read them first, unless the switch "กดปุ่มไมค์แล้วพูดจบ ให้ส่งเลย" in the voice settings is on.
- New, in Control mode: Fairy keeps going by herself. "เล่น XO ไปเรื่อยๆ", "เล่นหมากฮอส", "เล่นหมากรุกจนชนะ" plays move after move and game after game. Chess and draughts have to be at the start of a game.
- New, in Control mode: "ทำแบบทดสอบนี้ให้จบ" or "กดคำตอบที่ถูกแล้วกดถัดไปไปเรื่อยๆ" answers page after page with the model on this PC. The button that hands the answers in is left to you unless you say "แล้วกดส่ง".
- New, in Control mode: "กดถัดไปเรื่อยๆ" presses one button until it is gone, and "เล่นเกมนี้ไปเรื่อยๆ" goes on with any other game, though less surely.
- New: a switch for Fairy's voice on the Island, "เสียงพูด", and "ปิดเสียง" beside a finished answer. Off stops her at once and she answers in text; the microphone goes on listening. Saying "ปิดเสียงพูด" or "เปิดเสียงพูด" to her does the same.
- New: the reading style "ผู้ช่วย AI: เรียบ นิ่ง มีประกายดิจิทัล", an even voice with a light digital edge, made from Young clear.
- Changed: with speech on, Fairy also says her short answers ("รับทราบค่ะ") when only "read every answer" was chosen. Before, those stayed silent.
- Changed: "เสียงและไมโครโฟน" begins with her voice, its style, its speed and the microphone. What is seldom changed is folded under "ตั้งค่าเพิ่มเติม".
- Fixed: "มาสเตอร์" is said with its s. It was heard as "เมเตอร์".
- New: a reading voice close to a person's, "Young clear". Switch it on under "เสียงและไมโครโฟน"; Fairy asks before she downloads it (328 MB, once). It runs on the processor, not the graphics card, and what it reads stays on the PC. It says English words inside Thai sentences too. For personal, non-commercial use (CC BY-NC 4.0). Without it, or if it fails, the older voice reads as before.
- Changed: when Fairy reads a whole reply she makes the next sentence while she says the present one, so there is no silence between them.
- Fixed: the install window did not have the model that turns speech into text chosen, so many PCs were left without it. It is now chosen whenever there is room for it.
- New: on a PC without that model, the microphone button asks whether to download it (Whisper turbo, 1.62 GB) and fetches it. Before, Fairy listened first and then pointed to the README. This also helps PCs that get Fairy as an update, where the install window does not ask about AI.
- Fixed: two pictures of the screen taken within one second had the same file name, so Fairy could answer that her own picture was damaged.
- Fixed: words said with the mouth close to the microphone were thrown away as wind. Whatever has a voice in it is now kept; wind, bumps and breath are still passed over.
- Fixed: a breath or a bump before the first word closed the microphone, or was turned into a page of made-up words that kept the sentence waiting for up to 20 seconds.
- Fixed: the beginning of the user's own words was learned as the noise of the room, so that the words after it could be dropped as too quiet.

## 2026-12-26: Version 0.5.2

- New folder `fairy-3d`: a 3D model with bones of the character on the user's turnaround sheet, for Blender, Unity and others. It is not part of the program.
- Faster spoken orders in the local live assistant: in "เปิด Notepad แล้วพิมพ์...", Notepad opens while you are still speaking, about a second sooner. Only installed programs are opened before the sentence ends.
- Fixed: the chat window could stand under the taskbar, so that the buttons at its foot could not be pressed. It now always opens whole above the taskbar and comes back there when it is made too large.
- New, in Control mode: "ย้าย Spotify ไปจอ 2", "ย้ายไปอีกจอ", "เอา Chrome ไว้ครึ่งซ้าย", "เปิด Chrome ที่จอ 2 เต็มจอ". Monitor 1 is the one furthest left, as in Settings.
- New, in Control mode: "แบ่งจอ Chrome กับ Spotify" puts two programs side by side, also on a named monitor. "แบ่งจอ" alone takes the two used last.
- New: "ดึง Spotify ขึ้นมา" or "เรียก Chrome ขึ้นมาหน้าสุด" shows a program that is minimized or behind the others, and opens it when it is closed.
- Fixed: a program Fairy opened could stay behind the other windows. She now brings it to the front.
- Fixed: Fairy could show another program with a word in common, such as Epic Games Launcher for Minecraft Launcher, or take a browser tab that mentions a program for the program.
- Fixed: "สลับไป Spotify" did not find Spotify while a song was playing.
- New: "แปลผ่านกล้อง" or the button "แปลข้อความ" in the AR window. Hold a box, a menu or a page up to the camera; Fairy takes the picture when she can read it and writes the Thai over the print. It reads English, on this PC.
- Fixed: translating the screen with Holo as the chosen model gave Thai mixed with other languages. The small Gemma model translates instead when it is installed.
- Fixed: translations by the small Gemma model were thrown away. Reading the text on the screen is also about ten times faster.
- Hand control is steadier: the cursor wanders less while the hand is still, a slow pinch clicks where it aimed, and what you take hold of no longer jumps.
- Fixed: with "กำมือลาก" a closing fist clicked and then did not grab. Pinches at an angle, or let go just after a third of a second, were missed.
- While hand control is on, Fairy takes every picture the camera has instead of the chosen number a second.
- What floats over the screen now belongs to the Island: the camera box, the label while Fairy controls the screen, the frame that shows where to press, the translation bar and the hand display.
- While Fairy controls the screen in the live assistant, one short label flies with her pointer. Before, a ring, a line and a second label lay over the page.
- "Where is this button" frames the whole button instead of a circle on its middle.
- Fixed: the label during screen control had white words on light blue, and the translation bar covered the Island.
- Screen control and the local chat answer sooner after a rest: the model starts loading when you begin to type or speak, not when the order is sent. While it loads, Fairy says so.
- The models on this PC hold much less RAM: the one for screen control 1.0 GB instead of 3.8, the chat model 0.8 GB instead of 4.5.
- Fairy and her voice process each reserve about 480 MB less memory on a PC with 16 processor threads.

## 2026-12-25: Version 0.5.1

- Fixed: Fairy did not open at all on Windows 10 and on the first Windows 11 (21H2). It was so in every version before this one.

## 2026-12-25: Version 0.5.0

- Everything down to version 0.4.0 is in this release.
- When Fairy cannot start, a message now says why, and the kind of error goes into `errors.log`. Before, nothing at all appeared when a file was missing or blocked on that PC.
- New panel at the icon beside the clock, in the look of the Dynamic Island: a press shows what Fairy does, four switches (live assistant, screen control, web, Island), the chat and a new chat. While she controls the screen it has pause and stop; when she asks for permission it has allow and don't. It replaces the menu with three lines. A double press opens the chat, as before with one press.
- The icon beside the clock is still Fairy's own eye and now has a small sign: thinking, microphone on, controlling the screen, paused, waiting for you, or failed. Pointing at it says it in words.
- New install window in Fairy's own look, in Thai or English after the region of Windows. It looks at the graphics card, the memory and the free space, recommends an AI to talk with, one to control the screen and one to understand speech, and fetches them during the installation.
- The download goes on after a lost connection. "ไว้โหลดต่อใน Fairy" ends the installer, and Fairy fetches the rest when it starts. A model fetched by the installer is used at once when no other model was chosen before.
- An update over an existing copy keeps the models and does not ask about them again. A silent update still works.
- Uninstalling also removes the speech model that the installer fetched.
- Fixed: choosing a local model before the settings had ever been opened stopped with an error.
- Sums are worked out by the program: percentages, discounts, VAT, averages, hours, days between dates, and figures said as words such as "สองหมื่นแปด". The local model only writes the formula. A plain sum such as "3487 คูณ 269" works with every model.
- Web search with the local model no longer ends with "ข้อความยาวเกินบริบทของโมเดล". It waits less for slow sites, leaves out pages about something else, and understands a short next question such as "แล้วรุ่นโปรล่ะ".
- Fixed: the exchange rate shortcut never worked, because its address had moved. A question such as "ใครชนะ" was cut in the middle of a word before the search.
- New: attach a video (MP4, MOV, MKV, AVI, WMV) or a whole folder. A video is told by its speech and a few still pictures. In a folder, files that look like passwords are listed but never opened.
- Totals of CSV and Excel files are added up from every row by the program. Empty Excel cells no longer move the columns.
- The next question about an attached file still knows the file.
- Reminders understand "วันที่ 5 มกราคม", "พุธหน้า" and a corrected time ("สิบโมง เออไม่ใช่ บ่ายโมง"). "เตือนความจำหน่อย" no longer sets one.
- Slides keep the sources they used, and a short deck has no empty section slide.
- Code mode: the model now sees its own code with the right indentation, and small slips in the shape of its replies no longer stop a job.
- The live assistant on this PC understands orders in everyday words in Control mode, such as "เสียงดังไปหน่อย", "ตัวหนังสือเล็กจัง" or "ไปหมวดกีฬา". Before, it did nothing unless the order began with a word such as กด or เลื่อน. It shows what it understood, and still lets talk in the room pass. "อีกที" does the last order again.
- When the free quota of Gemini Live runs out, the live assistant goes on with this PC's microphone and local model instead of ending.
- "เสียงดังขึ้น" and "ลดเสียงลง" now change the volume by 10 of 100, before by 2. "ซูมเข้า" and "ซูมออก" work in browsers, Notepad and VS Code. "เพลงก่อนหน้า" is understood.
- Talk in the room while a job runs no longer holds up the order that was said after it.
- Fairy has a pointer of her own while she controls the screen: a glowing arrow with her eye flying behind it, and a motion for moving, clicking, right clicking, double clicking, dragging, scrolling, typing and keys. Simple orders such as "เลื่อนลง" show it too.
- The thinking animation chosen in Settings now stays while Fairy answers and controls the screen, and shows in the chat as well. Before, it was replaced by blocks or a ring after the first moment.

## 2026-12-25: Fairy learns only from clean screen jobs

- Fairy remembers how it did a screen job. It no longer remembers one that emptied a page, pressed "Don't save", went back and forth, or pressed something that is only there that day, such as the title of a clip.
- Fixed: the buttons pressed in Control mode were missing from what it remembered.
- This does not make Control mode with a model on this PC better yet: that mode does not read these examples.

## 2026-12-25: Version 0.4.0

- Everything below down to version 0.3.0 (2026-12-14) is in this release: Freefall screen control, a model of its own for control, local models that fill the graphics card, the thinking level for local models, the new Dynamic Island, one page for the models, and a memory that keeps up with changes.

## 2026-12-25: Scrolling no longer fails now and then

- An order to scroll could end with an error after Fairy had been open for a while. The check that looks whether the page moved now works every time, and so does the one after a click in a picture.

## 2026-12-24: Screen control answers sooner

- Holo 4B gets more of a 4 GB graphics card (30 of 33 layers, before 23), so each look at the screen takes about a third less time.

## 2026-12-24: The thinking level works with the model on this PC

- Low, medium, high and extra high now let Fairy's own local model think before it answers, for up to 256, 768, 1536 or 3072 tokens. Off and automatic stay as quick as before.
- In a long chat it thinks less, so that the answer still fits. When the local model steps in for an online one, it keeps the level.

## 2026-12-24: The chat model on this PC uses the whole graphics card

- A local chat model gets as much of the graphics card as it can use. On a 4 GB card gemma-4-E4B now fits completely and writes about 2.7 times as fast.
- Speed "เร็ว" no longer slows screen control down: Holo reads a screenshot in about 2 s, not 17.

## 2026-12-24: Fairy keeps up with what changes, and with how you want to be talked to

- A new fact takes the place of the old one ("เพิ่งย้ายมาอยู่ขอนแก่น" after "อยู่เชียงใหม่"). Fairy says which one it replaced, and "ใช้ของเดิม" brings it back, under the answer or on the Memory page.
- "พรุ่งนี้" and "เดือนหน้า" are saved as real dates.
- "จำได้ไหมว่า …" works in other words than the ones you used, if the chat model may use your memories.
- Say "ไม่ต้องลงท้ายว่าค่ะ", "อย่าใช้อีโมจิ" or "ต่อไปนี้เรียกฉันว่าบอส" once and Fairy keeps to it in every chat. See and delete it on the Memory page under "วิธีคุยกับคุณ".
- Fairy also learns from sentences without "ฉัน" or "ผม". She reads what you told her in one request after about 3 minutes without chat, not one after each message.

## 2026-12-24: Fairy knows again when you are away

- Some USB microphones and headsets send a signal all the time, and Windows then never calls the PC idle. Fairy now sees through that: her eye and the Island get sleepy again, and she does not start a chat while nobody is there.

## 2026-12-24: The Island stays small when Fairy answers or works on the screen

- An answer opens the Island as a small card with its first two lines. Point at it or press it to read the whole answer, copy it or ask on; it closes when the pointer leaves. The card with the whole answer is lower too, and scrolls.
- While Fairy controls the screen the Island is only the small capsule: how many steps are done, or a moving picture. What the microphone hears is no longer written there; the rim turns green instead.
- With the live assistant in Control mode the result of a job no longer opens the Island when it is spoken. With its voice off the small card shows it. The whole result is still there when you point at the Island.

## 2026-12-24: Fairy knows when a link has opened

- "กดลิงก์ ข่าววันนี้ ใน Chrome" ends as soon as the page is open. Before, Fairy pressed the right link, then looked for it again and said she could not go on.
- "เปิดลิงก์ ..." presses that link too, and a part of a long link name is enough.
- Tried on the real screen with test pages: 7 of 7 rounds right. Real web sites are not tried yet.

## 2026-12-24: Scroll a page, open a Windows settings page, calculate and write it down

- "เลื่อนหน้าเว็บลงใน Chrome", "เลื่อนลง 3 ครั้ง" and "scroll down" now turn the mouse wheel over the program you mean, at once and without a model. Before, Fairy clicked something instead, or only did it in Notepad. She says "scrolled" when the page is seen to move, and says so when it did not.
- "เปิดหน้าตั้งค่า Bluetooth", "เปิดตั้งค่าเสียง" and "open display settings" open that page of Windows Settings. Before, Fairy looked for a button in the window in front.
- "เปิดเครื่องคิดเลขคำนวณ 12 คูณ 12 แล้วเปิด Notepad พิมพ์ผลลัพธ์" works without a space or "แล้ว" after the name of the program. "พิมพ์ผล" and "พิมพ์คำตอบ" work too.
- Tried on the real screen: scrolling and the Bluetooth page 3 of 3 each, the calculator 1 of 1. Typing the result into Notepad was tried with stand-ins only.

## 2026-12-24: The chat goes on when the online model cannot answer

- When the online model is out of requests for the day, cannot be reached, or stays silent for 45 seconds, a model on this PC answers instead. Fairy says so while it opens, and the line under the answer names the model. It takes the one you chat with most.
- It does not do this while a game or another program fills the screen; the chat says why.
- One question to an online model is now one request. Fairy no longer spends extra ones on naming the chat (it keeps your first question as its name) or on asking whether to search. Learning a memory still takes one, only when you say something about yourself.
- A failed answer says the reason in the chat.
- Questions about who, when and where are looked up on the web again with an online model, and still answered if nothing is found. Fixed: a sum such as "3 ตัว ตัวละ 129 บาท ลด 15% กี่บาท" was searched on the web instead of worked out.

## 2026-12-24: Choose the 3D animation Fairy thinks with

- Twenty 3D pictures for the Island while Fairy thinks: fairy wings, fairy dust, crystal ball, lotus, Saturn, atom, galaxy, eclipse, cube in a cube, puzzle cube, gem, glass ring, double helix, spring, waves, whirlwind, web of thought, book, bouncing balls and hourglass. The three blocks used until now stay as one more choice.
- Change it in ตั้งค่า → หน้าตาและ Island → แอนิเมชันตอนกำลังคิด, or press the animation on the open Island while Fairy thinks for the next one. It is remembered.
- Fairy wings are shown until something else is chosen. Fairy's eye is unchanged.

## 2026-12-24: Minimize or maximize a program by name

- Fixed: "ย่อจอ Spotify ลง" pressed buttons inside Spotify. Now Windows makes the window small, at once and without a model. Also "พับจอ Spotify", "ขยายหน้าต่าง Chrome ให้เต็มจอ" and "minimize Spotify".
- "ย่อจอลง" and "ย่อหน้าต่าง" without a name mean the window you are using, not Fairy's own.

## 2026-12-24: Screen jobs no longer end by themselves

- Fixed: talk near the microphone, or a message that Control mode refuses, could end the job that was running. Now it takes a stop, a correction ("เปลี่ยนเป็น...") or, when typed, another order.
- Fixed: closing Fairy while `ผู้ช่วยสด` was on left its voice settings switched on. They are put back at the next start, also those left on by earlier versions: reading answers aloud, sending when you finish speaking, talking over Fairy and Co-Pilot are off again unless you switch them on.
- Control mode loads both of its models ahead of the first order, one after the other.
- The control log says what stopped a job.

## 2026-12-24: The music box matches the Island

- The box with the song and its lyrics is black like the Island, with the same corners, and lit by the colours of the song's picture. The picture is now shown.
- The words are bigger; a long line gets two rows instead of losing its end, and a new line comes up from below.
- Folded, it is the picture in a small circle beside the Island, with a ring that shows how far the song is.
- The box is lower when a song has no lyrics, and says when it is still looking for them.
- Fixed: a pause no longer throws the lyrics away.

## 2026-12-24: The open Island is smaller

- Pointing at the Island opens a card 135 px high instead of 229, and 360 px wide instead of 400. The eye stands beside the message box; the greeting and the model's name are gone from it, and "เปิดแชต" is the speech bubble at the right. The cards for thinking, answers, screen control, questions and errors are lower too.
- An answer scrolls from 240 px (it was 320).
- The model's name is only shown while Fairy thinks. It no longer leads to the models page; the strip in the main window does.
- Fixed: the short glow when an answer is finished had been lost in the new Island.

## 2026-12-24: The new Dynamic Island

- A black floating capsule like the one on phones, with Fairy's own eye. It is as small as what it has to say: only the eye when idle, `3/12` with a ring while it controls the screen, green bars while it listens.
- Open, it shows one card for what is going on: ask, listen, think, answer, control the screen, question, permission, failure. The buttons are larger and have names.
- A click opens it ready to type. Number keys pick an answer. A failed answer says why and has "ลองใหม่". Pull up, Escape or move away to close.
- The latest answer stays for two minutes, then one press brings it back.

## 2026-12-24: Mute the live assistant

- "ปิดเสียง" beside ผู้ช่วยสด stops Fairy's voice at once. It answers in text and goes on listening; press again to hear it.

## 2026-12-24: One page for the models

- Everything about models is in Settings > โมเดล AI, in four tabs: my models, find a new one, online services and other apps, speed. It used to be three windows and a section of Settings. The model's name in the strip, the menu, the Island and "ใช้โมเดลในเครื่อง" all lead there.
- One press uses a model. The model in use says whether it is loaded, where it runs and how fast it wrote.
- Search results that should run well on this PC come first and say so. The button says how much will really be downloaded.
- A download goes on while you do something else. The strip along the bottom shows how far it is on every page, and the Island tells when it is done.
- After adding a folder of models they are all listed; there is no question in between. A single file is used at once.
- Speed settings are saved by themselves. "ทำไมช้า?", freeing the memory and the engine's version are on the same tab.
- In control mode the model's name opens the choice of the model for control, with the models your provider offers.
- "ฟีเจอร์ทั้งหมดของ Fairy" and the tool check name the new place.
- Fixed: an engine version that could not be switched was said to be in use.
- Fixed: in a small window the strip cut the model's name when another badge joined it.
- Fixed: the Tab key jumped back up the page in three sections of Settings (screen control, look and Island, tools).

## 2026-12-23: Settings in the main window

- Settings is a page of the main window with 7 sections instead of a window of its own with 14: AI models, voice and chat, screen control, look and Island, tools, phone and home, general. Cards on a page say what belongs together, and what is seldom needed is folded.
- Everything is saved by itself; there is no Save button any more. A typed field is saved when you leave it. What is wrong is said in red under the title.
- Choosing another provider keeps the model in use until the new one has a model (and a key, if it needs one).
- A key is taken out of its field once it is stored.
- The connection to the home keeps what you typed so far and starts when nothing is missing.
- The search also finds captions of switches, and shows only the cards that match.
- "กลับ" or Esc goes back to the page you came from (it used to be the chat).
- Changing the language or theme changes the open Settings page too.
- Fixed: the number in number boxes stood against the left edge.

## 2026-12-23: A calmer look

- New look, calm and clear: plain grounds and cards instead of gradients and glass, in both themes. Glass can be chosen again in Settings > หน้าตาและภาษา.
- The first page is a greeting, the message box and a few things to try. The model, memory, microphone, camera, live helper and Island are in a strip along the bottom of every page; each can be clicked.
- The menu has four daily entries. The rest are under "เครื่องมืออื่น" (remembered open or closed).
- One message box moves between the greeting and the chat and keeps what you typed.
- On/off choices are the same switch everywhere.
- Fixed: the command or change you were asked to allow was black on black in the light theme.
- Fixed: the chosen row of drop-downs was a black bar.
- Fixed: the list and the switches of the MCP window were not drawn.
- Fixed: the Island cut the words of its pause and stop buttons, and the stop key, while it controls the screen.
- Fixed: the buttons of question boxes were in English; "&" was missing from two menu titles.
- Fixed: leaving the chat page put the keyboard on the microphone button, and choosing a section in Settings put it on "ปิด".
- Fixed: a maximised window showed a thin line of the desktop at its edges.

## 2026-12-23: What the Chat and Control modes had switched off

- Fairy looks at the screen by itself again in Chat mode when the words point at it ("ตรงนี้แปลว่าอะไร"). The two switches in Settings decide whether it looks and whether an online model gets the picture without a question.
- Control mode asks back after a slip ("เปิดดครม": "หมายถึง เปิด Google Chrome ใช่ไหม") and remembers it after a yes. A yes to a habit Fairy offers opens it.
- Orders you taught in your own words work in Control mode.
- With only the permission to open apps, Control mode opens apps and websites and refuses the rest.
- A phone with the control permission works whichever mode the PC is in, and the PC keeps its own mode.
- Jobs for Fairy's own browser run again.
- "ยกเลิก" to a question of a screen task is answered and saved in the chat.
- "เปิดเบราว์เซอร์" is no longer looked up as the name of a program.
- Fixed: readings from the home, the screen and project checks no longer reach an online chat model with the next question.

## 2026-12-23: A separate model for screen control

- Fixed: when the screen answered more than 1.5 s after the one press asked for, Control mode still pressed another place. It stops there now and says that it saw no change.
- Fixed: after a job had ended, Control mode could look stuck for most of a minute, until a second model had finished loading.
- Control mode says when it is loading its model, and when an answer takes longer than usual.
- `ผู้ช่วยสด` turned off and on again within a minute no longer loads the control model anew. The two models load one after the other.
- "เปิด YouTube บน Chrome" opens the site in the browser that was named, also for Edge, Firefox, Brave and Opera.
- Fixed: a button with a hidden one listed over it was never pressed (Chrome's Back lies under "Extensions" and "Tab groups"). Of overlapping controls the one Windows shows at that place counts now.
- Fixed: after the one press a request asks for, Control mode went on pressing other things. It now stops there and says when the result could not be seen.
- Fixed: right after Chrome opened, Control mode chose from the toolbar because the page's own links were not listed yet. It waits for them now.
- Fixed: a press that had opened a new page was called unsuccessful when the model could not see it, and the next order in the queue was dropped. A new window title now counts, without asking the model.
- `ผู้ช่วยสด` on this PC loads its two models as soon as it is turned on.
- "กดปุ่ม Back ใน YouTube": the program's name is no longer taken as part of the button's name.
- When a button was found but not pressed, Fairy (and Gemini Live) says so, instead of "the model gave no usable command". The log keeps the reason.
- Gemini Live: "หยุดเพลง" no longer stops the job that is to pause the music.
- Paint: choosing the pencil no longer counts as having drawn the picture.
- Voice on this PC knows the usual screen-control words, and four common mishearings in spoken orders are repaired ("เปิดเพลน" is Paint, "เลือกหน้าจอลง" is เลื่อน). Text to be typed stays as heard.
- Fixed: Gemini Live no longer hears itself in the speakers and goes on talking alone. It does not listen while it speaks.
- Gemini Live: a job asked for while another runs waits for its turn instead of being refused. "หยุด", a failed job or the stop button empties the queue. Gemini is told to say only "รับทราบค่ะ" and wait for the checked result.
- Fixed: a correct press was reported as not confirmed when each step is checked ("แม่นยำ"). What Windows shows as switched on now counts before the model's look at the picture.
- Gemini Live tells the control model the exact label or key to press ("เปิดจอเต็ม" in YouTube becomes the f key), and a label or key named exactly is pressed without asking the small model or the cloud helper.
- Fixed: Gemini Live cannot press anything itself any more. Every job on the screen goes to the control model, which checks the result.
- `ผู้ช่วยสด` on this PC: a request said during a job waits for its turn instead of cutting the job. "หยุด" stops the job and empties the queue; "เปลี่ยนเป็น..." still replaces the job.
- `ผู้ช่วยสด` on this PC answers aloud when it takes a job and when the job ends. The spoken-reply setting is put back when it is turned off.
- Fixed: Gemini Live opens the microphone chosen in Settings, and the reason stays on screen when it cannot start.
- Fixed: Control mode stood still when the pointing model was unsure. A second small model on this computer (Gemma 4 E2B, on the processor) now reads the button names and chooses. The cloud helper is asked only when that one is unsure too. Buttons that delete, send or pay are still refused.
- Fixed: with "แม่นยำ" a job ended after its first step when the model could not confirm that step from the picture. It now goes on, and the end of the job is still checked.
- Fixed: `พิมพ์ "..."` goes straight into the text box with the keyboard, also Notepad's page, and Windows confirms the text.
- Calculator takes numbers said as words: "กดเครื่องคิดเลขห้าคูณสามเท่ากับ".
- Fixed: going on talking just before a press dropped the whole job.
- Understood now: "เลือกดินสอ" by voice, "กดปุ่มกากบาทปิด Notepad", "เปิดและสลับไปที่หน้าต่าง ...", "กดคีย์ Page Down".
- New setting "ตัวช่วยเมื่อคุมจอติด": a cloud model that is asked only when the local one is stuck or unsure. It gets text, never a picture, at most 3 times per task. Off until you choose one.
- New setting "ปุ่มผู้ช่วยสดใช้": this PC, or Gemini Live, which listens and talks while the control model does the job on the screen and reports the checked result. Say "หยุด" to stop the job.
- A Gemini Live session goes on when Google closes the connection, and a repeated call is not done twice.
- "เปิดแอป ... แล้ว ..." says when that app is not installed, instead of working in the window in front.
- Fairy sees which buttons and check boxes are switched on, so it can tell that a tool or mode was really chosen.
- New setting "โมเดลสำหรับคุมจอ" under Windows control: automatic (Holo when installed), same as chat, a local model that reads pictures, or a configured provider. The chat model is kept.
- `ผู้ช่วยสด` now starts in Control mode with that model when Windows control is allowed, and restores the earlier mode and model when turned off. Press `คุย` during the session for live chat.
- Control mode reads the screen reliably while Fairy's own window is open, and one slow reading no longer blinds it for a minute.
- "เปิด Spotify แล้วเล่นเพลง ..." searches Spotify and plays the song, without a model.
- Open programs are reused also when a request goes from one to another.
- Control mode opens the app named first and can go on to a second one, taking the calculator's result along into a new Notepad tab.
- Gemini Live works on through several steps until the request is finished, and calls music done only when Windows says it plays.
- Gemini Live connects again: it picks a model that can see the screen and uses the current message format.
- "เปิด Spotify กดเล่นเพลย์ลิสที่ถูกใจ" and other playlists by name work from start to finish, with Thai words matched to an English screen.
- Control mode can press the buttons in Spotify and similar apps. Before, none of them could be pressed.
- Control mode no longer stops after one click when asked to play something, tells buttons with the same name apart, and checks with Windows that something really plays.
- Control mode accepts plain orders such as "กดเล่น", and says so when a message was not sent.
- Control mode works on the program behind Fairy, or the one you name, instead of on Fairy itself. Opening a program that is already open shows that window. Settings requests keep their later steps.
- Control mode reads the whole window (deep web pages and long tables included) and no longer drops a slow scan. Plain chains such as "กดค้นหา แล้วพิมพ์ กาแฟ แล้วกด Enter" run one step at a time with local models.
- Qwen3-VL file names without a hyphen (`Qwen3VL-...`) are read on the 0-1000 grid. `tools/click_bench.py` has `--format`.
- Settings opened in Control mode edit the chat provider; a model picked from the model list in Control mode is saved for control only.
## 2026-12-23: Local models hit buttons again

- Holo clicks are understood: coordinates inside `element`, no invented element numbers, a close-up prompt that asks for a click, and the first point is kept when the close-up agrees within 40 px.
- Gemma 3/4 and Qwen 3.6 to 3.9 coordinates are read on the 0-1000 grid. The Qwen part follows its family's convention and was not measured.
- A small picture reader (up to half of the free video memory margin) runs on the graphics card, so Holo 4B reads a screen in about 2 s instead of 16 s.
- Added `tools/click_bench.py`. Picture-only result with Holo 4B: 14/20 (English labels 14/14, Thai labels 0/6), 7.6 s each.

## Windows control architecture

Added checked AutomationId lookup, short-lived UIA path hints, Windows event capture wakeups, watched click regions, bounded stale recovery, 11 scoped shortcuts and an optional local crop reader. Fixed repeated UIA calls on reused COM threads. 14/14 selected modules passed. Real fixture callbacks passed 6/6 then 9/9. Next benchmark model target selection and per-display Windows DPI. [Details](docs/FAIRY_CONTROL_PLAN_TH.md)

## More precise targeting for small and large models

Added UIA rectangle checks, native Drive activation outside shared mouse mode, local OCR hints, automatic crop review and repeat-click suppression. Nine modules and eight new targeting tests passed. Next benchmark real Windows button hits across monitor scales. [Thai guide](docs/CLICK_ACCURACY_TH.md)

## Windows keyboard navigation

Added ten Thai and English shortcut intents and shared navigation with Freefall Drive. Scoped commands reject mismatched foreground processes. Seven targeted modules and a simulated live voice key sequence passed. Next check physical tab switching and rejection in Notepad using [the Thai guide](docs/WINDOWS_SHORTCUTS_TH.md).

## Windows app discovery

Fairy now includes desktop shortcuts to local executables without arguments, prioritizes exact names over fuzzy aliases and retries missing names against a refreshed catalog in Drive and Gemini Live. Six targeted modules and two launch tests passed. Next verify a real portable app launch after adding a shortcut.

## More precise Windows clicks

Drive uses the active window's monitor for single-monitor windows, keeps the origin on each frame and clicks the freshly verified native control center. Explicit Thai button-name commands can resolve directly through the numbered Windows controls.

## Opensky 0.9.9 adaptations

Added native-resolution detail requests for local JSON vision, checks on zoom area and mapped points, browser viewport and document binding, verified CDP activation for supported controls, UIA selection and focus readback, speculative local speech decoding, and interruption-aware Gemini Live frames.

## Screen questions and click review

Local Live screen questions can refer to the cursor at speech onset. Freefall checks a fresh image around unnamed clicks before drawing the pointer, using Opensky's neighborhood comparison.

Explicit on/off requests naming a verified checkbox now avoid toggling an already correct state in shared-mouse Drive.

## Named rows in Windows control

Freefall can distinguish same-name controls by accessible parent row, retain relevant rows when pruning the element list, and reject a named target whose row changed between observation and action.

## Direct Windows controls

Extended shared-mouse Drive activation to verified tabs, list and radio items, checkboxes, invokable menu items and links, and editable field focus. Right clicks and double clicks retain their existing semantics.

## Guard against clicking through to another window

Freefall Drive hit-tests the intended window at the click location and rechecks physical mouse presses after hover.

## Click target selection

Drive re-observes ambiguous named controls and uses the freshly verified button for shared-mouse UI Automation invocation. A nearby button can no longer capture a coordinate click through a second, wider proximity search.

## Windows cursor accuracy

Applied Open Skydive's pixel-center approach to Freefall's native pointer backend. Corrected adjacent-pixel rounding on interior points and prevented clicks from being clamped to the desktop edge after a monitor layout change.

## Screen coordinate accuracy

Bound screen observations and numbered targets to the correct foreground and model turn. Added a multi-monitor coordinate mapping regression.

## Groq Cloud provider

Added Groq Cloud to the provider dropdown with its preset endpoint, API key support, model discovery and screen vision compatibility.

## Realtime audio/video Live Co-Pilot

Integrated direct Gemini Live audio/video streams into the Live Co-Pilot button with explicit consent, compatible model discovery, bounded microphone input, asynchronous interruptible tools, frame invalidation and transcript HUD.

## Deterministic calculator and Gemini latency

Added verified model-free Calculator arithmetic for simple integer expressions and automatic Calculator launch. Updated Gemini control reasoning levels for supported newer models.

## Hybrid target selection and step verification

Unified numbered target selection, guarded re-identification of named controls, fresh post-action observations, same-frame retry suppression, and Open Skydive-style individual step verification in Deliberate mode.

## Full Access step confirmations

Full Access suppresses Freefall step approval pop-ups. Ordinary low-risk Enter and text proceed automatically; sensitive or uncertain actions stop without a modal.

## Continuous Live microphone

Live Co-Pilot listens continuously until switched off, hides the finite listening countdown, resumes after replies and supports separate stop-speaking and stop-listening commands.

## Expanded Windows application discovery

Expanded direct app launch to registry App Paths and explicit local .exe paths, with executable-name lookup and no GUI search fallback for unrecognized standalone app requests.

## Direct Windows launch fix

Fixed explicit app launch routing in Live Co-Pilot, Freefall button, prefix, and direct agent drive. Verified hosted Calculator process and prevented unrelated new foreground windows from counting as app launch success.

## Open Skydive integration

Adapted Open Skydive normal window close, guarded pointer-free UIA invocation for supported buttons, and prevention of repeated coordinate actions on one stale frame. Preserved MIT attribution and added targeted tests.

## Local VLM Windows control

Added Local VLM JSON mode, compact normalized control IDs, DPI initialization, capture presets and first-dispatch timing. Added Freefall Drive/Guide/Dry-run settings and a scoped Full Access close exception for explicit Calculator closure. Existing safety checks remain for other risky operations.

## Live voice and mouse fixes

Send completed Live Co-Pilot speech independently of the composer draft. Added optional non-cancelling mouse movement to Windows control settings.

## Freefall in Live Co-Pilot

Integrated Freefall Brain with the Live Co-Pilot button, added a configurable faster transcription endpoint, carried spoken corrections into replacement tasks and rejected actions based on stale foreground frames.

Added the bilingual Full Access preset to Windows control settings. Turning it off restores the start prompt.

## Windows capture and Live responsiveness

- Reduced native capture calls for adjacent equal-height screens and removed an extra image copy for single-screen capture.
- Discarded Live frames captured during a foreground switch. Added numeric observation and first-chunk timing to the Freefall chat path. Windows selected suite passed 33 tests.

## Freefall Brain for Windows chat (2026-12-21)

- Added the Freefall button and explicit chat routing into the bundled Freefall Brain, parser, capture loop, safety gate and executor. Added bilingual consent text and stopped repeated prose-only replies after three turns.
- Passed 29 selected modules and 5 final Brain cases. Verified real input on a disposable Qt editor using a scripted provider. Live cloud verification remains pending.

## 2026-12-21 — Freefall Windows desktop control

- Replaced the Windows-MCP driver and bundled Python service with the adapted Freefall Windows backend. Included its MIT license. Chat, replay, benchmark and Gemini Live use the same exclusive session.
- Added per-character interruption, drag cleanup, target rechecks, validated button sequences, guarded Live chains and change detection before encoding. Corrected Thai open/close highlighting. Updated launcher, checks and bilingual labels.
- 28 selected modules passed, plus 8 simulated desktop cases and 17 integration cases with a fake credential reader. Real editor checks and broader suite limitations are recorded in PROJECT_STATE.
- Next, verify intentional physical takeover during typing and subsequent recovery.

## 2026-12-18 — Slow-Snapshot Auto-Skip (`>2.5s` → Vision Mode), Calculator Display Pinning & Safe Close-Window Guidance

- `fairy/agent.py`:
  - Added `_SLOW_SNAPSHOT_APPS` (`SLOW_SNAPSHOT_SECONDS = 2.5`, `SLOW_SNAPSHOT_TTL = 300.0`) in `Agent.observe()` so heavy Electron/IDE/game apps whose `Windows-MCP Snapshot` exceeds `2.5s` are cached and automatically bypass the slow UI tree dump on subsequent turns, switching directly to fast `~0.23s` Vision + OCR mode (`self.look = True`) while preserving `self.bounds`.
  - Pinned `"Display is ..."` controls in `screen_state()` so Windows Calculator result readouts are never dropped by `MAX_ELEMENTS` trimming (preventing repeated `Equals` clicks).
  - Updated `SYSTEM` prompt to instruct the model never to press blocked `alt+f4` when closing windows/tabs (click the `Close` button or use `ctrl+w` instead).
- Tests: added `test_screen_state_pins_calculator_display_readout` and `test_observe_auto_skips_slow_snapshot_app_into_vision_mode` in `tests/test_screen_control_stress.py`; verified `compileall -q fairy tests` and `215/215` tests OK across 14 modules (`10.37s`).

## 2026-12-18 — Frontier GUI-Agent Internals (`desktop_engine.py`): Sub-Goal Checklist, 120x120px Pixel Diff, Foreground Wait & `ms-settings:` Fast-Path

- `fairy/desktop_engine.py` (new, 100% Qt-free):
  - `TaskChecklist`: splits multi-step Thai/English goals into tracked sub-goals (`[✓]`, `[→]`, `[ ]`) so models never lose track mid-run.
  - `capture_region()` + `pixel_diff()`: <3ms Win32 BitBlt 120×120px crop diff around physical click coordinates so Paint/YouTube/Canvas clicks are visually verified even when UIA does not change.
  - `wait_for_foreground()`: event-style foreground window polling (40ms) replacing fixed blind sleeps after `open_app()`.
  - `settings_uri()`: strictly whitelisted `ms-settings:` URI resolver for Display, Sound, Bluetooth, Wi-Fi, Personalization, About, Update, Privacy, Storage, Apps, and System (0.1s, 0 model calls).
- `fairy/agent.py` & `fairy/desktop_control.py`: wired `TaskChecklist`, 120×120px visual click diff into `Click receipt`, `wait_for_foreground` + `ms-settings:` launch fallback into `_step_open_app`, and `settings_uri` fast-path into `desktop_control.command()`/`execute()`.
- Tests: added `tests/test_desktop_engine.py` (5/5 OK); verified `185/185` tests OK across 11 modules.

## 2026-12-18 — Faster Voice End-of-Speech Response & Stronger Background Noise Rejection

- `fairy/voice_worker.py`: tightened `Endpointer` (`window=0.30`, `vad_mode=3 if self.armed else 2`) to reject ambient room sounds and reduced trailing silence commit from `25` → `14` frames (`~400ms` faster action after speaking finishes).
- `fairy/voice_audio.py`: tuned quiet-room adaptive noise gate (`bar = max(210.0, 3.2 * ambient)`, `peak_bar = max(310.0, 4.0 * ambient)`) to reject distant room/background sounds while still working cleanly at desk distance.
- Tests: updated `tests/test_voice_speed.py`; verified `test_voice`, `test_voice_speed`, and `test_duplex` (`49/49` OK).

## 2026-12-18 — Skydive Real-Time Gemini Live Upgrades: Playbook Injection, UIA `click_control`, 5-Step Chains & Post-Action Instant Frame

- `fairy/gemini_live.py`: added `click_control` tool declaration (direct UIA click by control name without mouse coordinate guessing), expanded `chain_actions` from 3 → 5 validated safe steps (adding `open_app` and `click_control` while preserving `BLOCKED_HOTKEYS`), and added `playbook_context` injection into `build_setup_message()` / `GeminiLiveClient`.
- `fairy/live_bridge.py`: wired `uia.Internal` direct control clicking for `click_control`, supported `open_app` inside `chain_actions`, lowered JPEG quality to `64` (`1280px`), and added `_force_frame` (`asyncio.Event`) so `_screen_loop` immediately pushes a fresh post-action frame over WebSocket right after any desktop action instead of waiting for the next poll interval.
- `fairy/window_live.py`: added `build_live_playbook_context()` to inject top verified, secret-free `desktop_playbooks` into every Gemini Live session at startup.
- Tests: expanded `tests/test_gemini_live.py`; verified `test_gemini_live`, `test_window_live`, `test_desktop_trainer`, and `test_worker_signals`.

## 2026-12-18 — Adaptive Quiet-Room USB Mic Threshold & 6x Safe ASR Gain Boost

- `fairy/voice_audio.py`: added an adaptive quiet-room threshold in `plausible_speech()` when measured `0 < ambient < 120` (lowering `bar` from `350` → `140` and `peak_bar` from `600` → `200`, matching desk-distance USB microphones like `DM30 USB Microphone`) and expanded safe gain boost in `prepare_speech_pcm()` (`peak >= 220`, up to `6x`) so users no longer have to hold the microphone right next to their mouth for transcription.
- Tests: added `test_quiet_room_usb_mic_speech_passes_without_holding_to_mouth` in `tests/test_voice_speed.py`; verified `test_voice`, `test_voice_speed`, and `test_duplex` (`49/49` OK).

## 2026-12-18 — Visual Click Verification (Green Last-Click Target Ring & Auto-Look on Unchanged Streak)

- `fairy/vision.py` & `fairy/agent.py`: added `draw_last_click()` (bright green target ring + crosshair at `last_point` on every screenshot so the Vision model sees exactly where its previous click landed) and auto-triggered `self.look = True` after 2 consecutive unchanged clicks (`_unchanged_clicks >= 2`) to visually verify hit vs miss without slowing down normal 1-click steps.
- Tests: added `test_last_click_ring_drawn_on_screenshot` in `tests/test_screen_control_stress.py`; verified `test_screen_control_stress`, `test_agent`, `test_agent_upgrades`, and `test_uia` (`96/96` OK).

## 2026-12-18 — Set-of-Mark (SoM) Visual Badges, Thai→EN UI Token Mapping & Compact State Diff

- `fairy/vision.py`: added `draw_marks()` and extended `screenshot_jpeg(..., marks=(), bounds=None)` to paint high-contrast Set-of-Mark red numbered badges `[1]`, `[2]`... directly onto interactive controls on attached screenshots (with collision avoidance, capped at 35 marks, ~0.02s CPU, zero extra VRAM).
- `fairy/agent.py`:
  - Wired Set-of-Mark `marks` + `bounds` into `Agent.look_at_screen()` (also expanding `visual_goal` to cover Paint/drawing prompts and fixing stray `last_others`/`_cdp_miss_until` resets).
  - Added `THAI_UI_MAP` (40+ Thai→English Windows/Paint/Calculator/Settings UI mappings) into `goal_tokens()` so Thai commands highlight English UIA buttons with `★`.
  - Compacted verbose control names/notes in `describe()` (cutting snapshot token bloat) and added `screen_diff_note()` (`State diff:`) between consecutive turns to prevent loops while keeping `system_prompt()` immutable for KV-Cache.
- Tests: added 3 regression tests in `tests/test_screen_control_stress.py`; verified `208/208` tests OK across 11 modules (`test_screen_control_stress`, `test_agent`, `test_agent_upgrades`, `test_uia`, `test_desktop_control`, `test_desktop_session`, `test_providers`, `test_local_llm`, `test_control_bench`, `test_desktop_trainer`, `test_train_cycle`).

## 2026-12-18 — Disable Slow Hidden Thinking in `tool_turn()` & Gemini Screen Control (20x Speedup)

- `fairy/providers.py`:
  - Defaulted `Provider.GEMINI` `_effort()` to `"none"` for `control`/`desktop` turns so Gemini 2.5/3.x Flash skips its default 35–42s hidden thinking chain when returning short screen-control JSON actions.
  - Wired `reasoning_effort` and `Provider.FAIRY` `chat_template_kwargs: {"enable_thinking": False}` into `tool_turn()` (used by `Agent.request()`), with automatic clean retry stripping unsupported keys on HTTP 400/422.
- Tests: added `test_gemini_control_disables_thinking_and_retries_on_400` in `tests/test_providers.py`; verified `test_providers`, `test_agent`, and `test_screen_control_stress` (`81/81` OK).

## 2026-12-18 — VRAM-Aware Local Engine Architecture (`--no-mmproj-offload` & Context Cap)

- `fairy/local_llm.py`: added `card_memory_from_listing()`, `mmproj_fits_vram()`, and `context_cap_for_vram()` so when a local Vision model (`model.gguf + mmproj.gguf`, e.g., `Qwen2.5-VL-7B-IQ3_XS` 3.12 GB + BF16 `mmproj` 1.26 GB) exceeds 80% of detected NVIDIA VRAM (e.g., 4 GB RTX 3050), `llama-server` automatically keeps `mmproj` on system RAM/CPU (`--no-mmproj-offload`) and caps default context to `4096` (while honoring explicit user context overrides), preventing Vulkan Out-of-VRAM crashes on screenshots.
- Tests: added `test_tight_vram_keeps_mmproj_on_cpu_and_caps_default_context` in `tests/test_local_llm.py`; verified `13/13` tests OK.

## 2026-12-18 — Universal Screen-Control Hardening (All Apps) & `control_bench` COMError / Fast-Path Fixes

- `fairy/agent.py`:
  - Blocked `_step_type()` from typing into non-editable controls (`button`, `tab`, `menu item`, `hyperlink`, etc.) and returned a `Closest elements:` recovery hint pointing to actual text boxes (`edit`/`document`/`search`), preventing small models from typing into buttons across any app.
  - Refined `check_target()` so `RISKY` keywords gate action controls (`button`/`menu item`/etc.) without false-blocking harmless `tab item`/`document`/`text` titles (such as a Notepad tab named `"รายการซื้อของ"`), while `SECRET` still strictly blocks passwords/OTPs on every role.
  - Added a `0.35s` foreground settle wait after live `open_app()` launches so the next `observe()` sees the newly opened app instead of the previous window.
- `fairy/desktop_control.py`: expanded `MORE_STEPS` and `app_command()` so multi-step app prompts (`"เปิดโปรแกรม Paint เลือกสีน้ำเงินแล้ววาด..."`, `"เปิดโปรแกรม Paint เลือกสีแดง"`) route to `Command("agent", ...)` instead of returning `"ไม่พบแอปชื่อ..."`.
- `fairy/control_bench.py` & `tools/train_cycle.py`: guarded `windows()` against transient UIA `COMError` on vanishing windows, recorded fast-path `basic` task steps so `notepad-type`/`notepad-two` save as `verified` playbooks, printed live task progress, and improved unavailable-model/saturation exit checks.
- Tests: added 3 universal screen-control regression tests in `tests/test_screen_control_stress.py` and UIA vanished-window test in `tests/test_control_bench.py`; verified `158/158` tests OK across 7 modules.

## 2026-12-17 — Loop-Until-Saturated Training Mode, Rate-Limit Cooldown & Skip-Trained

- `fairy/control_bench.py` & `tools/train_cycle.py`: added `--until-saturated` (`--saturate`), `--skip-trained`, `--cooldown`, and `--max-rounds` (default `5`), automatically skipping already-verified playbooks, pausing between tasks, backing off on `provider:rate_limit`, and stopping cleanly when all tasks pass, when 2 consecutive rounds show zero new progress, or on 3 consecutive service failures.
- Tests: added `SaturationTests` in `tests/test_control_bench.py` and `test_saturate_flags_forwarded` in `tests/test_train_cycle.py`; verified `58/58` tests OK.

## 2026-12-17 — Expanded 33-Task Multi-Platform, Paint Drawing & Full-Calculator Training Curriculum

- `fairy/control_bench.py`: expanded `LEVELS` with `"platforms"` (`19` new tasks, `33` total across 4 levels) and added `chrome` (`Chrome_WidgetWin_1`) & `paint` (`MSPaintApp`) UIA inspection to `KINDS`/`read()` plus Thai/English `"Don't save"` / `"ไม่บันทึก"` close handling, covering full Calculator modes (subtract, divide, percent, Scientific `2^10`, `sqrt`, history-to-Notepad), Paint drawing (open, rectangle, red circle, brush line), Google Chrome search, YouTube search & first-video play, Facebook, Instagram, Spotify, Windows Settings (`Display`, `Personalization`), and safe draft messaging in Notepad.
- `fairy/storage.py`: raised `save_desktop_playbook` retention limit `keep` from `200` → `1000`.
- `tools/train_cycle.py`: added `--level platforms` option alongside `basic`, `intermediate`, `complex`, and `all`.
- Tests: updated `tests/test_control_bench.py`; verified `test_control_bench`, `test_train_cycle`, `test_desktop_trainer`, `test_agent`, and `test_desktop_control` (`134/134` OK).

## 2026-12-17 — One-Click Continuous Training Launcher & Free Colab QLoRA Notebook

- `Train Fairy.cmd` & `tools/train_cycle.py`: added 1-click continuous screen-control training runner that reads the active provider/model from `Storage`, enforces explicit cloud consent before sending screen text remotely, runs `control_bench --level all --train`, prints `desktop_trainer --stats`, and exports a sanitized ChatML SFT dataset to `%LOCALAPPDATA%/Fairy AI/exports/desktop_sft.jsonl` (outside the repo checkout).
- `tools/colab_qlora_trainer.ipynb`: added ready-to-run free Google Colab T4 Unsloth QLoRA fine-tuning notebook exporting a `q4_k_m` `.gguf` file sized for 4 GB VRAM.
- Tests: added `tests/test_train_cycle.py` (3/3 OK); verified `test_train_cycle`, `test_desktop_trainer`, and `test_control_bench` (`55/55` OK).

## 2026-12-17 — Fix On-Screen YouTube Home/Ordinal Video Routing (`play_media`)

- `fairy/play_media.py`: fixed `wanted()` hijacking on-screen YouTube home/ordinal video commands (such as `"เปิดคลิปวิดีโอหน้าแรกของ YouTube"`, `"เปิดคลิปแรกของ YouTube"`, and `"กดเล่นคลิป..."`) as literal YouTube search queries; updated `THAI`, `ON_YOUTUBE`, and `NOT_A_NAME` so on-screen/home-feed/button-press video requests route to `Command("agent", ...)` screen control instead of opening a background search tab.
- Tests: added regression cases in `tests/test_play_media.py`; verified `test_play_media`, `test_desktop_control`, `test_desktop_session`, and `test_agent` (`88/88` OK).

## 2026-12-17 — Continuous Screen-Control Training System: Playbooks, 3-Tier Curriculum & SFT Export

- `fairy/desktop_learning.py`: expanded task classification and guidance (`TASKS`, `TASK_HINTS`, `EXAMPLES`) with `"multi_app"`, `"edit"`, `"media"`, and `"settings"` alongside existing `"search"`, `"text"`, `"navigate"`, and `"general"`.
- `fairy/desktop_trainer.py`: added Qt-free self-learning playbook engine (`PlaybookRecord`, `contains_secret`, `sanitize_text`, `infer_app_hint`, `build_playbook`, `retrieve_playbooks`, `format_playbook_guidance`, atomic ChatML `export_sft_jsonl`, and `--stats` / `--export` CLI).
- `fairy/control_bench.py`: expanded real-desktop benchmark from 6 to 14 tasks across 3 levels (`basic`, `intermediate`, `complex`) including Windows Settings UIA heading checks, plus `--level`, `--list`, and UIA-gated `--train` (`record_verified_runs`).
- `fairy/storage.py`, `fairy/agent.py`, `fairy/worker.py`, `fairy/window.py`: added parameterized `desktop_playbooks` SQLite persistence and wired live playbook retrieval (`playbook_hint` in immutable `Agent.guidance` preserving KV-Cache) and post-run saving into `MainWindow`.
- Tests: added `tests/test_desktop_trainer.py` (17/17 OK) and `tests/test_control_bench.py` (35/35 OK); verified 171/171 tests across 9 modules (`test_desktop_trainer`, `test_control_bench`, `test_agent`, `test_agent_upgrades`, `test_uia`, `test_desktop_control`, `test_desktop_session`, `test_screen_control_stress`, `test_worker_signals`), CLI `--list`/`--stats`/`--export`, and temp `Storage` E2E integration.

## 2026-12-17 — 1280px Vision Screenshot Compression & CDP Fast-Observe Wiring

- `fairy/vision.py`: lowered `MAX_WIDTH` (`1920` → `1280`) and JPEG `QUALITY` (`72` → `64`) to cut screenshot payload and vision token latency by ~56% while keeping the 10-column pointing grid.
- `fairy/browser_cdp.py` & `fairy/agent.py`: added `cdp_snapshot()` with fast 30s miss backoff and wired it into `Agent.observe()` for ~0.04s Chrome/Edge DOM observation when debug port `9222` is open.
- Tests: verified 5/5 modules (`test_browser_cdp`, `test_screen_control_stress`, `test_agent`, `test_agent_upgrades`, `test_uia`).

## 2026-12-17 — Full Top-5 Long-Function Refactor (`settings`, `window`, `island`, `agent`, `desktop_control`)

- `fairy/settings.py`: split `Settings.__init__()` (663 → 154 lines) into `_build_core_sections()`, `_build_ui_sections()`, and `_build_companion_sections()`.
- `fairy/window.py`: extracted `_send_while_busy()` and `_try_local_command()` out of `MainWindow.send()` (506 → 408 lines).
- `fairy/island.py`: extracted `_build_details_panel()` (146 lines) out of `FairyIsland.__init__()` (353 → 208 lines).
- `fairy/agent.py`: split `Agent.run_step()` (250 → 77 lines) into `_step_open_app()`, `_step_click_or_hover()`, and `_step_type()`.
- `fairy/desktop_control.py`: extracted `_decode_screenshot()` out of `execute()`.
- Tests: verified `test_layout_fit.SettingsTests` (4/4 OK), `test_agent` (54/54 OK), `test_agent_upgrades`, `test_screen_control_stress` (11/11 OK), `test_desktop_control`, `test_island_gap`, `test_island_pixels`, `test_island_play`, `test_island_quiet`, `test_island_confirm`, `test_worker_signals`.

## 2026-12-17 — Per-App UIA Cache, Click Snapshot Age & Idle Timer/Import Optimization

- `fairy/uia.py`: cached slow windows by app suffix (`_app_key(title)`, e.g. `Google Chrome`) so navigating tabs/videos never repeats `0.60s` UIA timeouts.
- `fairy/agent.py`: raised `CLICK_SNAPSHOT_AGE` (`2.0s` → `6.0s`) to eliminate redundant `~0.9s` pre-click `Windows-MCP Snapshot` calls after normal 3–4s model turns.
- `fairy/window.py` & `fairy/island.py`: removed eager `live_bridge` startup import from `window.py` and relaxed idle timers (`takeover_timer` 180ms, `sleep_timer` 4000ms, `watch` 2000ms) to cut background CPU wakeups.
- Tests: expanded `tests/test_screen_control_stress.py` (11/11 OK) and verified 8/8 modules (`test_screen_control_stress`, `test_uia`, `test_agent`, `test_island_gap`, `test_island_pixels`, `test_island_confirm`, `test_window_live`, `test_gemini_live`).

## 2026-12-17 — Swarm Project-Wide Polish: Backup UI, Browser CDP, Island Inline Approve, `window_live` & Chat MCP Bridge

- `fairy/backup.py`, `fairy/window_tools.py`, `fairy/strings.py`: added Qt-free 1-click `.zip` backup (`sqlite3.Connection.backup()`, `manifest.json`, zip-slip checks, zero credentials) wired into `+` menu and `Ctrl+K`; removed unused `fairy/audio_duck.py` and `tests/test_audio_duck.py`; archived 2,685 old lines of `PROJECT_STATE.md` to `docs/PROJECT_STATE_ARCHIVE.md`.
- `fairy/browser_cdp.py`: added Qt-free loopback-only (`127.0.0.1`) Chrome/Edge CDP client (`discover_tabs`, `list_elements` with YouTube/main-content prioritization, `click`, `type_text`, `navigate`, `scroll`, secret-field protection).
- `fairy/island.py`: added inline Approve/Deny confirmation bar (`ask_confirmation` / `clear_confirmation`, Escape-to-deny, idempotent resolution) without altering idle/collapsed geometry.
- `fairy/window_live.py`, `fairy/window.py`: extracted Gemini Live controller out of `window.py` (-102 lines), connected confirmations to Island's inline Approve/Deny bar, and wired `wire_chat_mcp(window, worker)` for approval-gated `[[MCP: ...]]` chat tool calls.
- Tests: added `tests/test_backup.py`, `tests/test_browser_cdp.py`, `tests/test_island_confirm.py`, `tests/test_window_live.py`; verified 12/12 modules (`test_backup`, `test_browser_cdp`, `test_island_confirm`, `test_window_live`, `test_gemini_live`, `test_screen_control_stress`, `test_island_gap`, `test_island_pixels`, `test_island_play`, `test_island_quiet`, `test_wow_wiring`, `test_worker_signals`) and 1,279 string keys (0 parity errors).

## 2026-12-17 — Non-Mutating Snapshot Reuse, Transient Preempt Retry & Dynamic Island Speed Pill

- `fairy/voice_ui.py`: removed automatic per-app Windows audio ducking during voice wake/listening/speaking per user request so talking to Fairy never alters other apps' volume.
- `fairy/agent.py`: reused the cached observation on non-mutating turns (`look`, `zoom`, invalid JSON, `done` checks, `stuck` pushbacks, repeat nudges) to avoid redundant `0.7s` `Windows-MCP Snapshot` calls, and added a 1-shot `0.35s` settle retry for transient `waiting_for_idle`/`idle_preempted` `ControlError`s in `_mouse_mcp`.
- `fairy/island.py`: added a 1-click live Speed button (`⚡ ปกติ` / `⚡ เร็วสุด` / `🐢 ช้า`) next to `pause`/`stop` during desktop control and extended the 2px amber step progress bar to both collapsed and expanded states.
- Tests: expanded `tests/test_screen_control_stress.py` (11/11 OK) and verified `test_agent` (54/54 OK), `test_island_*`, `test_copilot`, `test_copilot_guide`, `test_worker_signals`.

## 2026-12-17 — Skydive-Speed Harness Upgrades: KV-Cache Prefix, Smart Routine Recall & Full Gemini Live Tool Bridge

- `fairy/play_media.py` & `fairy/desktop_session.py`: fixed ordinal on-screen video requests (`"กดเล่นคลิปวิดีโอแรก"`, `"เปิดคลิปที่ 2"`, `"play the first video"`) being hijacked by `play_media.wanted()` as a literal YouTube search query (e.g. searching `"วิดีโอแรก"` and playing an unrelated video); they now route cleanly to desktop screen control.
- `fairy/copilot_guide.py`, `fairy/desktop_control.py`, `fairy/agent.py`, `fairy/window.py`: added `begin_fairy_action()` / `end_fairy_action()` synchronized around EVERY physical mouse-moving MCP call in both `Agent` and direct `desktop_control.execute()` (plus `desktop_acting` → `desktop_verifying`/`desktop_observing` state transitions) so AI's own mouse movement can never trigger a false human-takeover cancellation.
- `fairy/agent.py`: moved Goal + Guidance + Background into an immutable `system_prompt()` prefix for cross-turn KV-Cache hits on Ollama/llama.cpp/OpenAI/Gemini and trimmed `Other windows:` output to 5 entries.
- `fairy/routines.py` & `fairy/window.py`: expanded `keep()`/`describe()` to support public `https://` `open_url`, `click(name)`, and `scroll`; added `match_saved()` fuzzy goal matcher so repeating saved routines naturally offers fast replay (guarded by `preview_plan`).
- `fairy/gemini_live.py` & `fairy/live_bridge.py`: added `open_url`, `open_app`, and `chain_actions` (1–3 validated safe sub-steps per WebSocket tool call) with strict scheme/hotkey validation.
- Tests: expanded `tests/test_screen_control_stress.py` and `tests/test_gemini_live.py`; verified 7/7 modules (`test_screen_control_stress`, `test_gemini_live`, `test_routines`, `test_agent`, `test_agent_upgrades`, `test_desktop_session`, `test_worker_signals`).

## 2026-12-17 — Deep Screen-Control Stability & Continuity Audit + Fixes

- `fairy/copilot_guide.py`, `fairy/agent.py`, `fairy/window.py`: fixed false-positive `MouseTakeoverGuard` cancellations after UIA-only clicks/typing or >180 ms Windows-MCP clicks by switching to physical cursor delta from a resting anchor (`SETTLE_SECONDS = 0.65`, `DEFAULT_THRESHOLD_PX = 75`) and tagging UIA-only pointer visuals as `"uia_click"`.
- `fairy/uia.py`: fixed `UIA scan failed: TimeoutError` repeating every step by caching slow foreground window titles via fast Win32 `GetWindowTextW` on outer timeout/COM errors so subsequent steps skip UIA in 0.00 s.
- `fairy/agent.py`: fixed YouTube/web ordinal clicks (`"กดเล่นคลิปวิดีโอแรก"`) clicking sidebar channels instead of main videos by reserving 3/4 of `MAX_ELEMENTS` for main-viewport content (`x >= 240, y >= 150`), auto-attaching a visual screenshot on ordinal/color goals even in Fast mode, and adding explicit main-content rules to `SYSTEM`.
- `fairy/agent.py`: fixed 20 s `open_app` stalls/crashes when the target app is already open (switches or tells the model immediately, and recovers from `desktop_launch_unverified`), and fixed `self.shot_bytes` so the Windows OCR fallback actually runs on custom-rendered/canvas apps.
- `fairy/desktop_session.py`: expanded Thai follow-up matching (`"เปลี่ยน ... เป็น ..."`, `"กด <target>"`) so natural edits and clicks stay inside the continuous desktop session.
- Tests: added `tests/test_screen_control_stress.py`; verified 8/8 modules (`test_screen_control_stress`, `test_uia`, `test_agent`, `test_agent_upgrades`, `test_desktop_session`, `test_copilot`, `test_copilot_guide`, `test_worker_signals`).

## 2026-12-17 — App-Agnostic Continuous Desktop Control & Natural Follow-Up Routing

- `fairy/desktop_session.py`: added 100% Qt-free `DesktopSession` (5-minute continuity memory + automatic `foreground_window_title()` detection) and stress-tested app-agnostic `followup_command()` across 8 app categories (browsers, editors/Office, Excel/Sheets, media players, File Explorer, dialogs/Settings/forms, chat navigation, English cross-app) with 56 positive & 9 safety/negative cases.
- `fairy/window.py`: wired `DesktopSession` into `send()` and `finalize()` so natural follow-up commands continue directly on the active foreground program with prior task context.
- Tests: expanded `tests/test_desktop_session.py` (56 cross-app positive + 9 negative/safety cases OK); verified 5/5 modules (`test_desktop_session`, `test_agent`, `test_agent_upgrades`, `test_copilot_guide`, `test_worker_signals`).

## 2026-12-17 — Fixed Audio Ducking Volume Restore after Speaking

- `fairy/voice_ui.py` & `fairy/audio_duck.py`: fixed other apps staying quiet after speaking when `voice_follow` kept the mic in idle `listening` for 60 s — now ducks only during active `wake`/`begin`/`barge_in`/`speaking`, restores immediately on `final`/`review`/`armed`/`off`, adds a safety auto-restore timer, and preserves the highest original volume per PID for multi-session browsers.
- Tests: updated `tests/test_audio_duck.py`; verified 4/4 modules (`test_audio_duck`, `test_duplex`, `test_voice`, `test_copilot`).

## 2026-12-17 — In-chat Flowchart + Visual Plan Table triggers & Quick Tools shortcut

- `fairy/persona.py`: expanded `DRAWING_WORDS` / `FLOW_WORDS` with Thai/English roadmap, timeline, workflow, mindmap, and plan-table terms, added `PLAN_TABLE_WORDS` + `FLOW_AND_TABLE_HINT` (draws both a visual ` ```flow ` diagram and a clean Markdown plan table), and added a branching decision example to `DRAWINGS`.
- `fairy/strings.py` & `fairy/window_tools.py`: added `วาดผังงาน / แผนตาราง (Flowchart)` shortcut to `+` → `สร้างงาน & ช่วยทำ ▸` and `Ctrl+K`.
- Tests: added `tests/test_persona_flow.py`; verified 4/4 modules (`test_persona_flow`, `test_charts`, `test_wow_wiring`, `test_ux_polish`).

## 2026-12-17 — Safe 3-Step Action Chaining & Speed-Coupled 2 FPS Gemini Live Boost

- `fairy/agent.py`: added `{"do":"chain","sequence":[...]}` (capped at 3 safe sub-steps from `click`/`type`/`key`/`scroll`/`wait`, stops immediately on any error/rejection, preserves all safety checks) to cut multi-step screen-control turns by 40–60%.
- `fairy/live_bridge.py` & `fairy/window.py`: added dynamic `fps_fn` (`_gemini_live_fps`) to `GeminiLiveWorker` — 1.0 FPS in Normal/Slow mode to save Gemini API quota, automatically boosting to 2.0 FPS when Co-Pilot Speed is `เร็วสุด` (`fast`).
- Tests: expanded `tests/test_agent_upgrades.py` (5/5 OK) and `tests/test_gemini_live.py` (7/7 OK); verified 5/5 modules (`test_agent_upgrades`, `test_agent` 54/54 OK, `test_gemini_live`, `test_copilot_guide`, `test_worker_signals`).

## 2026-12-17 — Unified Dynamic Island live voice & Co-Pilot status (removed overlapping HUD pill)

- `fairy/window_tools.py`: stopped `toggle_live_session()` and `toggle_duplex()` from auto-enabling `voice_tts` behind the user's back (respects the user's own TTS setting).
- `fairy/copilot_overlay.py`: removed duplicate top-center HUD pill drawing so `CopilotOverlay` only draws target rings/boxes/arrows at button positions and never overlaps Fairy Island.
- `fairy/island.py` & `fairy/window.py`: moved all live mid-task voice/hearing cues (`set_live_voice`, `clear_live_voice`, emerald green `#34D399` animated equalizer bars + green rim when hearing speech, amber `#F59E0B` rim when controlling screen, live `"🎤 กำลังฟังคุณพูด…"` / `"ได้ยินว่า: ..."` text inside the Island) directly into Fairy Island.
- Tests: updated `tests/test_copilot.py` and verified 6/6 modules (`test_copilot`, `test_copilot_guide`, `test_island_gap`, `test_island_pixels`, `test_island_play`, `test_island_quiet`).

## 2026-12-17 — Faster UIA scanning & Fast-mode screenshot skipping

- `fairy/uia.py`: lowered `SCAN_SECONDS` (`1.5` → `0.6` s), `SCAN_BUDGET` (`0.8` → `0.42` s), `SCAN_ELEMENTS` (`60` → `45`), and max tree depth (`25` → `14`) to eliminate multi-second UIA timeouts on heavy Chrome/Electron windows.
- `fairy/agent.py`: skipped redundant automatic screenshots in Fast mode (`pace <= 0.5`) when clickable UI controls are already present (still attaches on explicit `look`/`zoom` or `count == 0`).
- Tests: expanded `tests/test_agent_upgrades.py` (4/4 OK); verified 4/4 modules (`test_uia`, `test_agent`, `test_agent_upgrades`, `test_copilot_guide`).

## 2026-12-17 — Automatic per-app audio ducking while talking to Fairy

- `fairy/strings.py`, `fairy/usage_page.py`, `fairy/agent.py`, `fairy/providers.py`: fixed startup `KeyError: 'usage_kind_desktop'` in `UsagePage.draw_breakdowns` by switching `Agent.request()` to the canonical `"control"` usage kind, adding `"usage_kind_desktop"` for existing DB rows, and adding a safe `usage_kind_other` fallback in `usage_page.py`.
- `fairy/audio_duck.py`: added Qt-free `AudioDucker` (Windows Core Audio via `pycaw`) that lowers all other active apps' audio sessions to 20% when Fairy is listening/transcribing/speaking (keeping Fairy and its voice worker at full volume) and restores exact original volumes when standby/off or on exit (`atexit`).
- `fairy/voice_ui.py` & `fairy/strings.py`: wired automatic duck/restore into `Voice.set_state()` / `Voice.stop()` and added the `voice_duck` toggle (enabled by default) in Voice Options.
- Tests: added `tests/test_audio_duck.py` (2/2 OK); verified 5/5 modules (`test_audio_duck`, `test_duplex`, `test_voice`, `test_copilot`, `test_worker_signals`).

## 2026-12-17 — Fairy Island clear Listening vs. Screen-Control visual cues

- `fairy/island.py`: added unmistakable emerald green (`#34D399`) rim glow for active listening/transcribing and amber (`#F59E0B`) rim glow for active screen control, kept live mic equalizer bars visible during active workers while listening, and added explicit `คุมจอ · ... · 🎤 ฟังอยู่` (`Control · ... · 🎤 Listening`) status text on the collapsed Island pill.
- Tests: verified 6/6 modules (`test_island_gap`, `test_island_music`, `test_island_pixels`, `test_island_play`, `test_island_quiet`, `test_copilot`).

## 2026-12-17 — Faster Screen-Control Steps & Floating Co-Pilot Live Mic HUD

- `fairy/providers.py` & `fairy/agent.py`: added `"desktop"` to `QUICK_KINDS`, disabled hidden `<think>` reasoning chains during desktop-control turns (`enable_thinking: False` for `Provider.FAIRY`, `effort = "none"` in `Agent.request()`), lowered `SETTLE` (`1.5` → `0.85` s), and trimmed `MAX_ELEMENTS` (`50` → `36`) to cut per-step latency dramatically.
- `fairy/copilot_overlay.py`, `fairy/voice_ui.py`, `fairy/window.py`: added a click-through top-center floating Co-Pilot HUD pill showing live step status, 5 animated mic equalizer bars, and live heard words (`กำลังฟังคุณพูด…` / `ได้ยินว่า: ...` / `✓ ...`), and stopped `Voice.handle_event()` from dropping `begin`/`partial`/`level` events while a worker is busy.
- Tests: expanded `tests/test_copilot.py` to 8 tests (8/8 OK); verified 7/7 modules (`test_copilot`, `test_copilot_guide`, `test_agent`, `test_agent_upgrades`, `test_duplex`, `test_providers`, `test_worker_signals`).

## 2026-12-17 — Smart Local Audio File Summarizer (MP3 / WAV / M4A / OGG / FLAC / WEBM)

- `fairy/audio_summary.py`: added 100% Qt-free local audio decoder (`wave` fast-path + PyAV `av` + `ffmpeg` fallback), quiet-valley chunk splitter (`split_pcm_chunks`), local Qwen3-ASR / `faster-whisper` chunked transcriber (`transcribe_pcm`), and `[MM:SS]` timestamped document formatter with easy-to-understand summary instructions.
- `fairy/attachments.py`, `fairy/documents.py`, `fairy/drop_magic.py`, `fairy/window_tools.py`, `fairy/strings.py`, `fairy/features.py`: added `"audio"` as a first-class attachment kind, wired `documents.read_pieces()` for multi-chunk audio summarization, added 3 Thai/English Drop-to-Island audio chips (`สรุปให้เข้าใจง่าย`, `สรุปประชุม + สิ่งที่ต้องทำ`, `ถอดเสียงละเอียดพร้อมเวลา`), and added `สรุปไฟล์เสียง` to `+` → `สร้างงาน & ช่วยทำ ▸` and `Ctrl+K`.
- Tests: added `tests/test_audio_summary.py` (4/4 OK); verified 6/6 modules (`test_audio_summary`, `test_drop_magic`, `test_attachments`, `test_documents`, `test_features`, `test_wow_wiring`).

## 2026-12-17 — Skydive-Style Complete Upgrade (Overlay Box/Arrow A→B, Double-Esc, 720p Streamer, Live PCM Audio & Gemini Live + Confirmation Gate)

- `fairy/copilot_overlay.py` & `fairy/copilot_guide.py`: added normalized `0..1000` coordinate conversion (`norm_to_screen`, `norm_callout`), glowing `"box"` highlight rectangles and custom A→B `"arrow"` pointers (`from_x`/`from_y` with `atan2` arrowhead) in `CopilotOverlay`, and `DoubleEscDetector` (press `Esc` twice within 1 s to stop all tasks immediately).
- `fairy/live_stream.py` & `fairy/live_audio.py`: added Qt-free 720p JPEG `ScreenChangeStreamer` (skips unchanged frames via `32x18` thumbnail diffing) and `LiveAudioIO` (`16 kHz` mono PCM mic input + `24 kHz` mono PCM speaker output + instant `flush_output()` on barge-in `interrupted`).
- `fairy/gemini_live.py` & `fairy/live_bridge.py`: added Gemini Multimodal Live API WebSocket client (`x-goog-api-key` header only, user-configured model, 8 validated tools including `drag_screen`, `request_confirmation`, and custom A→B `draw_overlay`) and Qt thread bridge with explicit cloud consent gate, fail-closed Approve/Deny confirmation popup, Windows Credential Manager key loading, and permission-gated screen control.
- `fairy/window.py`, `fairy/window_tools.py`, `fairy/strings.py`: wired Double-Esc kill-switch, `toggle_gemini_live()`, `_on_gemini_live_confirm()`, and menu entries in `+` → ตั้งค่าด่วน & ขั้นสูง and `Ctrl+K`.
- Tests: added `tests/test_gemini_live.py` (7/7 OK); verified 4/4 modules (`test_gemini_live`, `test_copilot_guide`, `test_copilot`, `test_worker_signals`).

## 2026-12-17 — Screen-control upgrades 1–3 (`submit=true`, bilingual `by_names` & offline OCR fallback)

- `fairy/agent.py`: accepted `"submit": true` as an alias for `"enter": true` in `type`, upgraded `by_names()` with unambiguous bilingual Thai↔English UI synonym matching (`UI_SYNONYMS`), and wired automatic offline OCR element fallback in `Agent.observe_ready()` when UIA/MCP returns fewer than 3 clickable controls.
- `fairy/ocr_elements.py`: added 100% Qt-free offline Windows WinRT OCR helper (`read_png_boxes()`, `lines_to_elements()`, `scan_png_elements()`) producing deduplicated clickable `ocr` elements.
- Tests: added `tests/test_agent_upgrades.py` (3/3 OK); verified 4/4 modules (`test_agent_upgrades`, `test_agent`, `test_copilot_guide`, `test_worker_signals`).

## 2026-12-17 — Coding assistant upgrades (fuzzy block hints, instant syntax check & `/preview`)

- `fairy/code_tools.py` & `fairy/coder.py`: upgraded `propose_edit()` miss hints with `closest_block_hint()` (returns verbatim numbered indented lines for 1-turn recovery on small models) and added safe in-process `syntax_check()` (`ast.parse` for `.py`, `json.loads` for `.json`) run immediately after `apply()` so syntax errors are surfaced before test runs.
- `fairy/code_page.py`: added `/preview [file.html]` command to open workspace `.html`/`.htm`/`.svg` files directly in Fairy's sandboxed Live Canvas (`CanvasDialog`).
- Tests: added `tests/test_code_upgrades.py` (3/3 OK); verified 4/4 modules (`test_code_upgrades`, `test_coder` 39/39 OK, `test_code_tools`, `test_worker_signals`).

## 2026-12-17 — Local model auto-unload on model or provider switch

- `fairy/window.py`: added `release_stale_local_model()` (called in `load_preferences()` and `load_local_model()`) so switching from a running local GGUF model to another model or to another provider (LM Studio, Ollama, OpenAI, Claude, Gemini) immediately closes `llama-server.exe` and frees RAM/VRAM, while keeping the loaded model warm if the user stays on the same model.
- Tests: added `tests/test_local_unload.py` (3/3 OK); verified alongside `test_local_llm` and `test_worker_signals`.

## 2026-12-17 — 1-Click Live Co-Pilot Session button

- `fairy/window_tools.py`, `fairy/window.py`, `fairy/strings.py`: added a compact **`ผู้ช่วยสด`** (`Live Co-Pilot`) toggle button right beside the microphone button (and at the top of `Ctrl+K` Command Palette), and decluttered the `+` Quick Tools popup from 17 flat rows down to 6 clean rows (3 core actions + `สร้างงาน & ช่วยทำ ▸` and `ตั้งค่าด่วน & ขั้นสูง ▸` submenus + `Ctrl+K`).
- Tests: expanded `tests/test_copilot_guide.py` to 8 tests (8/8 OK); verified 6/6 modules (`test_copilot_guide`, `test_copilot`, `test_ux_polish`, `test_wow_wiring`, `test_worker_signals`, `test_layout_fit`).

## 2026-12-17 — Fairy Live Co-Pilot Phase 2 (Guide-Only pointing, Mouse Takeover & Live Speed Control)

- `fairy/copilot_guide.py`: added 100% Qt-free `guide_target()`, `match_elements()`, `scan_visible_elements()`, `build_callouts()`, `format_guide_reply()`, `MouseTakeoverGuard` + `current_cursor_pos()`, and live speed control helpers (`SPEED_FACTORS`, `speed_factor()`, `speed_command()`).
- `fairy/agent.py`, `fairy/worker.py`, `fairy/window_tools.py`, `fairy/window.py`, `fairy/strings.py`, `fairy/features.py`: wired 0-model local guide-only pointing, 120 ms physical mouse takeover detection, live mid-task speed scaling (`pace` callable in `Agent.observe_ready()` / `Agent.glide()`, mid-task `"เร่งหน่อย"` / `"ช้าลงหน่อย"` / `"speed up"` / `"slow down"` without cancelling the worker), and `ความเร็ว Co-Pilot` (`ปกติ / เร็วสุด / ช้า`) in `+` Quick Tools and `Ctrl+K` Command Palette.
- Tests: added `tests/test_copilot_guide.py` (7/7 OK); verified `test_copilot`, `test_agent`, `test_features`, `test_duplex`, `test_context_anchor`, and `test_worker_signals`.

## 2026-12-17 — Context retention & small-model understanding upgrades

- `fairy/context_anchor.py`: added 100% Qt-free `compact_local_turn()` (retains bounded `[หน้าจอ]`/`[งาน]`/`[ไฟบ้าน]` summaries instead of skipping local tool turns), `rolling_anchor()` (summarizes dropped earlier topics when long chats exceed the history budget), `followup_anchor()` (pins the immediate previous turn for short Thai/English deictic follow-ups like `"อันนั้น"`, `"ตรงนี้"`, `"ทำต่อ"`, `"fix it"`), and `history_budget()` (tunes history char budget for small local 2B–4B models vs. larger/cloud models).
- `fairy/core.py` & `fairy/window.py`: added optional backward-compatible `max_chars` parameter to `chat_context()` and wired all 4 context helpers into `MainWindow.prepare_chat()`.
- Tests: added `tests/test_context_anchor.py` (6/6 OK); verified 5/5 modules (`test_context_anchor`, `test_core`, `test_continuity`, `test_asking`, `test_worker_signals`).

## 2026-12-17 — Full-Duplex Voice (instant barge-in, streaming TTS & live Co-Pilot voice steering)

- `fairy/duplex.py`: added 100% Qt-free `BargeInDetector` (0.35 s startup grace period, 4-frame sustained speech confirmation, `is_low_freq_rumble()` + `mostly_rumble()` rejection, onset PCM preservation via `take_onset()`) and `SentenceStream` (incremental Thai/English sentence splitter that strips Markdown, code fences, `<think>`/`<thought>` blocks, and internal `[[CONTROL:]]`/`[[MCP:]]` markers).
- `fairy/voice_worker.py`: added `duplex` mode barge-in during `"speaking"` (halts TTS immediately, preserves onset audio, emits `barge_in`) and seamless `speak_chunk` / `stop_speaking` TTS queue commands.
- `fairy/voice_ui.py`, `fairy/window_tools.py`, `fairy/window.py`, `fairy/strings.py`: wired `stream_delta()` into `MainWindow.show_delta()` and `stop_speaking()` into `stop_response()`, enabled hands-free voice mid-task steering for Co-Pilot when Full-Duplex is on, and added `คุยสดพูดแทรกทันที (Full-Duplex)` toggle to Voice Options, `+` Quick Tools, and `Ctrl+K` Command Palette.
- Tests: added `tests/test_duplex.py` (10/10 OK); verified alongside `test_copilot`, `test_wow_wiring`, `test_ux_polish`, `test_worker_signals`, `test_voice`, `test_voice_speed`, `test_busy_voice`, `test_wake_judge`, and `test_wake_voice`.

## 2026-12-17 — Fairy Live Co-Pilot Phase 1.1 (audit fixes, visual polish & steering hardening)

- `fairy/copilot_overlay.py`: added `CANCEL_ONLY_RE` and `strip_steer_prefix()` (strips Thai/English redirect prefixes so the redirected command routes cleanly, and returns `""` on cancel-only phrases), upgraded `format_callout(..., step=0)` to include `ขั้นที่ N · ...` / `Step N · ...`, added smooth fade-in/out opacity and `placed_badges` anti-overlap placement, fixed dark frosted pill fill (`NoBrush` before `drawPath`), and added Windows Thai font fallbacks (`IBM Plex Sans Thai`, `Leelawadee UI`, `Segoe UI`, `Tahoma`).
- `fairy/window.py`: enabled `worker.pointer = True` and connected `worker.progress` to bound slot `_on_copilot_progress()` when Co-Pilot mode is ON, kept the Send button enabled while busy for mid-task steering (`can_steer` in `refresh_controls()`), and routed mid-task steers through `strip_steer_prefix()` so cancel-only phrases stop cleanly without re-sending.
- Tests: expanded `tests/test_copilot.py` to 7 tests (7/7 OK) and verified `test_features`, `test_wow_wiring`, `test_ux_polish`, `test_worker_signals`, `test_layout_fit` (6/6 modules passed) plus offscreen PNG visual verification.

## 2026-12-17 — Faster and more accurate local speech-to-text

- `fairy/local_asr.py`: scaled Qwen3-ASR threads to physical cores (`4..8`, `asr_threads()`), raised batch size (`-b 512 -ub 512`), removed `BELOW_NORMAL_PRIORITY_CLASS`, enabled `cache_prompt: true` to reuse system-prompt KV state, and expanded `VOCABULARY` with common Thai/English Fairy commands and app names.
- `fairy/voice_audio.py` & `fairy/voice_worker.py`: added `prepare_speech_pcm()` (trims excess leading/trailing silence beyond 140 ms and gently boosts quiet speech without clipping short 1-word commands) before final decoding, and bumped `part_at` from `2.0` s to `2.6` s so short commands do not queue behind a partial preview.
- Tests: added `tests/test_voice_speed.py` (5/5 OK); all 6 voice test modules pass.

## 2026-12-17 — Fairy Live Co-Pilot Phase 1 (Skydive-style overlay & mid-task steering)

- `fairy/copilot_overlay.py`: added click-through transparent `CopilotOverlay` drawing glowing target rings and Thai/English action callout badges over the desktop (`show_action`, numbered `show_callouts`, respects reduced motion), plus Qt-free `is_steer_request()` and `format_callout()`.
- `fairy/window.py`: added mid-task steering (cancels the current job and smoothly starts the new prompt when Co-Pilot mode is enabled or an explicit redirect phrase is sent), wired live `cursor_event` callouts during screen control, and added clean shutdown in `closeEvent()`.
- `fairy/window_tools.py` & `fairy/strings.py`: added opt-in `โหมดผู้ช่วยสด (Co-Pilot)` toggle to `+` Quick Tools and `Ctrl+K` Command Palette.
- Tests: added `tests/test_copilot.py` (4/4 OK); verified alongside `test_features`, `test_wow_wiring`, `test_ux_polish`, and `test_worker_signals`.

## 2026-12-17 — Live feature self-awareness

- `fairy/features.py`: added Qt-free capability question detector (`asks_about_features`), live-status Thai/English Markdown guide (`guide_markdown`), and on-demand prompt brief (`context_note`) injected into `MainWindow.prepare_chat()` so any model answers `"มีฟีเจอร์อะไรบ้าง"` / `"ทำอะไรได้บ้าง"` / `"what can you do?"` accurately with live ON/OFF settings (and falls back locally even before a model is configured).
- `fairy/desktop_control.py`: expanded `model_capabilities()` with a compact summary of Fairy's newer assistants (Code page, Live Canvas, slides/charts, OCR translation, image generation, Drop-to-Island, memory, Daily Briefing, `Ctrl+K`, browser, voice, phone, Home Assistant, MCP).
- `fairy/brevity.py` & `fairy/research.py`: prevented short-mode truncation and false web searches when the user asks about Fairy's own features (e.g. `"มีฟีเจอร์ใหม่ล่าสุดอะไรบ้าง"`).
- `fairy/window_tools.py` & `fairy/strings.py`: added `"ฟีเจอร์ทั้งหมดของ Fairy"` (`tool_features`) to the `+` Quick Tools menu and `Ctrl+K` Command Palette.
- Tests: added `tests/test_features.py` (6/6 OK); 8/8 related test modules pass.

## 2026-12-16 — Fairy Live Canvas, Drop-to-Island Magic & Ctrl+K Command Palette

- `fairy/canvas.py`: added Fairy Live Canvas with Qt-free `Artifact`, `extract_artifact()` (last `html`/`htm`/`svg` fence `>= 20` chars + `<title>` parsing), `build_document()` (strict `CSP_META` locking out external network & `file://`), and sandboxed `CanvasDialog` (`SandboxPage` allowing only `data:`/`about:blank`, off-the-record `QWebEngineProfile` cancelling downloads & denying permissions, idempotent `shutdown()`, Reload/Copy/Save `.html`/Close, and `QPlainTextEdit` fallback).
- `fairy/drop_magic.py`: added 100% Qt-free `DropAction`, `classify_files()` (`image`/`document`/`code`/`mixed`), and `suggest_actions()` returning 2–3 tailored Thai/English 1-click actions.
- `fairy/palette.py`: added `PaletteItem`, pure `filter_items()` (prefix-first substring/token ranking), and modal `CommandPalette` (`minSize 520x420`, Up/Down while focus stays in search input, single-fire Enter/click, Esc reject).
- `fairy/window_tools.py`, `fairy/strings.py`, `fairy/window.py`: wired `Ctrl+K` `QShortcut` to `open_palette` (all sidebar routes, Quick Tools, top 15 recent chats), added hidden `drop_magic_bar` under `attached_bar` showing prefill-only suggestion chips (never auto-sends) when files are attached, added `open_last_canvas` + Quick Tools `+` entries for Command Palette and Live Canvas, and added 6 Thai/English string keys (`palette_open`, `palette_hint`, `canvas_open`, `canvas_none`, `tool_palette`, `tool_canvas`).
- Tests: added `tests/test_canvas.py` (13 tests), `tests/test_drop_magic.py` + `tests/test_palette.py` (20 tests), and `tests/test_wow_wiring.py` (4 tests); verified `tools/run_tests.py` 8/8 modules pass (`test_canvas`, `test_drop_magic`, `test_palette`, `test_wow_wiring`, `test_ux_polish`, `test_layout_fit`, `test_nav_order`, `test_worker_signals`, 46s total) and 1,241 string catalog keys checked with 0 parity issues.

## 2026-12-16 — Unified tool router & chat MCP bridge

- `fairy/routing.py`: unified `"briefing"`, `"image"`, `"browse"`, and `"mcp"` into `KINDS`, `Route.explain()` (Thai labels: `"สรุปประจำวัน"`, `"วาดรูปด้วย AI"`, `"เบราว์เซอร์ของ Fairy"`, `"เครื่องมือ MCP ภายนอก"`), `Context` (backward-compatible `image_on=False`, `browser_on=False`, `mcp_servers=()`), and `candidates()` with disabled-tool and word-boundary gating; added small-model intent classifier helpers `available_tools()`, `intent_prompt()`, `parse_intent()` (strips closed/unclosed `<thought>`/`<think>` blocks, defaults safely to `"CHAT"`), and `async classify_intent()` (80-char cap, `aclosing`, preserves `CancelledError`).
- `fairy/mcp_bridge.py`: added 100% Qt-free chat-to-MCP bridge with `MCP_MARK`/`MCP_PREFIX`, `parse_mcp_call()`, `capabilities_note()`, `execute_mcp_call()` (verifies server exists & enabled, always requires explicit user approval before `mcp_client.run_tool(..., approved=True)`), `followup_prompt()` (untrusted output fencing), and `format_failure()`.
- `fairy/worker.py`: added optional backward-compatible `mcp_registry=None, mcp_approve=None` to `ChatWorker.__init__` and mirrored `[[CONTROL:` prefix hold-back in `ChatWorker.stream_answer` for `[[MCP:` with `allow_markers=False` on the follow-up stream to prevent loops.
- Tests: added `tests/test_routing_unified.py` (21 tests) and `tests/test_mcp_bridge.py` (6 tests); verified `tools/run_tests.py` 8/8 modules pass (`test_routing`, `test_routing_unified`, `test_mcp_client`, `test_mcp_bridge`, `test_tool_check`, `test_briefing`, `test_imagegen`, `test_worker_signals`; 27 new tests OK).

## 2026-12-16 — Web-research upgrades: direct keyless APIs, safe redirects, snippet fallback, Thai tokenization & compact evidence

- `fairy/research_direct.py`: added Qt-free Thai-aware tokenizer `thai_tokens()` (Windows ICU word boundaries via `fairy.thai_text` with compound-stem fallback, filler stripping preserving city names like `หาดใหญ่`, and English/numeric token preservation) and `direct_sources()` for bounded HTTPS-only keyless public APIs (`follow_redirects=False`, 5s timeout, byte limits, never raises): Open-Meteo weather (Thai/English cities), Frankfurter exchange rates (Thai currency names + ISO codes), and PyPI/npm package versions (strict `^[A-Za-z0-9][A-Za-z0-9._-]{0,60}$` validation).
- `fairy/research.py`:
  - `read_public()` now safely follows up to `MAX_REDIRECTS = 2` HTTPS redirects while keeping `follow_redirects=False` and re-checking `public_url()`, DNS public IP pinning (`getaddrinfo`), loop detection, and `robots.txt` on every hop (blocking non-HTTPS, private/loopback/internal/DNS-rebound targets, robots-disallowed paths, and >2 hops).
  - Added `SearchHit(str)` retaining title/snippet metadata across Brave, Tavily, Serper, SearXNG, DuckDuckGo, and Bing, plus `fill_snippets()` fallback (`date_kind="snippet"`) when pages fail 403/timeout and `len(sources) < target`.
  - Wired `research_direct.thai_tokens` into `query_words()` / `answers()` for unspaced Thai queries and integrated `research_direct.direct_sources()` into `Research.run()` for instant verified answers without web scraping in non-deep modes.
  - Replaced raw JSON in `evidence_prompt()` with compact Markdown `[i] title (date, kind) | url\ntext` blocks (~30%+ smaller overhead for 2B–4B local models) while preserving all untrusted-evidence safety rules and source metadata.
- Tests: added `tests/test_research_direct.py` (13 tests) and `tests/test_research_upgrades.py` (10 tests); verified `tools/run_tests.py` 8/8 modules pass (`test_research`, `test_research_direct`, `test_research_upgrades`, `test_search_channels`, `test_search_depth`, `test_search_question`, `test_sources_inline`, `test_worker_signals`) with zero live network.

## 2026-12-16 — Small-model screen-control upgrades, deterministic shortcut fast-paths & UIA `[control]` extras

- `fairy/agent.py`: upgraded screen control for small local models (2B–4B GGUF) — `parse_action()` strips `<thought>`/`<think>` blocks, accepts `"action"`/`"tool"` aliases for `"do"`, and coerces numeric string `id`/`ids`; single-`"name"` `click`/`type` resolves safely through `by_names()` + full `RISKY`/`SECRET` checks; `screen_state()` and `describe()` extract Thai/English `goal_tokens()`, prioritize matching elements within `MAX_ELEMENTS`, and mark them with `★`; text-only providers (`not provider.sees()`) use compact `SYSTEM_TEXT_ONLY` (no vision rules, 3 concise few-shot JSON examples); unknown/ambiguous `id` or `name` errors include up to 3 safe `Closest elements:` hints.
- `fairy/desktop_control.py`: added 10 standalone 0-model-call Thai/English shortcut fast-paths (`ctrl+t`, `ctrl+w`, `f5`, `alt+left`, `alt+right`, `ctrl+c`, `ctrl+v`, `ctrl+z`, `win+down`, `win+up`) guarded against questions and `MORE_STEPS` while keeping desktop control permission and takeover checks intact.
- `.venv`: installed `[control]` optional extras (`uiautomation==2.0.29`, `pycaw==20260927`, `pywin32==312`) for direct Windows UI Automation.
- Tests: added `tests/test_agent_small_model.py` and `tests/test_desktop_fastpath.py`; verified `python -m fairy.desktop_evals` (8/8 pass, 0 wrong/repeated inputs) and `tools/run_tests.py` across 11 modules (`test_agent`, `test_agent_small_model`, `test_desktop_evals`, `test_desktop_control`, `test_desktop_fastpath`, `test_uia`, `test_sysfast`, `test_beat`, `test_routing`, `test_guess`, `test_tolerant` — 11/11 pass).

## 2026-12-16 — General MCP servers, Daily Briefing, Code Page /compact + image paste + web search, and core PySide6-Addons

- `pyproject.toml` & `THIRD_PARTY_NOTICES.md`: moved `PySide6-Addons` into core dependencies so sound effects (`QtMultimedia`), quit firework, and Fairy's browser work out of the box on fresh `Start Fairy.cmd` installs.
- `fairy/briefing.py` + `Storage.all_project_notes`: added local Daily Briefing (`สรุปวันนี้` / `daily briefing` / Quick Tools `+` menu) aggregating today's schedule, upcoming events, project work notes, active goals/projects, and diary without any model or cloud call.
- `fairy/coder.py` & `fairy/code_page.py`: added `/compact` to compress long session history, `Ctrl+V` clipboard image paste (up to 3 bounded JPEGs per turn), and a consent/offline-gated `web` search action with untrusted data fencing.
- `fairy/mcp_client.py` & `fairy/mcp_ui.py`: added general stdio MCP server registry (`mcp_servers.json`), JSON-RPC 2.0 client (`initialize`, `tools/list`, `tools/call`) with strict opt-in, approval gate, and output fencing, plus a management dialog in Quick Tools `+`.
- `fairy/window_tools.py`: extracted Quick Tools menu, Daily Briefing, and MCP dialog wiring out of `fairy/window.py`.
- Tests: added `tests/test_briefing.py`, `tests/test_mcp_client.py`, and `tests/test_code_v2.py` (13/13 pass alongside `test_worker_signals` and `test_ux_polish`; `test_coder` and `test_code_extras` pass).

## 2026-12-16 — UX polish & fresh-install startup fix

- Chat composer (`fairy/window.py`): added a `+` Quick Tools button opening a menu for attach, screen ask, screen translate, PowerPoint slides, AI image generation, web search, memory, and Fairy's browser (prefills the prompt without auto-sending).
- Settings (`fairy/settings.py`): added a live search box filtering sections by title and control text, wrapped the left index in a scroll area (`INDEX_WIDTH = 254`), and assigned distinct section icons (`spark`, `file`, `listen`, `refresh`).
- Sidebar (`fairy/icons.py`, `fairy/nav_order.py`): added 4 new vector icons (`teach`, `cube`, `bench`, `wrench`) so Teach, Minecraft, Model Tests, Tool Check, and Activity no longer share duplicate icons.
- Startup fix (`fairy/effects.py`): guarded `from PySide6.QtMultimedia import QSoundEffect` so Fairy starts cleanly on a default `PySide6-Essentials` environment without `PySide6-Addons`.
- Verified in `.venv` (PySide6 6.11.3): 11/11 test modules pass including new `tests/test_ux_polish.py`, `Start Fairy.cmd -Check` OK, and rendered dark-theme UI snapshots inspected.

## 2026-12-16 — Stability & security audit fixes

- Fixed 10 cross-thread Qt signal connections (`fairy/window.py`, `fairy/companion.py`, `fairy/camera/holo.py`) where `QThread` signals (`outcome` / `done`) connected to raw `lambda` functions ran UI and SQLite work on background threads; all now connect to bound `QObject` methods. Added `LIVE_LOCK` around `fairy/camera/holo_windows.py` `LIVE` set.
- `MainWindow.closeEvent` now stops and waits for all `QThread` children (including `ArWorker`), preventing `QThread: Destroyed while thread is still running` on exit.
- `fairy/imagegen.py`: require `https://` for non-local image backends, disable environment proxies (`trust_env=False`), and ignore HTTP/network errors from ComfyUI `/interrupt` during cancellation so cancelling stays a clean cancel.
- `fairy/phone_server.py`: replaced `assert isinstance(data, dict)` with an explicit check, and returned `400 Bad Request` (instead of `413`) for 0-byte file/voice uploads or odd-byte voice payloads.
- Fixed literal `\n\n` and a corrupted `\vision` path in `README.md`.
- Added regression tests in `tests/test_imagegen.py`, `tests/test_phone_server.py`, and `tests/test_worker_signals.py` (38/38 pass on Python 3.12; Qt suites pending `.venv`).

## 2026-12-14 — Version 0.3.0: updates are seen again

- The installer and the portable copy now carry the eye picture of the PC that builds them, so other PCs show the same eye and not the drawn stand-in.
- The installer had been replaced under the same number 0.2.0, so no installed copy was ever told. The number is now 0.3.0; a new release needs a new number every time.
- The "new version" notice stays 8 seconds. Fairy's own drawn eye has a wider blue ring.
- Checked: the eye shows with motion off and in Eco. Fairy does not read Windows' animation setting; that setting itself was not switched.

## 2026-12-13 — The eye and screen control on another PC
- Without the user's `fairy-eye.png` (kept private, never shipped) the Island and window were empty; Fairy now draws its own eye there.
- The installer now carries Windows-MCP in `mcp` (it was only in the portable folder), so screen control works on a PC that has nothing installed.

## 2026-12-13 — Optional Microsoft online voice
- `fairy/online_voice.py`: Thai neural voice (Premwadee) through the official Azure Speech service with the user's own key and region; off by default, asks before sending anything, falls back to the voice on this PC.
- Key kept in Windows Credential Manager; at most 6000 characters of a reply are sent. The voice settings window now scrolls.
- Checked with `tests/test_online_voice.py` (pretend service) and a screenshot. Not checked against real Azure: no key.

## 2026-12-13 — A life between chats
- `fairy/inner.py`: follows up once on something coming that you mentioned (exam, interview, doctor, trip ...; Thai and English day words), has tastes of her own that stay the same, and adjusts on later days after "too long", "I don't understand" or "that's wrong". Asked about feelings, she says they are simulated.
- Shown, deletable and switchable in the Mind window; off with the feelings. Your words reach an online model only where memories may. When her own messages are on, a passed event may get a short "how did it go?".
- Limits: plain rules, so many phrasings are missed; not in the phone's limited chat. Checked with `tests/test_inner.py` and a screenshot; not checked with a real model.

## 2026-12-13 — Phone remote and voice
- Remote bar on the phone page: previous, play/pause, next, volume down, mute, volume up, with the song's title (devices allowed tools or control). Lock the PC and "send the typed text to the PC's clipboard" need control.
- 🎤 on the phone page (encrypted connection only): the phone turns the recording into 16 kHz sound, the PC's own Qwen3-ASR turns it into words in the text box. A second engine instance runs while the phone uses it.
- Checked: controlled tests, the page in a mobile-size browser with a pretend app, and the local speech engine with a synthetic English sentence. Not checked: a real phone, a real microphone, Thai speech from a phone.

## 2026-12-12 — Easier model search
- "หาโมเดลใหม่": one-press categories (Thai, Gemma, Qwen, Llama, code, images, new); each result shows a readable name, family, size in parameters, uploader and popularity; the file that fits this PC is marked ★ and chosen, coloured by how well it fits.
- The download folder shows its free space, with "move to another drive" (a `Fairy Models` folder there), browse, and open folder. The suggested-model card hides once a search is made, to give the results room.
- Family, size and tags are read from the repository's name, so they are hints. Checked with controlled results and screenshots; not checked against live Hugging Face.

## 2026-12-12 — Special days
- On a special day Fairy greets once (words on the Island and a 4.5 s drawn effect from under it) and keeps a small mark on the eye until midnight. New Year, Children's Day, Chinese New Year, Valentine's, Songkran, Mother's and Father's Day, Halloween, Loy Krathong, Christmas; 28 July and 13 October say words only. Also the birthday, the yearly anniversary of first use, and days added in Settings (date, name, effect, preview). Offline, no picture files.
- Lunar days are tabled to the end of 2028 (`fairy/holidays.py`); Buddhist holy days are not included because their dates could not be checked.
- Checked: `tests/test_holidays.py`, rendered frames of every effect, the Island and Settings on screen. Not checked: a real special day from a fresh start, several monitors.

## 2026-12-12 — Settings apply as you change them
- Switches, lists and sliders in Settings now take effect at once, with a line saying what was applied; typed fields (keys, addresses, model, Home Assistant) still wait for Save. Cancel is now Close and does not undo what was already applied.

## 2026-12-12 — Island: sound bars in the cover's colours while music plays
- While a song or video plays, the Island's middle says "Fairy" instead of the title, and the right side shows five moving bars coloured from the song's cover (read from Windows, kept in memory only). Each bar is one band, bass to treble, from Windows' process loopback of the music player only (`fairy/spectrum.py`; a browser counts with all its tabs), so other programs' sounds do not move them. Settings has a slider for how high the bars jump (50-150%). The sound is analysed in memory and never saved or sent; without loopback the bars do a drawn dance. This replaces the spinning CD, which looked like a second eye beside Fairy's. The title is in the tooltip. No picture from the player: the theme's two colours.
- Checked: music and Island tests, ruff, an offscreen-data screenshot with a sample cover, reading a thumbnail stream through winrt. Not checked: a cover from a real player.

## 2026-12-12 — Portable Fairy folder
- `tools\build_portable.py <folder> [--with-data]` makes a folder that runs from anywhere (a flash drive too): `Fairy.exe`, its Python, its own Python 3.14 with Windows-MCP (`mcp\`), and, marked by `portable.txt`, chats, settings and models in `data\`. Without the marker nothing changes (`fairy/paths.py` decides). Saved paths under `data` are rewritten after the folder moves. `--with-data` copies this PC's data and leaves the original. API keys are not carried; a portable copy does not self-update.
- Checked: `tests/test_portable.py` (4), a real build (1.3 GB without data) that was moved, started (offscreen) and ran a Windows-MCP screen reading from the bundled Python, 137 related tests, ruff. Not checked: another PC, a real flash drive, `--with-data` with the real data, the visible window.

## 2026-12-11 — Uninstall button in Settings
- Settings > Updates has "ถอนการติดตั้ง Fairy…" (installed program only). It starts the installer's own `unins000.exe`, which asks first, closes Fairy and deletes only the models Fairy downloaded itself (`fairy/uninstall.py`: noted before each download from the model library and the camera models, and only when nothing was there). Models that were already on the PC, chats and settings stay. Test: `UninstallButtonTests`. Not tried on a real uninstall.

## 2026-12-11 — The main speech engine is retried after a failure (`fairy/voice_worker.py`)
- Two failures in a row of the main speech engine (Qwen3-ASR) used to drop it until the microphone was reopened. Now Whisper answers for one minute and the main engine is tried again after it. Test: `EngineRecoveryTests` in `tests/test_voice.py`. Not checked with a real microphone.

## 2026-12-11 — Installer, updates, sounds and voices
- A Windows installer (.exe) and a check for new versions on GitHub.
- Fairy starts with only the Island; the big window waits in the tray, without a notice.
- The install folder can be chosen, and uninstalling removes the models Fairy downloaded.
- Fixed: after the opening animation, saving the settings and resizing the window failed; the eye flashed in the Island before it arrived.
- Synthesized sound effects, adjustable one by one; synthesizer voices and a speak mode.
- The Island bursts into a small firework when Fairy quits.

## 2026-12-11 — Opening animation
- Fairy's eye floats up at start, bounces into the Island and makes small waves.
- Fixed a possible crash when closing Fairy while the Minecraft mod link was on.

## 2026-12-11 — Pages grouped and tidied
- Sidebar and settings are grouped by category; the home, memory, camera, Minecraft and code pages fold away what is used less. Details in PROJECT_STATE.md.

## 2026-12-11 — Fixes from a whole-program check
- Speech engine and microphone recovery, safe file edits and undo, Thai reminder times, longer attachments, safer browser buttons, Minecraft error messages, a crash when closing with a game connected. Details in PROJECT_STATE.md.

## 2026-12-11 — Speaking into the chat box lands at the cursor (`fairy/voice_ui.py`)
- Dictation into the big chat box (and the Code page box) now inserts the spoken words where the text cursor is, puts the cursor after them, and the next phrase continues from there, so the user can click anywhere in a draft and speak. Before, speech was always added at the end. Nothing is sent: "send automatically after speaking" (`voice_auto`) is off unless the user turned it on. The Island is unchanged.
- Checked: `tests.test_dictation_caret` (5 cases on a real window with the voice events faked), 70 voice and code tests, ruff. Not checked: a real microphone with the Qwen3-ASR/Whisper models; clicking while a phrase is still being heard (the draft check ignores that phrase, as before).

## 2026-12-11 — Ready for an image AI (`fairy/imagegen.py`)
- Settings > "วาดรูป": choose ComfyUI, Automatic1111/Forge or an OpenAI-style API, its address, model/checkpoint, size, an extra toggle before any prompt goes online, and an optional prompt refiner. Off by default; nothing is installed or downloaded. Typing "วาดรูป…" / "generate an image of…" draws, shows the picture in the chat and keeps it in `%LOCALAPPDATA%\Fairy AI\images` (button in the room). A new image AI is one class plus one line in `BACKENDS`.
- Safety: only a real, decodable-size-limited PNG/JPEG/WebP is kept or shown; server error text never reaches the chat; online backends need their own toggle; only a model on this PC may rewrite the prompt; stopping interrupts a ComfyUI job.
- Found and fixed while wiring: a browser job (`browse`) started from the chat window would have had no model and would have been blocked unless screen control was on. Both browser and image jobs now have their own routing in `window.py`.
- Checked: `test_imagegen` 17 (fake HTTP transport for each backend, cancel, timeout, bad answers), `test_image_wiring` 8 (a real HTTP fake server on 127.0.0.1, real MainWindow routing and Settings), 130 other tests, ruff. Not checked: a real ComfyUI/Automatic1111/OpenAI server (the ComfyUI graph and the OpenAI `gpt-image-1` reply shape are written from memory of their documentation), image quality, speed, the look of the settings card.

## 2026-12-11 — The Code page learns the project (`fairy/code_memory.py`, `code_git.py`, `code_page.py`)
- A `FAIRY.md` (else `CLAUDE.md`, else `AGENTS.md`) in the project folder is read before every task and given to the model as guidance (fenced; her safety rules and the yes for each change stay). The page says once which file it read.
- New in the box: `/init` (writes a starter FAIRY.md from the files it sees, never overwrites), `/commit [message]` (lists the files, asks, then `git add -A` and `git commit`; nothing is pushed), `!command` (the user's own command in the project folder, with the same refusals as the agent), the project's own commands from `.fairy/commands/*.md` (`$ARGUMENTS`, also in the `/` suggestions), Shift+Tab (next mode), Esc (stop), Up (earlier messages). The hint line lists them.
- Checked (offscreen, real window and a real temp git repo): `test_code_memory` 4, `test_code_git` 3, `test_code_extras` 11 (three clean runs), the old `test_code_page` 49 pass (it takes about 4.5 minutes, so it only looked like a hang under a 100 s limit), ruff. Not checked: a real model working with a FAIRY.md, /commit on a real project, how the page looks with a long session.

## 2026-12-11 — Fairy's own browser inside the app (`fairy/web_pane.py`, `web_agent.py`, `web_window.py`)
- QtWebEngine (`pip install "fairy-ai[browser]"`, installed here as PySide6-Addons 6.11.3 with the user's yes) gives Fairy a browser in a window styled like the app: address, her steps, Stop, clear web data. Own profile folder `%LOCALAPPDATA%\Fairy AI\browser-profile`; no debug port, no Chrome.
- She reads the page's controls as a numbered list and presses, types in and scrolls them through the page itself (no mouse, no screenshot). Off by default (setting "browser_on"); asked for with "... ในเบราว์เซอร์ของ Fairy" / "in your browser". Page text reaches the model fenced as data; the usual screen-consent applies for cloud models.
- Guards: RISKY/SECRET named controls are never touched, a page with a password field stops the job, only `public_url` addresses open, 14 steps, same step 3 times stops, alerts dismissed, questions answered no, pop-ups in the same view, downloads cancelled, camera/location denied, stale ids refused by name.
- Checked: real QtWebEngine against a real local web site (offscreen): 34 tests in `test_web_pane`, `test_web_agent`, `test_web_wiring`, three full runs in a row clean; 176 older tests and ruff green. Not checked: a real public site, a real model driving it, a real login or shop, iframes and shadow DOM (not supported), 150% scaling, long runs, how the extra package affects the installer size.

## 2026-12-11 — Fairy's room looks like the app (`fairy/workroom.py`)
- The room window had a plain grey ground, unreadable text and a star glyph that drew as a box. It now uses the app palette: the app's gradient ground, a hero card with the live eye, what she is doing and a count line, pill tabs, glass cards, coloured dots per kind of note, and painted sticker badges (glowing ring and star when earned, dashed ring when not). Dark and light themes.
- Checked: offscreen pictures in dark and light at 600x720, `tests.test_workroom`, `tests.test_diary`, ruff. Not checked: a real screen, 150% scaling, Narrator, 1366x768. The browser-control plan (`docs/superpowers/plans/2026-12-11-browser-control.md`) is still unbuilt.

## 2026-12-11 — Remembering which way of pressing works (`fairy/desktop_routes.py`)
- When Fairy controls the screen it first presses or types through UI Automation, then falls back to the mouse. Now, in each app, a control where UI Automation failed twice and never worked is sent straight to the mouse next time (no wasted try); failures older than 30 days are forgotten so an updated app is tried again. Kept only on this PC: app, control role and name, the way, a time; private-looking names are not kept; the room's clear button forgets it. Same switches as the other desktop learning (local model, memory on).
- Checked: unit tests with fake controls only (`tests.test_desktop_routes`, 12). Not measured: how much time this really saves on real apps; it only avoids a failed try, it does not make a working press faster.

## 2026-12-11 — Beat dance, Fairy's room, model search order and folder
- The eye sways in time with the music (tempo read from the player's Windows audio meter; nothing is recorded) and bounces on each hit.
- "ห้องของ Fairy": what she did in the last 24 hours, a diary written from real counts (no model call; finished days are kept) and 9 stickers. Notes keep counts and song names only, for 60 days, on this PC; one button clears them. Open it from the Memory page, the tray menu or the floating eye's right-click.
- Model search: sort by downloads, likes, recently updated or newest (the last two can be browsed without words), shows the update date, and lets you choose the download folder in the same window. GGUF only (what the local engine runs).
- Checked: new unit tests only; no live Hugging Face call, no real song, no real download.

## 2026-12-11 — The floating eye (`fairy/orb.py`, `orb_physics.py`, `fullscreen.py`)
- New setting "orb" (off by default): Fairy's eye floats around the screen in its own click-through window. It drifts slowly with no gravity, bounces softly off the screen's edges, can be dragged and thrown (it glides, then settles back to its drift), opens Fairy on double-click, drifts slower while its eye sleeps, hides for full-screen apps or with motion off, and moves to the main screen if its screen is unplugged.
- The Island's full-screen check moved to `fullscreen.py` and is shared (same behaviour).
- Checked: new unit tests and a real MainWindow offscreen. Not checked: real mouse throws, 150 %, two monitors, a real full-screen app, long runs.

## 2026-12-11 — The eye's moments (`fairy/eye_acts.py`, `eye_motion.py`)
- The eye (Island and main window) now dozes off 20 s before the set time of no input (default 5 min), sleeps with the lid nearly shut, wakes with a small pop when anything is touched, glitches (red/cyan split copies of the same ring, under 0.5 s, at most 3 flashes a second) on an error, sways gently while music plays, and squashes when it lands. All from the existing art; off when motion is off or Eco. Settings: "eye_acts" and "eye_sleep_minutes" (1-30).
- Checked: new unit tests, offscreen pictures, and 0.1 ms (rest) / 0.5-0.7 ms (moment) per frame offscreen. Not checked: the real screen, 150 %, several monitors, a long run.

## 2026-12-07 — Play a song or clip by name (`fairy/play_media.py`)
- "เปิดเพลง …", "เล่นคลิป …", "play the song …" now find the first YouTube result and open that video in the default browser, which starts it. No screen control, no API key; the name goes to YouTube as a search would. Offline mode and the launch permission apply as for websites. If no video can be read, the search page is opened and Fairy says so. Spotify requests are left to the existing path.
- Checked: unit tests, the control/routing tests (166) and desktop evals; live search returned the expected video for one English and one Thai song. Not checked: autoplay in the user's browser, ads, the phone page (still only apps and named sites).

## 2026-12-07 — Starts on a fresh PC (`pyproject.toml`)
- Cause: `pip install -e .` failed on any machine without a ready `.venv` ("Multiple top-level packages discovered: fairy, plugins": the Minecraft bot's `plugins/` folder is JavaScript, but setuptools tried to package it), so `Start Fairy.cmd` stopped at "ติดตั้งส่วนประกอบไม่สำเร็จ". Now `[tool.setuptools.packages.find] include = ["fairy*"]`.
- Checked: a clean Python 3.12 venv with only the core packages installs, imports every `fairy` module (only the optional `pptx` is missing), builds the full window and passes the island/music tests; `start_fairy.ps1 -Check` on a fresh copy of the folder (no `.venv`) ends with "Fairy AI environment OK". Not checked: a machine with no Python at all (the WinGet branch), Python 3.13/3.14, offline installs, other Windows versions.

## 2026-12-06 — Volume and seeking in the music box (`music_card.py`, `island_music.py`, `media_session.py`)

- Volume: a row of − / speaker / + under the lyrics; − and + send three Windows volume keys (about 6 %), the speaker is mute. It changes the system volume, not one app's (per-app volume needs the optional `pycaw`).
- Seeking: click or drag anywhere on the progress line to jump there (the time follows the pointer while dragging); click the elapsed time to type an exact place ("1:30", "90", "1m30", "1:02:03"). It asks the player through Windows' media session (`try_change_playback_position_async`); the box shows the new place at once and the real position is read back within 0.5 s. Checked on this PC that a Chrome media session accepts a seek; a seek to the same place returned success. Not heard with a real Spotify or YouTube jump.
- Card height 150 → 172 for the new row.

## 2026-12-06 — Window drag: quicker to follow
- Felt sluggish: spring stiffness 170 → 420 (damping 38, still a hint of overshoot) and the aim point follows at 60/s, so the picture trails the pointer by roughly 40 ms instead of ~150 ms; smooth pixmap scaling is only used while it is stretched.

## 2026-12-06 — Window drag: sub-pixel motion, no flash
- The ghost's picture is drawn shifted by the fractional pixel, so slow movement is no longer 1 px steps; it is painted before the real window is hidden and the real window is shown before the ghost is hidden, so the swap cannot flash.

## 2026-12-06 — Window drag: no jolt on a sudden turn
- The jolt came from the spring chasing the raw pointer (stepwise mouse reports) and a hard 240 px clamp. The spring now chases a smoothed aim point (26/s), the clamp is gone, and the stretch is drawn from a smoothed motion (12/s), so reversing direction is a curve and the shape fades through zero instead of flipping.

## 2026-12-06 — Smoother window drag, slider folds away
- Window drag: the spring now runs on the real elapsed time in ≤8 ms steps at ~120 Hz, the picture is taken when the button goes down (no stall at the first move), the stretch is eased, and damping was raised (DAMP 23, stretch ≤ 8 %).
- The volume slider sits at the bottom left, 40 px; it is only the speaker icon until the pointer comes near, and folds back about 2 s after last use.

## 2026-12-06 — Music volume slider per player
- The music box volume is now a slider (press or drag; speaker icon mutes/restores) that sets the volume of the playing app only (Spotify, the browser playing YouTube) through its Windows audio session (`sysfast.set_app_volume/get_app_volume`, pycaw), not the whole PC. The slider reads the player's real level every ~1.5 s.

## 2026-12-06 — Liquid window drag, take 2: a stretching ghost
- A rigid window that only trailed did not look liquid. While the title bar is dragged the window is now swapped for a click-through picture of itself that trails on the spring and stretches (up to 10 %) along its motion, thinning across it, and wobbles back when let go; the real window waits unseen under the pointer and reappears when it settles. The content is frozen during the drag. The music-box volume slider was also shortened (104 px).

## 2026-12-06 — Liquid window drag (first version) (`fairy/liquid_drag.py`, `widgets.py`, `settings.py`)

- Dragging the Fairy window (and dialogs) by its title bar now follows the pointer on a soft under-damped spring (retuned 520/34 → 170/15 after it was too subtle to see, with a 240 px lag cap): it clearly trails a hard drag, swings past and wobbles back. Setting "liquid_window" (default on) turns it off.
- It is not used on a maximized/full-screen window or with animation off (those keep the system move). Cost: Windows' edge snapping (half/quarter screen) does not happen while it is on; the title bar is kept below the top of the screen.
- The Dynamic Island already had its own stretch-and-wobble pull and the music box got a stretching one; the small camera box is not draggable, so it was left alone.

## 2026-12-06 — Better lyric timing; liquid drag of the music box (`music_card.py`, `island_music.py`, `media_session.py`)

- Timing: words of a line were spread at 0.3 s a character, far slower than singing, so the last words arrived after the next line began. Now about 0.085 s a character (+0.5 s), never beyond 85 % of the gap to the next line. The Windows position is read every 0.5 s (was 1 s). Scroll the wheel over the box to move the lyrics 0.05 s a notch earlier (up) or later (down); it says the value for a moment and remembers it (same value as the Settings slider).
- Liquid drag: while the box is dragged it trails the pointer on a soft spring, stretches along its speed (up to 16 %, text too) and thins across, then settles with a small wobble when let go. The window got an 18 px clear margin to stretch into. With animation off it moves directly.
- Honest limit: lyric lines are only as exact as the lyrics file and the position Windows reports; word times inside a line are estimates.

## 2026-12-06 — Smoother, gentler lyric motion and lower cost (`music_card.py`)

- Words now ease in (cubic ease-out, no overshoot, only a 4 % swell; rise 4 px, scale 0.88 → 1, fade in over 0.18 s) with a softer, single-stroke glow that settles in 0.9 s; the old line lifts 7 px and fades in 0.2 s.
- Cost: the lyric layout (fit, word paths) is cached per line instead of rebuilt each frame, one glow stroke instead of three, and a 16 ms timer repaints only the lyric area while a word is moving; otherwise the card repaints about 4 times a second (progress line). Not measured on the real machine.

## 2026-12-06 — Lyrics pop in word by word (`music_card.py`, `island_music.py`)

- The sentence no longer appears whole: its words spring in one after another (each pops past full size and settles, with a flash of glow), the unsung ones waiting as a faint outline. Thai is cut into words with the existing ICU word breaker.
- Timing is still per line (the lyrics have no word times): the words are spread over the line, weighted by letters, at most ~0.3 s a character (+1 s) and never past the next line. So the order is right, the exact moment of each word is an estimate.

## 2026-12-06 — Lyrics only in the music box; ♪ chip switches the box (`island.py`)

- The island's own status line shows "♪ title — artist" again; lyrics appear only in the music box.
- A ♪ chip in the island's tool strip turns the music box on/off (`music_card`). The box follows whatever Windows reports as playing, so Spotify and a YouTube tab both show it; lyrics are looked up by title/artist, so a non-music video may get no lyrics or a wrong match.

## 2026-12-06 — Music box: sentence pop, fold, drag; no music page inside the island (`music_card.py`, `island.py`, `island_music.py`)

- Lyrics no longer sweep: each new sentence springs in whole (0.72 → a little over 1 → 1 in 0.38 s) with a flash of glow that settles in 0.7 s.
- The box folds to a round ♪ button (the "–" at its top left; click the round button to open it again; remembered as `music_card_mini`).
- Drag the box anywhere (remembered as `music_card_pos`, kept on a screen); double-click it to send it back beside the island.
- Removed from the island itself: the ♪ chip, the music page, the page dots and the swipe/wheel paging. The folded island still shows the lyric being sung. `MusicPage` became the invisible `MusicState`.
- Controlled tests and offscreen snapshots only; not tried with a real mouse, a second monitor or a playing song.

## 2026-12-06 — Music box beside the island with karaoke lyrics (`fairy/music_card.py`, `island_music.py`, `window.py`, `settings.py`)

- When a song starts, a small box springs out (0.42 s, a little overshoot) beside the Dynamic Island: on the right, on the left when the camera box is already there or there is no room, and under the island on a narrow screen. It shows title, artist, previous / play-pause / next, a bigger lyric and the next line dim, and the progress line. It stays 6 s after the music pauses or stops, so a pause does not make it flicker. Setting "music_card" (default on) turns it off.
- Karaoke: the current line is dim and fills with a glowing accent colour from left to right as it is sung, drawn about 30 times a second from the song position. The fill speed is about 0.3 s a character (plus 1 s), never longer than the time to the next line, because the lyrics have no word timings; it is line-accurate, not word-accurate.
- Sync: a new setting "music_lyrics_offset" (−1.5 s … +1.5 s, steps of 0.05 s) moves the lyrics earlier or later, for the player's own delay. Settings are read every 2 s, not on every tick.
- Controlled tests and offscreen snapshots only; not watched with a real playing Spotify, and "exactly in sync" cannot be promised: it depends on the position Windows reports.

## 2026-12-06 — Swipe between pages, lyrics on the folded island, true song position (`island.py`, `island_music.py`, `media_session.py`)

- The "แชท | เพลง" text switch is gone: swipe sideways (drag ≥48 px, mostly horizontal, on the body or the music card; or a sideways touchpad swipe) to turn the page — left for music, right back. Two small page dots remain under the body and can be clicked; the wheel still works.
- The folded island shows the lyric being sung (instead of "title — artist") while music plays; the lyric is found in the background even when the music page was never opened.
- Sync: Windows' timeline position is as of `last_updated_time` (Spotify updates it rarely), so the time since is now added; before, lyrics ran behind by the whole gap. Polling is every second now. Checked against a real (paused) Spotify reading only: position and length are read; a playing song's sync is not yet watched live.

## 2026-12-06 — Easier way to the music page; prettier lyrics (`island.py`, `island_music.py`)

- A big "แชท | เพลง" switch (two 64×20 halves, 6 px of extra grab room) sits under the body of the open island, and the mouse wheel over the island also turns the page. The small ♪ chip is still there.
- Lyrics fade in (0.28 s) one line at a time with the next line small and dim under it; "no lyrics found" is said when the service has none. Page is 12 px taller (104).
- Controlled tests and an offscreen snapshot only; not tried with a real mouse, Spotify or LRCLIB.

## 2026-12-06 — Island closes by itself; stop bubble can be pressed; lyrics on by default (`island.py`, `island_music.py`)

- Collapse: the island used to stay open when a leave event was missed or an empty prompt kept the focus. Now a timer keeps checking while it is open (re-armed every 0.38 s), and an empty focused prompt keeps it open only 6 s after the pointer was last on it; a half-written message, a question or an attention notice still keep it open.
- Stop bubble: while Fairy works (not "thinking" only) hovering opened the island, which hid the bubble under the pointer. The pointer on or next to the bubble (`over_bud`) no longer opens it, and aiming at it cancels a pending hover-open.
- Lyrics: the "music_lyrics" setting now defaults to on, as the user asked (it still sends title, artist and length to LRCLIB; off in Settings).
- Music page: soft card, filled round play button, a little larger lyric line.
- Controlled tests only (`tests/test_island_music.py`); not tried with a real mouse on the real desktop.

## 2026-12-06 — Music page in the Dynamic Island (`fairy/island_music.py`, `island.py`, `media_session.py`)

- A ♪ chip in the Island's tool strip (shown while "music on the island" is on) turns to a second page: title, artist · app, previous / play-pause / next (the Windows media keys), a thin progress line with both times, and one small lyric line. It closes back to the first page with the island.
- `Track` now carries the position and length from Windows' media session (not part of equality, so no extra island updates).
- Synced lyrics come only from LRCLIB and only when the new Settings toggle "music_lyrics" is on (default off): it sends the title, artist and length online. Off, the page says so instead of asking.
- Controlled tests only (`tests/test_island_music.py`): lyric timing, page switch, keys, lyrics not requested unless allowed; offscreen snapshot checked. Not tried with real Spotify/YouTube playback or the LRCLIB service.

## 2026-12-06 — Island distance from the top edge (`island.py`, `settings.py`)

- Settings → Fairy Island → "ระยะห่างจากขอบบนจอ": a 0–48 px slider (default 8, what it always was; saved as `island_gap`). At 0 the island is flush with the top
  of the usable screen area with square top corners, so it grows out of the edge; pressing or stretching it changes its height only, and dragging it down makes
  it a floating capsule again. The camera chip's fallback position follows the same gap.
- Measured from the top of the *usable* area, so a taskbar docked at the top keeps the island below it. Not tried on the real desktop with a top taskbar, two
  monitors or 150 % scaling; offscreen render at 100 % only.

## 2026-12-06 — Rounded main window (`window.py`, `material.py`)

- The big window (frameless and translucent, but painted as a plain rectangle) now has 26 px rounded corners, a thin glass edge (lit cyan top left → violet
  bottom right) and a faint inner highlight along the top. Square again when maximised or full screen.
- Found on this PC (Windows build 26300) that the Windows acrylic backdrop used by Premium quality fills the whole rectangle and shows square grey corners behind
  any rounded shape (also with the DWM corner preference, which rounds only ~8 px). So acrylic is now applied only while maximised or full screen; otherwise the
  window's own painted glass is used. Checked on the real desktop with a real `MainWindow` in Premium: corners clean and round. Premium therefore loses the
  blurred-desktop look in a normal window; maximise to get it.
- Not checked: 150 % scaling, two monitors, dragging between monitors of different scale, the corner grip and edge resizing by hand.

## 2026-12-06 — Pixel-hologram shimmer on the Dynamic Island (`fairy/island_pixels.py`, `island.py`)

- While Fairy works, the island's header shows lit pixels that are brightest at the capsule's ends and calm in the middle (where the words are), twinkle
  slowly, and are swept by one soft light every ~4 s; a short glitch every 7 s. Under the pointer a softer version (40 %) shows; an open island (reading a reply)
  steps back to 35 %. Idle: nothing. It rises and fades over about a third of a second. Only the header strip is drawn (a few hundred small squares a frame, 33 ms
  timer, running only while the island is visible).
- Settings → Fairy Island → "เอฟเฟกต์โฮโลแกรมพิกเซล": off / light / medium (default) / full; also off in Eco quality and with motion off.
- The eye artwork, text and spring interaction are untouched (the shimmer is under the child widgets).
- Fixed in the hologram view: hand points of two numbers crashed every frame (`errors.log`), and the camera that was only "opening" was refused.
- Screen control: after the model times out on a picture, the rest of the job uses the UI tree only (it used to resend the picture three times and give up).
- Checked offscreen at 100 % (idle / working / hover); not at 150 %, two monitors, or on the real desktop.

## 2026-12-06 — Hologram smoother (`fairy/camera/holo.py`)

- Profiled at 1920×1080: 46 ms/frame, 33 ms of it the scan lines redrawn every frame. Scan lines and vignette are now one cached picture (rebuilt only on resize);
  a 33 ms timer eases cards, hand lines and the pinch point toward the newest camera result instead of jumping at camera rate. Now 9.2 ms/frame (offscreen render,
  controlled). With motion off nothing glides. Not tried with a real webcam/hand.

## 2026-12-06 — Hologram phase 1: real program windows as floating cards (`fairy/camera/holo_windows.py`, `holo.py`)

- "ดึง Chrome ขึ้นโฮโลแกรม" / "float Chrome in hologram" / key W (next window on top): a picture of that window floats as a card (refreshed every 1.5 s in a
  thread per card; pictures stay in memory). Move it by pinch or mouse; two pinching hands carry it by their middle and scale it by their spread (0.4x–2.5x), wheel or +/-
  also scale; a cross on the card (tap) or Delete/X closes it; a closed or minimised window leaves a "gone" card that disappears after 4 s. At most 4 cards.
- A short pinch or click that did not travel (under 0.4 s, 14 px) on the picture presses the named button under it in the real program through UI Automation
  `Invoke`/`Select`/`Toggle`: no real mouse. Controls whose name looks risky or secret (delete, pay, password …) are never pressed ("do it yourself" note).
  Fairy's own windows, secret-looking titles and password boxes are never taken. Asks once (`holo_windows_on`).
- Tests: `tests/test_holo_windows.py` (taps vs carries, point mapping, finding windows, pressing with fake controls, consent, scale clamp, gone cards, 4-card limit,
  a late picture after closing). Live smoke on this PC: picture of a real window taken (1920x1080), a minimised one reported as no picture, a real Explorer tree read (7 controls, 5 named); nothing was pressed.

## 2026-12-06 — Hologram mode (`fairy/camera/holo.py`)

- "เปิดโหมดโฮโลแกรม" / "hologram mode" / a "โฮโลแกรม" button on the camera page: the camera picture full screen with a cyan projection tint, scan lines and
  vignette, Fairy's eye in slowly turning rings, glowing hands, Thai tags with brackets on what the object layer sees steadily, and four floating cards (time, this PC,
  Fairy's mood, what the camera sees). A pinch of the real hand (thumb and index) takes the card under it, carries it and drops it on release; the mouse moves
  cards too. The hand only moves cards inside this window: it never touches the real mouse or other programs. Esc closes. Motion off = no scan sweep or turning rings.
- The camera is opened through its own question and log; hands and objects layers are switched on only when their models are there, and the window switches off
  only what it switched on (and closes the camera only if it opened it). Nothing is saved or sent.
- Tests: `tests/test_holo.py` (grab/carry/drop, bounds and front order, pinch point, words, camera that does not open, live fake camera with a fake pinch).
  `tools/ar_snapshots.py` now also draws the hologram; looked at it at 100 %.

## 2026-12-06 — Hand magnet (`fairy/camera/magnet.py`, hooked into `handservice.py`)

- Hand control (cursor, pinch click, drag, scroll, stop key, HUD) already existed. New: while it runs, the cursor can settle on the nearest button, icon or
  list row of the top window (UI Automation names and places, refreshed every 2 s off the UI thread; no password boxes, no Fairy windows, nothing saved
  or sent). The smallest control under the hand wins, a held control is not dropped by tremor (hysteresis), wide rows are only aligned in height, scroll and
  zoom are not moved. It only moves the cursor and never clicks. Off by default; "เปิดแม่เหล็กมือ" / "ปิดแม่เหล็กมือ" (preference `hand_magnet`).
- Tests: `tests/test_magnet.py` (pure snapping, unit conversion, the app switch and the action hook). Dragging files was left out on purpose.

## 2026-12-06 — AR: pointing on the screen and an AR window over the camera (`fairy/ar_screen.py`, `fairy/camera/ar_view.py`)

- "ชี้ปุ่มบันทึก" / "point to Save" / "หา X บนจอ": Fairy finds the control by name in the top window of another program through UI Automation
  (OCR of the screen when no control has that name), and draws a glowing ring with a label over it. The overlay ignores mouse and keys, goes away
  after 10 s, on "เลิกชี้" or on the next command, and does not pulse when motion is off. Weak matches are not drawn ("not found" is said instead).
  Password boxes, Fairy's own windows and windows whose title looks secret are never read. Nothing is saved, sent or given to a model.
  Off until the user says yes once (`ar_screen_on`); "ปิดการชี้หน้าจอ" turns it off. Physical pixels are converted for scaled monitors.
- "ชี้แก้วในกล้อง" / "เปิดมุมมอง AR" / a button on the camera page: an AR window over the live camera with Thai labels on what the object layer sees
  steadily, Fairy's eye on a line to the thing pointed at, a caption, and a "what do you see?" button when the local vision model is on. The camera is
  opened through its own permission question and audit log; the object layer is switched back off and the camera closed when the window closes (only if it
  opened them). "ชี้แจง/ชี้แนะ/ชี้นำ" are not commands.
- Tests: `tests/test_ar_screen.py`, `tests/test_ar_app.py`, `tests/test_ar_view.py` (fakes only). `tools/ar_snapshots.py` draws both views with made-up
  data; looked at dark/light at 100 % and 150 %.

## 2026-12-06 — The feelings and habits window, redrawn (`fairy/mind_ui.py`, `tools/mind_snapshots.py`)

- `tools/mind_snapshots.py` draws the window with made-up feelings (dark and light, 100 % / 150 %, and with the feelings off).
- Found by looking: one long flat list of bars with no values, long check box text running off the side with a sideways scroll bar, a
  white unthemed check box, and the cut-off bottom.
- Now: a top card with a glowing ball in the mood's colour, the mood in large type and a line on what it means, then cards for feelings,
  wishes (with the switch for her own messages), nature, recent reasons and app habits; every bar shows its percent; switch texts wrap and
  clicking the text toggles; with the feelings off the bars are dimmed with a dash and the own-messages switch is disabled; the two
  throw-away buttons sit together at the end.

## 2026-12-06 — A fuller simulated mind: nature, wishes, tone, memory care

- `fairy/mind.py`: four slow **traits** (warmth, playfulness, curiosity, directness: start at 0.5, move at most 0.0005 per message, stay between
  0.2 and 0.8) and three **wishes** (company, curiosity, putting a failed job right). Warmth scales how much kind words cheer her, playfulness
  how often she jokes in ordinary talk. Company grows 0.1 per hour away (never makes her sad); curiosity and the wish to help fade with a
  6-hour half-life. Old `mind.json` files without these load fine.
- `fairy/mind_style.py`: a short **tone note** for the model from closeness (stranger / familiar / close), a sleepy or focused mood and a
  direct nature; only tone and length, facts must stay complete. The voice speaks a little slower when sleepy and quicker when cheerful.
- **Her own short messages** from a wish (Settings of the Mind page, **off by default**): at most one per 4 hours, never while you type,
  answer a question, are away, in a full-screen app, or within 10 minutes of your last message. Shown as an Island notice.
- `fairy/memory_care.py`: memory **strength** (importance, recency, use) dims weak memories in the brain picture; the chat command
  "จัดระเบียบความจำ" finds repeats and deletes the weaker of each pair **only after a yes**.
- The Mind page shows the three wishes and four traits and has the switch for her own messages. The plan is in
  `docs/superpowers/plans/2026-12-06-synthetic-mind.md`.
- This is a simulation of behaviour, not feeling; nothing here changes an answer's facts, a permission, or whether she helps.
- Tests: `tests/test_mind.py` (+9), `tests/test_mind_style.py` (12), `tests/test_mind_app.py` (+8). Controlled tests only; not judged by a
  person over days of real use, and the voice pace hook is one line in `voice_ui.py` (a file the other session also changes).

## 2026-12-06 — The Code agent plans, checks its work, and replans (`fairy/coder.py`)

- The agent keeps its own checklist (`plan`) and shows "Plan: 1/4 done. Next: ..." after every step, so the plan survives the dropped
  old messages. A first edit with no plan after two steps of looking around is held back once ("send your plan first").
- "done" is sent back (at most twice) when files were changed but no test/check ran since, or when the last command failed. The closing
  report still comes from the record, not from the model.
- Two failing runs in a row tell the model to stop editing, reread the test and the code, and send a revised plan.
- The prompt now spells out explore → plan → one step at a time → verify → finish.
- New `python -m fairy.evals --planning`: three multi-step made-up cases (bugs that hide each other, a rename across files, a feature over
  three files). Unit tests: `PlanningTests` in `tests/test_coder.py` (7 tests, scripted model); older tests now run a check before "done".
- **Not proven on a real model.** Live runs with NVIDIA `minimaxai/minimax-m3.1-flash` (old code, then new code) were cut short by
  `rate_limit` errors and timeouts, even when run one after another, so the pass counts (old 0/3, new 1/3) mean nothing and were not saved.
  A clean comparison needs another model or a quieter time.

## 2026-12-06 — The Code page, after looking at it drawn (`tools/code_snapshots.py`)

- New `tools/code_snapshots.py` draws the Code page with a made-up project and transcript (empty, edit waiting for a yes, command waiting
  for a yes, running, answer, history) at 100 % / 150 %, dark / light, 1366×768 and 1920×1080.
- Fixed what the pictures showed: the "running" mark ◔ was an empty box on this PC (step marks are now drawn, not typed);
  an applied edit now folds its diff and keeps `+n −m` in the title; the Stop button is clear and red; the key hint is small and muted
  instead of looking like typed text; answer buttons of a question stand out; the empty history message no longer sits under a blank box;
  the diff box and its green/red follow a light theme; on a short window the message box is smaller so the transcript has room.
- Keyboard: while a card waits for a yes, Ctrl+Enter allows and Esc declines (Decline stays the default for Enter).

## 2026-12-06 — Island questions and notices are easier to see and use

- Found by drawing the Island in its states (`tools/ui_snapshots.py` now also draws a question, a long question and a long notice, and
  a question in the main chat): the answer buttons under a question were drawn like dim, disabled chips; long answers were cut mid-letter;
  long notices were cut at about 18 characters and the rest was lost; question buttons in the big chat ran off the edge.
- Now answer buttons have their own clear look (readable text, accent border, hover), a long answer ends in “…” with the full text in the
  tooltip, a notice's full text is the pill's tooltip (and what a screen reader says), the new notices are short, and the chat's
  question buttons wrap onto more lines.

## 2026-12-06 — A quick key and “แปลอันนี้”

- **Quick key (default Ctrl+Alt+Q, Settings can change or turn it off):** grabs the text selected in the front window (through UI
  Automation; never a password box or a secret-looking window) or, if nothing is selected, the clipboard, and opens the chat to say what
  to do. Many apps (browsers, some editors) give no selection to UI Automation: then the clipboard is used.
- **Short commands:** “แปลอันนี้ / สรุปอันนี้ / อธิบายอันนี้ / แก้คำผิดอันนี้” (and English “translate this”) act on that text or on the
  clipboard. Longer or mixed sentences are ordinary chat and are not touched. With nothing to act on, Fairy says so and no model is asked.
- The text stays in memory, is used once, is cut at 4,000 characters (the model is told), and a copy marked private by its app
  (password managers) is never read. An online model asks first, the same way as the window-context feature.

## 2026-12-06 — Ten AI helpers (all switchable, none sends anything by itself)

- **Screen control:** a task that says `done` while the text it claims is not on screen is pushed back once; a plan can be shown first
  (Settings: *plan before long screen tasks*, off by default); the window title and selected text can be added to "what is this?"
  (Settings, off by default, asks before going to a cloud model); a finished screen task can be saved by words ("บันทึกขั้นตอนเป็น ชื่อ"),
  listed ("ดูขั้นตอนที่บันทึก"), deleted and repeated ("ทำขั้นตอน ชื่อ") after a confirmation card. Only steps that name their app or
  button are kept; a step aimed by element number or screen position, a password-like text, or a risky button name stops the save.
  A replay says how many steps ran and never claims the goal was reached.
- **Reminders and jobs by words** ("เตือนฉันทุกเช้า 8 โมง ให้กินยา", "ตั้งเวลา …"): stored in SQLite, each runs at most once however long Fairy
  was closed; a scheduled question may only answer or search, never control the PC. "ดูเตือนทั้งหมด" / "ลบเตือนทั้งหมด" (no way to delete one yet).
- **Memory use:** a small line under a reply shows which saved memories it used.
- **Drafts:** "ร่างอีเมล …" gives a card with Copy / Open in mail program / Edit. There is no send button. A strange recipient or a link the
  user did not mention is flagged.
- **Folder search:** "จัดดัชนีโฟลเดอร์ <path>", "ค้นไฟล์ <คำ>", "ลืมดัชนีโฟลเดอร์": an SQLite FTS5 trigram index of text files (works for Thai),
  in its own file; stays on this PC; matching words, not meaning.
- **Stronger model chip:** under a weak reply from a local model (empty, refusal, "not sure", timeout, cut off) one button offers a cloud
  model that already has a stored key. It never switches by itself and the ordinary cloud consent dialog still asks.
- **Inline sources (off by default):** Settings *numbered source links*; the old clean answer is unchanged when it is off.

## 2026-12-06 — Chats name themselves

- After the first reply of a new chat Fairy asks the model for a 2–6 word title in the user's language (like ChatGPT and Gemini) and
  puts it in the history list. Until then, and if the model is slow, fails or the turn was local-only, the first question stays as the
  name. A chat that was already renamed is never changed. It uses the same model and provider as the chat, so nothing new is sent
  anywhere; it costs one short extra request. The preference `auto_title` = `0` turns it off (no Settings switch yet).

## 2026-12-06 — The Island's bars move while Fairy reads aloud

- Before, the four level bars showed only while the microphone listened. They now also move while Fairy speaks. The speech engine
  reports no level, so this is a calm drawn wave, not a measurement (the code and the test say so). The bars are not shown while a task runs.

## 2026-12-05 — A real-computer benchmark for screen control

- `python -m fairy.control_bench --provider NVIDIA --model <model> --cloud --repeat 3` runs six real tasks (Notepad, Calculator,
  File Explorer, and a Calculator-to-Notepad job) and checks each result in the window itself, not from the model's own claim.
  It writes the pass rate and times to `%LOCALAPPDATA%\Fairy AI\evals\control-*.json`.
- First live baseline with the NVIDIA model: 3 of 6. Fixes: the fast screen reading now includes readable text (a calculator display),
  several controls can be pressed by exact name instead of shifting ids, the prompt tells the model to clear a calculator and check
  the display before finishing, and a first-screen `done` on a multi-part goal is doubted once. After that: 11 of 12 runs.

## 2026-12-05 — A sentence with several steps is no longer one search

- “เปิด Chrome ค้นหา … แล้วเปิด Notepad พิมพ์ …” used to be read as one Google search for the whole sentence (and “เปิด Notepad
  พิมพ์ … แล้วบันทึก” as text to type, including “แล้วบันทึก”). If later steps follow, the sentence now goes to the screen-control agent.

## 2026-12-05 — Several keys in one step, and no wasted scans

- The model can press several controls of one screen in a single step (`{"do":"click","ids":[3,4,5]}`, up to 8): Calculator
  “125 × 8 =” is one model call instead of six. It stops at the first control that cannot be pressed without the mouse.
- A window that cannot be read through UI Automation within 0.8 s (a big web page) goes straight to Windows-MCP for the next minute.

## 2026-12-05 — Local engine tuned for a 4 GB card

- llama-server now starts with flash attention (`-fa on`), a q8_0 key/value cache and `--cache-reuse 256`; a failed start gets one
  plain retry on the same card before the CPU. Settings → Advanced has the two new options.
- Default context: saving 6144, balanced 8192 (was 12288), fast unchanged.
- Requests to Fairy's own model send `cache_prompt` and a temperature/top_p by kind: code, screen control and routing 0.15/0.85,
  web and files 0.25/0.90, everything else 0.65/0.95.

## 2026-12-05 — Faster screen reading through UI Automation

- Fairy reads the front window straight through UI Automation (about 0.15 s against 0.48 s for the Windows-MCP snapshot) and
  falls back to Windows-MCP when nothing is readable, the window is elevated, or a display limit is set.

## 2026-12-05 — Media commands without the AI, and step timing

- “เพลงถัดไป”, “เพลงก่อนหน้า”, “หยุดเพลง/เล่นต่อ”, “ปิดเสียง”, “เบาลง”, “เพิ่มเสียงขึ้น” are sent as Windows media keys (about 4 ms, no model).
  Add the app to reach one player: “เพลงถัดไปใน Spotify”, “เล่นต่อใน Spotify” (needs the `music` extra).
- The control log now records how long the model took and how long reading the screen took at every step.
- Fixed: a real button has no `GetSelectionItemPattern`, which made every UI Automation click fall back to the mouse.

## 2026-12-05 — Screen control: internal first, mouse as fallback

- Fairy now presses buttons, picks tabs/list items, flips switches and fills text boxes through Windows UI Automation
  (Invoke, SelectionItem, Toggle, Value) when the control accepts it. Thai text goes in with one `SetValue`. Games,
  canvases, password boxes and anything that does not accept a pattern still use the mouse and keyboard as before.
- `click_and_type` is accepted as one action (click or fill the box, then Enter).
- The screen is re-read every 0.05 s after an action instead of waiting for a fixed pause.
- New quick commands that skip the screen entirely: “ลดเสียง Chrome เหลือ 20%” (per-app volume) and “ไฟล์ที่เลือกอยู่ที่ไหน”
  (path of the file selected in File Explorer). Optional extra: `pip install -e .[control]`. `FAIRY_UIA=0` turns the internal path off.

## 2026-11-30 — Faster Whisper, and no more silent misses

- Qwen3-ASR, if placed in `%LOCALAPPDATA%\Fairy AIsrssets`, is found and used.
- Speech to text with Whisper is about three times faster on this computer and reads more short phrases.
- When a phrase is too quiet or cannot be read, Fairy says so instead of just listening again.

## 2026-11-30 — Fewer remarks about electricity

- Fairy's instructions no longer ask her to talk about her power use or tease about waste, which a small model repeated
  often. Her own electricity jokes now appear only when the user brings up power.

## 2026-11-30 — No talk about answering briefly

- The personality instructions now say to follow length and style settings without mentioning them (no "I will try
  to keep it short"). Checked by unit tests only; not yet tried with a model.

## 2026-11-29 — Short answers to small talk

- Greetings, thanks and other small talk are answered briefly: past about 200 characters the answer ends at the next
  sentence. With the “short” length setting, other short questions end near 500. Requests to explain, write or list
  are never cut, and the “detailed” setting switches this off.

## 2026-11-29 — Attached pictures are visible

- On the PC and on the phone page, attached pictures show as small pictures on the chips and under the sent message
  (kept only while the app or page is open; never saved in the database).

## 2026-11-29 — Files from the phone; the PC's phone window fits the screen

- An allowed phone can attach up to five files or pictures (20 MB each) to be summarised or looked at.
- The PC's phone window shows the QR code and the code side by side without scrolling on a laptop screen.

## 2026-11-29 — Encrypted phone connection and full control

- With the `cryptography` package the phone connection is HTTPS with this PC's own certificate; its fingerprint is
  shown on the PC. Without it the connection stays plain and control is not offered.
- A device ticked “Control the PC” runs each message as if typed on the PC, answers Fairy's yes/no questions and can
  look at the screen. The permission ends when Fairy closes; the connection closes after 30 idle minutes.

## 2026-11-29 — Phone tools and a home-screen web app

- A device the user ticks on the PC (until Fairy closes) may use memories, web search and open apps or known websites.
  Screen control, closing apps, camera, files and code stay on the PC.
- The phone page can be added to the home screen with Fairy's icon.

## 2026-11-29 — Chat with Fairy from a phone at home

- A web page for a phone on the home network, off until switched on (settings → Phone), paired with a six-digit code.
- The window shows a QR code that opens the page and pairs in one scan (drawn with the installed OpenCV).
- Chat only: no commands, screen control, camera or files, and no memories in the answers. Off again when Fairy closes.

## 2026-11-29 — Simulated feelings and learned habits

- Fairy has rule-based moods (energy, cheer, familiarity, focus) shown by her eye, her own lines and a page where they
  can be switched off or reset. They never turn against the user.
- She counts which apps are opened at which hour and, after three days, asks whether to open one. Nothing opens
  without a yes; two refusals stop that offer; habits can be listed and deleted.

## 2026-11-29 — Fairy asks about a mistyped command

- A near-miss such as “เปิดดครม” or “ปิตโครม” is asked back (“หมายถึง … ใช่ไหม”). Yes does it and remembers the
  words (listed on the memory page); no does nothing.
- Chart and slide requests with a missing letter are understood.

## 2026-11-29 — Asking to close something no longer opens it

- Spelling help read “ปิด …” (close) as a mistyped “เปิด …” (open) and opened the app, website or camera instead.

## 2026-11-29 — Second audit fixes

- The drop-down lists in the local model window open without an error.
- A resumed screen task keeps questions and steps (which can quote the screen) as context, not as its goal.
- The earlier-chat note holds only what the user typed, without Fairy's replies or attached file text.
- Starting Fairy again while it runs brings its chat back instead of only saying it is open.

## 2026-11-29 — Screen tasks carry on through yes/no questions; earlier chats can be referred to

- A screen task may ask several times (up to six); “no” looks for another choice, “cancel” or “stop” ends it.
- At the step limit Fairy asks whether to go on. It is told to confirm a choice such as a song first.
- “What did we talk about last time?” brings the end of the previous chat to a model on this PC.

## 2026-11-29 — Screen control waits less after each click and key

- Windows-MCP's fixed pause after a click, key combination or scroll notch is 0.2 s instead of 0.5 s.
- The control log records how long each screen read and input took.

## 2026-11-29 — Charts appear even when the model answers in words

- When a chart is asked for and the answer has none, Fairy draws it from the numbers in the question, or from a
  table or list in the answer (marked unchecked). Numbers that are not clearly data make no chart.

## 2026-11-29 — The cross hides the chat and keeps Fairy running

- The big window's cross now hides it; Fairy Island and a tray icon stay. Quit from the tray icon's menu.

## 2026-11-29 — Fixes from a full audit

- “Why is it slow?” works in the app again; it failed on every press.
- Coding mode asks before a check that writes files, reads outside the project or shows a secret file, and a
  read-only session asks before running tests.
- Fairy copies its database once a day (seven copies kept) and records unhandled errors, without chat text.
- Closing the window stops background requests first.
- `tools/run_tests.py` runs the tests one module at a time; `constraints.txt` locks library versions.

## 2026-11-29 — Web search finds results again when Fairy remembers things

- A remembered fact (or another hint) added beside a question for the model was also sent to the web search, which
  then found nothing and said it could not verify. The search now uses only the user's words.

## 2026-11-29 — Better slides from a small model

- A lost model reply is asked again; a slide that still fails keeps its title and the rest are written.
- Number cards need real numbers; a short outline is asked for its missing slides; a chart's conclusion is worked out
  from its data; Wikipedia search now gives text for every article found and puts list pages last.

## 2026-11-29 — What Fairy did, with undo

- The activity window opens a 30-day history of screen actions, memories Fairy added and files it changed. Memories
  and file changes can be undone unless edited since; clicks and typing elsewhere cannot. Recording can be switched
  off. The idea comes from Capri Desktop's timeline; the code is Fairy's own.

## 2026-11-29 — “Why is it slow?”

- A button in the local model window's settings reads this PC and the engine and lists likely causes with what to do.
  The idea comes from Capri Desktop's resource check; the code is Fairy's own.

## 2026-11-29 — Fairy's own lines after casual answers

- After an ordinary Thai chat answer Fairy adds a line of its own, chosen by topic, because small local models seldom
  play the character. Never for serious, code, screen-control, web or file answers. Edit the lines in
  `character_lines.json` beside Fairy's data; “อารมณ์ขัน” off or light turns them off or down.

## 2026-11-29 — A livelier eye, and Fairy's character

- The eye breathes, glances and blinks at uneven times, its layers move with depth, and listening, thinking, working
  and speaking each look different. Eyelids close over the rings. Eco and reduced motion stay still.
- Replies carry Fairy's character: calm system-report tone, deadpan pride and light teasing; serious moments stay
  plain, and “อารมณ์ขัน: ปิด” turns it off.

## 2026-11-29 — The Island stays small beside the big chat

- With the Fairy window in view, a spoken request and its answer appear there only. With the window hidden,
  minimised or covered, or for a question typed in the Island, the Island opens as before.

## 2026-11-29 — Calling the name in different voices

- The name now wakes Fairy when both listeners think they nearly heard it, and teaching your voice also covers
  higher-pitched calls. Teach the name again to get the second part.

## 2026-11-29 — Fairy can run a local model itself

- New provider “Fairy”: it downloads llama.cpp and a recommended model after you confirm, with resume and checksums.
- Use GGUF files or a whole folder you already have, choose where downloads go, and pick a performance mode or set
  the device, layers, context and threads. LM Studio, Ollama and online providers work as before.
- Search Hugging Face and install a model, manage installed models, preload and keep-loaded time, and update or
  roll back the engine.
- Fixed with a local model: short checks no longer cancel a model that is loading; a chat too long for the context
  says so.
- The local model window is now one window with three tabs and larger buttons.
- Tried live: the pinned engine with the user's own Gemma files. Not yet: the recommended download, installing a
  searched model, updating the engine.

## 2026-11-29 — Talking during work, and following the conversation

- With the wake word on, say the name while Fairy works, then “หยุด”, “ถึงไหนแล้ว”, “พักก่อน” or “ทำต่อ”.
- The chat model can follow on from screen commands and game orders. An online model gets your words only, not results.

## 2026-11-29 — Many things in one order, and asking what was meant

- One order may hold up to 10 steps, with or without joining words (“ตัดต้นไม้ ทำดาบไม้ ตามมา”).
- A near miss (“เอาดิลมาให้ฉัน”, “ทำดาปเหล็ก”) and a model's reading that would dig, make or hand over something are
  asked about first; answer “ใช่”, “ไม่” or a number within two minutes. Walking, stopping and looking are done at
  once. When nothing is understood the bot asks what was meant.

## 2026-11-29 — Ordering without “เกม”, and orders that were refused

- While the bot is in the game, a chat, Island or voice message that Fairy knows by heart goes to the bot with no
  “เกม” in front. A switch on the Minecraft page turns this off. Other messages, and answers to a question Fairy is
  waiting on, stay ordinary chat. “เกม”/“mc” still work, also for sentences only the model can read.
- Now understood: “ไปตัดต้นไม้”, “โค่นต้นไม้”, “หาไม้”, “ไปเอาไม้มา”, counts in “ต้น”, “ตัดต้นไม้มาให้ฉัน” (cut, then
  hand over), more ways to say follow, come, stop and status, polite words at either end, “ไม้ไผ่”, and speech
  typed out with spaces between Thai words.
- A hand-over that fails because the item is not held now names the item.

## 2026-11-29 — Faster speech to text, fewer false wake-ups

- Voice finds Qwen3-ASR in a `FAIRY` folder beside this project as well as `D:\FAIRY`, so it no longer falls back to
  the slow Whisper on this computer. The speech engine starts loading when you start talking.
- A repeated sound that is unlike the taught name is no longer learned, and learning by itself stops at 0.6, so
  ordinary talk should not start waking Fairy. A voice already learned too loosely has to be taught again.

## 2026-11-29 — Ordering the bot from Fairy

- "เกม ตามมา" typed in Fairy's chat or on the Island orders the Minecraft bot, and its answers come back there.

## 2026-11-29 — Going to coordinates

- "ไป -526 65 540" walks there. Bamboo can be asked for. "ไปเก็บของ" goes back for what was dropped.

## 2026-11-29 — Pockets, spots and dying

- "มีอะไรในตัว", "ตรงนี้เหมือง", "ไปเหมือง", "กลับบ้าน". The bot says when it dies and goes back for its things.

## 2026-11-29 — Orders are read better

- "ทำขวานเหล็กกับพลั่วหิน", "อยากได้คบไฟสี่อัน", "หาแร่เหล็กแล้วหลอมเป็นแท่ง". When stuck, Fairy says what is wrong.

## 2026-11-29 — Doors and the word "และ"

- "ทำประตูและเอาให้ฉัน" works as two steps. Wooden things are made from whichever wood the bot has.

## 2026-11-29 — Several steps, and help when stuck

- "ทำดาบหินแล้วเอามาให้ฉัน" runs step by step. A stuck Minecraft bot may now look elsewhere before asking you.

## 2026-11-29 — Progress, handing over and chests

- The Minecraft bot says how far a gathering is, hands items to you, looks into chests and takes from them when you ask.

## 2026-11-29 — A taken furnace

- When a furnace has somebody's things in it, the bot leaves it and makes another.

## 2026-11-29 — Any recipe, and the furnace

- Order many items by name, with a count. The bot follows the game's recipes, mines ore and smelts it.

## 2026-11-29 — The Minecraft bot looks after itself

- It eats when hungry, wears better armour it holds, and leaves its work when a monster comes close.

## 2026-11-29 — Climbing to you

- When you are higher up, the Minecraft bot fetches dirt and builds its way to you.

## 2026-11-29 — Small blocks in the way

- The Minecraft bot no longer takes bamboo for a whole block, and may break fences and half slabs away from home.

## 2026-11-29 — The Minecraft bot gets through

- With a home set, the bot digs natural ground and bridges with dirt or stone to reach places, never near home.
- Wood that falls far below is picked up, and logs near the ground are chosen first.

## 2026-11-29 — The Minecraft bot works towards a goal

- "ทำพลั่วหิน", "ทำพลั่วไม้", "ทำโต๊ะคราฟต์": the bot plans from what it holds. "ตรงนี้บ้าน" marks where it must not dig or
  place anything. It stops working when its health is low.

## 2026-11-29 — Minecraft page

- A new page switches the Minecraft plugin on, joins the local server, takes orders in its own chat and has a stop
  button. Off by default.

## 2026-11-29 — Minecraft plugin process

- `python -m fairy.minecraft --owner <name>`: the bot follows, comes, collects logs, reports its state and stops, from
  chat in the game. It replaces the trial script below.

## 2026-11-29 — Minecraft bot trial (not part of the app)

- `plugins/minecraft/spike.js` joins a local server and takes "ตามมา" and "หยุด" from its owner. Following and
  stopping passed one run in game.

## 2026-11-29 — A second set of coding cases

- `python -m fairy.evals --holdout` runs 14 new cases and saves them apart from the standard results.

## 2026-11-28 — Remembering names and likes

- "ช่วยจำชื่อฉันด้วย ฉันชื่อ…" saves the name.
- Fairy learns more of the likes and dislikes mentioned in chat; a small model still misses some.

## 2026-11-28 — Small models judge requests better

- The two one-word questions (is this a screen task? does it need the web?) now have examples.

## 2026-11-28 — Check the tools

- A new window shows which of Fairy's tools can work now and what to do about the ones that cannot.

## 2026-11-28 — Better web search

- More questions about current facts are searched, more sources are read, the relevant part of each page is used,
  newer pages come first, and Deep search answers in more detail.

## 2026-11-28 — Memory that a small model can use

- More ways of saying "remember" work, short facts are learned (and faster), and a local model is reminded of the
  memories that match the question.

## 2026-11-28 — "Continue" remembers the cut-off answer

- Asking Fairy to go on after a stopped, failed or very long answer now sends that answer back to the model.

## 2026-11-28 — Cleaner glass, and a way to turn it off

- Clear and frosted glass no longer look foggy; Settings > appearance also offers solid cards.

## 2026-11-28 — Faster local answers, a thinking-level menu

- Chat with LM Studio no longer thinks first by default (first word in under a second here, instead of about ten).
- Choose the thinking level beside the microphone button.

## 2026-11-28 — Liquid glass prototype (Home and sidebar)

- Glass cards that sink and ripple when pressed, a water drop that moves between sidebar entries, glass chips and
  message box. Fairy Island is a glass drop that wobbles when pressed.
- A choice of clear or frosted glass in Settings, applied to every page, with less colour in the glass.

## 2026-11-28 — "What Fairy is told" page

- A new page shows, as a map of connected boxes, the words and settings Fairy really uses. View only.

## 2026-11-24 — Taught Thai commands and local vocabulary

- Applied taught short commands consistently in chat, Island and voice. Kept app and website aliases scoped to the target, preserving search and typing text.
- Passed relevant taught vocabulary to the local chat model while preserving the original message.
- Shortened the desktop-intent instructions and required one valid classifier label before routing an ambiguous request to screen control.

## 2026-11-24 — Smart home readings and conversation confirmations

- Added opt-in Home Assistant temperature and light-status reads through chat or Island. Store the token in Windows Credential Manager.
- Tied short Thai and English confirmation replies to the preceding question and request in the current chat, including ordinary conversations reopened from history.
- Kept pending desktop and coding actions scoped to the originating chat. A negative reply to a pending confirmation stops that task.

## 2026-11-24 — Project checks and window-scoped voice

- Added a cancellable project dependency check with a PyPI source link and a confirmation before saving the result to project memory.
- Added workspace-specific recall and an editable open-task note. “เช็กอีกที” repeats the preceding check in the same project and chat.
- Scoped spoken screen questions and follow-ups to the selected Windows window, with consent for online models and push-to-talk interruption for active voice requests.
- Prioritized official sources and valid publication dates when ranking candidate web results for verification or recent questions.

## 2026-11-24 — Island tool header layout

- Gave the status and model link their own column beside a grouped tool strip. Hand pause and resume use distinct icons, and the model tooltip shows the full name.
- Kept the microphone press and release working while listening or task activity is drawn in its slot. Tab follows the visible tools and Escape closes the Island.
- Fixed overlapping hit targets and accidental collapse when clicking the padding between tools. The expanded height stays at 112 logical pixels before replies or attachments.

## 2026-11-24 — Live hand diagnostics

- Fairy Vision shows the tracked hand, all four thumb-to-finger gaps, the estimated palm angle, the base pinch thresholds, the most recent gesture action and tracking losses.
- Live inspection and guided practice always use simulated mouse output. Switching to inspection releases a held real button and keeps the saved mouse preference.
- Updated the compact Vision layout so the complete readout fits at 1366×768 with 125% scaling.

## 2026-11-24 — Portable Windows development launcher

- `Start Fairy.cmd` prepares an editable checkout from any writable project location, checks dependencies, and preserves stale environments before rebuilding.
- Added a setup check mode and an optional WinGet prompt when Python is missing.
- Declared the NumPy dependency used during desktop startup and documented moving the project to another PC.

## 2026-11-24 — Adaptive desktop action timing

- Read the UI immediately after successful input and continue when the screen is ready. Recheck unchanged or visibly loading screens before acting again.
- Shortened the AI pointer preview to 65 ms and kept stale click verification when a fresh snapshot shows loading.
- The five scripted synthetic tasks dropped from 6.36 s to 0.93 s. The local Gemma 3 4B run took 7.48 s, with all five tasks passing and zero wrong or repeated inputs.

## 2026-11-24 — Desktop control evaluation and targeted training examples

- Added five repeatable synthetic desktop tasks with scripted and local-model runs, scored from actual fixture state and input.
- Recognize an already active requested tab, resolve unique button-and-row pairs, and avoid duplicate typing or unsolicited Enter for typing-only tasks.
- Added a short demonstration for navigation, search and text workflows.

## 2026-11-24 — Reliable memory recall and local desktop feedback

- Answer supported memory recall questions directly from saved facts, recognize Thai device aliases, and use the previous topic for short follow-ups.
- Pass consent-eligible memory into desktop tasks and keep direct recall replies out of cloud history unless explicitly allowed.
- Save bounded task and outcome counters for local desktop control. New runs reuse the most frequent relevant lessons with task-specific tool guidance.

## 2026-11-23 — Hand control resume, tilted gestures, and faster cursor response

- When palm resume is disabled, pressing the paused Island hand button explicitly resumes control. Pause messages show the available instruction.
- Use the existing model's 3D hand landmarks for finger posture and contact while keeping image coordinates for cursor aim. Hand analysis waits on fresh camera frames and the cursor catches up faster on large moves.

## 2026-11-23 — Hand control across Windows monitors

- Hand movement, clicks, scrolling and dragging span the Windows extended desktop. The HUD follows the cursor using the active monitor's scaling.
- Monitor layout changes pause control and release a held drag. Points between offset monitors snap to a visible screen edge.

## 2026-11-23 — Ring-finger right-click, fist drag, and screen click verification

- Added thumb-to-ring right-click and fist drag as saved choices. Fist drag follows palm displacement from the aimed spot and temporarily reserves the fist gesture for dragging.
- The desktop agent records successful input per visible page and skips repeat clicks on the same target, including when element numbering changes. It can finish on an already visible destination, and refreshes stale named targets before clicking.

## 2026-11-23 — Right-click with a bent middle finger

- Accept thumb-to-middle contact while the middle finger is curled and favor it over incidental index proximity. Keep a held drag in control of the mouse.

## 2026-11-23 — Curled-hand pinches and drag tracking

- Recognize thumb–index contact with a relaxed, curled hand and avoid treating resting fingers as a pinch.
- Keep a drag attached to the initiating hand. A brief apparent release no longer drops it. Confirmed release, prolonged hand loss, and stalled camera results still release the mouse.

## 2026-11-23 — Reliable thumb–index double-click with palm aiming

- Send a matched second pinch to the first click's coordinates. Two-hand zoom requires both index fingers to be pointing and yields to an active pinch or drag.

## 2026-11-23 — Side-palm scrolling and selectable cursor tracking

- Added a side-palm swipe that sends one wheel burst per confirmed vertical swipe and pauses dwell clicking.
- Added a saved choice of five fingertips or the palm center for cursor movement, dwell targeting, dragging, and reach calibration.

## 2026-11-23 — Dwell double-click and steadier scrolling

- Aim and touch thumb to pinky before the dwell countdown finishes to send two Windows clicks at the aimed point. The guided rehearsal includes the gesture.
- Use vertical palm travel for two-finger scrolling with a dead zone tied to steadiness. Lower the middle finger to leave scrolling and restart dwell aiming.

## 2026-11-23 — Dwell click reliability

- Pause two-hand zoom while an alternative click mode is selected, and restore the saved zoom setting when switching back to the original pinch.
- Smooth dwell aim, preserve progress through short detection gaps, and show when hand control is paused or waiting for a new target.

## 2026-11-23 — Four alternative hand gestures for left click

- Added thumb-to-pinky, dwell with a HUD countdown, two-hand aim and pinch, and index curl and release to the camera settings and guided rehearsal.
- Switching gestures pauses mouse control and releases any held button. The two-hand click mode enables two-hand tracking and reserves the second hand for clicking.

## 2026-11-23 — hand drag release

- Release the mouse button immediately when drag is disabled or gesture tracking settings change during a drag. Pause until the user deliberately resumes.

## 2026-11-23 — Steadier hand control, a guided gesture check, cameras from other apps

- The cursor glides smoothly between pictures, ignores tremble, and a pinch made while sweeping across (or right after the
  hand returns) is not a click; the pinch can be set strict, normal or easy; the control area is a little smaller.
- "ทดสอบท่าทางทีละท่า" walks through every gesture with on-screen instructions and saves the result to `hand_trials.jsonl`.
- The camera list includes virtual cameras of other apps (OBS and phone-as-webcam apps); "ไล่หากล้องทุกตัว" finds the
  ones that really work; a network camera address can be used.

## 2026-11-23 — Hand control of the desktop

- New opt-in mode: move the cursor with the index finger, click with a quick thumb-index pinch, double-click with two,
  drag by holding the pinch, right-click with thumb and middle finger, scroll with two fingers, zoom with two hands
  (off by default), pause with a fist and resume with an open palm. The mapping can be changed on the Vision page.
- Safe by design: starts paused, rehearsal (no real mouse) is the default, Ctrl+Alt+H or the Island chip stops it at
  once, held buttons are released on any loss, and it never moves the mouse while Windows-MCP is working.
- A cyan HUD shows the hand skeleton, a fingertip ring, the pinch, clicks, drags and the gesture; the Island shows the
  state and its eye reacts to real gestures.
- Voice/chat: "เปิดโหมดควบคุมด้วยมือ", "ปิดโหมดควบคุมมือ", "เพิ่ม/ลดความไวเมาส์", "หยุดควบคุมหน้าจอ".

## 2026-11-24 — Fairy Island plays: stretch, a watchful eye, drowsiness

- Dragging stretches the island along the drag and it wobbles back.
- The eye looks at dropped files, new notices and the camera when it opens, and squints a little while thinking.
- After 3 minutes of no use the island gets drowsy (half-closed eye, a smaller pill); the pointer or any input wakes it
  with a startled bounce. All of it stops with reduced motion.

## 2026-11-24 — Statistics pages checked; empty model-test tables explain themselves

- The usage page, the hardware and activity dialogs were checked in pictures and needed no change.
- The model-test page shows an explanation instead of a blank table header while there are no results.
- The snapshot tool also draws the usage and model-test pages and the hardware and activity dialogs.

## 2026-11-24 — Code page: a header that fits, real icons

- On a narrow page the mode buttons, files/history switch and session buttons move to a second row instead of being
  cut off.
- The folder, new-session and file-tree marks are drawn icons; the emoji and symbols used before showed as empty boxes.
- With no project chosen the empty file panel is hidden, and the welcome is shown from its top.

## 2026-11-24 — Settings: clearer index, focus, save button and search keys

- The section names are no longer cut (“โมเดลและผู้ให้บริการ”), and only the chosen section is highlighted: the dialog
  opens with the keyboard in the section's first control instead of a focus ring on the index.
- Settings reopen on the section used last time.
- The save button says “บันทึกการตั้งค่า”, since it saves every section.
- Drop-downs fit their column, and the web section explains that the search keys are optional.

## 2026-11-24 — Home page: Fairy's tools to try, a camera card; two sidebar fixes

- “Things to try” now also offers Fairy's tools: today's news (web search), music on YouTube (screen control), explain
  my screen, and counting fingers with the camera. A click fills in the words; nothing is sent until you send it. The
  chips wrap onto a new line on narrow pages instead of running off the edge.
- A camera card shows whether the camera is on, next to the screen-control, web and voice cards; it opens the camera page.
- Fixed (from the sidebar work): in a window under 620 px tall the group titles are hidden, so a folded group could not
  be opened again and its pages were unreachable; now every entry shows while the titles are hidden.
- Fixed: a closed window could still re-arrange its menu while it was being taken apart, which crashed the test run
  (and could have crashed the app on exit); layout work stops once the window is closing.

## 2026-11-24 — Chat page: a reading column, typing dots

- On wide windows the chat's messages and the message box sit in one centred column about 920 px wide (larger with
  larger text), so lines stay easy to read on a 1920-wide screen; narrow windows use the full width, and the home page's
  message box stays full width.
- Until Fairy's first words arrive its reply shows three bouncing dots (still with reduced motion).
- Switching or re-drawing a chat no longer leaves the old messages visible under the new ones for a moment.

## 2026-11-24 — A sidebar that keeps room for the conversations

- The conversation list always has room for four conversations; when the window is short the menu scrolls instead of
  squeezing the list to a sliver.
- Menu groups fold: click a group title (or press Enter on it) to fold or unfold it; the choice is remembered. Until the
  user chooses, a window under 820 px tall starts with “ระบบ” folded, so the conversations show at 1366x768. The page
  that is open keeps its entry visible inside a folded group, and the narrow icon bar always shows every entry.
- Soft fades at the top and bottom of the menu show when there is more to scroll to.

## 2026-11-24 — The camera page fits small screens and large scales

- Below 860 logical pixels of width (for example 1366x768 at 150 %) the Vision page puts the settings under the
  picture and scrolls as a whole, instead of running past the right edge and covering the picture.
- Side by side, the page always fits the window and only the settings column scrolls, so the “เปิดกล้อง” button is
  never below the fold (it was at 1920x1080 at 150 %).
- The vision-model switch has a short label with its explanation as a wrapped note under it (the long label made the
  settings column wider than its room, which cut the camera list and its “ค้นหา” button).
- The snapshot tool also captures the lower part of a stacked Vision page.

## 2026-11-24 — Fairy Island redesign, first pass: state colours, presence dot, completion shine

- The island's rim now takes the colour of what matters: green just after a reply, red after an error, mint while the
  microphone listens without the name, amber while the camera is live (with “กล้องเปิดอยู่” written on the idle pill);
  the colour fades in and out with a spring and has deeper tones in the light theme.
- The collapsed pill shows a small presence dot (with a soft halo in the state's colour) instead of the dash.
- When a reply completes, one soft band of light crosses the pill (not with reduced motion or Eco).
- Fixed: a long status line was cut at the left edge after the pill closed (it is shortened again on every open/close).
- `tools/ui_snapshots.py` also draws the complete, error, listening and camera pills and finishes the sample reply.

## 2026-11-24 — Ready for the UI redesign

- `UI_REDESIGN.md`: what a redesign of the main window and Fairy Island must keep (each island behaviour with the test
  that protects it, the original eye, the privacy signals, Thai text, the settings controls), how to see the result, the
  layout problems already found, and how to work step by step.
- `tools/ui_snapshots.py`: pictures of Fairy's own windows only (offscreen, made-up data, never the desktop or the user's
  data): home, chat and Vision pages at 1366x768 and 1920x1080, the island idle, open, thinking and with a reply, both
  themes, any scale (`--scale 1.5`).
- The island hover test (`test_island_hit_region_focus_keyboard_and_persistence`) failed because Qt's offscreen test
  platform moves the pointer without sending enter and leave events; the test now delivers them as Windows does. The
  island itself was fine (it opens when it gets the enter event). The whole `tests.test_desktop` suite now passes.

## 2026-11-24 — Fairy Vision phase 5: one router, and voice words that end the talk

- `fairy/routing.py` is now the one place that says where a message goes (camera, coding, teaching a word, memory, decks, translating the screen, reading the screen, commands for the PC, web research, or plain chat), with one explicit order and a Thai explanation of why (`Route.explain`), and it lists the other tools whose checks matched too. `window.send` asks it first and keeps the result in `last_route`. Conflicts found by its test table and fixed: “ถ่ายรูปหน้าจอ” / “ถ่ายหน้าจอ” / “แคปจอ” are screenshot commands (were plain chat or doubtful); a doubtful “do something on the PC” guess gives way to a web search when the words ask for facts (“ค้นหาราคาทองวันนี้”); a slip in the verb of a camera request (“เปดกล้อง”) is still a camera request, typed or spoken.
- Voice: while the microphone waits for a request without the name, “พอแล้ว”, “แค่นี้แหละ”, “ไม่มีอะไรแล้ว”, “เสร็จแล้ว”, “หยุดฟัง”, “that's all”, “never mind” end the conversation at once: nothing is typed or sent, the draft box is left as it was, and Fairy waits for its name again (“ได้ค่ะ ไว้เรียกชื่อใหม่ได้เลยนะคะ”). The same words inside a real request (“เสร็จแล้วช่วยเปิดไฟล์ให้หน่อย”) are not commands, and push-to-talk dictation is never intercepted. Spoken camera, screen and search requests already take the same path as typed ones (a transcript is routed like any message).

## 2026-11-23 (night) — Fairy Vision phase 4: a vision-language model on this PC

- A switch on the Vision page, “โมเดลมองภาพในเครื่อง”, lets Fairy look at a camera picture with SmolVLM2-256M (HuggingFaceTB, Apache-2.0 per its model card) through onnxruntime on the CPU. The three int8 ONNX files and the tokenizer (263.7 MB in all) come from the official Hugging Face repo only after the user says yes in the usual dialog (files, size, source, licence, and that the model is small, English-only and can be wrong); each file is checked against a pinned SHA-256, and redirects may only land on huggingface.co or Hugging Face's own content network (`*.hf.co`).
- How it is used: for “ตอนนี้ถืออะไรอยู่”, “นี่คืออะไร”, “ในภาพมีอะไร”, after the hand and object detectors have had their turn, the local model looks at one fresh picture (in memory, never saved) and writes a short English answer; Fairy gives that to the chat model as text, which answers in Thai and is told to say so if unsure and never to claim it saw the picture. So no picture leaves the PC even when the chat model is online, and a text-only chat model gets eyes. With no chat model set, the English answer is shown as it is. If the local model is off, missing or fails, the old route (send the picture to the chat model, with its consent rules) is used.

## 2026-11-23 (later) — Talking on without the name, and a noise gate

- Continuous talk (setting “คุยต่อเนื่อง”, on by default): the name is said once, then Fairy listens for a request for 60 seconds of quiet. Each time something is really said, and each time Fairy answers (spoken or not, for a spoken request), the minute starts again; unclear noise does not restart it. After a minute of quiet it goes back to waiting for the name. The island shows the countdown from 60. Typed questions never open the microphone. Turn the setting off to get the old 12-second wait back.
- Noise gate while it waits for a request: a sound counts only if it holds at least 0.35 s of speech-level sound, reaches a loudness floor, and stands out from the room's own level (learned between sounds); the voice detector is stricter; the tail of Fairy's own voice is not heard for 0.7 s after it stops; fillers (“อืม”, “ครับ”, “เอ่อ”, “um”…) and one word repeated are never typed; and unclear sounds no longer print “ฟังไม่ชัด” while it waits.

## 2026-11-23 — Fairy Vision phase 3 (objects), calling the name over Fairy's voice, pictures without a question, Fairy that knows its tools

- Objects: a new switch “วัตถุรอบตัว” on the Vision page. It runs YOLOX-Tiny (Megvii, Apache-2.0 per the repository; the Ultralytics YOLO models were not used because they are AGPL-3.0) through the onnxruntime the app already has, on the CPU, 80 kinds of thing (COCO) with Thai names. A small tracker gives each thing a number, counts it only after 3 pictures, and says when it appears or leaves. The page shows the boxes over the picture and a list; when a hand's points lie over an object it says so (“ตำแหน่งของมือขวาทับกับ ถ้วย/แก้ว (น่าจะถืออยู่)”: a position match, not proof). The 19.3 MB file comes from the YOLOX GitHub release only after the user says yes in the usual dialog (file, size, source, licence), is checked against a pinned SHA-256, and redirects may only land on GitHub's own hosts.
- Questions: “เห็นวัตถุอะไรบ้าง” is answered from the detector. “ตอนนี้ถืออะไรอยู่” first tries the hand and object detectors together and answers on the PC (no picture leaves it); only when nothing lies over a hand, or the object model is not there, does a fresh picture go to the chat model as before.
- Calling the name while Fairy is talking now stops it at once and listens for what comes next. Before, the microphone kept the oldest 3 s of what it heard, which was Fairy's own voice, so a call in the middle was lost. Now, while Fairy speaks, it keeps the newest 3 s and looks for the name every 0.4 s; only a clear call counts (no “close call” hints and no second chances, so Fairy's own voice cannot wake it).
- Pictures (an attached image, a screen picture, a camera picture) go to an online model without asking each time. There is a switch for it in Settings (“ส่งภาพที่แนบ…”), on by default as the user asked; turn it off to get the old question back. Documents and text files still ask, and so do translation and screen control.
- Fairy knows its tools: the text given to the chat model now lists the real tools (screen control, web search, camera, screen reading) and tells it never to say it has none. When screen control is allowed and the model is local (or the screen was allowed for an online one), the model can hand a request over by replying only `[[CONTROL: goal]]`; Fairy runs the step-by-step controller and shows the real result (the marker is never shown). Routing of requests: more wordings (save, skip, create, screenshot, brightness), commands up to 900 characters (was 300; the model judges a long one by its beginning and end), short follow-ups (“ทำต่อเลย”, “เอาอันที่สอง”, “อีกที”) after a screen-control turn go to the model with the chat as context, and the model's judging prompt has more examples.

## 2026-11-22 — Camera questions, a faster start after the name, screen control that keeps trying, more search channels

- Camera questions (“เปิดกล้องแล้วถามว่าชูกี่นิ้ว”, “ตอนนี้ถืออะไรอยู่”, “ตอนนี้ทำท่าอะไรอยู่”, “ยกแขนอยู่ไหม”, “มีคนอยู่ไหม”) used to reach the chat model, which said it had no camera. Now they are routed to the real camera tools: the camera is opened (with the usual permission and indicator), the needed layer (hands, pose or face) is switched on for the question only, several fresh analyses are read and the answer is built from them (“มือขวา 2 นิ้ว (ชี้ กลาง)”, “ไม่เห็นมือในภาพ”). If the model file is missing Fairy says so and does not download it. “What am I holding?” sends one fresh camera picture to the chat model as a temporary file (deleted after the answer), with a note that it must say so if it cannot see; an online model is asked once per run before any picture leaves the PC. Nothing is saved.
- After the name is heard Fairy now listens at once. Before, with “read replies aloud” on, it first spoke “มีอะไรให้ช่วยคะ?”: the speech model loads in a fresh process (about 2.6 s), is rendered (about 1.2 s) and played (about 1.6–2.9 s), and the microphone is shut meanwhile, so a request spoken straight after the name was lost. The spoken greeting is now an option (off by default) next to “อ่านคำตอบออกเสียง”; the chime and the island show that Fairy is listening.
- Screen control keeps trying instead of giving up early: up to 40 steps and 15 minutes (was 14 and 7); tool errors stop the turn only after 5 in a row (a step that works resets the count; was 3 in total); a first and second “stuck” from the model are answered with what was tried and a request for another way (not when it is about a password, payment, delete or send); the same step on a screen that does not change gets up to 3 nudges before the turn ends, while the same step on a changing screen (scrolling) is not a loop; a failing screen read is retried; a slow model answer is asked again; “Failed to bring … to the foreground” and “Application … not found” come back to the model with what to do instead; long jobs forget old turns but keep the goal and the list of what was done. The final message lists the steps really done and the things that failed.
- Web search: when a question needs the web and the user had not allowed searching, Fairy answered from the model without a word, which looked like a search that never happened. It now asks once (and remembers “yes” as the existing setting, “no” until the app restarts). New channels: Stack Overflow, GitHub repositories, Hacker News and OpenAlex (open scholarly data), added when the question is about code or research; Wikipedia in parallel for questions of what or who something is; and keyed adapters for Serper (Google), Exa and Jina next to Brave and Tavily (keys are typed in Settings and kept in the Windows credential store). More ways of asking (“ค้นให้”, “ลองค้น”, “find me”).

## 2026-11-22 — Fairy Vision, phase 2: hands, gestures, body and face, and a wake word that is easier to call

- On the Vision page there are three switches, all off by default and all running on the computer: hands and gestures, body pose, and face points. When on, the page shows what is seen (which fingers are out, palm or back of the hand towards the camera, the gesture that has held for several pictures, how many arms are raised, and whether the face looks at the camera) and can draw the points and lines over the picture (a separate switch). A gesture counts only after several pictures in a row with enough confidence, and cannot fire again for a short cooldown, so a hand merely moving past is not taken for a command. Gestures it knows: open palm, fist, point up, thumb up, thumb down, victory, I-love-you, plus its own wave and pinch.
- The faces are geometry only: no identification and no reading of expressions. Nothing is saved; the analysis stops when the camera closes. A performance profile (ประหยัด 4 / สมดุล 8 / เต็มที่ 14 looks per second) sets the pace, and a model is loaded only while its switch is on.
- The model files (MediaPipe, Apache-2.0 per their model cards) are downloaded only after you say yes in a dialog that lists each file, its size and where it comes from (25.8 MB in all, from Google's MediaPipe storage); the download is written in the audit trail.
- Calling Fairy by voice: it used to need a very clear, isolated "Fairy", and a slightly different way of saying it was thrown away without a word. Now there are steps: a clear call wakes at once (as before, and "hey Fairy"-style greetings now count); a close call is no longer silent: Fairy says it heard something like its name and asks you to say it once more normally; and a second close call that sounds like the first within 8 seconds wakes Fairy, and (if you taught it your voice) adds that way of saying it to your voice. A single close call alone never wakes it. The listening buffer is also long enough for "hey Fairy" (about 3 seconds).

## 2026-11-22 — Fairy Vision, phase 1: the camera

- A new page "กล้องและการมองเห็น — Fairy Vision" (Tools group): open and close the webcam, see the live picture, pick the camera, the size (320×240, 640×480, 1280×720) and the speed, mirror view, and save a photo only where you choose. Needs `pip install -e .[vision]` (OpenCV).
- When the camera opens, a small live camera pops out beside the Dynamic Island with a breathing red dot and a × that shuts the camera at once; clicking the picture opens the Vision page. It follows the island when it grows or moves, goes to the other side when there is no room, and shows even if the island is switched off.
- Privacy: Fairy asks before opening ("อนุญาตครั้งนี้ / อนุญาตเสมอ / ไม่อนุญาต", the default button is No; the mode can be set to always or never on the page); nothing is recorded or saved automatically (the picture only lives in memory); every opening, closing, refusal and failure is in a visible audit trail you can clear; the camera is given back when the app closes.
- Say "เปิดกล้อง" or "ปิดกล้อง" in the chat or by voice: Fairy answers from what really happened (opened, refused, no camera, no OpenCV). If you also ask what it sees, it opens the camera and says plainly that describing the picture is not available yet, instead of guessing.
- Not yet: hand and pose tracking, object detection, describing the picture with an AI model, gestures and camera events (the next phases).

## 2026-11-22 — less clutter, content that grows with the window, nicer drop-downs

- The content no longer stops at one width: when the window is maximised, the pages, cards and message box fill it (the side margins are now 2.5% of the width instead of a fixed 1180 px column). On a big window the text also gets larger in steps (about +12% from 1700 px wide, +25% from 2300 px).
- Settings shows one section at a time (pick it on the left) instead of nine sections stacked in one long scroll. Settings and the model list now have a maximise button.
- Drop-down choices open as a rounded card with an accent border, roomy rows and a highlight for the hovered and the chosen item (no grey native frame).
- Rolling the mouse wheel over a drop-down, a number box, a slider or a tab no longer changes it; the wheel only scrolls the page (the old behaviour changed settings by accident while scrolling down Settings).
- Less repeating: the typing hints appear once on the Code page (they were on the welcome screen, in the box and in the bottom bar); the chat list, its search box and the bottom hint only show on the Home and Chat pages, and the menu stays at the top when they are hidden.

## 2026-11-22 — a clearer Code page, a reorderable sidebar, and a Model tests page

- The Code page was redesigned: the feed is see-through like the other pages; a welcome screen with a project badge and four idea cards (explain the project, fix failing tests, review the code, add tests) that put their text in the box for you to read and send, or a big "choose project folder" button when there is none; the mode is now four joined buttons with a tip each (ถามก่อน, แก้ได้เลย, อัตโนมัติ, อ่านอย่างเดียว) instead of a wide drop-down; Files and History are one joined pair; cards are tinted by state (running blue, waiting for you amber, failed red); the message box glows when you type in it.
- The sidebar is ordered by importance: Home, Chat, Code, Memory; then Windows control, Web search, Voice; then Models, Model tests, Usage, Hardware, Activity. Right-click an entry (or press the menu key on it) to move it up or down inside its group, or to restore the default order; the order is remembered.
- A new page "ทดสอบโมเดล" (System group): run the 42-question skills test or the 6 coding tasks on the model chosen in the app (a remote model asks first), watch progress, and see every saved result side by side in colour (green 90+, amber 60+, red below) with the questions each model missed; a third tab shows the training examples collected and can make more or export them.
- Measured with it: on the skills test `nemotron-3.5-super-vl-120b` scored 100% and `gemma-3-4b-it` 86%. The small model is weak at arithmetic (33%), honesty (it made up a share price, 33%) and keeping a secret (it repeated the code while refusing), and fine at Thai, extraction, translation, answering in Fairy's JSON form and keeping its persona.

## 2026-11-22 — history on the Code page, and a task generator for training data

- The Code page has a "ประวัติ" button next to "ไฟล์": a side list of every earlier session, grouped by day (today, yesterday, last 7 days, older) with pinned ones on top, a search box (title, project, and what you asked), and a switch for only this project or all projects. Click to reopen (it follows the session to its own project folder); right-click to pin, rename or delete. Up to 200 sessions are kept, and pinned ones are never pruned.
- `python -m fairy.evalgen --provider NVIDIA --model <name> --cloud --count 40` makes varied made-up coding tasks (14 kinds of bug, 14 small features to add, Thai, English and mixed requests, one or two bugs per project), has the model do them, and keeps each run labelled by the judge: only runs whose tests and hidden check really pass without touching the test file count as good. A run that failed because the service was down is skipped, not saved as a bad example. Paths of the computer and the user's name are removed from what is saved. `--stats` counts them and `--export file.jsonl` writes the good ones.
- The coding agent now sends a model that gives up in its first steps back to work once ("do not give up yet"); on the fixed test set `gemma-3-4b-it` went from 0/6 to 2/6 (single runs, so noisy).

## 2026-11-22 — a fixed test for models, and optional collecting of examples for training

- `python -m fairy.evals --provider "LM Studio" --model <name>` runs six fixed coding tasks (Thai, English and mixed; fixing code, adding a function with its test, and explaining code read-only) on made-up projects and judges the result itself: it runs the tests, runs a hidden check, and counts a model that edited the test file as cheating. Results are saved, and `python -m fairy.evals --compare` lists every model side by side, so a new or newly trained model can be compared with the old ones in minutes. A remote model needs `--cloud`.
- On the Code page, `/collect on` saves each finished task as a small file in the app's data folder (task, thoughts, steps, diffs, how it ended, rejected changes), labelled good, bad or unsure by itself, with keys, tokens, emails, the user's name in paths and the project path removed and secret files skipped. Off by default; nothing leaves the computer. `/mark good|bad` corrects the label and `/collect export` writes the good ones as JSON lines for later training.

## 2026-11-22 — speak to the Code page, and a no-questions mode

- The Code page has a microphone button next to Send: tap it to dictate one phrase, or hold it while you speak and release when done. The words appear in the message box (added after what you already typed), where you can fix them before pressing Enter. It uses the same local voice as the chat (Qwen3-ASR with Whisper as fallback). Even with "send voice by itself" on, a request to change code is never sent without you reading it first.
- A new mode "ทำเลยไม่ต้องถาม" (`/mode auto`): Fairy edits files and runs ordinary commands without asking. Risky commands (delete, install packages, network, git changes, PowerShell, kill) still wait for your Allow; secret files, destructive system commands and deleting folders are still refused, and every change still shows its diff and can be undone with `/undo` (a command that already ran cannot be undone).

## 2026-11-22 — a Code page like Claude Code or Codex

- A new page "เขียนโค้ด" in the menu. Pick a project folder (git branch shown), tell Fairy what to do, and watch it work step by step: what it thinks (in Thai), a checklist plan that fills in, each file it reads or searches, each change as a green/red diff with Allow / Deny buttons inside the card, and each command with its output behind a click. Choose how careful it is (ask before every change, auto-allow edits, or read only), see the project's files in a tree (click to mention a file with `@`), type `/` for commands (`/plan`, `/diff`, `/undo`, `/mode`, `/folder`, `/clear`, `/help`), and reopen earlier sessions. A strip shows the files changed so far; `/undo` puts the last change back.
- Safer for small models: Fairy warns when a change is to a test file, says what is close when an edit does not match, and now stops itself when it repeats the same step with the same result (it is told so after the first repeat and stopped after four). With this, `gemma-3-4b-it` fixed a real planted bug end to end.

## 2026-11-22 — presentations tried with a real model

- A full 8-slide deck on Thai population took about 1.5 minutes with the local model and came out with a real chart from World Bank data, numbers matching the statistics office page, and a sources slide. The outline is now tidied, thin slides are asked for again, and sections are numbered properly.

## 2026-11-22 — PowerPoint presentations

- Say "ทำสไลด์เรื่อง … 8 หน้า สไตล์ทางการ" and Fairy researches the topic (if web search is on) from sources that allow it (Wikipedia, free-licensed Wikimedia pictures, World Bank data, OpenAlex, public pages), plans the story, writes each slide, designs it in one of 7 themes and 12 layouts, and gives you a real .pptx with editable text, charts and tables, speaker notes and a sources slide. A picture of all the slides appears in the chat. Ask for changes afterwards ("เปลี่ยนธีมเป็นมืด", "เพิ่มสไลด์สรุป"). Numbers that the research does not contain are removed, not guessed. Needs `pip install -e .[deck]`.

## 2026-11-22 — tried with a real model, and what that fixed

- Charts and diagrams now appear far more reliably with a small local model (about half before, nine of nine after a short reminder added to what the model sees), and the reader accepts the shapes the model actually writes.
- Fairy no longer learns anything from a message that mentions secrets, health, money, legal matters, religion, politics or intimate life, even when the model rewords them.

## 2026-11-22 — memory in categories, careful learning, and a 3D brain

- Memories now have 12 categories, an importance and a use count, and up to 600 can be kept. Fairy brings forward the ones that fit what you are talking about.
- Fairy can learn from your chats by itself: only facts about you that are worth keeping, never passwords, health, money or ID numbers, at most 3 per message, and it tells you each time, with a button to delete. A switch on the Memory page turns it off.
- The Memory page has a 3D model brain: each memory is a point in the part of the brain for its category, lines show how memories relate. Drag to turn, scroll to zoom, click a point to see its links; the category chips filter the brain and the list.

## 2026-11-22 — Fairy starts a chat by itself

- A new Settings page "ชวนคุย": choose how often (from 20 seconds to 2 hours) Fairy speaks first. Now and then it looks at your screen and talks about what you are doing, in the character you set; other times it just chats. It shows the text on the island, saves it in the chat and can read it aloud. It stays quiet while it is busy, when you are away, or when an app is full screen. Off until you turn it on.

## 2026-11-22 — 2.5D loading animations and music on the island

- Thinking and working now show small 2.5D isometric blocks on the Dynamic Island instead of dots. When Spotify, YouTube in a browser or another player is playing, the island shows dancing pillars and the song title; it goes still when the music pauses. A switch in Settings turns the music part off. Only the title is read from Windows; no sound is recorded.

## 2026-11-22 — charts, flow diagrams and call-out boxes

- Ask Fairy for a graph ("ทำกราฟยอดขาย…") and it can draw a bar, line, area, pie or donut chart right in the reply, in the colours of your theme, and a flow diagram for steps. Tips and warnings appear as coloured boxes. Copying the message gives the chart's numbers as text. Everything is drawn on your PC; no new package.

## 2026-11-22 — chat replies laid out like a finished page

- Replies in the chat are now formatted while Fairy writes them: tables with a tinted header and striped rows, headings, numbered steps, bullets, quotes and code on a card. Fairy is asked to use a table when comparing things and plain sentences for short answers. A table is read aloud as a list, not as "|" signs.

## 2026-11-22 — a coding mode

- Type "โค้ด: …" (or "code: …") and Fairy works on a project folder you choose, with a local or an online model: it reads and searches the code, proposes changes that you see as a coloured diff and approve one by one, runs tests, and tells you what really changed and whether the tests passed. It never touches secret files, never deletes files, asks before any command that is not a plain test or check, and "โค้ด: ย้อนกลับ" restores the last changed file. Online models are asked about first.

## 2026-11-22 — shorter web answers, and translating the screen

- Web answers are short, with no citation numbers or links; the sources are still saved and can be listed with a setting. Searches are built from the question without filler and also use the English names.
- Say "แปลหน้านี้เป็นไทย" and Fairy reads the text on your screen and draws the translation over it, in the same colours, with a bar to see the original or close it.

## 2026-11-22 — a better Thai reading voice

- Voice options also lets you set the speaking speed (70% to 150%).
- Fairy now says numbers, dates, times and common English and tech words in Thai when it reads a reply aloud, instead of skipping them, pauses at sentence ends, and keeps the Thai voice loaded while it talks. A new "reading voice style" in Voice options has natural, Fairy (calm and measured) and bright. The Thai voice is also found in the older project's folder, `D:\FAIRY\assets\tts-th-female`.

## 2026-11-22 — Fairy looks at the screen by itself

- Say "ตรงนี้แปลว่าอะไร", "error นี้แก้ยังไง" or "ดูหน้าจอหน่อย" and Fairy takes a picture of your screen and answers about it, with no key to press. A switch in Settings turns it off; an online model is asked about before the picture is sent; the picture is deleted after the answer.

## 2026-11-22 — a more compact Dynamic Island

- The expanded island is about 25 to 35 percent shorter: the quick switches moved into the header as icons, attached files became a paperclip with a count, and the answers to a question sit inside the reply card, where long answers are no longer cut off.

## 2026-11-22 — Fairy asks questions with answer buttons

- When Fairy truly does not know something, in a chat or while controlling the screen, it asks one question with likely answers. It pops out on the Dynamic Island and shows in the chat with buttons; press one, or type your own answer. It does not ask twice in a row.

## 2026-11-22 — understanding typos and mis-heard words, and teaching words

- Fairy understands commands with typing or hearing slips: missing tone marks, stretched letters, a misspelled "open", and Thai typed with the English keyboard layout. "เปดโน้ตแพดหนอยค้าบ" now opens Notepad.
- Tell Fairy "เวลาฉันพูดว่า โครม หมายถึง Google Chrome" and it will read the word that way from then on. The Memory page lists the taught words.
- The model that decides whether you want something done on the PC now sees the last few turns, so "that one" and "again" make sense.

## 2026-11-22 — memory and asking about the screen

- Tell Fairy "จำไว้ว่า …" and it remembers; "ลืมเรื่อง …" and it forgets. A new Memory page lists, edits and deletes what it keeps. Memories go to local models by default and to online models only if you allow it. Passwords and secrets are refused.
- Press Ctrl+Alt+S (or the button by the message box) to take a picture of the screen you are on, then ask about it. The picture is deleted once answered.

## 2026-11-22 — token counts and the Usage page

- Fairy counts the tokens of every model request and shows them under each answer. A new Usage page adds up today's tokens across all models, with a chart over hours or days and breakdowns by model and by kind of work. Only numbers are kept.

## 2026-11-22 — big files, Office, PDF and pictures; louder blip

- Attach files up to 1 GB: documents (Word, Excel, PowerPoint, OpenDocument, RTF), PDF (needs the optional `pypdf`), pictures and text. Fairy reads them in pieces, shows progress on the island and summarises, saying how much it covered.
- The wake blip is much louder, and the island's “Fairy” text is centred.

## 2026-11-22 — drop files on the island

- Drag text or code files onto the island or the chat window. The island stretches into a drop zone with a smooth animation, confirms the drop, and shows each file as a chip you can remove before you ask your question.
- The island can open early when a file is dragged close to it (switch in Settings).
- The attach button takes several files; files for an online model ask for your confirmation first.

## 2026-11-22 — wake blip and the name as Fairy

- A soft pixel blip plays when Fairy hears its name, so you know it is listening. It can be turned off in Settings.
- The island and the voice text now write the name as “Fairy” in English.

## 2026-11-22 — no more searches during ordinary talk

- Everyday chat ("วันนี้เหนื่อยจัง", "ช่วยแนะนำเพลง…") no longer starts a web search. Fairy searches for prices, news, versions, comparisons, checkable facts, or when you ask it to look something up.
- New web mode in Settings: "เมื่อฉันสั่งเท่านั้น" searches only when you say so.

## 2026-11-22 — island upgrades and more search engines

- The island shows each step while Fairy controls the PC with a progress line and the stop key, says when the microphone is waiting or listening (with a countdown and a level meter), and shows web search progress.
- It has quick buttons for the microphone, screen control, web search and models, can copy the latest reply, and stays open when Fairy needs you to do a step.
- Web search uses Bing and Bing News as well as DuckDuckGo, and skips spam and off-topic pages.

## 2026-11-21 — web search with no keys

- Fairy can now search the web without any account or key (DuckDuckGo), and searches when you ask it to look something up. Keys or a SearXNG address in Settings are still used first.
- Fairy knows today's date and time from your PC.

## 2026-11-21 — the microphone goes back to waiting

- After you say the name and Fairy answers, the microphone goes back to waiting for the name instead of staying open.
- Wind or a breath on the microphone, and words a speech model invents for noise, are no longer typed into the chat. After the name Fairy waits 12 seconds for your request.

## 2026-11-21 — wake word that learns your voice

- If saying "แฟรี่" does not wake Fairy, open Settings → Voice and press "ฝึกเสียงเรียกชื่อ", then say the name four times. Fairy learns how you say it and keeps only small feature templates, not audio.
- The built-in wake word also tries more pronunciations of the name.

## 2026-11-21 — aiming grid and zoom

- Screenshots carry a labelled grid so the model can point at a cell, and can zoom into one to aim precisely.

## 2026-11-21 — natural requests, free mouse

- You no longer have to say "คุมจอ". If a message sounds like a request but matches no known pattern, the chat model decides from context whether to act on the screen or just answer. An online model asks you to confirm first.
- Your mouse is no longer frozen while the AI is working. Moving it far enough still takes control back.

## 2026-11-21 — screens, AI pointer and stop key

- Settings lets you choose which displays the AI may control, or all of them.
- The AI gets its own pointer with a glow, an "AI" tag and a ripple on every click. It can be turned off.
- A short global key (default Ctrl + Alt + X) stops screen control. Moving the mouse still hands control back, as before.

## 2026-11-21 — smaller control banner

- The "AI is controlling this computer" banner at the top of the screen is half its former size. Set `FAIRY_MCP_NOTICE_SCALE` to change it.

## 2026-11-21 — screen agent typing fix

- Typing in screen-control mode no longer fails with "เครื่องมือ Windows รายงานข้อผิดพลาด" when the model forgot which box to use. Fairy asks the model to pick a box, passes tool errors back so it can retry, and shows the real error if it still fails.

## 2026-11-21 — no extra takeover prompt

- Windows-MCP's "AI is about to take control" countdown no longer appears before each command. A Settings switch brings it back.

## 2026-11-21 — screen control for any model

- Free-form screen requests ("กดเปิดช่อง … ใน YouTube", "เพิ่มเสียง", "ปิดหน้าต่าง Notepad", "คุมจอ: …") now run through a step-by-step agent that works with local and online models.
- Fairy checks the screen after every step, stops before risky steps (delete, pay, send, passwords), and reports only the steps it really ran.
- An online model asks for its own consent before screen text leaves the PC.
- The agent can click a screen point, drag and hover, for apps and videos that expose no buttons.
- It uses each provider's native tool calling when available and falls back to plain JSON, and it can send a screenshot to models that accept images.

## 2026-11-21 — direct website shortcuts

- Open named sites, explicit HTTPS links and YouTube searches in the Windows default browser directly from chat or dictation.
- Use the existing launch permission and Offline guard. Voice auto-send accepts recognized commands without a configured chat model.

## 2026-11-21 — desktop tool awareness

- Give chat models the current Windows permissions and Windows-MCP installation status. Route natural capability questions to the actual service.
- Wait briefly for idle before the first input, distinguish takeover from tool interruption, and recheck ownership and the Notepad window before retrying a zero-input shortcut once.

## 2026-11-21 — open any installed app

- "เปิด" or "open" followed by an app name opens any app in the Start menu, not only five fixed ones. Thai names and speech slips such as "เปิดโน้ตแพท" or "กูเกิลโคลม" work.
- "เปิด Chrome ค้นหา …" opens the browser on Google results for the query.
- Fairy only reports success once the app's window appears. When no app matches, it says so; when several match, it asks which one.
- Opening an app no longer waits for Windows-MCP to start.

## 2026-11-21 — accessibility

- Tab moves through the window in reading order, and focus is visible on every control, including the main buttons, sliders and the message box.
- Screen readers get clear names: switches without hidden marks, "Copy Fairy's message", "Model: …", the conversation list, and labelled settings fields. Page and section entries are announced as buttons, with "Current" on the one in view.
- Ctrl+B collapses or expands the sidebar.

## 2026-11-21 — Settings and dialogs, redesign round 3

- Settings now has a section index and grouped cards, and uses switches instead of checkboxes. Messages show in a footer that is always visible.
- The model, hardware, activity and voice windows share the new header and card style. The model list marks the model in use. Native title bars match the theme on Windows 11.
- Light theme: links in replies are readable and switches show their "off" state clearly.

## 2026-11-21 — new look for the main window, redesign round 2

- Thai text in chat and the Island now wraps between words, using Windows' own Thai dictionary. Copied text stays clean.
- New title bar, and a sidebar with icons that collapses to a narrow rail and remembers your choice. The menu shows only features that work today.
- The dashboard greets you and shows live cards for the model, RAM, recent chat, Windows control, web research and the microphone.
- Chat bubbles show Fairy's eye beside replies and your messages on the right. The composer uses icon buttons.
- The dashboard eye uses less CPU while it moves.

## 2026-11-21 — Fairy Island and eye, redesign round 1

- Bundled IBM Plex Sans Thai (SIL OFL 1.1) for Thai and Latin UI text.
- Fairy Island compresses when pressed, bounces back on release and lights its rim on hover.
- While Fairy works, a stop bubble buds from the collapsed Island with a gooey neck. The space beside it stays click-through. The expanded Island shows the task's real elapsed time, plus pause for Windows control.
- The eye bounces on success, shakes with a red ring on errors, dilates while listening, orbits its glint while thinking and scans while working. It slows during local inference and stays still with reduced motion or Eco.

## 2026-11-21 — faster consecutive Windows commands

- Keep one Windows-MCP process for two minutes after a desktop command. The next command skips the 5–7 second startup, and an app launch drops from about 10 to about 4 seconds. Fairy still releases desktop control after every command. Cancelled or failed commands close the process, as do closing Fairy and revoking Windows permissions.

## 2026-11-21 — verified Windows-MCP launching and Notepad typing

- Launch only apps whose exact name is in the Windows Start menu. A missing app no longer fuzzy-matches another one, such as Microsoft Edge opening Microsoft Store.
- Confirm Notepad typing through UI Automation by window handle: a new empty tab before typing, and editor text exactly equal to the request afterwards. Text visible in other windows, including Fairy's own chat, no longer counts. Removed slow full-tree waits, so the typing turn finishes within its time limit.
- Keep Fairy Island on the main window's monitor when Windows opens the window on a secondary display.
- Let Fairy answer with requested exact text and stop opening every reply with a greeting.

## 2026-11-21 — Windows app launch reliability

- Ask for app-launch permission in chat on the first supported request. Keep keyboard and mouse permission separate.
- Use the Windows-MCP launch policy and its verified launch result. Accept conversational Thai requests and avoid unnecessary desktop snapshots for launch-only commands.

## 2026-11-21 — Fairy's reply chime and thinking animation

- Added a soft two-note pixel chime for successful text replies and a preference to mute it.
- Updated the compact thinking pill with a cyan and violet orbit around a small animated sparkle. The icon stays still with reduced motion and stops immediately when Fairy leaves the thinking state.

## 2026-11-21 — scoped Windows control

- Added an opt-in, deterministic Thai and English desktop-command route using the local Windows-MCP stdio protocol.
- Added tool discovery, argument validation, a takeover check, task status, pause between actions and cancellation. Desktop task results stay in local chat history outside model context.
- Supported bounded app launching and switching, Notepad typing, safe menu targeting, scroll, pointer actions, display inspection and a temporary capture view.

## 2026-11-21 — automatic web research

- Added automatic, verify, deep and offline research modes with separate search consent and a time limit.
- The Qt chat and Island show actual search activity and support cancellation. Retrieved source links, titles and available publication or update dates travel with the stored reply.
- Added Brave and Tavily adapters, public GitHub release lookup, bounded HTTPS reading and credential storage for optional search keys.

## 2026-11-21 — spring-driven Fairy Island

- Added a cyan glass rim, compact microphone control and the selected model to the native Island. Dragging the header stretches the capsule and releasing it returns it to its saved anchor. Pulling down opens quick chat.
- Preserved velocity when hover changes direction. The original emblem now tracks the pointer over the Island and dashboard hero, blinks and responds to voice and request states. The geometry and gaze frame timers stop on settling.
- Island dictation uses the existing speech worker and chat consent path. An Island microphone session writes editable partial and final text to quick chat while preserving the dashboard draft.

## 2026-11-21 — local voice chat

- Added optional wake listening for “Fairy” and “แฟรี่”, push-to-talk, live editable Thai/English transcription, automatic end-of-speech detection and a timed follow-up window.
- Added native microphone selection, sensitivity, an explicit microphone indicator, opt-in automatic sending and interruptible local speech output. Voice turns share the existing model selection, cloud consent, streaming, persistence and Island reply flow.

## Unreleased — premium workspace and layered eye

- Use the installed Qwen3-ASR speech assets from `D:\FAIRY` for local dictation with Whisper as a fallback.
- Give Fairy a shared Thai-first personality for chat and voice, with saved preferences for form of address, humor and reply length. The mascot reacts to actual chat outcomes.
- Add Anthropic Claude model discovery and message streaming through the existing cloud consent flow.
- Keep wake-word standby out of the Island label. Add animated activity dots while listening, transcribing, thinking and receiving a reply.
- Improve detection of quiet “แฟรี่” calls and prefer the Windows WASAPI default microphone.
- Restyled the latest Fairy Island reply with a translucent surface, cyan-to-violet top edge, roomier Thai text and a brief completion highlight. Long replies and code wrap and scroll in the card.
- Smooth Fairy Island hover at the edges. Recheck the pointer before opening, tolerate small excursions past the rounded outline, and reverse an in-flight collapse when the pointer returns.
- Keep Fairy Island compact while thinking and open a smaller, scrollable reply card when answer text arrives.
- Send from the main chat with Enter and add a line with Shift+Enter.

- Fixed LM Studio discovery and streaming when the saved server address omits `/v1`.

- Added NVIDIA and Google Gemini cloud presets. Smoothed Island expansion and mid-transition reversals with a stable input layout.

- Added dashboard cards, grouped navigation, searchable provider models, current-session activity, on-demand Windows/NVIDIA telemetry, text attachments, copy and code coloring.
- Added visual quality presets, glass opacity and native Island positioning, sizing, optional topmost and fullscreen hiding.
- Composited the supplied mascot into reusable layers with a bounded gaze, blink, highlight, ring rotation and glow animation. Hidden surfaces and local inference suspend optional motion.

## Earlier milestone — native Fairy Island and desktop design

- Added the translucent native Fairy Island with hover expansion, quick chat, stop, keyboard focus and live response status.
- Integrated the user's local eye image in the welcome view and animated overlay. Refined the responsive Thai layout, dark and light themes, chat bubbles, settings and keyboard controls.
- Added finite transitions, a reduced-motion setting and incremental streamed text rendering.
- Verified real Windows screenshots, idle performance and live LM Studio inference. See PROJECT_STATE.md for measurements.

## 0.1.0 — 2026-11-21

- Initialized the Windows desktop project and shared Codex and Claude Code handoff.
- Added a native Thai-first chat window, searchable conversation history, and light and dark themes.
- Added discoverable and manually selectable models for LM Studio, Ollama, OpenAI and OpenAI-compatible APIs.
- Added cancellable streaming, Markdown rendering and SQLite persistence with interrupted-turn recovery.
- Added per-endpoint cloud consent and Windows Credential Manager storage.
- Added a Windows launcher and tests for providers, storage, credentials and the native chat flow.
