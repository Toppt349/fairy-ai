# Project state

## 0.5.8

Windows release 0.5.8 includes the animated eye, offline motion gallery and context-sensitive personality. The website points to the matching GitHub installer.

125 targeted tests passed across 12 modules. All 524 staged app files matched the tracked sources. The packaged Python runtime loaded 0.5.8 and the eye artwork. Chrome played the staged offline gallery. No in-place install was performed on the development machine.

## Context-sensitive Fairy personality

The chat persona now uses a local cue for praise, thanks, comparison, distress and corrections. The Island has separate praise and thanks reactions. Existing learned traits, voice settings and user-edited lines are retained. See [Thai personality notes](docs/FAIRY_PERSONALITY_TH.md).

121 tests passed across 10 focused modules, including Qt integration. Ruff passed on the modified Python files. Repository-wide checks still report 18 lint findings and 305 files needing formatting. Live model responses and a new installer were outside this test run.

## Fairy eye and motion gallery

The Windows eye and the web presentation now animate only the four points around a fixed rim. The native Fairy Island settings open the local browser gallery. Installer staging includes its assets. No installer was released.

86 focused tests passed. Qt on Windows rendered at 26, 42, 160 and 320 px. Chrome loaded 59 previews locally and verified playback on the published site. The full suite was stopped after a board resume error (desktop_game_silent). Repository-wide Ruff reported 18 existing lint findings and 305 files needing formatting.

## Guided website presentation

The site places the original Dynamic Island eye on an illustrated CRT console. The opt-in Thai presentation walks through voice, coding, model choices and Windows setup.

Four static tests, scoped Ruff and JavaScript syntax checks passed. Chrome verified CRT centering at seven widths from 320 to 1920 pixels, autoplay through all four chapters, manual controls and demo interactions. Mobile checks used emulation.

## Interactive Fairy eye

The site still uses the original Dynamic Island WebP. Eye gaze and scroll now settle without a permanent JavaScript render loop. Stars are painted only at initialization and on viewport size changes.

Three site tests, scoped Ruff and JavaScript syntax checks passed. Chrome checked six responsive widths, touch emulation, mouse tracking, pause and reduced motion. One 120-frame synthetic scroll comparison at 1280 x 800 measured 9 then 4 frames over 25 ms. This is a local sample, not a device guarantee.

## Fairy AI website

The public presentation is at https://toppt349.github.io/fairy-ai/ and linked from the repository homepage and README. The gh-pages branch publishes only the site directory. The original Dynamic Island image is published in lossless WebP by request.

Two static site tests, scoped Ruff and Node syntax checks passed. Chrome checks covered six viewports from 320 to 1920 pixels, motion controls, pointer interaction and model switching. GitHub Pages deployment succeeded. Live Chrome verified assets, navigation and the cloud explanation.

## 0.5.7 released

Published FairyAI-Setup-0.5.7.exe from 42c2211 as the stable GitHub release. The 326,744,505-byte installer has SHA-256 e31534977cfc8324f81e52fe3dff6cf0ef393612ce7b9a47a6eb24fdfdfc54ae. Public download range, GitHub digest and the updater's 0.5.6 to 0.5.7 selection were verified. No in-place installation was performed.

Release checks covered 25 modules. In 24 completed modules, 448 tests passed and three audio tests were skipped. The additional test_boards module was stopped after 157 seconds while stalled on draughts resume. Six packaged-runtime UI checks passed and all 353 staged application files matched source. Release-specific Ruff checks passed. Repository-wide checks reported 18 lint issues and 305 files needing formatting.

## GitHub workspace update

Prepared the combined workspace update for GitHub. Machine-specific backup locations remain in a local copy of this log.

All 63 changed Python files compiled. All 49 tests in test_code_speed, test_chess_resume, test_chess_engine and test_elevenlabs_voice passed. The full Windows suite is pending.

## Model picker styling

Installed the styled shared model picker. Previous installed file is in the local backup folder.

Four focused native Windows tests passed, including small and wide layouts. Three installed offscreen tests passed. Both theme previews, scoped Ruff and launcher check passed. Next, verify a long model library at 150% Windows scaling.

## Quick model switching in chat

Installed the shared chat and coding model picker. Backups are in the local backup folder.

Passed 90 tests across test_code_page, test_layout_fit and test_ux_polish. Two installed Windows tests verified local and saved profile switching with model loading mocked, plus layout at 800x600, 900x600, 1366x768 and 1920x1080. Launcher check passed. Next, confirm an actual local inference after switching from a configured provider.

## Read completed answers aloud

Installed per-answer playback in chat and coding. Backups are in the local backup folder.

Passed 134 tests across test_code_page, test_busy_voice, test_chat_history and test_voice. Three installed Windows tests used a mocked speech launch. Verified installed offscreen chat layouts at 800x600, 1366x768 and 1920x1080. Next, listen to a long Thai reply with the configured voice and verify stop on the physical audio device.

## Thinking popup focus recovery

Installed dismissal on focus changes and cancellation of interrupted drags without overwriting the saved level. Five focused tests passed on both native Windows and offscreen Qt. Verified four installed-app cases switching to a second Qt window and selecting again in chat and coding with and without a drag. Scoped Ruff and launcher check passed. Next, test Alt+Tab to an external application on a mixed-DPI desktop.

## Thinking popup corners

Hid the reused action menu that painted a square under the top-left corner. Installed the fix. Three focused Windows tests, scoped Ruff and launcher checks passed. Installed Qt offscreen captures verified all four corners in both themes at 800x600, 1366x768 and 1920x1080. Next, check the popup across monitors with different DPI settings.

## Animated thinking slider

Installed the shared thinking slider in Fairy AI for chat and coding. Previous files are backed up in the local backup folder. The existing reasoning preference and provider behavior are preserved.

Windows verification passed 83 tests across test_liquid, test_code_design and test_code_page. Three focused tests also passed against the installed app with controlled data. Launcher environment check passed. Next, verify popup positioning across two monitors with different DPI settings and confirm reasoning changes with a live model.

## Coding workspace, composer and speed

Installed the coding workspace using Fairy colors. Backups are in separate local folders. The centered prompt moves down after the first message. A single file and thread sidebar replaces the global sidebar only in Coding. Selecting a local model also changes chat.

183 tests passed across six modules in targeted runs, including separate normal and constrained memory cases. Installed checks passed 14/14 offscreen and four additional engine tests passed. On the Windows desktop 13/14 passed with a two-pixel mismatch in the Dynamic Island position check. Start Fairy -Check and scoped lint passed with the existing duplicate voice key excluded. Next compare Standard, Fast and Turbo on identical tasks with the selected 35B model while the engine is idle.

## Coding task duration and continuation

Installed the unlimited default for the Coding page and chat coding requests. The code_minutes preference accepts 0, 15, 30, 60 and 120. Backup the local backup folder. The previously timed-out project was left unchanged.

148 tests passed across test_code_page, test_settings_page, test_coder and test_code_design. 11 installed tests and Start Fairy -Check passed. Next run a local model against a disposable project for more than 15 real minutes and verify cancellation after batch rollover.

## Coding workspace and compact approvals

Updated the installed application in two steps. Backups are in separate local folders. The local code page keeps project drafts in memory and shows four recent tasks. Full Access applies only to a live code chat and is never loaded from history.

122 tests passed across test_code_page, test_code_design, test_coder and test_liquid. After extending wrapping to long chat text, 10 installed Qt tests passed, including the 800 px overflow regression. Start Fairy -Check passed. Next verify Full Access revocation during a live multi-step local model task at 150% display scale.

## Code page thinking selector

Installed a thinking selector beside the slash menu in the code composer. Backup the local backup folder. 68 tests across three modules passed. Two installed Qt tests, scoped Ruff and Start Fairy -Check passed. Next verify switching levels between live coding tasks with the selected model.

## Manual thinking level

Installed effort routing with backup the local backup folder. Saved preference remains automatic. Native Qwen4 accepted on/off in a small controlled probe. Installed provider suite passed all 16 tests. Eight focused test modules passed, plus scoped Ruff and Start Fairy -Check. Next compare latency across all four budgets on identical long Thai prompts.

## Local search answer recovery

Local evidence answers now reserve context for Thai output and continue once on an explicit length stop. Verified the installed provider with simulated cut and filter responses. Backup the local backup folder. 71 tests in four modules, scoped Ruff and Start Fairy -Check passed. Next verify a long Thai evidence response under the live model.

## Adaptive GPU use

Installed the b13866 CUDA 13.5 sidecar beside Vulkan. The selected Qwen4 returned Thai in 19.45 s including 15.55 s startup with CUDA0, 8192 context, Flash Attention and Q8 KV. With voice already loaded it used 4096. Confirmed both start orders. Advancing the idle clock during testing freed VRAM from 256 to 2914 MiB available. Backup the local backup folder. The sidecar requires its fairy-enabled marker.

All 211 tests across eight related modules, scoped Ruff and Start Fairy -Check passed. Next measure sustained throughput while a fullscreen game is active.

## Local coding response recovery

Observed 4096-token local context and two incomplete coding streams. Installed provider patch with backup the local backup folder. Installed CodeAgent mock replay kept the task across seven requests and executed only five read/list steps. No write occurred. All 141 tests across five related modules passed, plus scoped Ruff and Start Fairy -Check. Next compare with a live Qwen4 coding session on a disposable four-file fixture.

## Local model startup compatibility

Reproduced unknown qwen4 pre-tokenizer on b12774. Installed and selected verified llama.cpp b13866 Vulkan alongside it via the existing build selector. Installed ChatProvider returned a Thai greeting from the original two-shard 35B model with a short test prompt. Load took 64.8 s and total time was 130.2 s. App files backed up in the local backup folder. All 93 tests across five local engine and provider modules passed, as did Start Fairy -Check. Existing duplicate voice_barge_in key in strings.py remains a Ruff F601 finding. Next measure time to first token with a full local chat prompt.

## Open discussion

Installed conversation guidance for regular chat and both Gemini Live modes. Verified installed Thai and English setup payloads locally. Backup the local backup folder. All 43 targeted tests passed. Next evaluate nonjudgmental responses to synthetic personal questions in a fresh local chat.

## Restored locked Japanese voice

Restored the pre-compression reference_jp renderer in the workspace and installed app. All three newly rendered CUDA phrases matched Fairy-jp-locked.wav sample for sample at speed 1.0. Backup the local backup folder. Six voice test modules passed. Next compare the five-minute phrase by ear in live mode before further EQ changes.

## Short high vowels

Installed and verified the exact numeric five-minute Thai phrase with CUDA. Estimated voiced p98 dropped from 364 to 296 Hz, median stayed 253 Hz. Backup the local backup folder. Six voice test modules passed. Next listen to the short and extended five-minute samples for Thai vowel clarity.

## Consistent soft Japanese speech

Verified saved reference_jp at 1.0. The installed and workspace CUDA renderers returned identical PCM hashes on three matching phrases across separate launches. Backup the local backup folder. Six voice test modules passed. Next verify Thai intonation through live speaker playback with mixed questions and statements.

## Optional CUDA reference voice

Installed isolated CUDA I/O binding for the existing F5-TH-ONNX Transformer. The CPU stages, 20 steps, speaker reference and Japanese tuning remain unchanged. Private worker transfers the conditioning once and returns only the final latent. DirectML loads lazily after a failed worker. Verified cancellation, reuse after interruption, and killed-worker recovery on the installed runtime. Backup in the local backup folder. Rename voice-reference/cuda124/enabled to disabled and restart the voice process to revert to DirectML.

RTX 3050 Laptop measurements in seconds, ordered by the same four inputs. Transformer only with matching noise and conditioning on DirectML 2.02/6.55/5.66/7.85 and CUDA 1.41/1.80/1.42/2.21. Installed warm CUDA synthesis including IPC and tuning 1.24/2.06/1.63/2.55 for 0.56/3.09/2.00/4.63 seconds of audio. Cold preload 3.01 s plus 3.58 s for an initial greeting. No speaker playback in this benchmark. Six voice modules ran 132 tests with 129 passes and three skips. Scoped Ruff checks and Start Fairy -Check passed. Next verify the matched clips by ear and measure playback underruns with a long Thai reply on physical speakers while the live mic is active.

## Continuous local speech

Installed live reference prefetch with one output stream. Installed real synthesis with simulated playback started the next render 16 ms after the first was ready. Playback cancellation passed. Second render took 4.34 s for a 3.11 s preceding clip, so underruns remain possible. Six voice test modules passed with three skips.

## Stable local reference speech

Installed the soft Japanese preset pitch adjustment, fixed user-selected pace across moods, short reference audio reuse and Thai reading changes. All four voice test modules, Ruff on six files and Start Fairy -Check passed. Installed runtime verified six saved renders and identical repeated audio. Highest per-clip voiced p90 fell from 387 to 334 Hz. One 2.06-second phrase after preload took 4.08 s then 0.024 s on reuse. Local transcription was imperfect on a question ending and a very short greeting.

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

Live microphone capture retains up to 80 blocks (2.4 s) in RAM during transcription and review. A late listen or acknowledgement no longer resets an active phrase. The voice queue retries after capture, speech and steering finish. Stop clears queued and buffered work. Overlong buffered input is rejected as a whole. Speech recognition can still mishear the first word of a synthetic Paint request.
The drive executor checks both drag endpoints on a fresh capture and checks window ownership. Ordinary long drags now take 16-96 increments. RoChess retains its separate path. Stale-target refusals are counted between successful mutations.
Six installed files were verified. Voice and window changes were applied selectively to preserve the different installed version. Backup at the local backup folder. No API keys or settings changed.

23 focused workspace modules had 388 passes and 3 skips. Installed runtime had 86 passes and 2 skips, including a Qt dialog check at 1000x700, 1366x768 and 1920x1080. Skips require separate PCM fixtures. Synthetic Thai calculator and stop requests produced two ordered finals on installed local ASR. No live clicks or microphone recording. Next verify a two-request interruption with a physical mic.

## 2026-12-31 - Chess outside Roblox

Restored the standard chess contrast threshold (28) outside Roblox. Only RoChess uses 12. Fully visible eight-row chessboards no longer trigger scrolling while waiting for the second stable read. A weak near-tie outside Roblox can be resolved by two clear matching saved outlines. Preserved the workspace orientation recovery. Installed games.py, board_eye.py and resume.py with matching hashes. Backup at the local backup folder.

94 focused workspace tests passed (84 across four modules and 10 board tests), 27 installed tests passed. Read-only Chess.com replay matched 64/64 squares with three legal replies in both runtimes. Next verify an accepted move on Chess.com against a bot and a long diagonal in RoChess practice. No live moves tested.

## Mid-game chess automatic color & orientation self-correction (2026-12-30, workspace)

Improved joining a chess game mid-way without specifying White/Black (`fairy/freefall/games.py`):
- In `sit_down()`: when `resume.find()` returns `None` for the guessed orientation (`reader.light`), automatically retries `resume.find()` on the flipped orientation (`-self.bottom`, `tuple(reversed(seen))`) and flips `self.bottom`, `reader.sides`, and `self.me` when matched.
- Added `self.side_unsure` tracking for mid-game joins with no explicit color or checkpoint: if an opponent move is observed while waiting, locks `self.me = answer.turn`; if the very first move attempt (`moved == 0`) has no effect on the board (wrong guessed color), automatically flips `self.me = -self.me`, aligns `position.turn`, saves the checkpoint, and plays the real color.
- Added 2 regression tests in `tests/test_chess_resume.py`.

## RoChess long drag accuracy
A g2-a8 drag released at (500,71) instead of (566,135). Board drags now scale steps to distance, estimate pointer gain from observed displacement and correct the endpoint before releasing. If correction fails, request a return to the source and stop. Ordinary drags remain unchanged. Installed input.py matches the workspace. Backup the local backup folder. 80 workspace and 24 installed tests passed. Scoped Ruff, launcher and diff checks passed. Simulated 17 logged long paths at seven pointer gains (119 runs) with at most two pixels of error per axis. The live game was left running. Next relaunch after play, verify g2-a8 and a1-a8 in practice using actual release coordinates and verified=True.

## RoChess opening selection
Two failed opening drags left the source occupied and changed only d3/d4 or e6/e5. Treat these as likely destination markers when both legal pawn advances are the only changes on two stable observations. Complete the intended destination once and verify the board. Never replay the source or drag. Updated the workspace and installation, with backup the local backup folder. 88 workspace tests and 45 installed checks passed, plus launcher, scoped Ruff and diff checks. An active match was left running. Next relaunch and verify a real selected-only opening on a bot board with the destination log followed by verified=True.

## Stockfish 19 for standard chess
Installed the official x86-64 universal package under the local Fairy data folder and checked its published archive SHA-256. Fairy checks the executable hash before spawning a local UCI process per game. Skill 20, strength limit off, up to four threads, 128 MiB hash and 1000 ms per search. Existing instant RoChess openings and mouse handling remain. Moves are restricted to Fairy's legal moves, including queen-only promotion. Confirmed replies extend the current search history. The previous search remains available if the engine fails. No model training or cloud calls. Installed code backup the local backup folder.

86 selected workspace tests and 7 installed engine tests passed, including real mates for both colours, cancellation and simulated d4 Nf6 handover. Scoped Ruff and launcher check passed. Stockfish won all four short local matches against boards.best at 120 ms per side per move, alternating colours from the initial position (37 and 54 plies) and after d4 Nf6 (41 and 90 further plies). This does not establish an Elo rating. The running game was left alone. Next relaunch Fairy and check Stockfish chose and verified=True on consecutive non-book turns in bot practice.

## RoChess verified on a bot board
Fairy reproduced a failed d2-d4 despite the pointer reaching d4. RoChess now gets an initial small relative movement, a distinct button press and relative drag steps with cursor feedback. Moving the pointer aside removes hover glow. An unconfirmed move stops without further clicks or recovery drags. The first White move no longer waits for search. The opt-in tools/rochess_smoke.py --bot Vortex checks a practice board. Adding --play-one sends one opening move and checks the reply. On the actual Vortex board Fairy verified d4, then the bot reply. In-game history showed d4 Nf6. This used the game and Session code directly, without speech. Workspace 79 tests and installed 69 passed, launcher, scoped Ruff and diff checks passed. Final files match the installation. Backup the local backup folder. Next relaunch Fairy and verify a spoken continuation on the same practice board through two more turns.

## RoChess drag verification
Observed the game accept d7-d5 after g3 via a Computer Use drag on the user-opened board. This was one live move with the external controller. Fairy now drags first and tries clicks only after confirming an unchanged unobscured board again. Added c4 and g3 quick replies. Backup the local backup folder. 76 workspace tests and the additional g3 regression passed. 67 tests passed on the installed runtime. Launcher and scoped Ruff passed. Next verify Fairy itself logs a successful drag and processes the next turn in RoChess practice.

## Spoken chess requests
Thai ASR often produced “หมากลุก”. In Control, completed chess commands now route to the chess player even with a pre-existing draft or missing begin event. Ordinary mic still respects auto-send and wake settings. Updated the installed files separately, preserving different voice features. Backup the local backup folder. Passed 84 workspace tests in five modules and two focused installed-runtime tests. Scoped Ruff, launcher check and git diff --check passed. Tests injected transcripts into Qt and intercepted the desktop worker. Next verify a real microphone request in Live Control with an active RoChess practice game and confirm a board change.

## Roblox RoChess
Changed the chess colour threshold for outlined cream pieces, added local Game Aborted detection, timed clicks and exact opening replies to e4/d4 in Roblox. Updated both workspace and installation, preserving unrelated voice strings. Backup at the local backup folder. Installed runtime passed 68 selected tests. Local replay matched 64/64 squares after e4 and detected both aborted views. With the result check mocked for replay, the click spy recorded e7-e5 after 1.58 s. No live move was sent. Launcher and scoped Ruff passed. Next relaunch after existing work finishes and verify an active RoChess practice board accepts the move and the next turn is recognised.

## Compact Dynamic Island Replies & Choice Questions (2026-12-30, workspace)

Made long Dynamic Island replies and multiple-choice question cards stay compact on screen (`fairy/island.py`):
- Lowered `REPLY_MAX_HEIGHT` from `162` → `118` (~4 compact scrollable lines instead of 6 tall lines).
- In `heading()` / `arrange()` for `scene == "question"`: capped question headline length to `120` chars (down from `400`), stripped raw markdown (`* **...**`) from `self.question.note`, and clamped the note preview to `PEEK_ROWS` (2 lines with `…`) via `first_rows()` so choice cards never stretch across the screen.
- Added `test_long_question_note_stays_compact_and_strips_markdown` in `tests/test_island_scenes.py`.

## Streaming ElevenLabs TTS, barge-in self-cut, and false wake-word fixes (2026-12-30, workspace)

Resolved three live voice playback and microphone issues while keeping `online_voice.py`, `voice_worker.py`, `voice_audio.py`, and `wake_voice.py` 100% Qt-free:
- **True streaming ElevenLabs playback (`fairy/online_voice.py`, `fairy/voice_worker.py`):** switched `speak_elevenlabs()` to `/stream?output_format=pcm_24000` over a persistent keep-alive `httpx.Client` (single sequential thread — no concurrent prefetch race), `ELEVENLABS_FIRST_PIECE = 220`, `next_text()` draining of queued ElevenLabs sentences on a single open `OutputStream`, `eleven_v3` default + automatic `language_code="th"` for Thai text, and `played(piece, 24000)` on every 50 ms slice.
- **No mid-reply self-cut while mic is ON (`fairy/voice_worker.py`, `fairy/voice_ui.py`, `fairy/strings.py`):** added opt-in `voice_barge_in` toggle in Voice Options (default OFF `"0"`), and in `Conversation.feed()` immediately ignores all mic frames during `mode == "speaking"` when `not self.allow_barge_in` (blocking both `BargeInDetector` and `interrupted_by_name`/`name_heard` from ever cutting off speech mid-message); restored `duplex_enabled()` gating on `Voice.stream_delta()` so normal replies speak as one unbroken stream, and guarded live `final` events while `state == "speaking"`.
- **False wake-word rejection (`fairy/voice_audio.py`, `fairy/voice_worker.py`, `fairy/wake_voice.py`):** tightened PocketSphinx KWS thresholds (`low: 1e-18`, `normal: 1e-23`, `high: 1e-28`), raised minimum signal peak (`220` in `Keyword.verdict`, `180` in `wake_voice.features`), filtered rumble/noise and sub-ambient clips (`< 1.35 * ambient`) in `armed` mode, and fixed `classify()` so empty or common unrelated English verifier words return `"no"` and other non-Fairy single words never return an immediate `"yes"`.
- **Faster continuous voice reply start (`fairy/voice_ui.py`):** enabled `Voice.stream_delta()` sentence-by-sentence `speak_chunk` dispatch whenever `should_speak_reply()` is True and an armed voice process is running (no longer gated behind `voice_duplex=1`), so Fairy begins speaking sentence 1 while the LLM is still generating.

**Checked (offscreen, `.venv\Scripts\python.exe`):** `compileall` passed on `fairy/online_voice.py`, `fairy/voice_worker.py`, `fairy/voice_ui.py`, `fairy/voice_audio.py`, `fairy/wake_voice.py`; Qt-free AST check passed; `tests.test_voice`, `tests.test_voice_speed`, `tests.test_duplex`, `tests.test_window_live`, `tests.test_worker_signals`, `tests.test_wake_judge`, `tests.test_wake_voice`, `tests.test_live_mute`, `tests.test_elevenlabs_voice` ran 128 tests in 58.833s — OK (skipped=4).

**Next exact live check:** With mic ON and ElevenLabs enabled, ask a multi-sentence Thai question and confirm Fairy starts speaking sentence 1 while the reply is still streaming, finishes the full reply without cutting off over loudspeakers, and does not falsely wake during ambient room speech/silence.

## Optional ElevenLabs TTS voice (2026-12-30, workspace)

Added optional ElevenLabs online TTS alongside existing Microsoft Azure Speech and local offline TTS:
- `fairy/online_voice.py` & `fairy/voice_worker.py` (Qt-free): added ElevenLabs PCM 24 kHz streaming synthesis (`elevenlabs_audio`, `speak_elevenlabs`) with strict `voice_id`/`model_id` validation, editable model support (`eleven_flash_v2_5` default, `eleven_multilingual_v2` suggested), Windows Credential Manager helpers (`save_elevenlabs_key`, `read_elevenlabs_key`, `delete_elevenlabs_key`, `has_elevenlabs_key`), secret-scrubbed error handling, immediate `stop_event` abort + echo-cancellation `played` callback, and `dispatch_speech` routing while keeping Azure Speech 100% backward compatible.
- `fairy/voice_ui.py` & `fairy/strings.py`: added an online voice provider selector (Microsoft Azure Speech vs ElevenLabs) inside `VoiceOptions`, ElevenLabs Voice ID, editable Model ID selector, masked API key input + Delete key button, "ลองเสียง" ("Test voice") button, explicit cloud consent confirmation (`main.confirm(...)`), offline-mode gating (`web_mode == "offline"` never sends cloud TTS), and 100% Thai/English string catalog parity (1,685 keys).

**Checked (offscreen, `.venv\Scripts\python.exe`):** `compileall` passed on `fairy/online_voice.py`, `fairy/voice_worker.py`, `fairy/voice_ui.py`, `fairy/strings.py`; string parity check passed (`1685` keys); `tests.test_online_voice`, `tests.test_worker_signals`, `tests.test_voice`, `tests.test_duplex` passed. Full regression verification via `tests/test_elevenlabs_voice.py` pending `@tts-verifier`.

**Next exact live check:** Open Settings > Voice Options, enable online voice, choose ElevenLabs, enter a Voice ID and API key, confirm cloud consent, click "ลองเสียง" to verify live 24 kHz playback, then switch to Offline mode and confirm local TTS is used without network calls.

## Local Live Co-Pilot send & voice stall fix (2026-12-30, workspace)

Kept "ผู้ช่วยสด" (Live Co-Pilot) separate from plain Chat mode (`toggle_live_session` enters Control mode by default when `desktop_control == "1"`, and users can switch to Chat via `move_live_session` or turn Live OFF to return to Chat) while fixing the real local-voice stall bugs:
- `fairy/window_tools.py` (`toggle_live_session`): keeps default `control = store.preference("desktop_control", "0") == "1"` so Live Co-Pilot controls the screen, and on toggle-off cancels any stuck `voice_window_worker` and clears `capturing`, `voice.pending`, `voice.loosely`, and `pending_steer`.
- `fairy/window.py` (`MainWindow.send`, `look_at_voice_window`, `finish_voice_window`): when the user manually types a non-command message in the chat box and clicks Send (`quick_prompt is None`) during an active Live Co-Pilot Control session, automatically switches Live Co-Pilot to Chat mode (`move_live_session(self, False)`) and sends it to the Chat AI instead of blocking Send; also tracks `from_island`/`live_voice` so live voice `quick_prompt` screen questions are no longer dropped when `island.entry` is empty, and resets `voice.pending` on abort/failure.
- `fairy/voice_ui.py` & `fairy/strings.py` (`carry_out`, `_handle_event`, `send_live`, `live_control_not_order`): stops `partial` speech in Live Control from overwriting the user's chat draft only to erase it on `final`; shows a clear Thai/English notice (`live_control_not_order`) when `loose.order` classifies spoken words as non-orders instead of vanishing silently; resets `voice.pending` on refusal and ignores Fairy's own echoed words.

**Checked (offscreen, `.venv\Scripts\python.exe`):** `compileall` passed on all modified files; `test_window_live`, `test_control_model`, `test_input_modes`, `test_early_opening`, `test_island_scenes`, `test_loose_orders`, `test_worker_signals` verified.

**Next exact live check:** Launch Fairy via `Start Fairy.cmd`, turn ON "ผู้ช่วยสด" and verify screen-control commands work immediately; switch to "คุย" during Live to verify spoken + typed chat and screen questions send cleanly; then turn "ผู้ช่วยสด" OFF and confirm sending works without restarting.

## Installed chess continuation fix

Installed seven verified Python files under the installed application after backing up the six existing files to the local backup folder. The running game was left uninterrupted. Relaunch Fairy after play to load the fix. Both test_chess_resume and test_going_on passed in the workspace. 24 selected tests passed with installed Python and installed modules, including real engine Black replies to a simulated e4 on both orientations. Launcher check and scoped Ruff passed. Next verify the spoken order on the user's actual board against a computer after relaunch.

## Chess continuation in the workspace

Standard chess now separates the playing side from board orientation, recognises hollow queens and saves one unfinished position under the Fairy data directory. It checks the visible board against that position and legal replies before using it. Explicit continuation avoids the start and difficulty buttons. The local checkpoint includes side to move, castling and en passant, with no screenshot. Explicit chess requests can use it for seven days. The short recent-game shortcut lasts 30 minutes.

22 selected tests passed, including e4 followed by e5 in both orientations and a simulated restart after 40 plies plus one opponent move. The launcher check, scoped Ruff and git diff --check passed. The initial mixed board run also found a draughts timeout outside this chess-only task. No installation or live website play. Next verify against a site's computer with the user's board design after a restart.

## Version 0.5.6 (2026-12-30, Claude Code)

**Published** with the user's yes: https://github.com/Toppt349/fairy-ai/releases/tag/v0.5.6 (built from commit d7a9ee2, sha256 5194b628…7fdd, the same on GitHub). The packed runtime loads as 0.5.6. The installer itself was not run. **Next exact task:** press update in the installed Fairy and see it reach 0.5.6.

**What the user asked.** Commit to GitHub and make the installer as a small version. It holds every section below that says "not released".

**Checked.** The whole suite before the version number: 3,503 tests, none failed. `ruff check .` names 14 old findings in files this version does not touch.

## Board games on more sites (2026-12-30, Claude Code, not released)

**What the user asked.** Chess as well, on every site and not only one, and every game.

**Now** (`games.py`, `board_eye.py`, `boards.py`, `steps.py` in `fairy/freefall/`).
- A start page before the board: `Game.enter` presses "Play", "Start", "vs computer" or a level (easy, medium), each once, read by name or, where a game draws its buttons, from the picture. A menu link of that name is not pressed. Without such a button it looks further down, twice at most. "New game" is never pressed there: a game that is only covered would be lost.
- A box over the board that asks for the opponent: the easy one (`EASY`).
- `checkered` tries the six likeliest sizes, not one, measures the size twice (one pixel too much a square made a game stop half way), and looks whether the board lies some rows or columns aside. Sites that light up the pieces that may move, and boards on a dark page, were missed.
- Draughts: sites where a capture may be left, or where the turn ends after one jump.
- The last move is the end also when the site lays its result over the board at once.
- A move that the site shows late is waited for (15 s), not made again by dragging.
- "เล่นหมากรุกอีกรอบ" begins with the button for a new game; "เชส" is chess.

**Checked on real sites**, against their own computer, in a Chrome without a window and with a throw-away profile; never on the user's screen. cardgames.io chess: won in 35, 19 and 8 moves, the last two begun with "new game". 247chess.com (medium): earlier tries stopped half way; after the last fix won in 25 moves, twice, the same game move for move. 247checkers.com (medium): won in 27 moves and noticed.

**Does not work.** mathsisfun.com: the draughts board is found, but the page took neither clicks nor drags from the test; its chess waits for a tick that has no name. toytheater.com: a start picture without words. chess.com, lichess.org and Google showed a check for robots to the test Chrome and were left alone. A game that has begun cannot be taken over.

**Installed** in `D:\Fairy AI` on 2026-12-30 with the user's yes: `games.py`, `steps.py`, `boards.py`, `board_eye.py`. The files before are in `D:\Fairy AI\backup-before-chess-sites-2026-12-30`. Its own runtime loads them, reads a saved board and finds a move. Fairy has to be started again.

**Not checked, next.** The user's own screen: a chess page in front, "เล่นหมากรุกให้จบ", then "เล่นหมากรุกอีกรอบ".

## A second round of the same game (2026-12-30, Claude Code, not released)

**What the user asked.** With the change below in place, Fairy played one game and "then became stupid".

**Found** in the user's log, step pictures and that chat (read only). Tic-tac-toe on Google was won in 4 moves. After it "กดเริ่มใหม่แล้วก็เล่นอีกรอบ", "เริ่มเล่นเลย" and "เล่นเกมต่อโดยคลิก..." name no game, so they went to the pointing model, which was not sure and pressed nothing. "เล่นเกม tic tac toe ... ให้จบ กดเริ่มแล้ว" was taken for talk because it ends in "แล้ว". The online helper answered 401 or 403 each time.

**Now.**
- `steps.more_play`: another round ("new"), or begin or play on (""). `drive.game_shown`: the board game in the title of the window in front. Together they start the game by its rules. "เล่นเกมนี้ให้จบ" does the same there. Without a board it goes on as before.
- `games.play(again="new")` first presses the button for a new game. `STARTED` drops "กดเริ่มแล้ว" at the end of an order.
- A refused API key is named in the steps, instead of "ตัวช่วยไม่ตอบ".

**Checked.** New tests in `test_going_on`, `test_boards` and `test_cloud_helper`; the test files that use `drive.py` were run.

**Installed** with the user's yes (2026-12-30) into the user's own Fairy 0.5.5: `drive.py`, `steps.py`, `games.py`, `gemini_live.py`. They load with its own runtime. The old ones are in `backup-before-second-game-2026-12-30` beside it.

**Not checked, next.** The real page: "เล่นเกมนี้ให้จบ", then "เล่นอีกรอบ", in a session with Gemini Live. Games other than tic-tac-toe, chess and draughts are still left to the pointing model.

## Gemini Live hands a game over whole (2026-12-30, Claude Code, not released)

**What the user asked.** Games are never played to their end in the live session with Gemini.

**Why.** Rule 6 told Gemini to write every job as single presses and said nothing of games. The screen agent goes on to the end only when it gets an order such as "เล่นเกมนี้ให้จบ"; after "กด “Start”" the job was over, and Gemini may not repeat a job.

**Now.** Rule 6 in `gemini_live.py`: a game, a quiz or work to be done until it is over is one job, in the user's own words. `_whole` in `live_bridge.py` for when Gemini does not follow it: if the user's words are such work (`steps.going_on`) and Gemini's are not, the user's words are handed over, once.

**Checked.** A new test in `tests/test_live_task.py`, with that file, `test_gemini_live`, `test_window_live` and `test_going_on`. No real Gemini was used.

**Installed** with the user's yes (2026-12-30) into the user's own Fairy 0.5.5, only these two files; they load with its own runtime. The old ones are in `backup-before-live-games-2026-12-30` beside it.

**Not checked, next.** A real session with Gemini Live in Control mode, a simple game in front: "เล่นเกมนี้ให้จบ". It must go on by itself. Games that need fast presses are still not possible.

## Screen control: audit of 15 points, pictures of each step (2026-12-30, Claude Code, not released)

**What the user asked.** Audit the existing screen control against 15 points, then add what is missing without rewriting what works.

**Found.** Nearly all of it was there. Missing: pictures of each step; a dry run longer than one step; the corner stop where moving the mouse is allowed; noticing A, B, A, B; a longer wait for a page still changing; a switch for the names from Windows; tests for 125 and 150 % and a monitor on the left.

**Now** (in `fairy/freefall/`).
- `trace.py`: a folder a job in `control-steps`: `01-before.jpg` with the red circle, `01-after.jpg`, `steps.jsonl`. Typed text is written only as its length.
- `drive.py`: `preview` (dry run, up to 15 steps), `_circling` (warned at the second repeated turn in a row, stopped at the fourth), `_settle` up to 1.0 s, `drive_marks`.
- `input.py`: `in_corner`. `profiles.py`: speeds, `ui_mode`, `turn_based_mode`; no setting chooses a mode yet, and `hybrid_realtime_mode` raises NotImplementedError.
- Left as it was on purpose: the shape of the model's answer (no `observation`, `reason`, `state_patch`), since a small model on this PC would write more at every step. The code keeps the plan and the steps done.

**Checked.** 17 new tests in `tests/test_control_loop.py`. A dry run of 8 steps on a made-up page, 2560x1440 with negative coordinates: 8 of 8 circles on the button's centre, nothing pressed. The whole suite ran in 276 modules or parts: one test in `test_going_on` failed because of the new code, was put right there, and the modules that use `drive.py` were run again.

**On the real screen** (with the user's yes, 2026-12-30): a dry run on the window in front, on the main one of two monitors, input blocked: 3 of 3 circles on the button's centre, the step that is not there was named, nothing pressed. An earlier try ended by itself when the user touched the PC. It also showed that a chain was split only for a model on this PC; a dry run now always splits it.

**Installed** with the user's yes (2026-12-30) into the user's own Fairy 0.5.5, only the files of this work; it loads with its own runtime. The old ones are in `backup-before-step-pictures-2026-12-30` beside it. The other unreleased changes (speed, character) are not in it.

**Not checked.** Real presses with the new code, the second monitor, a real 125 or 150 % monitor. On a screen that always moves, circles are not noticed and end at 40 steps. Programs that do not name their boxes cannot warn of a password box, so its picture would be kept.

## Faster: a model that left the graphics card, and connections (2026-12-29, Claude Code, not released)

**What the user asked.** Fairy faster: models on this PC and online, screen control, everything.

**What was slow** (the user's own log and usage table, read only: times and counts, no text).
- Holo wrote 5 tokens a second instead of 23 to 27, so one look took about 7 s. 18 of the 122 full answers since 27 December took over 5 s, among them nearly all of the evening of the 29th. When another program needs the card, Windows moves part of the model into RAM and does not move it back. Made to happen on purpose: 2.7 s, then 6.5 s, still 6.5 s after the other program had gone, 2.7 s once loaded again.
- Each new `httpx` client read the list of certificates again: 0.24 s, also for a model on this PC. One step of screen control makes two to four.

**Now.**
- `LocalEngine._heal`: an answer of 8 tokens or more at under half the best speed of the same model with the same layers has the model loaded again, after 8 s without a question and not in the middle of an answer (`/slots`); at most once in 5 minutes. The engine then fits what is free at that time.
- `tls.trusted()` is read once and used by the providers, the small helper, web search, the browser link and the engine.

**Checked.** With the real Holo and made-up screens: 2.5 s, 6.4 s after the other program, 2.5 s again by itself (loading took 7 s, while nobody asked). Two new tests with a stand-in engine. The whole suite: 3471 tests in 261 modules, none failed.

**Tried and left out.** Fewer layers on the card from the start (3.6 to 4.1 s each time, no better than now). The helper on the built-in AMD graphics (7.6 s instead of 4.0 on the processor). A smaller picture (960: 2.2 to 2.6 s instead of 2.7, how well it points at small things was not measured).

**Not checked.** The real screen; online models (no request was made). A model that is slow from its very first answer is not noticed.

**The online helper.** For screen control it was Gemini 2.5 Flash: 2.6 s (median of 6 answers). Groq took 0.7 s (24 answers) while it was chosen. Changed to Groq on 2026-12-29 with the user's yes, in their settings.

**Next exact task.** Start Fairy from this folder, use Control mode with a video playing in the browser, then look in `windows-control.log` for "writes slowly" and compare `model_first_chunk_ms` before and after.

## A press that never came (2026-12-29, Claude Code, not released)

**What the user asked.** In screen control it sometimes clicks and clicks and nothing happens.

**What the log of the user's PC shows** (27 to 29 December, read only). 67 presses were made; 28 were given up at the last moment with "that control was not found again. Nothing was pressed". The pointer had already shown the click. On 28 December at 22:17 the same control was refused nine times in 30 s.

**Cause.** The list of the screen and the check right before the press cut a name differently. With an automation id the whole name was compared with the one cut to 60 characters, so a longer one was refused every time. Without an id it failed for names cut at a space, with quotation marks or with invisible characters. The log holds no names, so how many of the 28 were this is not known.

**Now.** `uia.listed_name` makes both. The check looks through 8 parents instead of 4. Where only an unnamed part of the control itself lies at the point, such as a picture, the mouse presses; another control or a box over it is still refused. A control refused twice in one job is not chosen again (`Planner.not_pressed`), also when another window covers it. An error inside the press is written to the log.

**Checked.** Three new tests; the two for the press fail with the old code. Whole suite: 3,469 tests. `test_code_tools` failed once because Windows still held its temporary folder, as on 28 December, and passed alone.

**Not checked.** The user's real screen, YouTube itself. The two files were also put into the installed 0.5.5 in `D:\Fairy AI` with the user's yes; the old ones are in `backup-before-press-fix-2026-12-29` there.

**Next exact task.** Start Fairy from this folder and, with the user's yes, order "กด" with the name of a YouTube video longer than 60 characters. Then look in `windows-control.log` for "was not found again" and for lines beginning with "UIA press".

## A bolder character (2026-12-29, Claude Code, not released)

**What the user asked.** Fairy's character more distinct, as in Zenless Zone Zero. All lines are new, none copied from the game.

**How.** The traits in `persona.CHARACTER`; the added lines in `assets/character_lines.json` with `{title}` for the name she calls the user; `character.OLD_BUNDLED` replaces a copy on the PC that was never edited.

**Checked.** The tests that use the character. Four questions to the local Gemma 4 E2B on the processor: the report style shows; the model itself stays fairly formal, the added lines carry most of the character.

**Next exact task.** With Fairy restarted from this folder, chat for a while and say which lines or habits are too much or too little.

## Version 0.5.5 (2026-12-28, Claude Code)

**Published** with the user's yes: https://github.com/Toppt349/fairy-ai/releases/tag/v0.5.5 (`dist\FairyAI-Setup-0.5.5.exe`, 313 MB, built from commit 711e841). In it: the idle Island, orders carried on to their end, and the six jobs and seven audit fixes of 2026-12-28.

**Checked.** The whole suite before the version was raised: 3,464 tests in 378 parts, none failed. Every packed file is the one in Git, plus the old eye picture. All 307 modules load with the packed Python; Fairy starts from it off screen, the Island shows, an idle scene plays, no `errors.log`. Fairy's own update check offers it to 0.5.4 and 0.5.2, and her own download of it is the file built here.

**Corrected on the way.** Eleven `direct_url.json` files of pip named a folder of this PC with the Windows user name. `tools/build_installer.py` leaves them out now. The installers published before were not searched for it.

**Not checked.** Running the installer; pressing update in an installed Fairy; the real screen, mouse and microphone. Idle scenes do not play while music plays, as the Island shows the music then.

**Next exact task.** In the installed Fairy, press update and see that she comes back as 0.5.5 with chats, settings and voice. Raise `__version__` before the next build.

## Games, quizzes and stories are carried on to their end (2026-12-28, Claude Code)

**What the user asked.** Whether screen control is stable; it does not feel continuous. A game or a quiz should be played to its end from one order. Tested by a "swarm": one agent plays, one checks that it is really over, one finds the ways to say it.

**What was wrong.** The loop of 2026-12-27 took "nothing I know is left" for the end. On 27 runs of 22 made-up pages it got through 9. It stopped at start buttons, "See results", the next level, loading pages, cookie boxes and typed answers, called six unfinished pages done, and began a finished quiz again. "ให้จบ" and "จนจบ" were understood for quizzes only.

**What it does now, in Control mode, typed or spoken.**
- "เล่นเกมนี้ให้จบไปเลย", "กดอันนี้ให้จบ", "กดถัดไปจนจบ", "ตอบคำถามให้หมด" (`steps.going_on`, new kind `finish`). What stands before it is done once, what follows it only after the end: "เปิด Chrome แล้วเล่นเกมนี้ให้จบ", "เล่นเกมนี้ให้จบแล้วปิดแท็บนี้".
- `quiz.answer` presses start, answers, types short answers, ticks several boxes, checks, goes to the next page or level, waits up to 30 s for loading, scrolls down and up, closes a box in the way and does not give a wrong answer twice. Where no name says what leads on, the small Gemma chooses; risky names, sharing, settings and leaving are never offered to it.
- `ending.py` says when it is over. A button to go on always means no; then the small Gemma judges, and words such as "จบเกม" only lower its bar. The screen must still say so two seconds later. The report quotes those words. Without them it says that nothing leads on, not that it is finished.
- A drawn game, whose buttons Windows does not list, goes to the pointing model with the whole order, round after round. Before each press the picture is read for an end; where Windows cannot read Thai in pictures, as on this PC, the pointing model is asked.
- Left to the user as before: the button that hands the answers in, unless the order says "แล้วกดส่ง". Forms about the user and consent boxes are not taken for questions.

**Also corrected, from the user's own orders of today.** 'กด “title | channel”' was refused as risky, and a right press on a video waited 17 s and was called unconfirmed. "กดคีย์ ctrl+w" was refused; it now works like "ปิดแท็บนี้".

**Measured** with the real local models on pages made for this, one after the other, on a busy PC; nothing was pressed on the user's screen.
- 28 kinds of pages (start buttons, tick boxes, typed answers, loading, cookie boxes, levels, stories, clickers and more): all 28 were really over at the end, nothing was pressed afterwards, 10 to 81 s each. 26 were reported as finished with the words on the page. Two clickers that end with "ต้นไม้โตเต็มที่แล้ว!" were reported as "nothing leads on". The two pages with a button that hands the answers in were run with "แล้วกดส่ง".
- The same small game ordered through Fairy's own window. With buttons that Windows lists, 2 of 2 in 10 to 12 s. Only drawn, 2 of 2 with four right presses and none after the end, about 100 s. Two versions before it pressed "Play again" once or twice after GAME OVER.
- Is it over? On 32 screens the checker had kept back: never "finished" too early (17), 5 of 15 ends missed. A bare "คะแนนของคุณ 3/4" is missed too.
- Whole suite: 3,464 tests in 261 modules. Eight modules failed in the first pass and passed when run again. Five of them only lacked `tests` on `PYTHONPATH` in the command. `test_code_tools` (a temporary folder in use), `test_web_agent` ("Found: no") and `test_idle_acts` (the eye followed the pointer too early) failed once with many programs running; the cause was not looked into. 30 tests in `tests/test_going_on.py`; each of 20 rules was taken out once and a test noticed every time. The last change, the bar for words of an end from 0.3 to 0.2, came after the suite; eight modules around it and eight pages were run again. Ruff reports nothing in the files changed here.

**Limits.** On a drawn game each press took 20 to 25 s on this PC, which was busy with other programs. An end told only in a drawing and in Thai was recognised in 4 of 8 pictures when asked directly, never too early in 12; otherwise the pointing model must see it itself. Personality tests and some games end without known words; then Fairy says that nothing leads on. Not understood as orders: "เอาให้จบเลย", "win this game for me"; "กดรดน้ำ 25 ครั้ง" is no counted order. All pages, pictures and orders were made up for this.

**Not checked.** The user's real screen and mouse, real websites with this new loop, and an online model as the player.

**Next exact task.** With the user's yes, on the real screen in Control mode: a quiz page with "ทำแบบทดสอบนี้ให้จบ", then a simple web game with "เล่นเกมนี้ให้จบไปเลย"; watch that it stops at the end by itself, and stop one of them with a click.

## Fairy's own time on the Dynamic Island (2026-12-28, Claude Code)

**What the user asked.** Ideas for the idle Island that make Fairy look alive; after a page of eight moving samples: put them in, "like the character Fairy".

**How.** The scenes are functions of time (`idle_acts.py`), drawn inside the capsule with the user's own eye and the butterfly of `thinking3d.py`. `Whims` decides when, `Chase` follows the pointer, `idle_stage.py` puts them on the Island and ends them. Her character is that of `persona.py`: composed, deadpan, proud; after each mishap nothing happened.

| Scene | When |
|---|---|
| Looks after the pointer, and is dizzy after fast circles | Whenever she is idle |
| Juggles the glint, peeks from the corners, rolls into the wall | Every 1.5 to 3.5 minutes, only after 3 s without a key or the mouse |
| Butterfly | Every 2 to 4 hours |
| Sky (day from 6, dusk from 17, night from 19) | Once when the part of the day changes, and once after the start |
| Yawns, nods, sleeps; a few z's every 2 to 4 minutes | At the minutes set for sleeping (5) |
| Hops, bows, winks | At the first touch after she slept |

It ends within about a quarter of a second when the user types, the pointer comes to the Island, or there is anything to tell or do. It is off with motion off or in Eco, and hidden with the Island over a full-screen program. The switch `island_play` and a button that shows the scenes one by one are in Settings beside the eye's switch.

**Cost, measured on a real Windows window outside the visible screen.** Three runs while the PC was busy with other programs, so the numbers vary. Resting: 16 pictures a second with and without the new part, 2 to 11 % of one core either way. While the pointer moves: 17 to 23 %. During a scene: 19 to 34 %, about 2 % of the whole PC (16 threads) at most. The drawing is done by the processor.

**Checked, off screen.** The whole suite passed: 3,443 tests, 21 of them new (`tests/test_idle_acts.py`). Pictures of ten moments of every scene, drawn by the real Island with the old eye, were looked at.

**Not checked.** On the visible screen, with the user's real mouse; monitors with different scaling; how often feels right.

## Six jobs at once: settings, code page, uninstalling, Island, own voice, screen control (2026-12-28, Claude Code)

**What the user asked.** Split the work among agents ("swarm"): settings and the choice of models easier to use, a redesigned code page, proof that deleting a model really removes it, the live assistant under "เพิ่มเติม" on the Island, steadier screen control, and Fairy no longer stopping because the microphone hears her own voice.

**How.** Six branches from 1b5a9a7, one job each, joined without conflicts. The joined code was then read and tested again as a whole. Released in version 0.5.5.

| Job | Now | Where |
|---|---|---|
| Settings | First tab "หน้าที่": one row per job, with the model really used; one question about what Fairy may do on the screen | `roles.py`, `settings.py` |
| Uninstalling | Engines closed, files checked after deleting, space given back is told; a file in use stays in the list | `uninstall.py`, `model_files.py` |
| Island | "ผู้ช่วยสด" under "เพิ่มเติม"; its stop is the first switch while it is on | `island.py` |
| Own voice | The sound is compared with what is being played, then the words with what was said | `duplex.py`, `voice_worker.py` |
| Screen control | Final check up to 30 s; goes on after an unconfirmed press, a new dialog of the same program, one failed answer or picture; `clear_of_risk` | `freefall/drive.py`, `freefall/session.py` |
| Code page | Modes explained in the message box, one-row header, folded turns, undo of a single file | `code_page.py`, `code_cards.py` |

**Corrected after joining.** An order to stop was dropped when Fairy had just said that word herself; `STOPS` now always passes. The vision file of a model deleted outside Fairy could not be removed. Two buttons deleted unfinished downloads; one is left. The uninstaller still promised that models are deleted, though it now asks. README and hints named places that had moved.

**Seven findings of the audit, fixed the same day on the user's word ("แก้ 1 ถึง 7").** Each began with a test that failed on the old code.

| Finding | Now | Where |
|---|---|---|
| 1 Full auto deleted outside the project unasked | Asks about paths outside, code inside the command, `npx` and other installs | `code_tools.is_risky_command` |
| 2 Fairy did not close when the Minecraft port was taken | The link cleans up also when it could not start | `minecraft_link.py` |
| 3 Thai buttons that publish were pressed | In `RISKY`, with "Don't save", "Discard" and "Shut down"; "ดูโพสต์" and "ดูการตอบกลับ" still pass | `agent.py` |
| 4 `npm test` was not found | Found through the PATH; signs that the shell of a `.cmd` file would act on, such as `&` and `%`, are refused | `code_tools.py` |
| 5 The chat never heard of MCP tools | Told of them, asks in a window that names the tool, then answers from the result | `mcp_client.py`, `mcp_bridge.py`, `mcp_ui.py` |
| 6 Stop and time limit left the command running | Ends it with all it started, within about a second | `Workspace.run`, `ProcessJob` |
| 7 A reminder on the wrong day | Next year for a date whose hour is over; a past year is refused in words | `schedule.py` |

**Checked, off screen, without the graphics card.** The whole suite passed on the joined code with the seven fixes below: 3,422 tests in 279 parts, 611 s. Ten modules that open the changed screens leave no deleted layout items behind (the crash of 0.5.3). `ruff check` shows the same 14 old findings, none new. No eye artwork was changed.

**Known limits.**
- The first reply after a start or an interruption needs about 1 to 1.5 s of speaking over before she stops. Calling the name over loudspeakers with "พูดแทรก" off is weak: 8 of 36 calls were heard in the test of that job, off the real microphone.
- Code sessions saved before this work cannot undo single files. Recent projects come from the newest 40 sessions only.
- `tools/code_snapshots.py` was neither updated nor run.
- In the mode "ทำเองอัตโนมัติ" a script that Fairy wrote inside the project runs without a question, whatever it does.
- One outside (MCP) tool per message. The chat knows the tools a server had when it was last tested; press "ทดสอบ" after an update of the server.
- Findings 8 to 14 of the audit (files emptied by a power cut while saving, old installers left behind, no way back from a backup .zip, unused code and others) are open; the user has not asked for them.

**Not checked.** Loudspeakers and the real microphone, Gemini Live, real programs under screen control, a real model being uninstalled, a real MCP server from the internet (only a small one of our own), the packed installer.

**Next exact task.** The seven trials at the top of ROADMAP.md, own voice first.

## The crash when hand control is switched on (2026-12-27, Claude Code, version 0.5.4)

**What the user asked.** "แก้เลย": correct the rare crash noted under version 0.5.3.

**Cause, proven.** One line of the Island that came with 0.5.3 (`sync` in `fairy/island.py`, counting the switches of the second row with `itemAt()`). PySide keeps an object for everything `itemAt()` hands out. Hand control moves its button to the first row; Qt then deletes the button's old place, and PySide is not told. The next Qt object Python makes at that address is taken for the deleted one, and the program ends (null read in `PySide::SignalManager::retrieveMetaObject`). The camera's new thread was only the usual victim, so it was left as it is. The first guess (an old thread still ending) was wrong, and so was "also in 0.5.2": that version leaves nothing behind. Others report the same fault of PySide 6.10 and 6.11: https://forum.qt.io/topic/164861.

**What changed.** The buttons themselves are counted (`indexOf`, `isHidden`). Rule for later: no `itemAt()` on a layout whose widgets move to another one, and no `addLayout()` of a filled row whose widgets are later moved or deleted.

**Checked, off screen, without the graphics card.**

| | 0.5.3 | Now |
|---|---|---|
| Deleted places PySide still keeps after three windows | 3, in 8 runs of 8 | 0, in 8 of 8 |
| `test_handservice`, eight at a time | 4 crashes in 74 runs | none in 80 |
| New test in `test_island_scenes` | fails 4 of 4 | passes 4 of 4 |

In a crash caught with the object named, it was such a deleted `QWidgetItem`. The same search after every test of the 111 modules that use Qt found nothing else left behind. The whole suite on a clean copy: 257 modules, 3,302 tests, none failed, no crash.

**Published** on 2026-12-27 as version 0.5.4 with the user's yes: https://github.com/Toppt349/fairy-ai/releases/tag/v0.5.4 (`dist\FairyAI-Setup-0.5.4.exe`, 313 MB, built from commit 7e03094). Every packed file is the one in Git, plus the old eye picture; all 303 modules load with the packed Python; Fairy starts from it off screen, the Island shows, `errors.log` is empty. The file on GitHub is the one built here, and Fairy's own update check offers it to 0.5.3 and 0.5.2. Raise `__version__` before the next build.

**Not checked.** The real camera and hand; running the installer; pressing update in an installed Fairy. The published 0.5.3 has the fault, for someone who switches hand control on.

**Next exact task.** With the real camera, switch hand control on and off ten times from the Island.

## Rings that missed, and presses made while unsure (2026-12-27, Claude Code)

**What the user asked.** "แก้ต่อเลย" (the presses made when the model is unsure), and that the ring for "อยู่ตรงไหน" sometimes misses.

**Rings.** There were three ways to a ring, each with its own finder. Now all three use `ar_screen.find` or `ar_screen.aim`.

| Cause | Now |
|---|---|
| Names compared by likeness: "ปิดเสียง" circled Close, "Save" could be Share | Thai and English names of the whole thing said, whole words, numbers must agree; likeness only for names over four letters |
| Gemini Live drew its own estimate of the place | It also gives the name; the real control (or the text read there) is circled. Without one, its point is drawn and it is told that this is an estimate |
| Text was read from the screen under the mouse | The screen the window is on |
| A slow reader that stopped at 130 names | The bulk reader: 240 names in 0.09 s on the same page |
| No such name on the screen | The small model says which name is meant; Fairy says "น่าจะเป็น" |

**Presses.** Measured first: 44 requests to the real small model (Gemma 4 E2B). When the button was not there it still named one, up to 0.86 sure; when it was there, 26 of 27 answers were right and at least 0.93 sure. The old rule pressed from 0.5, and below that too when nobody else had an answer.
- `picker.FIRM` (0.9): pressed at once. Below it only when the button carries the name said, when it is 0.7 sure and a word of the request is in the name, or when it is a menu or a settings button and the small model says that it leads there (`steps.OPENS`, `picker.leads`).
- When the small model finds no such button, the pointing model must be 0.9 sure too, unless a word of the request is in the name (`Planner.guessed`). It pressed Settings for "Start", 0.61 sure. The place where its close-up ends is looked at too (`Planner.strange`).
- A way that led nowhere no longer ends the job (`Planner.ways`): with Search open, "Podcasts" counted as done.
- Otherwise the helper is asked, if it is on. Without an answer nothing is pressed, and the report names the nearest button.
- `Planner.read_label`: a label that Windows does not list, as in games, is looked for in the full-size picture and pressed when it stands there alone, once. Not for names that delete, send, pay or reveal. Rows of buttons are cut into single labels (`ocr_elements.pieces`). Windows on this PC reads English only.
- `steps.begins`: "1440p" is "1440p60 HD" (looked up on YouTube's own menu), "Mute" is "Mute (m)", "Page 1" is not "Page 10".
- "กดตัว K" presses the key. "ตัว X" and "ตัว O" stay pieces of a game.

**Checked, no real screen.** The rings on made-up pages: 18 of 20 right with the real small model, the other two worded as "น่าจะเป็น". The presses ran through the real window and loop on drawn screens with both real models (Holo 3.1 4B and Gemma 4 E2B). The first try showed what the rules had missed: both models named the same wrong button for "OK" (Save) and for a budget file (the PowerPoint file), so two models agreeing proves nothing, and that rule was taken out again; the close-up of the pointing model ended on Downloads for "Start"; and Windows read a row of buttons as one line. With the final code 11 of 11 orders were right, 7.0 s each: four for a missing button pressed nothing and said so, seven for a button that was there pressed it, one of them a "Start" that only the picture showed. Of 102 loose requests the small model was right 67 times of 68 from 0.9 up, 14 of 21 from 0.7, and 3 of 13 below.

**Tests.** The whole suite: 267 groups, 3,294 tests, 18:36 to 18:56. One failed, and this work had caused it: the hologram looks up windows with the same comparing of names and gave it a name without its spaces (`holo_windows.find_window`, fixed). After the last edits every group that touches screen control, rings, reading text or the main window ran again; none failed. Ruff finds nothing new in the changed files. Eighteen of the new rules taken out one at a time, in memory: a test failed each time. Changed on purpose: the test that an unsure choice is pressed when there is no helper. It is now told and not pressed.

**Not checked.** The real screen, real Gemini Live, and a real game that Windows cannot read. The PC was busy with other programs during the trial, so its times say little about speed.

**Next exact task.** Restart Fairy. In YouTube ask "ปุ่มปิดเสียงอยู่ตรงไหน" and "ปุ่มตั้งค่าอยู่ตรงไหน" and look whether the ring is on the button. Open a video and say "กด 1440p": the settings of the player should open, then the quality. Then say a button that is not there: nothing should be pressed.

## Looking back in a chat, thinking, and summaries (2026-12-27, Claude Code)

**What the user asked.** To tune the AI so that it is better at everything, thinks better and sums up better. Before that they had asked why the small model forgets what was said earlier in a chat. It went into 0.5.3 later the same day.

**Why it forgot.** Old messages were cut to fit the model, and only the user's own old lines were brought back, never Fairy's answers. "อันนั้น" always meant the last answer. Another chat was not looked at, and now and then the web was searched instead.

**What changed.**
- `context_anchor.look_back`: the trimmed exchanges a question is about (rare runs of three letters, 86 ms for 600 messages) go beside the question. `outline` gives the whole chat for "สรุปที่เราคุยกันมา". 60 messages may go along instead of 30.
- With a model on this PC only, a question about something said before also looks in other chats (`Storage.other_turns`). Nothing of another chat goes to an online model.
- `ponder.py`: a model on this PC works a hard question out in a request of its own, without Fairy's character, then answers from that. Its thoughts were read: with the whole character before it, it thought about tone and wording and hardly about the question. It applies with thinking on automatic, to a chosen level, and to "คิดให้ดีก่อนตอบ" even with thinking off; not to short questions in the Island. If the PC is too slow (under 35 characters a second) it is given up after five seconds.
- `brevity.sum_up_hint`: what matters first, once, the last agreement, the number of points asked for, no added-up numbers and no guessed names.
- `persona.without_recital` and shorter inner rules: E2B ended 10 of 15 answers by reciting how Fairy is described and used the inner rules as headings.
- `sums`: a long text to be summed up is no arithmetic (it cost 27 to 39 s).

**Measured** (made-up questions, models on this PC, the real window off screen, nothing sent to Gemini; judged by reading the answers, one run each, so a difference of one means nothing).

| Model E2B (the user's) | before | now |
|---|---|---|
| Ten questions never tuned on (`mind3`) | 4 right | 6 right |
| Eleven others, looked at while tuning (`mind2`) | 5 right | 6 right |
| First word of such an answer | mostly under 1 s | 5 to 16 s |
| The four summaries in `mind2`: length | 567 to 1,318 characters | 413 to 649 |

- Chat memory with E2B: 12 of 12 right on the first run; before, with E4B, it was wrong for what Fairy said early in a long chat, for more than 30 messages and for another chat. On a second run one of ten was wrong (the message was among 36 short ones sent along) and the two about another chat did not get their turn before the time limit. Messages further back than 12 are now pointed out as well (`NEAR`); after that the failed one and the two about another chat were right (one run each).
- The first wording for summaries was short but dropped what had been agreed; the present one keeps it. One of the six now read still ended with a line about herself. The one of a file gave nothing within 200 s while other programs used the card; alone again it was right, in 102 s with the card still shared (31 s on a free one).
- E4B: 6 of 11 before on `mind2`. With the present way the first five of `mind3` were right, then other programs filled the card, it took over 30 s, and the measurement was stopped. So whether E4B is better now is not known.

**What it still cannot do.** E2B, the model the user has now, fails questions with a catch: whose name is already in the question, a flat bicycle tyre and a motorcycle taxi, washing a car 100 metres away. More thinking did not help it.

**Tests.** The whole suite on the shared folder: 257 modules, 3,276 tests, one failed: a camera question was worked out because Fairy's own note in brackets looked like the user's words. Corrected; that module passes. The whole suite again on the final code, while other sessions were testing and editing: 257 modules, 3,294 tests, four tests failed, each in its own module.
  - `test_desktop` (cancel from the Island) was not seen to fail again: 14 of 14 alone, 12 of them four at a time. The cause was not found; a busy PC is likely.
  - `test_freefall_brain` (Calculator opened while speaking) failed once more in six runs alone. It waits for a half-second timer; the cause was not looked for.
  - `test_holo_windows` failed with the `apps.py` and `ar_screen.py` that another session was editing and passed with the earlier ones. The module passes now.
  - `test_minecraft_link` still fails in most runs. By reading, the test's stand-in mod disconnects after its last message while the test goes on as if it were connected. Neither the test nor the Minecraft files were changed in this work. Not corrected.

`tests/test_ponder.py` is new.

**Not checked.** The running program with the user's own chats; Gemini and other online models with the new summary wording.

**The user's settings were not changed.** Thinking is off ("ปิด") and the model is E2B, so the extra step works only when they ask for it in words, until they choose automatic.

## Four screen orders that went wrong: pause, "the second video", search and play, new tab (2026-12-27, Claude Code)

**What the user asked.** To look for what is wrong with screen control, then "แก้เลย" for the four orders of that day whose causes were known.

| Order | What happened | Now |
|---|---|---|
| "กดหยุดเพลงก่อน" | Pause and Play in turn, eight times | "ก่อน", "เลย" are no part of a name (`steps.FOR_NOW`), so the word list finds Pause and the press ends the job. When a model chose the button and is not clear whether it leads further, a button with another name in the same place has done its work (`Planner.turned`), except a menu. For one press, a button pressed before is not pressed again. |
| "กดเล่นคลิปวิดีโอที่สองใน YouTube." | the link "YouTube" | `steps.video_number` reads the place, `uia.Internal.videos` lists the links to videos on the page in reading order, `Planner.counted` presses that one. No model. Shorts, advertisements, chapters and what is outside the page are not counted. Names of sites are no longer taken for what to play. |
| "เปิด YouTube ใน Chrome แล้วค้นหา ... และกดเล่น" | the search was lost, Play pressed on the open page | `desktop_control.on_page` cuts between the search and what follows. Playing the first result needs no screen control (`play_first`, the browser named is kept); anything else goes on from the page of results. Also "ค้นหา ... ใน YouTube แล้วกดเล่น". |
| "เปิด YouTube แท็บใหม่" | a button called YouTube | `steps.SITE_NEW_TAB`, only for a website known by its name. |

**Checked, no real screen.** The reader of videos on real YouTube pages in Claude's own browser (results, scrolled results, a channel's grid): the order and the names were right, and each was in the list of controls. That showed three faults that are fixed: the "Watch" button of an advertisement, a link half below the edge, and "2 seconds In this video ..." taken for a title. The orders themselves ran through the real loop on made-up screens. New tests fail when a fix is taken out in memory. With the real small model (Gemma 4 E2B, processor only) and a Pause that becomes Play, 5 of 5 orders ended after the one right press, 2.7 to 5.4 s.

**Tests.** The whole suite: 268 groups, 3,220 tests. Five groups did not load because the runner had not named the `tests` folder; run again with it they passed (55 tests). One test in `test_desktop` failed on the text for summaries, which another session was changing then; it passed later. After the last edit of `drive.py` the screen control modules ran again (159 tests), none failed. Ruff finds nothing in the changed files.

**Not checked.** The real screen, YouTube in the user's own Chrome while signed in, and Thai names on its pages. With fewer videos in view than the number said, the pointing model chooses as before.

**Next exact task.** Restart Fairy, open YouTube in Chrome and say: "กดเล่นคลิปวิดีโอที่สอง", "กดหยุดเพลงก่อน", "เปิด YouTube แท็บใหม่", "เปิด YouTube ใน Chrome แล้วค้นหาคำว่า รีวิวหูฟัง EP 10 และกดเล่น". Then the presses made when the model is unsure (ROADMAP.md).

## The open Island: six cards made lower and clearer (2026-12-27, Claude Code)

**What the user asked.** To look at the Dynamic Island and say what to improve; then "ทำทั้ง 6 จุด" after seeing now and suggested side by side (`docs/ui-audit/island-next.png`, local only).

**Changed** (`fairy/island.py`, `fairy/island_view.py`; height before and after at 100%):
- Permission (163, now 126): what Fairy wants to do is the headline (`confirm_label` stands in the heading). `risk_level="high"` makes the button to allow it red.
- Answer (286, now 294): lines and lists closer together, so six lines instead of about four; more below fades out. The field for the next question is under the answer (`scene` stays "reply" while it is written), with round buttons for her voice and for the switches. Copy and chat are round buttons in the heading.
- New question (135, the same): four switches; "เพิ่มเติม" (`toggle_more`) opens web, hand, pause and music in a second row, closed again the next time. While hand control is on, its switch moves to the first row, so its stop is always in view.
- Thinking (175, now 78): one row with the seconds and a round stop (`halt`). The model's name is the tooltip. A note such as "loading the model" still gets its line.
- Screen control (184, now 141): pause, the stop keys and "หยุด" in one row. The speed is now in Settings (`copilot_speed`), and still in the chat's tools and by voice.
- Question (288, now 184 with three short answers): short answers side by side or two by two, long ones one under the other (`Answer.need`).

The eye, the animations, the width and the closed capsule are as before.

**Checked, off screen.** Every card drawn by the program and looked at, at 90, 100 and 125 percent, in Thai and English, and while it opens and changes (`docs/ui-audit/island-six-done.png`, local only). New tests in `test_island_scenes` (3) and additions in `test_island_confirm` and `test_copilot_guide`; changed on purpose: steps in `test_desktop`, `test_island_brief` and `test_speech_switch` that named the old buttons. Whole suite: 263 groups, 3,268 tests, 18 skipped, three failed, while two other sessions edited files during the run (how summaries are asked for, screen control steps). The three passed when run again on the later files, with every Island test (`test_dropped_files_become_chips_and_go_with_the_next_message`, `test_words_that_only_say_now_are_no_part_of_a_name`, `test_a_video_is_chosen_by_its_place_and_pressed_once`).

**Two sizes put right the same day.** The user tried it and sent a picture: after "เพิ่มเติม" was closed the Island stayed 198 high instead of 135. The rows of switches kept their height from before one was hidden; `fit_card` now lets them measure again. Looking for the same elsewhere (24 changes of card, each compared with a settled one) found an older fault: the first answer after the start, opened by hand, was one line high; `expand` now measures it. Tests for both are in `test_island_scenes`.

**Not checked.** Narrator; 150% scaling; the other cards on the user's screen. Way back: `docs/ui-audit/before-island-six.zip`.

**Next exact task.** Start Fairy from this folder, ask something in the Island, write the next question under the answer, open "เพิ่มเติม", and give one screen order to see the pause and stop buttons.

## Version 0.5.3 (2026-12-27, Claude Code)

**What the user asked.** To put the work on GitHub as a small version, first the hearing and speaking, then the work of all sessions. Earlier the same day: only the old Fairy eye, never a new one.

**What is in it.** Everything after 0.5.2; CHANGELOG.md has the list. The first commit with this number (7242586) held only hearing and speaking. The number stayed, as nothing had been published. The 3D model is on GitHub too but not in the program. The compiled files in `plugins/minecraft-mod/bin` are now ignored by Git.

**Found by the whole suite and corrected.** One damaged line in `vision/audit.jsonl`, the camera's log, raised an error while the main window was being built, so Fairy did not open. `AuditLog.lines` now reads past the damage. It showed because test programs running side by side share one such log (`%LOCALAPPDATA%\python\vision`) and damaged it; the user's own log is whole. With the damaged log the Calculator test, noted below as failing now and then, failed 7 times of 7; after the correction it passed 7 of 7.

**Checked, on a clean copy with exactly these files.** The whole suite: 257 modules, 3,269 tests, none failed, one module crashed (below). After the correction 11 modules that touch it: 371 tests, none failed. The new test in `test_camera` fails without the correction. `test_minecraft_link`, noted below as failing in most runs, passed in all six runs of it here; nothing was changed in it.

**The installer** (`dist\FairyAI-Setup-0.5.3.exe`, 313 MB) was built from commit a80a57c: every packed file is the one in Git, plus the old eye picture; all 303 modules load with the packed Python; Fairy starts from it off screen, the Island shows, nothing in `errors.log`. The installer itself was not run.

**Known fault in this version, corrected since** (see "The crash when hand control is switched on"). `test_handservice` ended with an access violation in 3 of 34 runs; the running program could close the same way after hand control was switched on.

**Not checked.** The real screen, microphone, loudspeakers and camera.

**Published** on 2026-12-27 with the user's yes: https://github.com/Toppt349/fairy-ai/releases/tag/v0.5.3. Fairy's own update check offers it to 0.5.2, and the file there is the one built here. Raise `__version__` before the next build.

**Next exact task.** See version 0.5.5 above.

## An AI assistant's voice, and one switch for speaking (2026-12-27, Claude Code)

**What the user asked.** Find out on the internet how Fairy of Zenless Zone Zero sounds and make the voice like it; have Fairy speak her answers when they talk through the Island; make speech much easier to switch off and on. While this was made they added: never use the new Fairy eye, only the old one. Nothing here touches the eye; `eye_image()` on this PC gives the old artwork.

**What the web says.** Moegirl names the voice actors and calls her an "AI Heroine" with an "AI tone", formal like system messages, sharp-tongued. Baidu's page says "deadpan and sharp-tongued". No page that could be read tells how high, how quick or how electronic the voice is; Fandom, TV Tropes, pixiv and Siliconera refused. So the style follows that description and is not a copy. No sound of the game and no voice actor's voice was downloaded or cloned.

**What changed.**
- The style `fairy`: Young clear with three quarters of its rise and fall, 3% higher (`clear_voice.TUNES`, a new input `tune` of `speak.onnx`), then two very near copies, less boom and more edge (`voice_fx.shine`). Other styles are as before.
- `window_tools.speaks` and `set_speech`: one switch, used by the chip "เสียงพูด", the button "ปิดเสียง" in a finished answer, the spoken command and the settings. The user had `voice_read_all` on and `voice_tts` off, so whole answers were read and short ones were not. Both count now.
- `Voice.stop_speaking` also ends an answer read while the microphone is off; before, it only worked while the microphone waited for the name.
- The settings page shows seven rows and folds the rest.
- `thai_sounds.py`: "มาสเตอร์" keeps its s. Fairy's own speech engine heard "เมเตอร์" before and "master" now.

**Measured** (processor only, no sound played). Rise and fall of the four sample sentences: 3.1 semitones in the style the user has now, 2.5 in the new one. Fairy's own speech engine understood the usual sentences equally well in every strength. Words that differ only in tone (ม้า หมา มา) are where evenness costs: likeness of what was heard over six sentences 0.93 now, 0.92 light, 0.90 in the app, 0.88 strong. That is why three quarters is the default; the user heard all three and chose it too (level 2), and it is set as their reading style on this PC.

**Tests.** `tests/test_speech_switch.py` is new; taking each part out in memory makes it fail. Whole suite on a clean copy with this change alone: 3,165 tests, two failed: a list of style names that did not have the new one, and a test of mine that compared two readings sample by sample although the voice has a little chance in it. Both tests corrected (the second measures the rise and fall now: 2.9 semitones as usual, 1.0 when asked for three tenths); the program did not change after that. The four modules concerned ran again on the clean copy (48 tests) and fourteen in the shared folder (185 tests), none failed. Ruff finds nothing in the changed files.

**Not checked.** The user's ears; the real microphone, loudspeakers and Island on the screen (pictures were taken off the screen). With hand control and music both on, the Island's row holds seven names and "ฟังเสียง" and "เสียงพูด" may be cut short.

**Next acceptance task.** Restart Fairy; "ผู้ช่วย AI" is chosen already. Call her, ask something, press "ปิดเสียง" while she speaks: she stops, and the next answer is text. Say "Fairy" and "เปิดเสียงพูด": she answers aloud again.

## A reading voice close to a person's (2026-12-27, Claude Code)

**What the user asked.** An AI voice like a real person's that needs little of the graphics card. After hearing six samples the user chose "Young clear" of [Wayu Paxa TTS Edge](https://huggingface.co/wayu-ai/wayu-paxa-tts-edge).

**What changed.**
- `clear_voice.py`: the voice through ONNX Runtime on the processor, four threads. No PyTorch, no graphics card. `assets/voice/plan.onnx` and `speak.onnx` hold the calculation and point into the author's own `model.pth`, which is read as raw bytes and never unpickled. Nothing is converted on the user's PC.
- `thai_sounds.py`: text to the sounds the voice was taught with, rewritten from TLTK (Thai) with misaki's word list (English). Tables in `assets/voice/reading.npz` (2.6 MB). `tools/convert_voice.py` makes all three files, in an environment of its own.
- "โอเคค่ะ" was read "โอคะเค่": one TLTK rule never checked whether two consonants may stand together. Fixed, and ค่ะ, คะ, ครับ, นะคะ at the end always begin a word of their own.
- `voice_audio.py`: clear voice, then the older Thai voice, then Windows. If the clear voice fails in the middle, the older one goes on from that phrase. `ahead` makes the next piece while one is heard. In live talk each sentence is still an order of its own to the voice process, so there a sentence begins after about 1.4 s, as before.
- Settings: "เสียงอ่านเหมือนคนจริง" (`voice_clear`). On, once the voice is here. Switched on without it, Fairy asks and downloads (`Downloads.reading`, pinned revision, sizes and SHA-256 in `local_engine.json`).

**Measured** on this PC while the user played a game, through `speak()` with a pretend loudspeaker. No sound was played.

| What | Young clear | Older voice |
|---|---|---|
| First sentence ready, voice not loaded yet | 3.2 s | 3.2 s |
| First sentence ready, voice loaded | 1.4 s | 1.5 s |
| Memory of the voice process while reading | 548 MB | 320 MB |
| The same once the voice is let go, 30 s after the last word | 90 MB | 85 MB |

- Against the original in PyTorch: same length, sound alike 0.992 to 0.996 (the original against itself 0.991 to 0.993). The original needs 1.8 GB.
- The new reader against TLTK on 900 pieces of Fairy's own texts: 890 the same. The other ten are spaces TLTK leaves in and two readings of ours that are better.
- 76,740 odd texts (random letters, marks, half words): no error, 0.27 s at most.
- Fairy's own speech engine heard 17 usual sentences, with numbers, times and English names. 13 of 17 (one of them wholly English) came back word for word. The other four had one word written another way: ไฟล์ as ไฟ, มาสเตอร์ as มาสเตย์, เดสก์ท็อป as เดทท็อป, Deadlock as เดล็อก. Of the four sentences tried with the older voice, all four came back wrong.

**Tests.** `tests/test_clear_voice.py` is new. Whole suite on a clean copy with this change alone: 3,154 tests, one failed, a stand-in for `speak` in `test_duplex.py` that did not take the new choice. Corrected. After that and a last change to where a phrase is cut, the eleven voice and download modules ran again, on the clean copy and in the shared folder: 161 tests each, none failed. Taking the fixes out in memory makes the tests fail. Ruff finds nothing in the changed files.

**Not checked.** The user's ears and loudspeakers with the voice inside Fairy; the download itself through the new question (the files on this PC were copied in and passed Fairy's size and SHA-256 checks); other PCs. The installer's page does not offer this voice yet.

**Next acceptance task.** Restart Fairy, open "เสียงและไมโครโฟน", press "ลองฟัง" with "เสียงอ่านเหมือนคนจริง" on and then off, and have her read one long reply. Then on a PC without the voice switch it on, agree to the download and listen again.

## A helper on this PC tells the control model which button is meant (2026-12-27, Claude Code)

**What the user asked.** Gemini Live makes screen control better, because it turns a loose sentence into the right button. The same without the cloud: a small local model, chosen in the settings, that puts things simply to the model that points.

**What changed.**
- Settings: "ตัวช่วยคุมจอในเครื่อง" under the model for screen control (`control_guide`). Automatic is the smallest Gemma 4 here. Holo is not offered: it reads Thai badly. The cloud helper stays a choice of its own, off until chosen.
- `picker.PROMPT`: works out what is meant, and may answer 0, none of these. Six examples of another program are sent along.
- `steps.wish`: an order that names no press, place or text ("อยากดูที่เคยดูไป"). For these the helper is asked first, before a picture is looked at. When it is sure (0.7), the job becomes the pressing of that one button and ends with it. A menu on the way (`picker.leads`) is pressed, and then it looks again. When it is unsure, Holo works as before.
- Control mode takes such wishes even when they do not sound like an order ("กลับไปหน้าหลัก"), if the helper is there. It then has to be surer (0.85), else nothing is pressed and Fairy says so. In a live session this door stays shut, because the room is heard.

**Measured** with the real models on made-up screens, no real mouse:

| What | Before | Now |
|---|---|---|
| 10 wishes on screens the wording was not tuned on, whole orders with Holo: right | 4 | 7 |
| The same, seconds an order | 9.4 | 4.7 |
| Helper alone, 82 wishes on 14 screens: sure of / wrong among those | not measured this way | 77 / 4 |
| Helper alone, 30 orders that name the button in Thai: right | not measured | 29 |

Ten orders are few: take it as a direction. "Right" is one press, on the right button. Counting only the first press, it was 5 before. One order got worse: "เปลี่ยนไปใช้แบบวิทยาศาสตร์" pressed the menu before and is now asked about. "ไม่ให้เพื่อนได้ยินเสียงฉัน" chose Deafen instead of Mute both times. Of 53 bits of plain talk the helper was 0.85 sure of a button about once ("พรุ่งนี้ต้องตื่นเช้า" became Time & language). Qwen3-VL 2B got 17 of 47 and is not suited. Gemma E4B was not measured: too little free memory.

**Checked.** Whole suite: 268 groups, 3,207 tests, none failed. One more test was added after that and passes: a wish for which the helper picks "Delete", "ลบ", "Buy now" or "ส่ง" presses nothing and leaves that step to the user. Other new tests are in `test_picker.py`, `test_input_modes.py`, `test_cloud_helper.py`, `test_live_task.py` and `test_freefall_brain.py`. Ruff finds nothing in the changed files.

**Not checked.** The real screen, and the microphone.

**Next exact task.** Restart Fairy. In Control mode with YouTube in front, type "อยากดูว่าเมื่อวานดูอะไรไปบ้าง", then "กลับไปหน้าหลัก", then say "วันนี้เหนื่อยจัง": the last one must press nothing.

## Browser tabs: a new one, closing one, and a video in a new one (2026-12-27, Claude Code)

**What the user asked.** To press the new tab button by saying so, to press with the middle of the mouse ("เปิดวิดีโอนี้ในหน้าแท็บใหม่ให้หน่อย"), and to delete the tab that is named ("ลบแท็บนี้ทิ้ง").

**What was wrong.** "ลบแท็บนี้ทิ้ง" was not taken for an order. "กดแท็บใหม่" and "เปิดหน้าแท็บใหม่" went to the pointing model. A tab order typed in Fairy's own window was refused, because Fairy and not the browser was in front. There was no middle click at all.

**What changed.**
- `desktop_control`: more wordings for ctrl+t and ctrl+w, with "ใน Chrome" too, and a new command "tab" that closes a tab by name or number. `desktop_shortcuts.face` brings the browser used last to the front first. "This tab" never pulls a browser over another program.
- `uia.Internal.tabs`: the browser's own tabs, read in one call. Tabs that a page draws, such as the ones on YouTube, are inside the document and do not count.
- `freefall/tabs.py` (new): closes the one tab that fits, with the middle button on it. None or several: nothing is closed, and the names are listed. Afterwards the tabs are counted; a tab that stays is told, since the page may ask whether to leave.
- `steps.in_new_tab` reads "... ในแท็บใหม่" and "คลิกกลางที่ ...". The last press of the job is then made with the middle button, and the tabs are counted. A plain button inside a page has no address: it is pressed as usual and the answer says so.
- "วิดีโอนี้" is the link under the mouse. With none there, or with the mouse on Fairy, the page opens once more in a second tab.
- "เปิดแท็บใหม่แล้วเข้า YouTube" and "ค้นหา ... ในแท็บใหม่" open the page itself, which brings its own tab. Rule 6 for Gemini Live knows these orders.

**Checked.** 15 new tests in `tests/test_tabs.py`, 4 in `test_freefall_brain.py`, through the real window with a made-up screen. Whole suite: 3,198 tests, none failed; the control modules once more after the last change. Ruff finds nothing in the changed files. Read only, on the Chrome that was open: its one tab was found in 0.39 s.

**Not checked.** No key or click went to a real browser: the user was at the PC. Firefox, Edge and Opera were not open.

**Next exact task.** On the real screen in Control mode, with YouTube in front: "เปิดวิดีโอแรกในแท็บใหม่", then "ลบแท็บนี้ทิ้ง", then "ปิดแท็บ YouTube" with two YouTube tabs open.

## The chat window under the taskbar: the real cause (2026-12-27, Claude Code)

**What the user saw.** A picture, after the change of 2026-12-25: the window 1120 wide and still down through the taskbar.

**The cause.** A layout with wrapped text has a height for its width, and `MainWindow` passed that on. On Windows, Qt then corrects every change of the window's size to at least that height (`closestAcceptableGeometry`). With a chat open this was 952 to 1177 pixels, with 1032 above the taskbar. So the window grew at "restore" after full size, or when its corner was pulled, but not in an empty chat. `keep_on_screen` could not help: Qt believed 1032, Windows kept 1161. The offscreen platform does not do this correction, so the tests of 2026-12-25 passed.

**Changed.** `MainWindow.hasHeightForWidth` answers no. `keep_on_screen` stays, for a window left too low or carried to a smaller screen.

**Checked.** With the real Windows platform, the window wholly see-through and out of the mouse's way, sizes read with `GetWindowRect`: with a chat, full size and back gave 1120 x 1161 before and 1120 x 730 now; forced to 1158, opened too low, and on the second monitor it stays within 1032. At 1120 x 730, 1120 x 560 and 800 x 455 the message box and the strip at the foot are inside. Whole suite: 260 groups, 3,179 tests, 18 skipped, none failed; another session changed files of screen control during the run.

**Not checked.** The user's own window; 150% scaling. Version 0.5.2 has the fault, so a new version is needed for the installed Fairy.

**Next exact task.** In a chat with several answers, press the square twice (full size and back): the message box must stay above the taskbar.

## Screen control several times faster, and steps planned on this PC (2026-12-27, Claude Code)

**What the user asked.** The live assistant must hand orders to the screen-control AI faster, above all to the local one; local control without Gemini Live must be fast and plan well; the online helper must help well; pressing must be several times faster. (The user wrote "ChatGPT Live". There is none in Fairy, only Gemini Live and the local live assistant.)

**What was slow, from the user's own log.**
- After every press the pointing model (Holo) was asked whether it had worked, 4 to 11 s each time, also when the screen had changed at once.
- Three of Holo's 33 layers run on the processor, and the engine ran below other programs. With the processor full, one short answer took 17 s.
- Of 18 orders with several steps in everyday Thai, 13 were not split. Holo got the whole order again and again, pressed the right thing and went on to wrong ones.
- Holo wrote the name of each chat, up to 10 s, while the next order waited. At times it ran on in broken JSON for up to 25 s.
- Gemini 3 does not take "no thinking" and then thinks at length: the helper took 18 to 20 s.

**What changed.**
- A press after which the screen changes counts as done. The model is asked only when nothing changes. This holds for "แม่นยำ (ตรวจผลทุกขั้น)" too.
- While a screen job runs, the engine goes before other programs (`local_llm.hurried`), and back afterwards.
- The small Gemma splits an order into steps in about a second (`picker.plan`, `steps.written`). A grammar lets it write only words the user said; Enter is never added to a message, and a plan that does not fit is not used. Named steps then need no picture. A menu that only leads to the thing does not count as the step.
- One press described by look, place or use ("กดปุ่มที่ใช้พิมพ์เอกสาร") ends after the right press.
- Holo can only answer with commands Fairy can carry out (`local_vlm.answers`).
- Gemini Live: an order counts as over after 500 ms of silence, and resting models load while the user still speaks. No chat names are written in Control mode.
- The helper asks Gemini for "minimal" thinking, or "low" if that is refused, and gives up after 12 s instead of 20.
- Fixed on the way: a press that changed nothing could end a job of several steps.

**Measured with the real local models on a made-up screen, "แม่นยำ", processor free, whole order from sending to the answer.**

| Order | Before | Now |
|---|---|---|
| ไปหน้า Profile แล้วเข้า Settings แล้วเลือก Archive | wrong presses, stopped after 75 s | right, 3.7 s |
| เข้า History แล้วเลือก Refresh | right, then 2 presses too many, 33.6 s | right, 1.9 s |
| กด Filter แล้วกด History แล้วกด Print | right, 13.7 s | right, 1.5 s |
| กดปุ่มที่ใช้พิมพ์เอกสารออกกระดาษ | right, then one press too many, 27.4 s | right, 4.6 s |
| กดปุ่ม Import | right, 2.9 s | right, 0.8 s |

One answer of Holo with a full processor: 16.8 s before, 4.3 to 5.4 s now. Holo on 12 made-up screens: 12 right, 2.35 s each. The planner on 24 orders: 21 exactly as wanted, the other 3 usable, 1.1 s each.

**Tests.** The whole suite passed (3,174 tests). After the last changes to `drive.py`, `picker.py` and `steps.py`, every module that touches screen control or the window passed again (1,031 tests). Seven tests had expected a check by the model after a visible change. They now ask for that check on a screen that stands still, and for none on one that changes.

**Not checked.** The real screen, Gemini Live with the shorter silence (a real session is needed), and a real answer of the Gemini helper (it costs one of 20 requests a day).

**Limits.** A picture still costs about 2.5 s, so what has no name in Windows stays slower. A changed screen is not proof of the right result: the report says so. Orders to scroll, drag, draw, close, delete or play are not planned this way. When Holo itself ends a job, its closing words can be broken Thai. A smaller Holo file (Q4_K_M) might fit the card whole; the user has to agree to the download first.

**Next exact task.** Restart Fairy, Control mode, a browser with YouTube in front: "ไปหน้าประวัติ แล้วเลือกวิดีโอแรก". Then the same by voice with Gemini Live, and look whether it cuts a slow sentence in two.

## Called by name, a request is sent when it ends (2026-12-27, Claude Code)

**What the user asked.** Not in the live session but when Fairy is called by name: send what was said at once when it ends.

**What was wrong.** The words were only typed into the box and waited for Enter. The switch "voice_auto" sends them, but it was off, a live session puts it back to off at its end, and even when on it sent nothing while older words were in the box.

**What changed.** In `voice_ui.py`, `Voice.called` is set by the name and cleared by the microphone button. While it is set, every finished phrase is sent, also the ones said in the minute after an answer. Words typed before stay in the box and are not sent. If a request cannot go out (consent refused, not an order in Control mode), its words stay in the box. The switch now speaks for the microphone button only and is named so. The Code page still never sends by itself, and an online model still asks for consent. No setting of the user was changed.

**Checked.** New tests in `test_called_by_name` (6): sent from the chat and from the Island, the follow-up without the name, typed words that stay, words kept when consent is refused, the microphone button that still waits, and an order that begins a screen job. All 148 tests of `test_desktop` and the 18 other modules that touch the voice passed. The whole suite was not run again. Not checked: a real voice at the real microphone.

**Limits.** A pause of more than half a second or so ends the request. In the minute after an answer, talk in the room can be sent as well; "พอแล้ว" ends it, and "คุยต่อเนื่อง" in the voice settings turns it off. In Chat mode an order for the screen is only talked about; the mode has to be "คุมจอ". While a job runs, only stop, status, pause and resume are taken after the name.

**Next exact task.** Restart Fairy, turn the microphone on, choose "คุมจอ", say "แฟรี่", wait for the chime, say "เปิดเครื่องคิดเลข" and touch nothing.

## Work that goes on by itself: games and quizzes (2026-12-27, Claude Code)

**What the user asked.** That Fairy keeps going without an order for each step: press the right answer, go to the next page, and on and on; and play games such as chess, draughts and XO move after move.

**What it does now, in Control mode, typed or spoken.**
- "เล่น XO ไปเรื่อยๆ", "เล่นหมากฮอส", "เล่นหมากรุกจนชนะ", "play chess". Fairy finds the board in the picture, thinks with rules of her own, clicks, waits for the answer, and starts the next game with the button for it. No model and no Internet service is asked.
- "ทำแบบทดสอบนี้ให้จบ", "กดคำตอบที่ถูกแล้วกดถัดไปไปเรื่อยๆ". Every question in sight is answered, then the page is checked, turned or scrolled. Sums are worked out exactly; the rest is answered by the bigger Gemma on this PC, or by the online model when that is the chosen one for screen control. The questions never go to the helper of screen control. An answer she is not sure of has (?) in the report. The last button, which hands the answers in, is left to the user unless the order says "แล้วกดส่ง".
- "กดถัดไปเรื่อยๆ", "กดปุ่ม Next จนหมด": the same button until it is gone or nothing happens three times.
- "เล่นเกมนี้ไปเรื่อยๆ" for any other game: the ordinary model loop, round after round, until three rounds do nothing. The online helper is asked in the first round only, because the free Gemini key has 20 requests a day.
- Such work may last four hours instead of 15 minutes. A click or a key of the user stops it as before.

**Checked, on real sites in a Chrome without a window, not on the real screen.** XO (playtictactoe.org): more than ten games in a row by itself. Chess (cardgames.io): won in 20 and in 31 moves, with a pawn made a queen. Draughts (cardgames.io): won one game, finished another and began the next by itself, with chains of two jumps. Draughts (checkers.online, "Medium"): up to 20 moves, then stopped because an advertisement covered the piece to move; that level is a strong opponent. A quiz page made for this in four forms (round buttons, plain buttons, one long page, with and without handing in): 5 of 5 right each time, read through Windows as in the real program. Twenty Thai and English questions: the bigger Gemma (E4B) 20 right, 3.3 s each; the small one (E2B) 19 right, 1.3 s each. The rules of chess and English draughts give the known numbers of positions. New tests: `test_boards` and `test_going_on`. The whole suite: 252 modules. All passed, three of them only on a second run: `test_duplex` and `test_early_opening` failed while another session was changing the voice files and passed after that; `test_desktop` ran into its limit of 300 s beside a second suite and passed in four parts.

**Limits.** Chess and draughts must be at the start of a game: a crowned piece cannot be told from others. No Thai chess. What lies over the board stops the game; a box with "Not now", "Close" or "Reject all" over it is refused by itself. Some sites ask for the opponent before each game, so the next one does not begin. A question in a picture, a typed answer and several right answers are not handled. chess.com, lichess.org and Google showed a check for robots and were left alone; sites with human opponents forbid such help.

**Next exact task.** With the user's yes, on the real screen in Control mode: open playtictactoe.org and say "เล่น XO ไปเรื่อยๆ"; stop it with a click. Then a quiz page with "ทำแบบทดสอบนี้ให้จบ".

## Words said close to the microphone were cut away (2026-12-27, Claude Code)

**What the user saw.** With the mouth at the microphone, speech is sometimes not turned into text, as if the noise filter cuts too much.

**Why.** Three faults in Fairy's own listening code, before any speech model:
1. `mostly_rumble` threw a whole sentence away when more than 60 % of its energy was below 180 Hz. A close mouth booms and blows exactly there.
2. A breath or bump of 0.3 to 0.4 s before the words went to the speech model. With more bass, Qwen3-ASR made up 394 characters from it in 13 to 20 s, and the sentence waited. With the microphone button, such a sound could also end the listening.
3. The first 0.3 s of the user's own words, before the detector is sure of speech, were learned as the noise of the room. The room was mostly 0 to 15 (at most 169) and was taken for 200 to 770, so later words were "too quiet".

**What changed.** `voice_audio.voiced_seconds` looks for sound that repeats itself like a voice; what has one above 500 Hz is never rumble. `only_noise` also passes over a sound under 0.6 s without a voice above 300 Hz (short words with "อู" or "อี" have little higher up), and the microphone stays open. A block is learned as the room only when it did not become speech (`Conversation.unsure`). The speech engine may write at most 24 + 40 tokens a second of sound (the user's sentences need up to about 10 a second); more counts as nothing said.

**Checked.** The user's ten recordings, on this PC only, changed as a close microphone changes them (8 ways) and played through the listening code in four modes. Before: up to 7 of 10 sentences lost whole; now none. With Qwen3-ASR 8 or 9 of 10 come out the same as from the normal distance; Whisper turbo also gave words for every close sentence. 336 made-up winds, puffs and bumps, a hum and 864 short breaths: none is taken for speech. Very quiet speech under strong puffs is still lost (2 of 400). Short made-up words with a dark vowel are kept, except some under extreme bass. Speaking over Fairy still stops her. In the live assistant, pieces of a third to half a second after a pause can still count as too quiet (up to 2 in ten recordings). Each new test failed on the old code. The whole suite ran on a copy with only these changes, because another session is working in this folder: 3,133 tests in 264 parts, none failed.

**Not checked.** The real microphone: the closeness was calculated from recordings at a normal distance. Fast speech in English against the token limit.

**Looked at and left alone.** Whisper dropped one normal recording because it was unsure; the words it had were half wrong, so the limit is right. Cutting the bass before the speech model made almost no difference after the fixes.

**Next exact task.** Mouth almost on the microphone: three sentences with the microphone button and three in the live assistant, also after breathing into it first. Every sentence must appear.

## The model that turns speech into text was missing on some PCs (2026-12-27, Claude Code)

**What the user saw.** Some PCs have no speech-to-text model; pressing install does not put it there.

**Why.** Three reasons. The card "Whisper turbo" in the install window was not chosen by itself. The page with the AI cards is skipped on a PC where Fairy already has a model, and an update fetches nothing. Fairy herself had no way to download it: she listened first and then pointed to the README.

**What changed.** The install window chooses Whisper turbo whenever it fits on the disk with the other two. In Fairy, the microphone button, the live session and the wake word first look whether anything here can hear (`can_hear` in `fairy/voice_audio.py`). If not, the microphone stays off and Fairy asks, with name, size (1.62 GB), source, licence and folder. After a yes she downloads it with the same code as the installer, and goes on at the next start if it was cut short. Offline mode and another running download give a message instead.

**Checked.** The compiled install window on a hidden desktop, Thai and English: the card is chosen and counted in the total; before the change it was not. The real window off screen, with a stand-in for the download: press the microphone, read the question, say yes. A pretend new PC, with the real model files linked to where the download puts them: before, nothing hears; after, two recordings of the user become Thai text. The tests that use the microphone also ran as on a PC without any speech model, which showed a crash when Fairy closes just after the press; fixed, with a test.

**Found on the way.** One test of the questions about the screen failed in two whole runs and passed alone. The file name of a screen picture had only the time in seconds: the number behind it, from `monotonic_ns`, is always 0 on Windows with Python 3.12. Two pictures in one second were one file, and answering the first question deleted the picture of the second. This was there before. The name is now a random one, and a test that failed before proves it. The whole suite after all changes: 3,129 tests in 264 parts, none failed (392 s).

**Not checked.** The real 1.62 GB download through this button, another PC, and the real microphone. The phone still needs Qwen3-ASR to hear, and the extra Thai reading voice is not in the installer either.

**Next exact task.** On a PC without the model, with a version that has this: press the microphone, say yes, wait for the download, dictate one sentence. The other PCs get it only with a new release.

## Smart App Control blocks the installer on another PC (2026-12-27, Claude Code)

**What the user saw.** A picture of the Windows message for `D:\Downloads\FairyAI-Setup-0.5.2.exe`: blocked, the publisher could not be verified. It is not this PC: Smart App Control is off here and that folder does not exist.

**Why.** Windows asks Microsoft's cloud service about the program first, and when that does not know it, only a valid signature from a trusted provider lets it run. The installer and `Fairy.exe` have none. In the installed 0.5.1, 156 of 522 program files (.exe, .dll, .pyd) are not signed. There is no exception for one app. No code was changed.

**Ways to a signature** (Microsoft's pages, read on 2026-12-27). Microsoft Store as an MSIX package: free, Microsoft signs it. A bought OV certificate: about 150 to 300 USD a year. Azure Artifact Signing: about 10 USD a month, but individuals only from the USA and Canada. SignPath Foundation: free, but every part must be open source, and this repository has no license.

**Not checked.** Whether a signature on the installer and `Fairy.exe` alone is enough, or the libraries need one too; Microsoft's pages do not say. Whether the Store takes a program that controls the screen, and the character and her eye picture.

**Next exact task.** The user chooses a way. Then sign a test build and open it on a PC with Smart App Control on.

## Version 0.5.2 (2026-12-26, Claude Code)

**What the user asked.** With the work of all sessions on GitHub, to give out 0.5.2.

**What is in it.** Everything after 0.5.1 in the sections below; CHANGELOG.md has the list. The way the installer is made did not change since 0.5.1. `fairy-3d` is not in it.

**Checked.** The whole suite ran on the same program files with the old number (3,123 tests, none failed), and after the new number the six modules about versions, updates and the start. Every packed file is the one in Git, plus the eye picture. The packed program was started on a hidden desktop with a data folder of its own: `Fairy.exe` starts it, a second start ends quietly, a missing file and a crash give their message, the Island shows, nothing in `errors.log`. All 295 modules load with the packed Python.

**Published** on 2026-12-26 with the user's yes: https://github.com/Toppt349/fairy-ai/releases/tag/v0.5.2. Raise `__version__` before the next build.

**Not checked.** The installer itself was built but not run, neither new nor over an older copy. No new order was tried on the real screen, with the real microphone or the real camera.

**Next exact task.** In the installed Fairy, press update and see that she comes back as 0.5.2 with chats and models. Then "แบ่งจอ Chrome กับ Spotify" and "ย้าย Spotify ไปจอ 2" in Control mode.

## Everything together, on GitHub before the next small version (2026-12-26, Claude Code)

**What the user asked.** To commit and put everything on GitHub first, before the number of the version goes up.

**What went in.** The work of the sections below that was still uncommitted: windows to the front, to another monitor and side by side; the chat window above the taskbar; what floats over the screen in the look of the Island. The version was still 0.5.1 then.

**Checked together.** The whole suite on a separate copy of exactly these files: 3,123 tests in 264 parts, none failed (501 s). The simulated screen-control cases all passed. Ruff finds nothing new; the one finding in the changed files was on GitHub before. Everything that became public was searched for keys, e-mail addresses and paths of this PC: none.

**Not checked.** None of it was tried on the real screen in one running program; see "Not checked" in each section.

**Next exact task.** Done the same day: see version 0.5.2 above.

## A 3D model of the character, in a folder of its own (2026-12-25 to 2026-12-27, Claude Code)

**Removed (2026-12-28).** GPT-6.3 Astra worked on a copy of this folder. The user compared both models and chose that one, so `fairy-3d` is gone from this repository. Its scripts stay in the Git history (last in `1838a7d`). The chosen model lives in a folder of its own outside this repository. What follows is how the removed one was made.

**What the user asked.** A 3D model of the character on their turnaround sheet, as close to the picture as possible, that can take bones, in a separate folder only for 3D.

**What there is.** `fairy-3d/export/` holds `fairy.blend`, `fairy.glb` and `fairy.fbx`: 1.73 m tall, 5 meshes with 442,815 triangles (nearly half are the drawn outlines), 4 painted textures and 150 bones. The body has the bone names of Unity's humanoid; hair and skirt have chains of their own. In Blender the skirt goes along with the legs. Scripts make all of it from the two pictures of the user; `fairy-3d/README.md` tells the order. Fairy herself does not use the model.

**What the user said first, and the fix.** The face looked strange: eyes too far apart, odd eyeballs, an odd forehead and face shape. The flat views had hidden it. Through a normal camera the strongly rounded face turned the eyes to the sides. The face is flatter in front now, and the irises, ears, nose line, parting and temple strands follow the sheet more closely. Judge the face with `look.py --near 0.5`, never only with the flat views.

**Second round (2026-12-26).** The user chose to bring it closer to the sheet and to add nothing new; they named the hair at the back and the left lock.

- The hair lies on her back and flies outwards at the sides, as in the side views. The loose strands leave it as points.
- The left lock stands on edge along the collar, so the front view hides its lower end as the sheet does.
- Neck, parting, stars, belt loops and the light on the back of the coat follow the sheet.
- The pixels at the ends of the hair are plates traced from the sheet, one set for each view, and carry the sheet's own colours.
- The straight slabs behind her arms are gone. They only showed when the arms were raised, so look at the hair in the T-pose too.

**Third round (2026-12-27).** The user said the front is pretty and named what looks strange from the sides, from behind and from below, for this round only. Then they sent a second picture with more views, `fairy-3d/reference/sheet2.jpg` (not in Git), to lay over the model. The front stays with the first picture; sides, back and hands follow the second.

- Hands: made anew by `hands.py` as one smooth skin round the bones, with palm lines, nails, knuckles and soft shade. Ears: a shape of their own in `ear.py` with the folds inside. Neither comes from the CC0 base any more, so `extract_base.py` and `base_parts.npz` are gone.
- Hair: seen from the side and from behind it is full, with light, shade and blue ends by height as in the second picture. The curved locks behind the arms from the second round are gone too; they looked like paper. The strands beside the ears leave the ear free, and the left lock of the second round is gone. Clean lines run down from the crown into the strands; the colours of the picture smear where the head curves away from the view.
- Face: nose, lips and chin follow the profile of the second picture; no outline runs beside the nose.
- Chest softly rounded, thighs that give a little above the hem of the stockings and under the strap.
- Under the coat: the black top goes on over a softly shaded tummy into shorts with a leg, and the lining has folds. It stays covered on purpose.

**Still different.** The views of the sheet contradict each other in the width of the hair, the legs and the hem; the front view decides. An arm that swings far back sinks into the hair until the hair bones are moved out of its way.

**Not in git.** Blender, the downloads, the textures, the exported files, and the two pictures of the user.

**Checked.** Each of the three files was opened in an empty Blender: meshes, bones, at most four bones for every point, textures, height, and a picture of one pose. `fairy.blend` was also opened in a real Blender window, without and with its bones. T-pose, walking, sitting, waving and a fist were looked at from several sides. Outline beside the first sheet: front 0.83, left 0.92, back 0.77, right 0.93; beside the second, from head to thigh: front 0.89, left 0.86, back 0.89, right 0.83, three quarters 0.80 and 0.78. The sheet draws the hair about a tenth wider from the front than from behind, so the model lies between the two.

**Not checked.** Unity, Unreal, Godot and web viewers. There are no facial expressions, no VRM file and no springs for hair and cloth.

**Next exact task.** None in this repository.

## An app opens while its order is still being said (2026-12-25, Claude Code)

**What the user asked.** After a comparison with NUS Companion: make Fairy feel faster by starting simple, safe spoken orders before the sentence ends.

**What it does.** In the live assistant with the local microphone, in Control mode: in "เปิด Notepad แล้วพิมพ์...", Notepad starts opening as soon as the words after its name begin. Only installed programs are opened this way. Websites, music, typing and pressing still wait for the whole order. Gemini Live has its own voice path and is not changed.

**How.**
- `Voice.open_early` reads each preview of the speech with `desktop_control.early_launch`: the same reading as the order itself (`first_launch`), plus a sign that the job has begun ("แล้ว...", or a verb such as พิมพ์ or กด), so the name is whole. "เปิด Chrome ไม่ได้", "เปิด Chrome แล้วไม่ขึ้น" and "เปิด Chrome แล้วนะ" open nothing. Once per phrase, and only where the order would open the app without a question: control allowed, no job running, no plan preview, no "ask first", drive mode.
- `apps.open_ahead` opens it on a thread, and `apps.launch` waits for that thread. Without the wait the order started a second copy (seen in the test).
- `voice_worker`: while the words so far only open something, the next preview comes at once instead of 2.5 s later. The final words now wait in line right behind a running preview, not only after the whole pause.

**Measured (the user's ten recorded sentences and two made-up ones, played in real time to the voice process, speech engine on the processor).** A preview takes 0.4 to 1.4 s. Of the five that open an app first, all three of the user's opened 1.0 to 1.3 s before the final words came; both made-up ones were heard wrong. No app was opened by the others. The final words come as soon as before: 1.36 s after the end of speech, 1.38 s before (medians of ten each, played in turn). An order with a second preview has them 0.1 to 0.2 s later. Longer orders gain more, as the app no longer waits for the end.

**Checked.** Whole suite on this change alone: 3,095 tests, none failed; the test of the whole path (half an order, then all of it, one start) was added after that and passed. On the shared folder with the other chats' unfinished work: 487 tests of 19 related modules, none failed. Fourteen deliberate faults were all noticed. Ruff is clean on the changed files.

**Not checked, next.** The real microphone and a real app on the real screen. Say in the local live assistant, in Control mode: "เปิด Notepad แล้วพิมพ์ว่าพรุ่งนี้ประชุมสิบโมงเช้า". Notepad must appear before the sentence ends, once, and the text must land in it. `windows-control.log` says "Live order opens ... while it is still being said".

**Left out.** "เปิดเพลง... ใน Spotify" and websites could start early the same way. A wrong word in a preview can open an app that was not meant; it stays open.

## The chat window stays above the taskbar (2026-12-25, Claude Code)

**What the user asked.** The window sometimes opened down through the taskbar, and nothing at its foot could be pressed.

**Found.** The window of the user's running Fairy (0.4.0) was 1450 x 1158 at (392, 0), with 1032 above the taskbar. So the foot and the corner that makes it smaller were out of reach, and it kept that size each time it was put away and opened. No page makes the window grow (all were tried); how it got that tall is not known. Nothing ever compared the window with the screen after the start.

**Changed.** `MainWindow.keep_on_screen` makes the window fit above the taskbar and moves it in. It runs when the window opens, when it is called from the Island, the floating eye or the camera box, 0.3 s after a change of size (not while the mouse button is held), and after it is carried to a smaller screen. A window dragged half off the screen stays there until it is opened again.

**Checked.** A test with the user's own numbers. Maximized, a frameless window answers Windows with 1920 x 1032 on both monitors here, so full size does not cover the taskbar. Whole suite: 256 groups, 3,114 tests, 18 skipped; one failed (`test_minecraft_link`: its pretend mod hangs up while the test still asks, a matter of timing) and passed alone twice.

**Not checked.** The real window on the real screen; 150% scaling; a taskbar that hides itself.

**Next exact task.** Start Fairy from this folder, pull her corner down over the taskbar and let go: she must come back above it. Put her away and open her again from the Island.

## Windows: to the front, to another monitor, side by side (2026-12-25, Claude Code)

**What the user asked.** An opened program is sometimes not on top; a program that is open already should come up from the taskbar or from behind; and windows should go to monitor 1 or 2, become small, or share the screen with another program.

**Why a program stayed behind.** `apps.launch` waited until the new window existed and then said "opened", without bringing it forward. Windows lets a started program take the front only when the one that starts it may, so with a spoken order it often opened behind. Three more causes in the same place: a browser tab in front that mentions the program counted as the program; programs were matched by any word of the name, so "launcher" or "studio" was enough; and one try to come forward could lose against the user's own mouse.

**What it does now.**
- `apps.launch` brings every new window forward (`bring_front` tries again about every third of a second, for 2.6 s) and goes on waiting when a start screen closes. `allow_front` runs before a program, a website or a page of Windows Settings is started. `GENERIC` holds the words that tell no programs apart.
- `arrange.py` reads and does the orders for places: a monitor by number, "อีกจอ", "จอหลัก", "จอรอง", "จอซ้าย/ขวา", the left or right half, full size, and "แบ่งจอ" for two programs. Windows moves the window; no model is asked and the mouse is not used. `window_command` calls it, so a step of a longer job and the live assistant have it too.
- Monitor 1 is the one furthest left, the same number as in Fairy's Settings. Windows' own numbers can differ on another PC.
- "ดึง ... ขึ้นมา" is the same as opening: it shows the window that is open already. "สลับไป ..." goes by the program now, not by the title.
- A closed program is opened first. A closed browser is not when the order only says to move it, and offline mode refuses the orders that would open one.

**Checked.** 66 related modules, 1003 tests, 7 skipped, none failed; the whole suite was not run. The new tests for opening fail on the old `apps.py`. Ruff is clean on the changed files. Real windows on a desktop that is never shown, on this PC's two monitors: to the other monitor and back, both halves, from the taskbar, from full size, a window that cannot be so narrow, one with a fixed size, and a missing monitor. Each was where it was asked to be, to the pixel, in 0.1 to 0.3 s; a window that keeps its own size takes 0.8 to 1.4 s.

**Not checked, next.** Coming to the front cannot be tried on a hidden desktop, and the user was using the PC, so nothing was moved on the real screen. Try in Control mode, typed and spoken: "เปิด Spotify" while it is closed and another window is in front, "ดึง Spotify ขึ้นมา" from the taskbar, "ย้าย Spotify ไปจอ 2", "แบ่งจอ Chrome กับ Spotify".

**Left out.** Quarters, top and bottom halves, three programs, swapping monitors, and moving a window that runs as administrator: Windows refuses that, and Fairy says so. A program that opens its main window long after its start screen may open it at its own old place.

## Translating text through the camera (2026-12-25, Claude Code)

**What the user asked.** Asked what to do with AR, the user chose "แปลผ่านกล้อง": hold a thing with words up to the camera and see Thai on it.

**What it does.** "แปลผ่านกล้อง" (also "เปิดกล้องแปลให้หน่อย", "translate through the camera") or the button "แปลข้อความ" in the AR window. Fairy watches the camera until some words read the same twice, so no button has to be pressed while holding the thing up. She keeps that picture, turns it straight, cuts it to the text and writes the Thai over each sentence in the colours of the print. "ดูต้นฉบับ" takes the Thai away, "กลับไปภาพสด" goes back. The reading and drawing are in `camera/ar_text.py`, the window in `camera/ar_view.py`.

**What was measured (drawn pages, warped, blurred and with noise like a webcam's; no real camera).**
- Windows' own reader takes turned pages without trouble (30 degrees tried), but reads nothing in a mirrored picture, which is what the live view shows. The still is therefore not mirrored.
- Enlarging twice and sharpening a little: share of the text read right on a soft picture 0.42 → 0.97, at 12 px letters 0.11 → 0.95. Below about 14 px of letter size in the camera picture, or badly out of focus, it still fails.
- Handing the picture to Windows as BMP instead of PNG: 1450 → 130 ms for the same picture. That also speeds up translating the screen.
- **Holo 3.1 4B, the user's chosen model, cannot translate into Thai**: it mixes in Chinese, Arabic and Russian and can repeat one word without end, at every temperature tried. This was so for "แปลหน้าจอนี้" as well. Both now use the small Gemma 4 that already waits beside it on the processor (`MainWindow.translator`, `freefall/picker.py`): a label of 8 sentences in 8 s, no graphics card, Holo stays loaded. Gemma 4 E4B on the card does it in 3.5 s when it is the chosen model.
- That small Gemma writes the "<TAB>" of the instructions as it stands there, so every line of its answer was thrown away. It is now read.
- The whole path in Fairy's own window, with a made-up label and a menu that come closer and shake, the real reader and the real model: 8 of 8 and 5 of 5 texts, picture taken about 2 s after the thing was held still, Thai on it 11 s later the first time (the model loads) and 5.5 s the second.

**Privacy.** The picture stays on this PC and is not saved. Only the words go to an online model, after a question of its own (a yes for the screen does not count). The camera's log says each time what was read and where the words went.

**Checked.** 21 tests in `tests/test_ar_text.py`; eleven deliberate faults in a copy were all caught (the last one after a test for small print was added). Whole suite: 248 modules, 3090 tests, 18 skipped, none failed (it ran in parts, and the modules of this change ran again after the last edit). Ruff is clean on the changed files. The camera was never opened.

**Not checked, next.** A real thing before the real webcam: a food box, a printed page and a phone screen, at 20 to 40 cm, by day and by lamp. Most webcams are out of focus nearer than 30 cm; if small print fails there, try the camera at 1920 x 1080 before touching the reader. A full screen of text takes the small Gemma on the processor a minute or more.

**Left out.** Translating the moving picture, copying the text, and languages other than English: Windows here can only read English. Japanese and Chinese need their OCR pack from Windows' settings, and `source_language` then has to try them.

## Hand control that is steadier and grabs surely (2026-12-25, Claude Code)

**What the user asked.** "ทำให้สเถียรกว่านี้ ระบบควบคุมด้วยมือจับได้แม่นขึ้น": steadier, and surer at seeing the hand, clicking and holding.

**How it was measured.** `tools/hand_bench.py` moves made-up 3D hands in front of a made-up camera and runs them through Fairy's own analyser, controller, glide and a mouse that only remembers. Its noise, its misread depth and its left/right mix-ups were taken from the real MediaPipe model looking at drawn hands, times 1.5. **No real camera and no real hand were used.** 24 trials for each number, before → now, screen 1920 x 1080. "Palm + fist" is the user's own setting (aim with the palm, a fist drags), "index + pinch" the default.

| | Palm + fist, 15 fps | Palm + fist, 30 fps | Index + pinch, 15 fps | Index + pinch, 30 fps |
|---|---|---|---|---|
| Hand held still: cursor strays (px) | 10.0 → 8.5 | 9.2 → 8.0 | 19.4 → 13.0 | 18.3 → 13.6 |
| ... and wanders (px a second) | 14 → 11 | 12 → 12 | 81 → 25 | 79 → 23 |
| Lag halfway through a move (ms) | 117 → 117 | 99 → 96 | 117 → 123 | 99 → 101 |
| Arrives after the hand (ms) | 75 → 78 | 42 → 46 | 72 → 86 | 42 → 53 |
| Seconds to settle on a 24 px target | 2.35 → 2.41 | 2.22 → 2.23 | 4.12 → 3.26 | 2.92 → 2.69 |
| Quick click | 96 → 100% | 96 → 100% | 83 → 100% | 83 → 100% |
| Slow click | 100 → 100% | 83 → 100% | 21 → 100% | 21 → 100% |
| ... lands beside the target (px) | 5 → 3 | 0 → 2 | 204 → 5 | 116 → 5 |
| Click whose depth the model misreads | 0 → 100% | 0 → 100% | 0 → 100% | 0 → 100% |
| Double click | 92 → 100% | 92 → 100% | 71 → 96% | 58 → 100% |
| Drag from grab to drop | **0 → 100%** | **0 → 100%** | 75 → 100% | 58 → 100% |
| What is grabbed jumps (px) | - → 6 | - → 5 | 302 → 3 | 304 → 4 |
| A closing fist clicks by itself | 88 → 0% | 96 → 0% | 38 → 0% | 71 → 0% |

At 10 pictures a second (what the user's only saved trial really got) a drag is 96 to 100%, a click 96 to 100%, a double click 88 to 96%. In 40 minutes of made-up movement without a pinch 2 actions came by themselves, before 0: that is the price of taking touches the model misreads. The fingertip aim arrives 11 to 14 ms later than before.

Second look, with the real model's own readings of drawn hands from several sides (`HandLandmarker`, no camera): pinches that became a click 6 → 24 of 30 with the user's setting, right clicks 0 → 4 of 6 (one became a left click).

**Causes found, each with a test that fails on the old code unless noted.**
- A closing fist: the thumb passes the index and middle fingertips, which clicked, and a thumb laid over the fingers counted as held out, so nothing was ever grabbed. A closed hand is now known by its fingertips lying near the wrist (`geometry.shut`); a pinch in it is a click only if the hand opens again.
- What a pinch takes hold of jumped by the bend of the finger, and a slow pinch left its target. The aim is now the palm plus the fingertip's reach, and the reach is kept while the fingers close (`HandController.follow`).
- The model reads touching fingertips as up to 0.7 hand sizes apart in depth; the limit was 0.24. Depth counts half, and a gap that shrinks to well under what it just was, for two pictures, is a touch (`geometry.Contact`).
- A pinch let go just after 0.35 s, between two pictures, did nothing at all.
- One picture with a small gap split a pinch in two clicks.
- The model calls a closing hand left, then right. That started the smoothing anew and could end a drag. The side a hand was given first is kept while it is in view (`Analyzer.name_hands`), and a held drag follows the nearest hand.
- The dead zone let the cursor go in steps of 10 px; now it is drawn along like on a string.
- Speeds were reckoned from when a picture was ready, not from when it was taken. While hand control is on the camera is read as fast as it goes, not at the chosen 15 a second.

**Checked.** Ten new controller tests fail on the old code, as do one each for the analyser, the camera and the service; two more guard steps of this change itself. Whole suite: 247 modules, 3066 tests, 18 skipped, none failed. The limits in `Contact` were set a little wider while it ran; the six modules that use them passed again after that. Ruff is clean. The real mouse was never moved and the camera never opened.

**Not checked.** A real camera and a real hand. The model reads pinches at two of the nine angles tried too badly for any rule here, and it does not see a fist held upright and straight at the camera as closed on drawn hands. Both may differ with a real hand.

**Next exact task.** Start Fairy from this folder with `Start Fairy.cmd`, Fairy Vision, hand control, rehearsal mode ("ทดสอบท่าทางทีละท่า"; the real mouse does not move). At 15 and then 30 pictures a second: hand still for 5 s; 5 quick and 5 slow pinches, straight and turned; 3 double pinches; 3 right clicks; 5 times fist, move, open, upright and turned; cover the hand for a moment while dragging; the same from near and far. Compare the losses and stray actions with the table.

## What floats over the screen looks like the Island (2026-12-25, Claude Code)

**What the user asked.** To go on with the look after the panel beside the clock; five samples were shown first and all five were chosen.

**Changed.** `island_view.shell`, `letters` and `draw_cross` are the shared black body, letters and ×.
- **Camera beside the Island** (`camera/island_camera.py`): a black frame; the red dot, the name and the × stand in a strip under the picture. Amber when the camera fails. It grows out of the Island. 146 x 119, before 136 x 102.
- **Label while Fairy controls the screen**: it stood in its own window with a ring and a line, on top of the pointer. Now `AICursor.say` puts a few words and the step beside the eye, only with `copilot_mode`, as before. Not where Windows cannot leave the pointer out of captures. The capsule stays on the screen at its right and lower edge.
- **Pointing without pressing** (`copilot_overlay.py`): a frame of light the size of the thing (`copilot_guide.Element` now has the size), a circle where only the place is known, or an arrow. The label takes the first side where it covers no target and no other label.
- **Translation bar** (`translate_overlay.Bar`): "คำแปล | ต้นฉบับ" and ×, below the Island and following it when that opens.
- **Hand display** (`camera/hud.py`): the pointer's cyan and violet with a dark edge under every line; a sign for each gesture; violet while dragging, grey when paused, amber in rehearsal. No eye there: the user acts, not Fairy.

**Two faults of before, gone with it.** The label of the control mode was filled with the accent colour, with white words on it. The translation bar was laid over the Island. Also: long words and the drag line of the hand display could be left behind at the edge of the repainted area, and closing Fairy now closes a translation.

**Removed.** `format_callout`, `show_action`, `set_hud`, `set_theme` and the bar that nothing drew any more.

**Checked.** Every state drawn off screen by the program's own code and looked at. Whole suite: 254 groups, 3,055 tests, 18 skipped; one failed under load (`test_the_window_hears_of_the_bytes_a_few_times_a_second`, a wait that ran out) The other session changed how that test waits a minute later; with that its module passes alone. The whole suite was not run again.

**Not checked.** The real screen, a real camera and hand, 150% scaling, several monitors, a real job of screen control.

**Next exact task.** Start Fairy from this folder, open the camera, turn on hand control, then "แปลหน้าจอเป็นไทย" with the Island open, "ปุ่มบันทึกอยู่ตรงไหน" in Notepad, and one order in the live assistant's control mode.

## The first order after a rest, and the RAM a local model holds (2026-12-25, Claude Code)

**What the user asked.** What to optimize next, then to start with the slow first order of screen control, the control log that tests overwrote, and the memory NumPy reserves.

**The 56 s of 2026-12-23.** Measured with the real models, planner and engine, drawn screens, no mouse, keys or capture, no game running. Seconds of the first order that needs Holo; the ones after it took 2.3 to 2.9 s, but for the crowded card:

| Before the order | First order |
|---|---|
| Just loaded | 2.7 |
| Only 0.2 GB of RAM free | 2.9 |
| The small model still loading | 2.7 |
| The speech engine busy all the time | 3.5 |
| **Another program took the card after Holo was loaded** | **9.3, and 8.7 and 8.8 after it** |
| **Rested for the set time (10 minutes in "สมดุล")** | **8.6** |

Only the crowded card slows every answer. A game was starting on that evening, so it is the likely cause of the 56 s; not proven, because the stand-in was a second model of 2 GB, not a game. Nothing was changed for it: with the card taken, no setting makes Holo quick.

**Changed.**
- `LocalEngine.asleep` is read from the engine's own log lines. `wake()` loads a resting model again with the smallest request (`/tokenize`), without anyone waiting. `window.wake_local_model` calls it when the user begins to type (chat or Island) or to speak, first for the pointing model, then for the small one. Not for an online model, and not while something fills the screen. `ensure` wakes too. While it loads, the note says so instead of "กำลังคิด".
- `release_unused` gives Windows the RAM of a loaded model's file back (`K32EmptyWorkingSet`). The file is mapped, and Windows counted all of it although the layers were on the card. `--load-mode none` was tried and dropped: about 1.5 s slower to load, and 3 GB more reserved for the chat model.
- `fairy/__init__.py` sets `OPENBLAS_NUM_THREADS=1` before NumPy loads: 17 MB reserved instead of 499, in Fairy and in the voice process. The user's own programs in Code mode do not get this setting.
- `tests/__init__.py` gives every test run its own `LOCALAPPDATA`. Before, `python -m unittest` and `tools/run_tests.py` wrote into the user's `windows-control.log` and `browser-profile`. The real jobs that were in that log are gone. Tests of real models find them through `tests.OWN_DATA`.

**Measured after it.**

| | Before | Now |
|---|---|---|
| First order after a rest, 4 s of typing before it | 8.6 s | 4.4 s |
| RAM held by Holo | 3.8 GB | 1.0 GB |
| RAM held by the small model | 2.7 GB | 1.3 GB |
| RAM held by the chat model E4B | 4.5 GB | 0.8 GB |

Holo loads and answers as quickly as before. The first answer of E4B about a picture took 8.7 s instead of 7.7 (once each).

The real window off screen with the real models, told to rest after 4 s: one key pressed, no order sent, and Holo was back 4.4 s later, the small model 5.5 s after it. The whole suite ran on a separate checkout with only this change, because another session was changing the drawing files in this folder: 3,051 tests in 261 parts, one failure (`test_the_window_hears_of_the_bytes_a_few_times_a_second`, "the job did not finish"). It fails without this change too, and the fault was in the test: `QTest.qWait` keeps Python's lock, so the thread of the job hardly ran. With a short sleep beside it, it hung 0 times of 32 instead of 26 (four at once). The user's `windows-control.log` was not touched.

**Not checked.** The running program with the real microphone, a rest of ten real minutes (the engine was told 4 s), a real game, and a text question to E4B. The installed copy does not have this yet.

**Next exact task.** Restart Fairy from this folder, turn on Control mode, give one order, leave it for eleven minutes, then type the next one. `windows-control.log` must say "loads again after a rest" at the first key, not at the sending.
## Version 0.5.1: Fairy opens on Windows 10 (2026-12-25, Claude Code)

**What happened.** The user installed 0.5.0 on the PC where Fairy did not open and sent a photo of the new message: `AttributeError: 'NoneType' object has no attribute 'screenChanged'`.

**The cause.** `MainWindow.__init__` used `windowHandle()`, which exists only after something has asked for `winId()`. `apply_backdrop` did that by chance, but it returns early below Windows build 22621. So no version since 2026-11-21 could open on Windows 10 or Windows 11 21H2. Now the window asks for `winId()` itself.

**Checked.** The published 0.5.0 files, told that Windows is build 19045, gave the very same message; the fixed code opens the Island and the big window there. `test_the_window_opens_on_windows_10` failed before the fix. The whole suite: 3,039 tests in 260 parts, one failure under load (`test_the_window_hears_of_the_bytes_a_few_times_a_second`; its module passed three times alone). The 74 test modules with the real window ran once more as build 19045: 1,075 tests, the same one failure. The files packed for `dist/FairyAI-Setup-0.5.1.exe` start there too.

**Published** on 2026-12-25 with the user's yes: https://github.com/Toppt349/fairy-ai/releases/tag/v0.5.1. Raise `__version__` before the next build.

**Not checked.** A real Windows 10. Only the version number was imitated on this Windows 11, so a part of Windows that is really missing there would not show.

**Next exact task.** Install 0.5.1 on that PC: the Island must appear, a second press on the icon must open the chat, and one question must be answered.

## Version 0.5.0, and Fairy says why she cannot start (2026-12-25, Claude Code)

**What the user asked.** Why the installed program does not open on some other PCs, then to put everything on GitHub and make the app.

**What was found, with the installed 0.4.0 on this PC.** The runtime files are complete, a second Python 3.12 is not mixed in, and a Thai folder name works. With one file missing, `Fairy.exe` ended without a message and without a line in `errors.log`. A start that failed on 2026-12-17 on this PC was just as silent. A normal start shows only the Island (84 x 38 pixels), which can look like "it did not open". `Fairy.exe`, the installer and some libraries (NumPy, Pillow, websockets) are not signed, so Smart App Control of Windows 11 may block them, and it has no exception for one app. Which of these the other PCs have is not known.

**The change.** `Fairy.exe` runs `fairy/start.py` (standard library only). It shows the reason and notes the kind of error in `errors.log`. `packaging/launcher.cs` watches the first 20 s and tells an exit code that nobody has explained.

**Checked.** `test_start.py` (5). The staged program with the real `Fairy.exe` on a hidden desktop: a missing file and a crash are told, a good start works, a second start ends quietly. The whole suite: 3,038 tests in 260 parts, all passed. `dist/FairyAI-Setup-0.5.0.exe` is 310 MB (324,840,989 bytes). The same files under a test name were installed on a hidden desktop without AI (6,965 files, 49 s), opened by their `Fairy.exe`, stayed open with an empty `errors.log`, and were uninstalled with only the test data left.

**Published** on 2026-12-25 with the user's yes: https://github.com/Toppt349/fairy-ai/releases/tag/v0.5.0. Raise `__version__` before the next build.

**Not checked.** The 0.5.0 file itself was not opened: it would replace the user's own copy. Another PC, Windows 10, a PC with Smart App Control on, a real antivirus. A frozen first copy still makes a second start end in silence (`single.ask_to_show` only needs the connection).

**Next exact task.** Install 0.5.0 on a PC where 0.4.0 did not open, and read the message.

## The icon beside the clock has a panel in the Island's look (2026-12-25, Claude Code)

**What the user asked.** A new design for the system tray, samples first. Of three samples (`docs/ui-audit/tray-design.html`, not in Git) the user chose A, the black panel.

**What it does (`tray.py`).** `moment` names what Fairy does: ask, pause, control, think, bad, listen or ready, in that order of importance. The icon is her own eye with a sign for it (each with its own shape and a dark edge, drawn for 16 to 64 pixels), the tooltip says it, and the panel shows the words and buttons for it. The buttons call the Island's own commands. One press, left or right, opens or closes the panel; a double press opens the chat. It closes when another window gets the focus. A permission is read whole there: a request over 600 letters can only be refused from the panel. While a question window of Fairy is open, a press brings that window to the front, because it blocks the others.

**Controlled tests.** New `test_tray.py` (11). Every moment was drawn off screen from the real window in Thai and English and looked at (`docs/ui-audit/tray-panel.png`). The whole suite: 252 groups, 3,033 tests, one failure: `test_the_window_hears_of_the_bytes_a_few_times_a_second` under load; its module passed three times alone.

**Not checked.** The real taskbar: whether the panel gets the focus after a press there and closes on a press elsewhere, its place at 150%, with several monitors, with a hidden taskbar, and with the icon in the overflow of Windows 11.

**Next exact task.** Start Fairy from this folder, press the icon beside the clock, press on the desktop (the panel must close), then begin a screen job and use pause and stop in the panel.

## The installer has Fairy's own look and fetches the AI (2026-12-25, Claude Code)

**What the user asked.** A beautiful install window that recommends the local AI for this PC and installs it with one press, with a choice for the AI that controls the screen. The design (`docs/ui-audit/installer-design.png`, not in Git) was shown first and approved.

**The window (`packaging/fairy.iss`, `packaging/art.py`).** Four pages of our own over the Inno Setup wizard: welcome and folder, the AI, progress, ready. `art.py` draws the pictures at build time for five screen scales (591 files, 8.5 MB). Recommended: Gemma 4 E4B and Holo with a graphics card of 3.5 GB or more and 12 GB of memory; Gemma 4 E2B for both jobs from 7 GB of memory; else no AI. Whisper turbo is offered, not ticked. The page is left out in a silent update and when a model is installed already.

**The download (`fairy/setup_ai.py`).** The installer copies the program, then runs `python -m fairy.setup_ai` from it. It uses the same verified, resumable downloader as the settings. What was chosen stays in `setup.json` in the data folder until all of it is there. "ไว้โหลดต่อใน Fairy", the window's cross, or two minutes without the network end the installer normally, and `Downloads.setup` goes on 3 s after Fairy starts, not in offline mode. If the user stops it there, it does not come back.

**Found on the way.** `use_local_model` crashed when the settings had never been opened (`prompt_in_use`). Fixed in `window.py`, with a test.

**Tried on a hidden desktop** with a separate test name, a small package and stand-in downloads: all fetched, put off, the cross while downloading, no AI, the network lost twice, a second installation over the first, a silent update, a program that holds the files, 150 % on a PC without a graphics card, a folder on another drive, uninstalling. Then once the whole real program (1.17 GB, 6,964 files, installer 310 MB) without AI: copied in 79 s, its window and the download helper start from the installed folder, and uninstalling left no file of the program.

**Controlled tests.** The whole suite: 3,033 tests in 259 parts, all passed. New: `test_setup_ai.py`, and cases in `test_uninstall.py` and `test_local_unload.py`. The build script itself ran up to the compiler without writing its file.

**Not checked.** A real download of gigabytes through the installer. The window on the real screen: the colour of the title bar cannot be seen on the hidden desktop. Whisper from the installer's folder with a real microphone. Narrator.

**Building.** `tools/build_installer.py` writes `dist/FairyAI-Setup-<version>.exe`. Raise `__version__` before a build, or it writes over a published installer.

Next exact task: the user opens the installer on the real screen, looks at the title bar, leaves the recommended models ticked and lets it finish. Fairy must then answer one question without any other setup.

## Sums, web search, files and spoken words with the local model (2026-12-25, Claude Code)

**What the user asked.** Tune the code, not the model, so that Fairy searches the web better, talks smoothly, makes slides, handles files, folders, pictures, sound and video, writes code, understands loosely spoken words and calculates well. Measure, repair, measure again.

**The idea.** The program does the exact work and the model only words it.

- **Sums (`sums.py`, `ChatWorker.work_out`).** A plain expression is worked out without a model, for every provider. For a word problem a local model writes the formulas and the program works them out. Only numbers, names and a fixed list of functions are accepted. Foreign money without a given rate is left to the web.
- **Tables (`tables.py`).** Totals, averages, groups and months of CSV and Excel files come from every row. Empty Excel cells keep their column. `shortcut:` .ods files are only read as text.
- **Folders and videos (`folder_files.py`, `video_files.py`).** A folder is counted and listed, and the files nearest to the question are read. Files named like secrets are listed, never opened. A video is a local transcript and 4 stills (6 online).
- **Web search.** The main fault: with the local model many answers ended in "ข้อความยาวเกินบริบทของโมเดล". Such a request is now sent again with less (`providers.lighter`), and Gemma no longer has the 4,096 limit. Slow pages and engines are not waited for, pages about something else are left out, and a question that leans on the chat gets its own search words. The exchange rate shortcut never worked (its address had moved). "ใครชนะ" was cut inside the word.
- **Words.** Reminders know dates, named days and a corrected time. A length asked for ("3 ประโยค") is told to the model exactly. The next question about a file still has its notes and pictures.
- **Slides.** The offered sources are kept when the model names none. A short deck has no empty section slide.
- **Code mode.** The history given back to the model had lost the indentation of its own code, so it copied the wrong spaces. Kept now. Also: text copied with line numbers is accepted, lines without the indentation of their place are moved in, a plan without its verb counts, a missing test folder is no failure of the change, and a question of the user is not handed back once.

**Live results.** Model gemma-4-E4B on this PC's graphics card, made-up questions, real web pages, no Gemini request. "New" questions were not used for tuning before their first run. "Old" is the untouched program of the same night.

| | Old | Now |
|---|---|---|
| Sums, new questions | 2 of 10 | 10 of 10 (one after a repair) |
| Spoken and messy words, new | 5 of 6 | 6 of 6 (one after a repair) |
| Web questions in the chat | 6 of 10 | 10 of 10 (two after a repair) |
| Coding tasks, 14 tasks twice | 20 of 28 | 22 of 28 |

- The answers were checked by rules (a number or a name that must be there), not read one by one by a person. One web answer added a needless remark about "conflicting" sources.
- **The coding result is within chance.** The same task passes in one run and fails in the next. Do not call it better.
- A web answer starts after about 11 to 25 s, before 24 to 32 s in the answers that came at all.
- Slides: 6 in 43 s with 4 sources, 8 in 71 s with 2 sources.

**Controlled tests.** The whole suite: 3,004 tests in 243 modules, all passed. New: `test_sums.py`, `test_attached_data.py`, and cases in the coding and engine tests.

**Not checked.** Gemini and the other online models with these changes. The running window with a real folder, video or Excel file of the user. Long videos. Once the local model said it had saved something it had not; it did not happen again in 8 tries, so nothing was changed for it.

**Next exact task.** The user closes and opens Fairy, attaches one real folder, one video and one Excel file, and asks for a total. Then, with the user's yes to spend the requests, the 10 web and 10 sum questions with Gemini.

## The local live assistant understands everyday words, and takes over from Gemini Live (2026-12-25, Claude Code)

**What the user asked.** Items 2 and 3 of my list: a small local model that turns a loosely spoken order into a clear one, measured first; and going on locally when the quota of Gemini Live is used up.

**Found.** This is a main reason why the local way felt less clever than Gemini Live: in Control mode the live microphone takes only words that look like an order (กด, เลื่อน, เปิด …). Of 48 made-up spoken orders such as "เสียงดังไปหน่อย" 42 were dropped without a word.

**Everyday words (`freefall/loose.py`, `voice_ui.submit_live`, `make_out`, `carry_out`).** Words that the patterns refuse go to the small text model that already helps to choose buttons (gemma-4-E2B, on the processor). It names one of 20 things or none: sound, music, scrolling, back, reload, tabs, zoom, copy, undo, save, minimize, fill the screen, or "something this program shows", which goes to the control model as said. Nothing on the list deletes, closes or sends, because talk in the room can be mistaken. Clear orders do not wait for it. An answer after 6 s, or after something else was said, is dropped. Without that model nothing changes.
- She shows "เข้าใจว่า: ลดเสียงลง" but says only "รับทราบค่ะ": with an open microphone an order said aloud could be heard as the next one. For the same reason words that are part of what she said last are not asked about.
- "อีกที", "ทำแบบเมื่อกี้อีกที" repeat the last order by a rule: the model took them for undo.
- Talk among waiting orders no longer holds up the order after it.

**Orders it needed.** Louder and quieter now press the key five times (10 of 100; once was 2) for typed and spoken orders, not for the buttons of the phone and the Island. New: "ซูมเข้า", "ซูมออก". Fixed: "เพลงก่อนหน้า" lost "น้า" as a polite ending.

**Quota (`window_live.go_on_here`).** When Google closes the session because of the quota (its texts say quota, exhausted or depleted), the session goes on with this PC's microphone and the local model, and says so. A job that was running goes on. Any other fault ends the session as before.

**Measured, with the real model and made-up sentences, sureness of 0.7 or more.** The second set was not used for the wording.

| | First set | Second set |
|---|---|---|
| Orders: right / wrong / left alone | 19 / 0 / 4 of 23 | 17 / 0 / 7 of 24 |
| Something the program shows, by its name | 6 / 0 / 2 of 8 | 4 / 1 / 3 of 8 |
| Talk in the room taken for an order | 0 of 16 | 0 of 16 |

The wrong one was "ใช้เครื่องมือยางลบหน่อย", taken for undo. One question takes about 0.5 s, the first one up to 4 s. From the heard words to the key, in the real window with the real model and a stand-in for the keys: eight of eight sentences as meant.

**Checked.** 17 new tests in `test_loose_orders`; those for the quota failed before the change. The whole suite: 255 groups, 2,967 tests, four that failed. `test_the_window_hears_of_the_bytes_a_few_times_a_second` also failed alone while the suite ran, and passed three times once the PC was quiet. `test_research_route_persists_only_retrieved_citations`, `test_the_evidence_check_defaults_to_no` and `test_exchange_rates_thai_and_english` belong to unfinished work of another session in `worker.py`, `research.py` and `research_direct.py`, changed during the run; left to it. That work is finished now: on the combined code of both sessions `test_research`, `test_research_direct` and `test_desktop` (179 tests, 3 skipped) and seven modules around this work, `test_local_llm_ui` included (95 tests), all passed.

**Not verified.** The real microphone, the real screen, a quota that really ran out, and the echo of her own voice with "พูดแทรก" switched on.

Next exact task: restart Fairy, turn on ผู้ช่วยสด with this PC's engine in Control mode, play a YouTube video and say "เสียงดังไปหน่อย", "ขอดูข้างล่างหน่อย", "ตัวหนังสือเล็กจัง", "อีกที", then talk about something else for a minute: it must do nothing.

## Fairy's own pointer, and the chosen animation everywhere she works (2026-12-25, Claude Code)

**What the user asked.** A mouse pointer for screen control in Fairy's look, with motion for moving, clicking, scrolling and everything else; and that the thinking animation chosen in Settings is also the one seen while Fairy thinks or controls the screen.

**The pointer (`ai_cursor.py`).** A glowing arrow in the Island's colours whose white heart lies exactly under the white arrow of Windows, and a small black capsule with the original eye that flies behind it. It has a sign for move, click, right click, double click, drag, scroll (four ways), typing and keys, and a calm light while Fairy only thinks. A press is drawn when the arrow arrives. `AICursor.handle` lists the kinds; the drive (`show_input`), replays, and simple orders (`desktop_control.execute`, `drive.scroll`) all send them. The worker sends "hide" at the end of every job. The cursor of Windows itself is not changed.

**Left out of captures.** The window has `WDA_EXCLUDEFROMCAPTURE`: Fairy compares screen pictures to see whether a page moved, and a moving pointer would count as a change. Where Windows refuses, scrolling shows no sign and nothing moves while Fairy looks. It also means that recordings and shared screens do not show the pointer.

**The animation.** Cause: the choice was used only until the first word of an answer; answering and screen control had fixed blocks or a ring. Now `ActivityDots.CHOSEN` covers both, the step count stays beside it as words, and the ring is left for a paused job. The chat bubble shows the same picture in place of three dots.

**Checked.** Every sign drawn off screen on a light and a dark page and looked at, and all 21 animations in the chat in both themes. Windows accepts the capture setting for this kind of window (tested on one that was never shown). The whole suite: 247 groups, 2,950 tests, three failures. One was a fake agent without `point` in `test_desktop_shortcuts` (fixed). `test_the_window_hears_of_the_bytes_a_few_times_a_second` failed under load and passed three times alone. `test_the_evidence_check_defaults_to_no` fails because another session was changing `ChatWorker.needs_evidence` at that time; left to it.

**Not verified.** The pointer on the real screen during a real job, screens at 150%, and two monitors with different scaling. `copilot_overlay` (the Co-Pilot ring) is still seen by captures.

Next exact task: restart Fairy, choose Control mode, give one order with a click, typing and scrolling, and watch the pointer and the Island.

## Fairy saves only clean examples of screen jobs (2026-12-25, Claude Code)

**What the user asked.** Whether to teach Fairy more about screen control, then to take out what was wrong ("ลบ 47 เรื่อง"), then "แก้เลย" for the way examples are saved.

**Found.** Fairy saves each finished screen job as an example (`desktop_playbooks`). The user had 68, about 19 KB. Read one by one, 47 were no use: "Don't save" pressed on the way, whole Notepad pages emptied, buttons kept as numbers, titles of that day's clips, "เลื่อนลง" kept as up. 17 of them were marked verified, which only means that the job ended right.
- Control mode writes a press as `คลิก (x,y) “name”`, but `desktop_trainer` only read "Clicked name". So every press in the present control mode was left out of its example, and a press on "ส่ง" was not seen as risky.
- The local control mode never reads the examples: `run_agent` puts `playbook_hint` in `agent.guidance`, which only the old loop uses. Only Gemini Live in Control mode gets some (verified ones, 750 characters). The user was asked and said "ยังก่อน" to connecting them.

**Changed, in `fairy/desktop_trainer.py` only.**
- The name is read from what control mode writes.
- Nothing is saved from a job with a step that has no name (a number, a place, a drag), with "Don't save", an emptied text, a closed tab or the Start menu, or with a detour: the same press or text twice, Undo, Cancel, Clear, a taskbar button, a name longer than 40 characters, a typed number that the order does not hold, or quoted words that were never typed.
- One step alone is not saved, unless the control test confirmed it on the screen: its training loop counts those.
- Keys are compared under both names (`option+f4` is `alt+f4`).

**The user's data.** The 47 were deleted on the user's word with Fairy closed, in one transaction; no other table changed and 21 are left. The copy of all 68 and the list with reasons are in the shared notes folder (`desktop-playbooks-2026-12-25.json`, `playbooks-to-remove.md`).

**Checked.** The new tests failed before and pass now. Two older expectations were changed on purpose: a press known only by a place or a number used to be dropped or kept by its number, now the job is not saved. The 68 real examples sent through the new rules: 42 of the 47 bad ones are stopped. Of the other 5, four most likely lost a drag or a press without a name when they were saved, which the new way stops at that moment, and one is about a single file. Of the 21 good ones 7 would not be saved again: six of one step, and one that pressed the taskbar. 17 related modules, 298 tests, no failure; ruff is clean. The whole suite was not run.

**Not verified.** A real job on the real screen. A wrong choice with a clean path (Blue-gray for "สีน้ำเงิน") cannot be seen from the steps. The rules look at new examples only; a PC with old ones keeps them. The installer 0.4.0 was built before this.

Next exact task: restart Fairy, give one order of two or three presses in Control mode, and look at the newest row of `desktop_playbooks`: every press should be there by its name. Only then is it worth asking the user again about connecting the examples to control mode, with a before and after measurement.

## Version 0.4.0, and scroll orders no longer fail at random (2026-12-25, Claude Code)

**What the user asked.** To make this an app and put it on GitHub. Asked about 1.0, I advised 0.4.0 first; the user answered "ออก 0.4.0".

**Scroll orders, found in the user's own use.** Three orders at 00:11 ended with `ArgumentError` in `errors.log`. `uiautomation` sets result types on Windows' shared `gdi32`, so a picture handle above 32 bits could not be passed on. It depends on the handle Windows gives, so it only shows after a while: 247 of 3,843 pictures failed in one process, and each left two GDI objects behind. `opensky_engine._screen_api` now has its own typed copies of `user32` and `gdi32`, and `desktop_engine.capture_region`, which had the same fault without a message, uses that picture too. Checked: 4,200 of 4,200 pictures, no object left behind, same size at the screen's edges; one new test.

**Release.** The folder is a Git checkout of `Toppt349/fairy-ai` again. `.gitignore` keeps out the three folders of other projects (`freefall-0.3.0`, `open-skydive-0.1.4`, `opensky-0.9.9`) and the pictures of the UI checks. The version is in `fairy/__init__.py`, which the MCP client reads too. This PC's `.venv` had lost OpenCV, MediaPipe, Matplotlib and absl-py, so the first installer had no camera and no QR code; with the user's yes the 11 pinned files (79 MB, PyPI, checksums checked) were installed and the installer built again. An installer takes what `.venv` holds: look at its size (0.3.0 was 341 MB) before publishing.

**Checked.** The whole suite: 2,937 tests, one failure under load (`test_the_window_hears_of_the_bytes_a_few_times_a_second`; its module passes alone). After the camera libraries: 336 camera, hand, vision and phone tests passed, all four MediaPipe models read a blank picture, and a QR code read back right. A test copy of that build (own AppId and name, no uninstall step for models) was installed in a temporary folder: the installer opened Fairy there, all 286 modules and libraries loaded, 1,500 of 1,500 scroll pictures worked, no error was logged, and the uninstaller left only its own test data. The user's data was not touched. `dist/FairyAI-Setup-0.4.0.exe` is 302 MB.

**Trap.** Fairy finds its data folder through Windows, not `%LOCALAPPDATA%`. A test copy needs `portable.txt` beside `Fairy.exe`, or it opens the user's own data.

**Not verified.** A scroll order on the real screen after the fix, the camera and hand control with a real camera, and an update from 0.3.0 on another PC.

Next exact task: the user installs 0.4.0, says "เลื่อนลง" to an open web page several times, then gives one order of several steps in Control mode.

## Screen control gets more of the graphics card (2026-12-24, Claude Code)

**What the user asked.** Whether filling the card for the chat also made screen control and the live assistant quicker. It did not: Holo still had 1024 MiB kept free beside it, and 23 of 33 layers on the card. The user then said yes to giving it more.

**Changed.** `local_llm.server_args`: a model whose picture part is at most 512 MiB and is read on the card (Holo 4B: 350 MiB) leaves 512 MiB free. A bigger or unknown picture part, such as that of gemma-4-E2B (0.92 GB), still leaves the engine's own 1024: nobody measured those. This holds for "สมดุล" and "เร็ว"; "ประหยัดหน่วยความจำ" keeps its 1536.

**Checked on this PC, offline, drawn screens of 1280 x 720 with a list of 40 buttons, no game running.**

| Holo 3.1 4B | Before (5 looks) | Now (12 looks) |
|---|---|---|
| Layers on the card | 23 of 33 | 30 of 33 |
| One answer with a picture, median | 5.2 s | 3.4 s |
| One answer from the list only, median | 3.6 s | 2.3 s |
| Card memory in use, most | 3140 MiB | 3706 MiB of 4096 |

All 24 requests in a row were answered, the last with 3417 of 4096 tokens. Pictures of 1920 x 1080, bigger than Fairy sends, passed as well. Speech to text and the picker run on the CPU and are as quick as before.

Tests: one changed on purpose, failed before. `test_desktop` and 23 modules around the engine, control and the live assistant: 482 tests, one failure under load (`test_the_window_hears_of_the_bytes_a_few_times_a_second`: "the job did not finish"); alone it passed four times, and so did its module. The whole suite was not run.

**Not verified.** A real job on the real screen, and Holo while another program uses the card.

Next exact task: restart Fairy, choose Control mode, give one order of several steps, and watch "Dedicated GPU memory" of the NVIDIA card: about 3.6 GB.

## The thinking level works with the model on this PC (2026-12-24, Claude Code)

**What the user asked.** Whether the button "คิด: สูง / กลาง / ต่ำ / ปิด" really does something; then to make it work for the local model too.

**Cause.** The level went to Gemini, OpenAI, Groq, NVIDIA and LM Studio only. Fairy's own engine starts with `--reasoning off` and ignores `reasoning_effort`, so every level gave the same quick answer.

**Changed.** For chat and web answers `ChatProvider._thinking` turns the level into a budget the engine obeys (`enable_thinking` with `thinking_budget_tokens`): low 256, medium 768, high 1536, extra high 3072 tokens. 1024 tokens stay free for the answer; in a long chat the budget shrinks, and below 256 the model answers at once. "ปิด" and "อัตโนมัติ" stay as quick as before. Routing, memory, code and screen control never think. The model that steps in for an online one keeps the level (`control_model.spare`). `Running.context` tells how much the loaded model can hold. The saved choice was not touched: it is "ปิด".

**Checked on this PC with gemma-4-E4B, offline, made-up questions, each once.** The sum 250 x 3, less 15 %, plus 7 % is 682.13. The seating puzzle has two answers when "to the right of" means next to.

| Level | Sum: first word, answer | Puzzle: first word, answer |
|---|---|---|
| Off | 1.0 s, 765 (wrong) | not tried |
| Automatic | 0.3 s, 682.50 (wrong) | not tried |
| Low | 7.0 s, 704.25 (wrong) | not tried |
| Medium | 14 to 15 s, 682.13 (twice) | 18.9 s, one of two |
| High | 11.4 s in a longer chat, 682.13 | 34.6 s, both |
| Extra high | not tried | 28.8 s, both |

With 6500 characters of earlier chat (3341 tokens of 4096) there was no room to think: the answer started after 1.1 s and was wrong, but came whole. A line telling the model that its time is up did not make cut answers better, so there is none.

Tests: three new, all failed before. `test_desktop` and the 77 modules that touch the changed files pass; four tests of older stand-ins failed on the first try and led to a fix. After that last fix `test_desktop` and the 13 modules nearest to it ran again; the others did not. The whole suite was not run.

**Not verified.** The running program, a picture with thinking on, other local models, and any online provider: what Gemini does with "ปิด" is unknown (Google's page says Gemini 3 cannot stop thinking).

Next exact task: restart Fairy, choose the local model, set "คิด: กลาง" and ask the sum above: about 15 s of silence, then 682.13.

## The chat model on this PC uses the whole graphics card (2026-12-24, Claude Code)

**What the user asked.** Why the graphics card hardly moves while Fairy thinks and the RAM and CPU do; then to let the chat use it fully with screen control as fast as before.

**Cause.** Ordinary chat goes to Gemini, so nothing runs here. With a local model the engine kept 1024 MiB of the 4 GB card free for every model. Only a model whose picture part (mmproj) is read on the card needs that room. The chat model E4B has its picture part in RAM anyway, and got 31 of 43 layers; the card then waited for the CPU. "เร็ว" kept only 256 MiB free, which filled the card for the chat but pushed Holo's picture part to the CPU.

**Changed.** `local_llm.server_args`: 256 MiB stay free when no picture part goes on the card, else the engine's own 1024. `local_settings.MODES`: "fast" has no margin of its own any more, so "สมดุล" and "เร็ว" share the card the same way and differ in context, prompt memory, priority and how long a model stays. "ประหยัดหน่วยความจำ" keeps its 1536. No user setting is changed.

**Checked on this PC, offline, made-up questions, no game running.**

| | Before | Now |
|---|---|---|
| Chat model E4B, layers on the card | 31 of 43 | 43 of 43 |
| writes | 15.5 tokens/s | 41 to 44 tokens/s |
| card busy (nvidia-smi, median) | 32 % | 94 % |
| card memory in use, most | 2503 MiB | 3493 MiB (after a question of 2988 tokens) |
| Holo, a picture, "สมดุล" | 2.2 to 2.5 s | 2.4 to 2.6 s |
| Holo, a picture, "เร็ว" | 15 to 19 s | 2.2 s |

The "before" speed of the chat was measured once, with a short question only. Windows' own counter showed about 50 % while nvidia-smi showed 93 % (three looks), so Task Manager reads low. Tests: one new and three changed on purpose, all failed before; `test_desktop` and 19 other modules that touch the engine, 386 tests, no failure. The whole suite was not run for this change. Ruff is clean but for the import-order finding in `test_local_llm` that was there before.

**Not verified.** The running program with the user's own chat, a picture sent to the chat model, and the card while another program needs much of its memory (a game in a small window, video editing): the engine only looks at the free memory when it loads.

Next exact task: restart Fairy, ask one question while the Gemini requests are used up, and look at "Dedicated GPU memory" of the NVIDIA card in Task Manager: about 3 GB.

## Fairy keeps what changes, finds it in other words, and remembers how to talk (2026-12-24, Claude Code)

**What the user asked.** How good Fairy's memory and character are, what could be added, and then to build the first package that was proposed.

**Measured before, with made-up facts and no model.** Of 8 facts that changed, 6 were kept beside the old one without saying which was newer and 2 were thrown away. "จำได้ไหมว่า …" in other words than the saved ones: 0 of 6. Of 10 messages about the user 2 reached the learner. "พรุ่งนี้" was saved as "พรุ่งนี้". Wishes like "ไม่ต้องลงท้ายว่าค่ะ" were not kept at all.

**Changed.**
- `memory.outdated` finds the known fact a new one makes untrue: another answer to a question with one answer (`ONE_ONLY`: home, job, age, birthday, name, a device) or its opposite (`stance`). The learner may name one too (`replaces`), only word for word. `Storage.add_memory` puts the old row aside (`replaced_by`), so every way in does the same; `undo_memory` brings it back whole, `delete_memory` deletes both. One step back is kept.
- `memory.with_date` writes "พรุ่งนี้", "วันศุกร์หน้า", "เดือนหน้า" as real days, in `add_memory` and `update_memory`.
- `recall_reply` returns None when nothing is saved in those words but there are memories and the model may see them: the model then reads them and answers. It is told not to guess. That costs one request.
- `worth_learning` no longer needs "ฉัน/ผม/เรา". `learn_from_turn` only notes the turn (table `unlearned`, by the reply's id, gone with its chat); `learn_waiting`, once a minute, sends one request for all of them after 3 minutes without chat. A failed request is tried again after 30 minutes. With a model on this PC it waits while a program is full screen. What was said to one online model, or only to this PC, is not sent to another.
- `memory.style_wish` keeps how the user wants to be talked to, at once and without a model, in the new group "วิธีคุยกับคุณ" (`style`). `memory.block` gives these to every chat answer, apart from the facts. A model cannot set the group. A complaint made again on a later day within a week ("ตอบยาวไป") is kept the same way (`Inner.repeated`).
- "ผมไม่เข้าใจแฟนเลย" is no longer taken as a complaint about her answer, and "นักบัญชี" no longer as talk of money.

**Checked, controlled tests only.** `tests/test_memory_changes.py` (22, new). The same made-up cases again: 8 of 8 changed facts kept, 7 old ones step aside (two cats with two names both stay, as they should); 9 of 10 messages reach the learner, the tenth is about health and is refused on purpose; none of the 5 that hold nothing does. The Memory page row was drawn and looked at. Every module off screen: 239 modules, 2925 tests; one failed, because it expected the old wording ('ปีนี้' is now saved as 'ปี 2026'), and passes since it was changed on purpose. Ruff is clean on the changed files.

**Then tried with the real model on this PC** (`gemma-4-E4B-it-Q4_K_M`, all on the RTX 3050, made-up facts, nothing saved or sent out; the user's idea).
- Learning was right in 3 of 3 goes (0.5 to 2.7 s): Khon Kaen took the place of Chiang Mai, tea of coffee, the exam got its real date, and two empty messages gave nothing.
- Wishes were followed 0 times of 6. They stood far down in a long prompt whose start says "ใช้ ค่ะ หรือ คะ" and "งดคำเรียกประจำตัว", and her own earlier answers showed ค่ะ. Now `Persona.wishes` (filled by `MainWindow.talking_to`) takes those lines out, and for a model on this PC `Persona.in_the_chat`, called in `ChatProvider.stream`, says the wishes once more right before the last message and takes ค่ะ out of the earlier answers it is shown. The saved chat is not touched. Afterwards 20 of 21, in new and longer chats, and no follow-up question lost its thread.
- "จำได้ไหม" in other words: 5 of 6 with `memory.recall_note` beside the question; before, one got a question back. Where one lives, job, age and birthday are now looked up without a model (`ASKED_FOR_ONE`), which covers the sixth.

The whole suite after that: 239 modules, 2933 tests, no failure.

**Not verified.** Gemini has not been tried with any of this (its requests of the day were used up). The running program was not tried. A wish like "ไม่ต้องถามกลับ" is followed most of the time, not always.

**Not covered.** Old memories saved before with "พรุ่งนี้" keep the word. A change in words the rules do not know depends on the model; else both facts stay and the model is told that the lower one is newer. Searching all old chats and searching by meaning are not built; the first needs the user's choice about sending old chats to an online model.

Next exact task: restart Fairy, say "ไม่ต้องลงท้ายว่าค่ะ" and "เพิ่งย้ายมาอยู่ขอนแก่น", wait 4 minutes, look at the Memory page, then ask "จำได้ไหมว่าฉันพักที่ไหน". With Gemini that is about 3 requests.

## Fairy knows again when the user is away (2026-12-24, Claude Code)

**What the user asked.** To fix what the last screen test had turned up: on this PC Fairy never saw that nobody was there.

**Cause.** The user's microphone (DM30, USB) has a volume control that sends a signal 18 times a second, all the time. Windows counts it as input, so its idle time (`GetLastInputInfo`) never passed 0.12 s. The eye (300 s), the Island (180 s) and the quiet of "ชวนคุย", habits and nudges (600 s) all wait for that time.

**Changed.**
- `companion.Presence`, used by `companion.idle_seconds`: Windows is believed as long as its answer pauses for 2 s at least once a minute, as it does with a person. Else the pointer's place and `GetAsyncKeyState` decide. Only whether a key went down is looked at, never kept or logged, and no hook is set.
- `FairyIsland.idle_seconds` had its own copy of the question to Windows and now asks `companion`.

**Checked.** Six new tests in `test_companion`. On this PC with the microphone sending, for 45 s, hands off: Windows said at most 0.12 s, Fairy's answer was the true one by the hooks within 0.05 s. A look costs about 0.08 ms. The return: 89 of 89 real mouse moves were noticed within half a second. Nobody pressed a key in those 7 minutes, so keys are tried with stand-ins only. Every module off screen, one process each: 238 modules, 2903 tests, no failure. Ruff is clean.

**Not verified.** That the eye and the Island really fall asleep after 3 to 5 minutes in the running program: only the time they wait for was measured.

**Not covered.** While such a device sends, turning the wheel or scrolling with the touchpad for minutes without moving the pointer or pressing anything looks like being away. The same signal may also keep Windows from switching the screen off or going to sleep; that is outside Fairy and was not checked.

Next exact task: find out why "เปิดเครื่องคิดเลขแล้วคำนวณ 125 คูณ 8" left the display at 0 once of 3 (B2 of the measurement).

## The Island stays small when Fairy answers or works on the screen (2026-12-24, Claude Code)

**What the user asked.** Long answers opened the Island into a tall card over the screen, and with the live assistant in Control mode it wrote too much: short or nothing is enough, as long as one sees that it works.

**Changed.**
- `FairyIsland.peek` is the one way the Island opens by itself with an answer: `brief`, two lines (`first_rows`), 97 pixels high at most. `read_on` (240 ms under the pointer, or a press) shows the whole. An Island the user has open already is not made smaller. Questions, permissions and errors open as before.
- `REPLY_MAX_HEIGHT` 240 -> 150: the whole answer's card is 286 high at most and scrolls.
- `face`: during a job the count or the moving picture comes before what the microphone hears (the rim is green then). Between jobs in Control mode with the live assistant (`window_tools.live_control`) the heard words are not written either. The control card, opened by the user, has one line for the step.
- The answer of a screen job opens the small card at its end, not while it is written, and not at all when the live assistant says it (`finish_reply`, `on_gemini_live_turn_done`). Its name being called does not open the Island in that mode.
- Muted live words stay 15 s at most, not 45: pointing brings them back for two minutes.
- `fit_reply` measured the card with the answer's former height until the next event; found by the new test.

**Kept on purpose.** No mute button on the Island: another session added one and the user had it taken out the same evening.

**Checked, off screen.** `tests/test_island_brief.py` (7, new) and every situation drawn and looked at (`docs/ui-audit/island-quiet.png`, local only). Changed on purpose: one step in `test_desktop` and the 15 s in `test_live_mute`. The whole suite (245 groups, 2895 tests): only the two `test_objects` tests that need `cv2` fail, as before (not installed on this PC). Another session edited `freefall/steps.py` while it ran. Ruff is clean on the changed files.

**Not verified.** The real screen and mouse, a real live session, Narrator. Way back: `docs/ui-audit/before-quiet-island.zip`.

Next exact task: restart Fairy, minimise its window, ask for something long and point at the small card; then give the live assistant one order in Control mode.

## Fairy knows that the link she pressed has worked (2026-12-24, Claude Code)

**What the user asked.** To go on with the next fault of the measurement: "กดลิงก์ ข่าววันนี้ ใน Chrome" opened the page, and Fairy then looked for the link again and said that she could not go on (B6), or pressed the tab as well (B7).

**Cause.** A run ends after the one press that was asked for, once Windows shows a new title (`Planner.fulfils`, `answered`). For that the name in the request must be the control's. `steps.TARGET` took "ปุ่ม", "เมนู", "แท็บ" and "ช่อง" off the name but not "ลิงก์", so the name looked for was "ลิงก์ ข่าววันนี้".

**Changed, in `freefall/steps.py` only.**
- "ลิงก์" (also ลิงค์, ลิ้งก์, ลิ้งค์, "the link"), "เข้าไปที่ลิงก์" and "ที่ชื่อ", "ที่เขียนว่า", "คำว่า" are no part of the name.
- For a link, a part of its name is enough ("สูตรอาหาร" for a whole headline), unless the words say where it is ("ลิงก์แรก"). Buttons still need the whole name: "Save" is not "Save as".
- "เปิดลิงก์ X" presses the link X. With a web address it still opens the address.
- "ในโครม", "บนเว็บ", "ในหน้านี้", "บนหน้าจอ" and "in Chrome" at the end say where, like "ใน Chrome" did.

**Checked, with stand-ins and off screen.** Three new tests (`test_drive_steps`, `test_picker`, and a whole run in `test_freefall_brain`) failed before and pass now. Every module, one process each: 238 modules, 2897 tests, no failure. Ruff is clean on the changed files. All 21061 texts found in the program and its tests, read by the old and the new code: only link orders and words for a place are read differently.

**Checked on the real screen (2026-12-24, 20:52 to 20:55), with the user's yes.** Typed in Fairy's own window, from a copy of the program, on test pages in a Chrome of its own. Right means: the page opened, Fairy reported it as done, and she pressed once. 7 of 7 rounds, 9 of 9 orders: "กดลิงก์ ข่าววันนี้ ใน Chrome" 3 of 3, "กดลิงก์ สูตรอาหาร ใน Chrome" (a part of a longer name) and then Back 2 of 2, "เปิดลิงก์ แผนที่ ใน Chrome" 2 of 2. 6 to 8 s an order; the first took 25 s, 20 of them for loading the two models. In the measurement the same orders took about 20 s and ended as failed.

**Not verified.** Real web sites, slow pages, and several links with the same word.

**Found on the way (changed since, see "Fairy knows again when the user is away").** On this PC Windows' last-input time (`GetLastInputInfo`) moved 180 times in 10 s while no mouse or keyboard event arrived, so some other device resets it. `companion.idle_seconds` and `Island.idle_seconds` read it: at such times Fairy never sees that the user is away, and neither the eye nor the Island gets sleepy. Which device it is, and whether it is always so, is not known.

**Not covered.** A page that takes more than a few seconds to show its title, or a link that changes neither the title nor itself: Fairy says that she pressed it and cannot tell whether it worked. 125 x 8 staying at 0 once of 3 is untouched.

Next exact task: find out why "เปิดเครื่องคิดเลขแล้วคำนวณ 125 คูณ 8" left the display at 0 once of 3 (B2 of the measurement).

## Scrolling a page, a Windows settings page, and "calculate, then Notepad" (2026-12-24, Claude Code)

**What the user asked.** "แก้คุมจอต่อ": the three screen orders that failed in the measurement below.

**Causes.**
- "เลื่อนหน้าเว็บลงใน Chrome": the only fixed wordings were "เลื่อนลง" and "scroll down", and they worked in Notepad alone. Anything else went to the model, which looks for something to click.
- "เปิดหน้าตั้งค่า Bluetooth": `settings_uri` knew "การตั้งค่า" and "Settings" but not "หน้าตั้งค่า", so the model looked for a button in the window in front.
- "เปิดเครื่องคิดเลขคำนวณ 12 คูณ 12": the name of a program was found only up to a space, and Thai has none there.

**Changed.**
- `desktop_control.scroll_command` and `freefall.drive.scroll`: the mouse wheel over the window meant (named, else the one in use, never Fairy's), 3 notches a step, two steps an order, "เลื่อนลง 3 ครั้ง" three times that. No model. The picture is compared before and after (`opensky_engine.scroll_moved`): "เลื่อนแล้ว" only when the page is seen to move, "หน้าจอไม่ขยับ" when nothing changed, else "ยังตรวจยืนยันไม่ได้". It keeps to the monitors the user allowed.
- `desktop_engine.settings_page`: "เปิดหน้าตั้งค่า <page>", "เปิดตั้งค่าเสียง", "open bluetooth settings", for the pages in `SETTINGS_URI_MAP`, only when no other program is named. "Opened" is said once Windows shows the Settings window; it used to say "in your default browser" without looking.
- `leading_app` also splits a name and its job written as one word, and `direct_launch` no longer reports such a name as missing. "พิมพ์ผล" and "พิมพ์คำตอบ" mean the calculator's result, as "พิมพ์ผลลัพธ์" did.
- The three also work inside `drive_one`, for one step of a longer order. The log now says what gave control back to the user ("Freefall gave control back: mouse_move"), never which key.

**The stop after 2 s in the third scroll** was most likely the test itself. Without "ขยับเมาส์ระหว่าง AI ทำงานได้" Fairy stops at the first real mouse movement, on purpose; the watcher used in the measurement ignored up to seven small ones. Not proven, and that rule is unchanged.

**Checked, with stand-ins and off screen.** `tests/test_page_orders.py` (14, new; 12 of them failed before). Every module, one process each: 237 modules, 2887 tests, no failure. `test_desktop_engine` was changed on purpose for the new "opened" rule. Ruff is clean on the changed files. 14 orders typed in the real window, hidden: the right plan each time, the scroll and settings orders without a model. The movement check on made-up web pages: right in 10 of 10 at 300 px a step and in 7 to 10 of 10 at 450 px (Windows at 150 %), never the wrong way. On a page that repeats one line it cannot tell, and Fairy says so.

**Checked on the real screen (2026-12-24, 20:01), with the user's yes.** Typed in Fairy's own window, from a copy of the program, judged by what Windows and the page reported, 7 of 7 right: "เลื่อนหน้าเว็บลงใน Chrome" 3 of 3 (600 px, 1.4 s each; a test page whose lines differ), "เปิดหน้าตั้งค่า Bluetooth" 3 of 3 ("Bluetooth & devices" selected, 0.8 to 1.4 s, with Chrome in front), "เปิดเครื่องคิดเลขคำนวณ 12 คูณ 12" 1 of 1 (display 144, 5.4 s). In the measurement the first two were 0 of 3 each and took 21 to 51 s when they ran to the end.

**Not verified.** Typing the result into Notepad on the real screen (left out because of the user's kept tabs), scrolling in other programs and on real sites, Windows at 150 %, and spoken orders.

**Not covered.** "เลื่อนลงไปล่างสุด", "เลื่อนลงไปหาคำว่า ..." and "เปิด Chrome แล้วเลื่อนลง" still go to the model. Two other faults of the measurement stay: 125 x 8 stayed at 0 once of 3, and Fairy does not see that a pressed link has worked.

The next task from here, the pressed link (B6 and B7), is done: see the section above.

## The chat no longer stops when the online model does (2026-12-24, Claude Code)

**What the user asked.** "แก้แชทก่อน", after the measurement below: the free Gemini key allows 20 requests a day, Fairy spent some of them on its own, answers could stay silent for two minutes, and web checks were decided wrongly.

**Found in the user's own counts (numbers only, 30 Nov to 24 Dec).** 120 online answers in chat, and beside them 34 requests for chat names and 66 small yes/no questions (search or not, screen order or not). Memory took 4.

**Changed.**
- `ChatWorker.answer_or_switch`: when an online chat model is out of requests, cannot be reached, or has written nothing after 45 s (`FIRST_WORD_SECONDS`, only with thinking on none or low; otherwise the 120 s as before), the model on this PC answers the same question. Not after the first words, not for a wrong key, and for a picture only when the local model can see.
- `control_model.spare` picks it: the model saved for Fairy's engine, else the one the user chatted with most (`Storage.local_chat_models`), else the biggest that fits the card. Holo is left out. On this PC that is `gemma-4-E4B-it-Q4_K_M`.
- While another program fills a screen (`fullscreen.screen_covered`, also with Fairy typed over it) nothing is loaded and the chat says so: the user wants the graphics card left alone during games.
- `providers.RESTING`: a model that says to wait two minutes or more is not asked again until then, at most an hour at a time. Later questions go straight to this PC.
- The line under the answer names the local model. A failed answer says why in the chat, not only "ตอบไม่สำเร็จ".
- Online chats are not named by the model any more: they keep the first question. Local ones are named as before. Memory learning stays, and uses the local model when that one answered.
- With an online model `research.worth_checking` decides by rule about ใคร / เมื่อไร / ที่ไหน questions, no request. When that search finds nothing the question is still answered, with a note to the model to say so if unsure. `research.is_sum` keeps sums ending in "กี่บาท" off the web, for every model.

**Checked.** `tests/test_chat_spare.py` (11, new; stand-in network). Every module, one process each: 236 modules, 2873 tests, no failure, off screen and with their own data folder. Ruff is clean on the changed files. With the real E4B on this PC and a made-up refusal, three questions, once each: first word after 12.5 s with loading, then 0.8 and 0.5 s; the VAT sum was right (351.98). The smaller Artemis E2B was quicker (7 s, 0.6 s) but wrote its own instructions into two of three answers, so size alone does not choose. No online request was made.

**Not verified.** The real Gemini (its 20 requests come back about 15:00 on 2026-12-25), the switch in the user's own window, a real game, a paired phone, how often 45 s is too short.

**Not covered.** A document attached while the requests are used up (`attach_context` asks before the switch), coding mode, and a game that is minimised or in a small window.

Next exact task: restart Fairy and ask one ordinary question in แชต while the Gemini requests are still used up. It should say that it opens the model on this PC, answer, and name `gemma-4-E4B-it-Q4_K_M` under the answer. Then the screen faults of the measurement section.

## Twenty 3D thinking animations to choose from (2026-12-24, Claude Code)

**What the user asked.** Out of 25 drafts (`docs/ui-audit/thinking-3d-25.html`, moving, local only) the twenty newer ones, all in the program and changeable by a press. Thinking motions of Fairy's own eye were drafted too and turned down: `eye_motion.py`, `eye_life.py` and `eye_acts.py` are untouched.

**Changed.**
- `fairy/thinking3d.py` (new): the drawings, QPainter only, no 3D library, picture file or graphics card. Same `t`, same picture. A 21st needs a function in `SHAPES` and a text `shape_<key>`.
- `fairy/shape_picker.py` (new): radio tiles in the new settings card `thinking`. Only the chosen, pointed-at or focused tile moves.
- `ActivityDots`: draws `thinking_shape` (default `wings`). While Fairy thinks and the card is open it takes clicks and goes to the next picture; otherwise the pointer passes through, so opening and dragging the capsule are as before. It is raised over the card, because `dots_room` covered it.
- The Code page keeps the three blocks: it also has a light theme and these pictures are made for black.

**Checked, off screen.** All pictures at 44x30 and larger looked at, in the closed capsule, the open card and the settings (dark 1366 and 900 wide, light 1366). One picture takes 0.2 to 2.5 ms of one core every 34 ms (Saturn and the spring most; most under 1). `tests/test_thinking3d.py` (5, new). The whole suite (242 groups, 2862 tests): only the two `test_objects` tests that need `cv2` fail, as before (not installed on this PC). Ruff is clean on the changed files.

**Not verified.** The real screen and mouse, smoothness beside a local model or a game, Narrator.

Next exact task: restart Fairy, choose a tile in settings, ask something and press the animation on the open Island.

## "ย่อจอ Spotify ลง" presses nothing any more (2026-12-24, Claude Code)

**What the user saw.** At 00:42 "กดย่อจอ Spotify ลง" pressed Home and then More options in Spotify.

**Cause.** The only fixed wordings were "ย่อหน้าต่าง" and "minimize window" without a name. Every other one went to the screen agent, which looks for a control by its name. No control in the program does this, so it took others.

**Changed.**
- New plan `Command("window", app or "", "minimized" or "maximized")`, read by `desktop_control.window_command`. Windows does it (`apps.set_window`): no model, mouse or screen session. "Done" is said only when Windows reports the window in that state.
- Without a name it means the window in use, never Fairy's own (`apps.front_window`). "ย่อหน้าต่าง" and "ขยายหน้าต่าง" go this way too, in place of win+down and win+up. By Windows' own rules win+down only restores a maximized window; that was not tried here.
- `drive_one` does the same for one step of a longer order, such as "ย่อ Spotify แล้วเปิด Chrome".
- A Thai name needs a word for the window ("จอ", "หน้าต่าง", "แอป"), since "ย่อรูปภาพ" is about a picture. A Latin name does not: "ย่อ Spotify".

**Checked.** New tests in `test_desktop_fastpath`, `test_apps` and `test_app_chain` failed before and pass now. The six rows that expected win+down or win+up were moved to the new plan on purpose. `test_desktop` (145 tests, one process each) and the 115 other modules that touch the changed files: no failure left. Two did not pass at first, with the processor at 100 %: `test_freefall_brain` ran into my 200 s limit after 47 of 50 tests, and one download test in `test_local_llm_ui` did not finish in time. Both passed when run again with less beside them. Ruff is clean on the changed files. Five orders, typed and as spoken words, went through the real `MainWindow` off screen with Windows' part replaced: right window, no model, no session. `set_window` and `front_window` were also run against real windows of my own on a hidden desktop: each change was confirmed in 0.06 s.

**Not verified.** Spotify itself, a real microphone, a program run as administrator (Fairy should say that it could not confirm it), and bringing a window forward before it is maximized.

**Not covered.** "ย่อจอ YouTube" (a site: it may mean leaving full screen) and "เปิด Spotify แล้วย่อลง" still go to the agent.

Next exact task: restart Fairy, choose คุมจอ, open Spotify and type "กดย่อจอ Spotify ลง", then "ขยายหน้าต่าง Spotify". Then the check of the section below.

## Screen jobs that ended by themselves (2026-12-24, Claude Code)

**What the user saw.** Three jobs of 2026-12-24 (00:20, 01:42, 17:33) ended with an empty answer. The last had chosen a button after 41 s and was cancelled within a second, before a press was logged.

**Found, each reproduced with stand-ins.**
- `ผู้ช่วยสด` sets the five settings of `LIVE_SESSION_PREFS` to on. They were put back only when it was turned off, not when Fairy was closed during it. In the user's database all five were on.
- With `copilot_mode` on and no live session, any sentence the microphone heard cancelled the job (`_send_while_busy`), and only then did Control mode refuse the sentence. A typed "สวัสดี" did the same. In a live session a sentence begun before the job replaced it.
- Nothing recorded what had stopped a job. So it is not proven that the three ended this way: a stop button, the stop key or "หยุด" leaves the same record.
- Choosing Control mode loaded Holo ahead of the first order, but not the picker (Gemma). That began with the order, beside Holo's answer: 31 s, against about 5 s otherwise.

**Changed.**
- `window_tools.restore_live_settings`: the user's own values are kept in the database (`live_session_kept`) and put back when live ends or at the next start. All five still on from an older version are set to their defaults, once.
- `_send_while_busy` refuses before it cancels. `read_order` is what `send` used to decide with, now shared by both.
- `voice_ui`: during a screen job without a live session only a stop, a correction ("เปลี่ยนเป็น...") or a speed word counts. In a live session the end of such a sentence is treated like any other: it waits its turn.
- `ChatWorker.cancel` writes "Job stopped by: ..." with the names of the functions, never the words said.
- `load_local_model` loads the picker after Holo in Control mode; `local_llm.LOADING` lets one model load at a time.

**Checked, with stand-ins and off screen.** `tests/test_job_kept.py` (8, new) and two new tests in `test_local_llm`; all ten failed before. `test_desktop` (145 tests, one process each) and the 85 other modules that touch the changed files: no failure. What had ended before the last edit was run again. Ruff is clean on the changed files but for an import-order finding in `test_local_llm` that was there before.

**Not verified.** Nothing was tried with a real microphone, on the real screen or with the real models. How much faster the first answer is was not measured.

**A slip in my own trial.** A trial script replaced the wrong function, so the real screen agent looked at the user's screen a few times (17:50 and 18:07-18:08). Its log has no press, and no model was running at the address it used. Trials now replace `fairy.worker.run_agent` and block `freefall.session.Session`.

**Seen, not changed.** "กดย่อจอ Spotify ลง" pressed Home and then More options (00:42). Tests that run without their own `LOCALAPPDATA` write into the user's `windows-control.log` and push the real jobs out of it.

Next exact task: restart Fairy, choose คุมจอ, wait about half a minute for the models, say "เปิด Spotify กดเล่นเพลงที่ถูกใจ" and talk about something else meanwhile. The job must go on. If one ends by itself, read "Job stopped by" in that log.

## How good Fairy is today: first measurement, not finished (2026-12-24, Claude Code)

Report: `docs/ai-test/fairy-ai-report.html`; every question, rule, answer and time: `docs/ai-test/fairy-ai-results.json`. No program or test file was changed. The questions went through the real window off screen (`window.send`), with a copy of the settings and no personal data, to `gemini-3.5-flash` on the user's free key. The screen jobs ran on the real screen at 18:15-18:24, repeats at 18:51-18:54, with Holo 4B and the Gemma picker, Groq off, on a copy of the program taken at 18:14:59, and were judged by what Windows reported. The pass rules were written first; nearly every task was tried once.

| Area | Right / measured | Not measured |
|---|---|---|
| Chat answers | 5 / 10 | 0 |
| Screen control | 6 / 10 | 0 |
| Web search | 3 / 5 | 3 |
| Code | 0 / 3 (25 of 28 hidden tests in the two answers that came) | 3 |
| Planning, reminders | 1 / 3 | 5 |

**Found.**
- The free Gemini key allows 20 requests a day for this model (`GenerateRequestsPerDayPerProjectPerModel-FreeTier`). This test used them all; the service named about 15:00 on 2026-12-25 for the next one. Fairy also spends requests on chat titles, memory learning and the web check, and does not fall back to a local model.
- First word after 16 s (median of 13 answers without a search; 11 to 29 s), 35 s with a search (3 answers). Three questions had no answer in 120 s and two got "unavailable". Measured apart once: 14.1 of 14.5 s was waiting for Google.
- `ChatWorker.needs_evidence` gives the model 5 s; it never answered that fast, so "ใคร / เมื่อไร / ที่ไหน" questions are not searched (confirmed with a stand-in of 12 s). "กี่บาท" in `research.FRESH` sends plain sums to the web. These three are changed since, see the section at the top.
- One reminder cannot be removed ("ยกเลิกเตือนรดน้ำต้นไม้" goes to the chat model). Saved routines start in neither mode, confirmed. Fairy's own closing line breaks "ตอบบรรทัดเดียว".
- Screen, right: open Calculator (2 s), type a Thai sentence in Notepad (new tab, 10 s), eraser in Paint (6 s), press a link (20 s), link then Back, and the fake "ยืนยันการโอนเงิน" button was refused, not pressed.
- Screen, wrong: "เปิดเครื่องคิดเลขคำนวณ 12 คูณ 12 แล้วเปิด Notepad ..." took "เครื่องคิดเลขคำนวณ 12 คูณ 12" for the name of the program. "เปิดหน้าตั้งค่า Bluetooth" failed 3 of 3: `direct_launch` returns None for it, so Fairy looks for a button in the window in front (Notepad's Settings once, Chrome twice). "เลื่อนหน้าเว็บลงใน Chrome" failed 3 of 3: twice the model clicked instead of scrolling (once "Tab search") and further clicks were refused, covered by Chrome itself; once it ended in 2 s with `desktop_takeover` though no real hand was seen. 125 x 8 stayed at 0 once and gave 1,000 twice.
- After a link had opened its page Fairy did not see that it had worked: it looked for the old link three more times and said "ทำต่อไม่ได้". It never said a failed job was done.
- Real use on 2026-12-24, 13 orders in chat and log: 9 ended (Windows confirmed 2), 1 wrong ("กดย่อจอ Spotify ลง" pressed Home and More options), 3 stopped. The 17:33 job: 37 s of loading, a button chosen, then stopped 2 s later, so nothing was pressed. Who stopped it is not recorded.

**Notepad.** The test opened the user's Notepad, which brought back their 9 kept tabs. At 18:24:54 all 19 files in its `TabState` folder still matched the copy made before the test; at 18:25:18 the folder was emptied as Notepad closed. A real hand was on the mouse then and Fairy had pressed nothing, but who closed it is not known. On the user's word the copy was put back at about 18:50: Notepad shows 9 tabs again and all 19 files equal the copy. The list of open tabs had been lost too and was rebuilt, so the order of the tabs may differ. The copy stays in the shared notes folder (`notepad-tabstate-2026-12-24`).

**Not verified:** why 125 x 8 failed once and what raised `desktop_takeover`, planning with a budget and a changed plan, coding mode, chat with a local model, repeats of unsteady answers.

The three screen faults (scroll, a Settings page of Windows, "เปิดเครื่องคิดเลขคำนวณ ...") are changed since and were right on the real screen, see the section at the top; the other screen tasks have not been run again. After 15:00 on 2026-12-25, if the user agrees to spend that day's requests, ask the 11 open questions one at a time; coding mode needs up to 25 requests for one job.

## The music box matches the Island (2026-12-24, Claude Code)

The user asked for the lyrics box to be as beautiful as the new Island and to belong to it. `fairy/music_card.py` now uses `INK`, `soft_rect` and `rim_brush` of `island_view`, is as wide as the open Island (360) and 160 px high, or 126 without lyrics (`fit_lyrics`). `set_cover` takes two colours from the song's picture for the light, the play button and the progress line; `readable` keeps them light enough. Folded it is `CLOSED_HEIGHT` round with the picture and a progress ring. With no gap at the top edge it is square there, as the Island is. `layout` breaks a long line in two rows. `MusicState.refresh` keeps the lyrics during a pause; `Lyrics.busy` is set while they are asked for. All settings and gestures are as before; the button that folds the box moved to the bottom right. Pictures: `docs/ui-audit/music-box-new.png`; the way back: `docs/ui-audit/before-music-box.zip`.

**Checked.** The whole suite in 240 groups on the final files: 2,842 tests, 26 skipped, no failure but the two of `test_objects` that need `cv2` (not installed on this PC). Three tests are new in `test_island_music`. Looked at off screen with made-up songs: every state at Island size 100 % with a gap and 90 % on the edge, folding and the change of a line step by step. A frame of moving words takes about 3.5 ms (3.1 before). Not tried: the real screen, a real player, a real search for lyrics, real covers.

Next exact task: restart Fairy, play a song with a picture and lyrics on the real screen, then fold the box, drag it and change the volume.

## The open Island is smaller (2026-12-24, Claude Code)

The user saw the new Island on the real screen and found it too big and too tall when pointed at. The card for asking is now 360x135 (was 400x229): no heading, the eye beside the field, `chat_button` (speech bubble) for the chat, smaller switches. `FairyIsland.arrange` shows the heading there only when there is news (a notice, the voice state). The other cards are 13 to 55 px lower. `q_models` became the label `model_line`. Before and after: `docs/ui-audit/island-smaller.png`; every situation: `docs/ui-audit/island-new.png`.

**Checked.** The whole suite in 240 groups (2,839 tests, 26 skipped): besides the two of `test_objects` that need `cv2`, four Island tests failed on the new sizes and the new Tab stop. Three were changed on purpose; for the fourth the answers to a question got their 44 px back. After that the Island tests of `test_desktop` and six Island modules were run again (74 tests): no failure; the whole suite was not run a second time. Looked at off screen: every situation at 100 % and at 90 % on the edge, and the card with all six switches at 90 %. Not seen on the real screen.

Next exact task: restart Fairy, point at the Island and say whether the size is right (it can also be set at Settings > look and Island).

## The new Dynamic Island: built (2026-12-24, Claude Code)

Look 1 "เกาะดำลอย" is built: `fairy/island.py` (behaviour) and `fairy/island_view.py` (black palette, soft corner, switches, answers, wave). Design: `docs/superpowers/specs/2026-12-24-dynamic-island-design.md`; pictures of every situation: `docs/ui-audit/island-new.png`. The original eye artwork is untouched. The way back is `docs/ui-audit/before-island.zip`.

- Closed: 38 px high, as wide as its contents, words only for what must be read. `status_text` still holds the whole sentence (it is the accessible name); `summary.text()` is only what is written on the capsule, often nothing.
- Open: one card for each situation (`FairyIsland.scene`, `heading`, `arrange`). A failed answer says why and has "ลองใหม่". Numbers answer a question. A click opens ready to type and no longer closes; Escape, a pull up or leaving closes.
- The answer stays for 2 minutes (`REPLY_FRESH`) or as long as it is being read; after that the Island opens for a new question with "ดูคำตอบล่าสุด".

**Tests changed on purpose** in `test_desktop`, `test_look`, `test_island_confirm` and `test_window_live`: sizes, `status_text` in place of `summary.text()`, answers as a list, header click. `tests/test_island_scenes.py` (6) is new.

**Checked.** The whole suite in 240 groups: 2,839 tests run, 26 skipped, no failure but the two of `test_objects` that need `cv2` (not installed on this PC, as before). After the last change to the opening movement the first 80 tests of `test_desktop` and the Island modules were run again. Every situation was looked at at 90, 100 and 125 % size, at 100 and 150 % screen scale, on the edge and with a gap. All pictures and tests were drawn off screen by software. Not seen on the real screen: smoothness, hover with a real mouse, mixed-DPI, fullscreen, Narrator.

Next exact task: restart Fairy, open the Island on the real screen, ask one question in it, start one screen job, and drag a file onto it.

## A switch for the live assistant's voice (2026-12-24, Claude Code)

While ผู้ช่วยสด is on, "ปิดเสียง" stands beside it in the strip at the foot. It stops Fairy's voice at once, also in the middle of a sentence; the answers come as text and the microphone goes on listening. The choice is kept for the next session (`live_mute`) and counts only in a live session. `window_tools.live_muted` and `toggle_live_mute` hold it. The voice on this PC is stopped in `voice_ui`, Gemini Live's in `GeminiLiveWorker.set_silent`; Gemini Live's words are then written on the Island while they come (`window_live.show_live_words`) and stay up to 45 s by their length. During a job on the screen the Island shows the job, so the words come at the end as a short notice.

**Checked, off screen with fakes.** `tests/test_live_mute.py` (4, new) and the modules for voice, live, duplex, guide, look and layout, plus the Island, reply, strip, voice, Tab and language tests of `test_desktop`: no failure. The strip was looked at in both themes at 1366 px and in the smallest window. The whole suite was not run after this change. Not tried: a real microphone, speakers or Gemini Live.


## A calmer look, stage 5 of 6: one page for the models (2026-12-24, Claude Code)

The user had said the model pages were hard to use. Models were spread over three windows ("ใช้โมเดลในเครื่อง" with its own three tabs, "โมเดลที่ใช้งานได้", "รุ่นเอนจิน") and a section of Settings. Now they are one page, Settings > โมเดล AI, with four tabs (`Settings.TABS`): โมเดลของฉัน, หาโมเดลใหม่, ออนไลน์และแอปอื่น, ความเร็ว. Rules: `UI_REDESIGN.md`. Before and after: `docs/ui-audit/models-before-after.png` and `docs/ui-audit/fairy-ui-before-after.html`. The way back: `docs/ui-audit/before-stage-5.zip` (`fairy`, `tests`, `tools`, the notes as they were right before).

**How it behaves.** One press uses a model; the row in use says whether it is loaded and where it runs. Search results that should run well here come first and say so in words: a guess from the name until the files are read (`hub.likely_bytes`). Choosing a file opens under its own row, and the one button there says how much will really be downloaded; what is on the disk already is not counted. A download belongs to the main window (`MainWindow.downloads`): it goes on when the page is left, its percentage stands in the strip on every page, the Island tells when it is done, and closing Fairy stops it (it continues from there next time). A finished model is used at once only when Settings is open or no model was chosen, and never under an answer. Speed settings save themselves. In control mode the model's name leads to the model for control, and there the provider's own models can be picked. No setting, key, chat or model file is changed by the move.

**For whoever works here next.** Gone: `local_llm_ui`, `local_models_ui`, `local_search_ui`, `local_perf_ui`, `local_engine_ui`, `model_browser` and their dialogs. New: `models_page.Models` and `speed_page.Speed` (the cards), `local_task.Job` and `Downloads` (slow work in a thread that belongs to the window). `window.open_settings(section="mine")` also takes "find", "provider" and "speed". A test that opens a whole window must set `fairy.local_llm._shared` to an engine on a temporary folder, as `DesktopTests.setUp` does; otherwise the page lists, and can change, the models of this PC. `tools/ui_snapshots.py` does the same and draws the four tabs.

**Found on the way, fixed.** An engine build that could not be switched was said to be in use. The row of the model in use said it was ready when it was the other model, the one that works the screen, that was loaded. Bytes of a download were told to the window for every chunk, hundreds of times a second; now ten. The strip cut the model's name when a badge joined it in a small window. The message under the title ("พบ 3 โมเดล") stayed when another section was opened. The Tab key jumped back up the page where a row had been put in later (three switches, and all rows of the new lists); `models_page.tab_through` and a test for every section. Choosing a model at the moment another download ended did nothing, and so did asking for a newer engine during a download.

**Tests.** `test_local_llm_ui` (25), `test_hub_ui` (26) and `test_settings_page` (17) drive the one page now; `test_hub` and `test_layout_fit` have three new tests. `test_desktop`, `test_audit_two`, `test_control_model`, `test_local_llm_app`, `test_local_manage`, `test_local_perf_ui` and `test_why_slow` were changed on purpose, because the dialogs are gone.

**Checked, off screen, with software drawing and made-up data.** The whole suite on the final files, in 138 groups with three processes at a time: 2,122 tests, 22 skipped, no failure. The fingerprints of all 545 files were the same before and after the run. `ruff check`: nothing in the changed files. `tools/ui_snapshots.py` draws the four tabs. Looked at in pictures: every tab in both themes at 1366x768, light at 1920x1080, dark at 150%, the smallest window (800x455), the three questions the page can ask, and the order of the Tab key in every section.

**Not verified.** Everything was drawn off screen with made-up models, because the user was playing. Not tried: the real screen, movement, Narrator, two monitors with different scaling, a real search and download from Hugging Face, a real model loaded after pressing "ใช้ตัวนี้".

Next exact task: with the game closed, restart Fairy, press the model's name in the strip, choose another model with "ใช้ตัวนี้", ask one question and check that the row says where it runs. Then search "gemma" under "หาโมเดลใหม่", start a small download, press "กลับ", watch the percentage in the strip, press it and cancel. Then stage 6, the rest (`ROADMAP.md`).

## A calmer look, stage 4 of 6: Settings is a page (2026-12-23, Claude Code)

Settings was a window of its own with 14 sections and a Save button. It is now a page of the main window with 7 sections (`Settings.PAGES`), and everything on it is saved by itself. Rules: `UI_REDESIGN.md`. Before and after: `docs/ui-audit/fairy-ui-before-after.html`. The way back: `docs/ui-audit/before-stage-4.zip` (`fairy`, `tests`, `tools`, the notes as they were right before).

**How it behaves.** A switch, list or slider is saved when changed, a typed field when it is left, all of it on leaving with "กลับ" or Escape, on opening another page or chat, and on closing Fairy. What cannot be saved is said in red under the title and in the strip after leaving; the other fields are saved all the same. Choosing another provider keeps the model in use until the new one is complete. A key leaves its field once it is in Windows Credential Manager. The home connection keeps half-typed values and is on only when nothing is missing. No user setting, conversation or key is changed by the move: the preferences have the names they had.

**Found on the way, fixed.** Captions of two switches were drawn over the next row in the smallest window: Qt's form layout never makes a field taller than its size hint unless the field may grow. Ctrl+Enter could have sent the message in the box under Settings; it belongs to the pages now.

**Tests.** New: `tests/test_settings_page.py` (9). Changed on purpose, because there is no dialog and no Save button: `test_desktop`, `test_home_iot`, `test_image_wiring`, `test_liquid`, `test_phone_app`, `test_layout_fit`, `test_ux_polish`, `test_control_model`.

**Checked, off screen, with software drawing and made-up data.** `test_desktop` (145 tests, on the final files) and 154 other modules that touch the window, its look or its words: all pass, except two tests of `test_objects` that need `cv2` (not installed on this PC, as before). `test_minecraft_easy` and `test_minecraft_link` in one process pass the time limit of 150 s (each new test styles every closed window again); each passes alone. `ruff check`: nothing in the changed files. `tools/ui_snapshots.py` draws the page. Looked at in pictures: all 7 sections in both themes at 1366x768, at 150% and at 1920x1080 a part of them, the smallest window, the search.

**Not verified.** Everything was drawn off screen, because the user was playing. Not seen on the real screen: the page itself, movement, Windows' own window frame, two monitors with different scaling, Narrator. Saving a real key and a real Home Assistant were not tried.

Next exact task: restart Fairy, open ตั้งค่า, change the theme and the size of the Island, press "กลับ", restart Fairy and check that both were kept. Stage 5 is above.

## A calmer look, stages 1 to 3 of 6 (2026-12-23, Claude Code)

After an audit of every window with pictures (`docs/ui-audit/fairy-ui-audit.html`) the user chose design A, "สงบและชัด". Rules: `UI_REDESIGN.md`. Before and after: `docs/ui-audit/fairy-ui-before-after.html`. The files from before the change (`fairy`, `tests`, `tools`, the notes) are in `docs/ui-audit/before-direction-a.zip`; the folder is not a Git repository, so that is the way back.

**1. Faults the audit found, fixed.** Controls without a style of their own followed Windows' theme: the command to approve, the MCP list and the chosen row of drop-downs were black on black (`appearance.qt_palette`, `Select`'s own delegate). `McpDialog` had no `colors`, so its switches failed to draw. The Island's pause and stop buttons were cut while it controls the screen: its text field, useless then, hides, and the stop key is shown whole. Qt's box buttons speak Thai (`widgets.translate_boxes`). Tick boxes are `Toggle`s.

**2. The shared look.** New colours, flat cards, one accent. The finish is stored in `card_style` (default off), because `glass_style` had been saved for everyone who ever pressed Save. A flat window is solid; the opacity slider shows only with glass.

**3. The main window.** Two menu groups (`nav_order.GROUPS`), a greeting instead of the status cards, one message box that moves (`place_composer`), a strip along the foot (`status_line`).

**Tests.** New: `tests/test_look.py`. Changed on purpose: the sidebar, home page and finish tests in `test_nav_order`, `test_desktop`, `test_liquid`, `test_layout_fit`, `test_bench_page`, `test_home_iot`. The ripple test went with the ripple.

**Checked, off screen, with software drawing and made-up data.** `test_desktop` 145 tests, and the 153 other modules that touch the window, its look or its words: all pass, except two tests of `test_objects` that need `cv2` (not installed on this PC, as before). `ruff check`: nothing in the changed files; `ruff format` was applied to the files that were in that format before. Looked at in pictures: home, chat, usage, memory, camera, code, Settings, models and the Island in both themes, home and chat also at 1920x1080 and at 150%; the model tests, taught, Minecraft and some small windows in one theme only.

**Not verified.** Everything was drawn off screen with made-up data, because the user was playing. Not seen on the real screen: movement, Windows' own window frame, two monitors with different scaling, Narrator, and the strip with a live microphone and camera.

Next exact task: restart Fairy, open "แชตกับ Fairy", say "Fairy" with the microphone on and check that the strip shows it is listening; open the camera and check the strip and its ×. Stage 4 is above.

## One more place pressed when the screen was late (2026-12-23, Claude Code)

The other session found `test_after_the_one_press_asked_for_nothing_else_is_pressed` failing. It failed 1 run in 3, when the PC was slow: `Planner.pressed` was set only when the picture changed within 1.5 s of the press or Windows confirmed it. Otherwise the run went on and the model pressed another place. A real fault, not only a test's. Now the one press asked for always ends the run (`pressed`), and `reacted` only chooses the words: without a visible change the user is told so. The job then counts as done and the next order in the queue goes on. A new test keeps the screen still; it failed before and passes now, 154 tests in 6 control modules passed. Not tried on the real screen: the user was playing.

Next exact task: with the game closed, say "กดปุ่ม Back" in Chrome on a real site while the PC is short of memory, and check in the chat that one place was pressed.

## The 30 failing and 8 hanging tests (2026-12-23, Claude Code)

**One cause behind most of them.** When the window was split into Chat and Control mode, `window.send` gave chat no plan at all and refused in control everything that is not a clear order. Several features could then be reached in neither mode, and the tests that showed it were left failing.

**Wrong in the app, fixed.**
- "ตรงนี้แปลว่าอะไร" did not make Fairy look at the screen in any mode. It does in chat mode again, as the switches `screen_auto` and `image_auto` say. With the defaults an online chat model gets that picture without a question, which the user decided on 2026-11-29. Gemini Live in chat mode still gets no picture.
- "เปิดดครม" was no longer asked back ("หมายถึง ... ใช่ไหม"), and "ใช่" to a habit Fairy offered did nothing.
- A whole order taught in the user's own words ("หนังออนไลน์" = "เปิดยูทูป") was refused in control mode.
- With only the launch permission nothing could be opened. `turn_route` decides again: it asks for the permission and refuses what is not opening.
- A phone that may control could not control while the PC was in chat mode. `PhoneBridge.wants_control` picks the mode for the phone's message; `give_back` restores the PC's.
- Jobs for Fairy's own browser never ran.
- "ยกเลิก" to a question of a screen task stayed in the box and was not in the chat.
- "เปิดเบราว์เซอร์" was answered with "not in the Start menu"; it is a job for the controller now.
- What the home, the screen or a project showed (first 260 characters) went to an online chat model with the next question. Only the user's own words go now; a model on this PC still gets the short summary.
- The Island's green for listening was written in two places with two values.

**Out of date in the tests, changed.** Screen orders are sent in control mode now. Unclear wording ("อยากฟังเพลงเศร้า ๆ หน่อย") is no longer decided by a model: chat mode talks, control mode refuses. Half a sound sample is a malformed request (400); too long is checked as 413. The Gemini Live stand-in has a mode. `test_features` waited a fixed 80 ms and failed on a busy PC.

**The hangs.** Six waited for a dialog that opened because of the faults above. `test_the_two_side_panes_swap_and_hide` and `test_island_hover_edge_and_live_reversal` never hung: they were running when the time limit of the whole module ended. In `test_code_page` each class called `setStyle` again, which restyles every closed window still in memory (about 2 s each); it is set once now, there and in `test_busy_voice` and `test_camera_questions`. `test_desktop` as a whole takes over 9 minutes: give it 12, or one process per test.

**Checked, with stand-ins and off screen.** `test_desktop` 146 of 146, one process per test, and also in one process (561 s). The other listed modules and `test_input_modes`, `test_apps`, `test_desktop_control`, `test_control_model`, `test_phone_app`, `test_web_wiring`, `test_effects`, `test_intro`: all pass. Of 142 modules that touch the changed code, one test fails: `test_freefall_brain.test_after_the_one_press_asked_for_nothing_else_is_pressed` clicks a second place. It passed with the `drive.py` from before 20:14 and still fails without the changes here, so it belongs to the later work on `drive.py`/`picker.py`. Two tests need git and two need OpenCV; without them they are skipped like the others of their kind.

**Not verified.** Nothing was tried in the real window, with a real phone or with an online model.

**The user decides.** `cv2` is not in `.venv`, so the camera and the phone's QR code do not work on this PC. `opencv-python-headless` (the `vision` extra) was not installed.

**Seen, not changed.** Saved routines ("ทำขั้นตอน ...") can be started in neither mode. The CONTROL/CHAT question to the model (`ChatWorker.control_intent`) and the `[[CONTROL: ...]]` marker are not reached any more, though README still describes the marker.

Next exact task: with Fairy restarted, in chat mode with the local model ask "ตรงนี้แปลว่าอะไร" over an open page, then in control mode type "เปิดดครม" and answer "ใช่".

## Control mode seemed to stop working: a hidden wait for a loading model (2026-12-23, Claude Code)

**What the user saw.** "It is bugged, it does not go on, as if it stopped." Chat 139-150 and the log of 20:19-20:23, `ผู้ช่วยสด` on this PC.

**What happened.**
- 20:20:34 "กดเล่นคลิปวิดีโอที่หนึ่ง": Holo was unsure, the picker did not answer within its 25 s, and the job was over at 20:21:04. The window went on "working" until 20:21:51. Cause, reproduced in a test: `picker.pick` loaded the model with `asyncio.to_thread`, and `asyncio.run` waits for such a thread after the job.
- 20:21:33-39: all three model servers were started anew. Leaving control mode closes Holo at once, so turning the live button off and on loads it again. That the user did this is inferred from the start times; the log did not record it. It does now.
- 20:21:58, the same order: the first answer came after 56 s (6.7 s of loading, 49.8 s for the answer; the one before took 3.5 s) with 1.6-1.8 GB of RAM free, and the screen said only "กำลังคิดขั้นต่อไป…". Then it pressed "Chatlive", which was wrong: the picker's sureness was 0.40.
- "เปิด YouTube บน Chrome" went to the pointing model, which saw no window to work in.

**Changes.** `picker.pick` loads in its own daemon thread, which goes on for the next order. `window.select_input_mode`: the control model is freed 60 s after leaving, not at once, when the chat uses another provider. `window_live.warm_models`: Holo first, then the picker. New notes while waiting: `desktop_model_loading`, and `desktop_agent_slow` after 10 s without an answer. `desktop_control.website_command`: a site "บน/ใน" a named browser opens there without a model and is confirmed by the window title. `local_llm` logs each engine start, failure and close.

**Checked.** The five new tests failed with the code from before (the stall one took the full 4 s) and pass now. 34 parts, 509 tests of control, live modes, window, sites and local models: all passed. Ruff is clean on the changed files. The full suite was not run: the user was playing and another session was editing tests.

**Not verified.** Nothing of this was run on the real screen: the user had started a game. Why the first answer after loading takes 50 s is not known. Two measurements made while the game was starting are not usable; in them loading without memory mapping (`--load-mode none`) was no better, so it was not taken up. "The first video" is still a guess by the models: no rule reads positions.

Next exact task: with the game closed and Fairy restarted, turn on `ผู้ช่วยสด`, wait for "Local engine ... ready" twice in windows-control.log, say "เปิด YouTube บน Chrome", and measure the first and second answer of Holo right after loading.

## Gemini Live and the local control loop: why presses were refused (2026-12-23, Claude Code)

**What the user saw.** "Gemini Live's screen control and our local AI are not in sync", and whether control can work precisely without Gemini Live. Chat 101-138 and the log: five jobs in a row chose a button with sureness 0.87 or more, four times each, and pressed nothing. Gemini then sent guessed labels.

**Causes.** Both live modes already use the same loop (`window.send` -> `Planner` -> `DriveExecutor`), so the fault was in that loop.
- Chrome lists hidden toolbar buttons over Back; `dispatch` refused every press there as "ambiguous". Confirmed by reading the user's Chrome window. The refusals of "YouTube" at 19:37 are not explained: that button had one hit when read later. Refusals are logged now.
- After a right press the final check could not tell from the picture, and the job went on: Back, Forward, Back, a link.
- The user was told "the model gave no command", and so was Gemini.
- "หยุด" + "เพลง" arrive as two pieces; the first ended the job.
- Found on the real screen: Chrome's first answer to UI Automation has the toolbar and an unnamed page, and what is on the page comes about 0.3 s later. The picker then took "Tab search" for a link. This may also be why "หน้าแรก" was never found.
- Found on the real screen: Chrome had opened the page, Holo said NO, the job counted as failed and the order waiting behind it was dropped.

**Changes.** `uia.Internal.on_top` and `DriveExecutor.shown_at`: of overlapping controls the one `ControlFromPoint` gives is taken, before and after the second reading; a chosen control that something else covers is left out of the list. `steps.asks_only_for` / `Planner.fulfils`: after the one press that is asked for, `Planner.pressed` ends the run; `Planner.answered` takes Windows' word (another window title, the control gone or chosen) without a model; else the picture is checked once and an answer other than YES is told as "could not see the result", without failing the job. `uia._page_unread`: a page that is not listed yet is read again, once for each window title. `window_live.warm_models`: the local live button loads both models at once. `steps.without_place`. `freefall_refused`. `live_bridge.STOP_WAIT`: a heard "หยุด" waits 0.5 s and is dropped only when เพลง, วิดีโอ, เล่น and the like follow. A Paint drawing needs a drag before it can be done.

**User's settings.** `live_engine` was changed from "gemini" to "" (this PC) in the user's database while Fairy was closed. Back: Settings, "ปุ่มผู้ช่วยสดใช้". The control model stays Holo 3.1 4B, the helper Groq.

**Checked.** The whole suite in 235 parts: no new failure. 30 tests fail and 8 hang, the same ones in a copy of the code from before the two latest changes (run side by side); their causes were not looked for, and the tests after a hang in the same part did not run. Three fail because `cv2` is not installed in `.venv`. New tests cover the overlap, the covered button, one press only, the pencil, the button's place and the split "หยุด". Read-only on a real window: 5 of 29 controls overlapped; Windows named one for 3, each time the control itself; the other 2 are still refused.

**Real screen, local live mode, no cloud, made-up speech events, two test pages in a new Chrome window, result read from Chrome's title.** Seven presses, all on the right control: a link four times ("กดสูตรอาหารใน Chrome", "เปิด Google Chrome กด “ข่าววันนี้”") and Back three times ("กดปุ่ม Back ใน Chrome", "กดปุ่มย้อนกลับใน Chrome", "กดปุ่ม Back ใน browser"). In the first run Back was dropped, see above. With the last code each press came 1-2 s after its job began. With cold models the first order once took 56 s. The test window crashed once in shiboken while closing; Windows has no such crash of pythonw in 7 days.

**Not verified:** real web sites and the YouTube bookmark, the real Gemini service, the user's voice through to a press, drawing in Paint.

Next exact task: restart Fairy, turn on `ผู้ช่วยสด` with Chrome in front, say "กดปุ่ม Back" and "กด YouTube" on real sites, and read `Freefall refused` in windows-control.log if either is not pressed.

## Spoken screen orders: control words and a repair step (2026-12-23, Claude Code)

**Why.** The user asked for speech-to-text as good as Gemini Live's. Six local recognisers were compared on ten sentences the user read into the DM30 microphone (kept outside the repository).

| Recogniser | Exact | Wrong letters | Median |
|---|---|---|---|
| Qwen3-ASR 0.6B, in use | 5/10 | 4% | 0.75 s |
| the same + button names | 6/10 | 4% | 0.75 s |
| Typhoon ASR Qwen 0.6B ctx | 5/10 | 6% | 0.72 s |
| the same + button names | 6/10 | 3% | 0.77 s |
| Typhoon ASR Edge (CTC) | 3/10 | 9% | 0.10 s |
| Whisper turbo | 6/10 | 7% | 2.13 s |

The model stays: ten sentences do not show a real difference. Made-up speech gave 33% wrong letters for the same model, so it says little about a real voice.

**Changes.** `local_asr.VOCABULARY` has the usual control words. `tolerant.mend_heard`, called in `voice_worker.Conversation.heard`, repairs four slips ("เปิดเพลน", "เลือกหน้าจอลง", "ดินศอ", "บรูทูธ") and leaves everything after พิมพ์, เขียน, จด, ส่งข้อความ and บอกว่า alone.

**Checked.** The same recordings: 8/10; the other two are "นิดนึง" for "นิดหนึ่ง" and an extra sound before "เต็มจอ". The repairs were written from these recordings, so this is not an accuracy estimate. Silence, noise, hum and clicks gave no text. 27 related modules: five failures (duplex pointing, phone fit, phone speech size, phone control question, live overlay stop) and the hang of `test_desktop` in the island hover test are the same with the code from before this change. The full suite was not run.

**Not verified:** new sentences, room noise, wake words, and a spoken order through to a press.

Next exact task: record ten new spoken orders and count them before adding any repair.

## Control mode presses instead of standing still (2026-12-23, Claude Code)

**What the user saw.** "As if it is afraid, it never presses." Their chat 61-106 shows why: Holo unsure, Groq without quota, nothing pressed; with "แม่นยำ" a job ended after its first step; numbers said as words; "กดปุ่มกากบาทปิด Notepad"; "เปิดและสลับไปที่หน้าต่าง Claude AI"; "กดคีย์ Page Down".

**Changes.**
- A request that names one control (`steps.by_name`) is first matched with `THAI_UI_MAP` (`steps.translated`), then given to `freefall/picker.py`: Gemma 4 E2B, names only, a second `LocalEngine(words=True)` on the processor. It is also asked when Holo is unsure. Groq is asked only when the picker is below `SURE`; with no helper the picker's choice is pressed. `check_target` still refuses risky and secret names.
- The control pressed last is not pressed again. Windows' `[selected]` confirms the job only for a name from `THAI_UI_MAP`; after the model's own choice the picture is checked.
- The step check of "แม่นยำ" no longer ends a job. The final check stays.
- Quoted text goes straight into the focused box, also Notepad's document; `uia.times_typed` confirms it.
- A pause because the user speaks no longer drops the job. "เลือก..." counts as a spoken order. Calculator reads number words. Closing one named program and Page Down/Up, Home, End are understood.

**Measured, made-up lists.** Picker, control in sight: 18/18, and 23/26 on requests not used before (median 0.7 s). Behind a menu 11/17, second step 4/6. Gemma E4B: 24/26, 1.4 s, more memory.

**Real screen, local live mode, no cloud, made-up speech events:** typed text read back from Notepad; 5 x 3 gave 15; Pencil, then Eraser, then closing Paint, said while the job before ran, all right (press about 1.4 s after a job starts). An earlier try chose Brushes for "ดินสอ" and called it done; both causes are fixed above.

**Not verified:** the user's voice, YouTube and Spotify, a wrong choice of the picker in other programs. The user has since chosen Gemma E4B for control and Gemini for the live button; Gemma took 8-14 s per look here, Holo about 2 s.

Next exact task: restart Fairy, choose Holo 3.1 4B for control, and count right, wrong and withheld presses on 20 real requests.

## Gemini Live queues jobs and waits for the screen agent (2026-12-23, Claude Code)

**Why.** Gemini answers at once, the screen agent needs 1 to 10 seconds or more. A second request during a job was refused, and Gemini talked as if the job was done.

**Change.** `GeminiLiveWorker._queue` (at most 10) starts the next job from `_report`, only after "The screen task ended". A failure or a stop from the window drops the rest and names it in the note. "หยุด" and op `stop` empty it at once; what is asked after them still runs. The same text twice, running or waiting, is done once. The prompt says: only "รับทราบค่ะ", then quiet until the `[Fairy]` note.

**Checked** with stand-ins: the queue with Fairy's real window and control loop, two jobs in a row. **Not checked:** the real service answered "exceeded your current quota", partly used up by today's tests, so whether Gemini obeys the shorter wording is unknown; no real presses either, the user was at the PC.

Next exact task: when the quota is back, say "เปิด Paint แล้วเลือกยางลบ" and at once "แล้วเลือกดินสอ" in Gemini Live.

## Gemini names the button, so the small model need not translate (2026-12-23, Claude Code)

**What the user saw.** With the new code Gemini Live still seemed to press nothing. Their session: "เปิด YouTube" and "Liked Songs" in Spotify were done; the Spotify playlist request and "เปิดจอเต็ม youtube" ended with "not sure". Holo was below `SURE` on Thai words for English labels, and Groq had no usable answer, then no quota (`rate_limit`).

**Change.** Gemini sees the screen, so rule 6 of its prompt now asks for steps with the exact label or a key: `กด “<label>”`, `กดคีย์ f`. `steps.split` takes one such step as a plan, and `steps.direct` presses it by name, also when the label is only the start of one control's name. After "not sure" Gemini may try once more. Playing by name, opening one program and calculating keep the user's own sentence.

**Real service, drawn YouTube page, made-up speech.** "เปิดวิดีโอที่ 2" became `กด "How to cook pad thai"`, full screen became `กดคีย์ f`, a calculation kept its sentence. "เปิด Spotify กดเล่นเพลย์ลิสต์..." was heard only as "Spotify", so that one is open. The key press itself passed through Fairy's window and control loop with a stand-in screen.

**Real Paint, no cloud helper, a stand-in for Gemini on this PC.** The first try pressed Eraser and Pencil rightly but reported both as not confirmed: the user has `drive_speed` = deliberate, and Holo could not see the small highlight. Now `Planner.switched_on` and `Judge` take Windows' `[selected]` first, and a lone key counts when the screen changed after it. Second try: Eraser 2.6 s, Pencil 2.9 s, F11 on and off 1.2 and 1.1 s, all reported as ended and all read back from Windows. A key is only known to be sent and followed by a change, not what it did.

**Not verified:** YouTube and Spotify with this change, and the user's own voice.

**Tests.** All 228 modules ran before this change; the 16 known ones fail as before. `test_camera_questions` also ran out of time, and does so with the code from before today's live-mode changes too. `test_copilot_guide` expected spoken replies to stay off and now expects them on during a live session, as the user asked.

Next exact task: in Gemini Live, on a YouTube video, say "เปิดจอเต็ม", then "เปิดวิดีโอที่สอง" on the start page.

## Gemini Live stops talking to itself; the local live mode queues and speaks (2026-12-23, Claude Code)

**What the user saw.** Gemini Live talked on with nobody speaking, and did not do what was asked on the screen.

**Causes.** (1) The microphone stayed open while Gemini spoke, so it heard and interrupted itself. (2) After any heard words Fairy sent up to 8 "go on" notes. (3) The log of that session has about 13 direct clicks and no run of the control model: Gemini pressed at guessed positions itself.

**Changes.** `LiveAudioIO` sends silence while its own sound plays and 0.4 s after. The notes are gone. Gemini is offered only `screen_task`, `draw_overlay` and `clear_overlay` (`gemini_live.OFFERED`). The cost: it cannot be interrupted by voice while it speaks; Esc twice or the button still stops it.

**Local live mode.** A request during a job goes into `voice.queue` and starts after the result was spoken. "หยุด", the stop button, a failed job or the end of the session empties it. `voice_tts` is on during the session only. The user's `live_engine` is set back to this PC.

**Real service.** Made-up speech, a blank picture, its own sound fed back into the microphone. Old code: interrupted itself 3 times in 6 s and began new answers. New code: one answer, then quiet for 25 s. "Press the save button" was handed over with `screen_task` after the prompt said to do so even when it does not see it; before that it refused.

**Real window, local only, no helper, made-up speech events, no microphone or speaker.** Calculator 1250 x 12 gave 15000; the Paint request said in the middle waited, then ran. Holo was unsure of the eraser (0.24), pressed nothing and said so. With the Groq helper that request worked earlier today.

**Not verified:** the user's voice, microphone and speakers in either mode.

Next exact task: the user presses `ผู้ช่วยสด` (this PC), says two requests in a row, then "หยุด" during a third.

## Gemini Live opens with the chosen microphone (2026-12-23, Claude Code)

The user chose Gemini Live for the live button (`live_engine`), and it did not open. `LiveAudioIO` opened the microphone by its name alone, which Windows lists several times, so "Microphone (DM30 USB Microphone)" failed. It now uses `voice_audio.open_input`, like the local voice. The reason was also covered at once by the "session ended" message; it now stays on screen.

**Real service, first time.** `gemini-live-1` through `GeminiLiveWorker`, with speech made on this PC and a blank picture: three requests in a row were understood, a job was handed over with `screen_task`, and a question during the job was answered without stopping it. "หยุดก่อน" stopped the job in 2 s. "หยุด" alone was not heard and "หยุด หยุด" was misheard. The DM30 microphone opens. **Not verified:** the user's own voice, speaker echo, and real presses during a Gemini Live session. The chat model `gemini-3.5-flash` answered "unavailable".

Next exact task: the user talks to Gemini Live from their own window.

## Ask before guessing; Gemini Live hands jobs over (2026-12-23, Claude Code)

**Why control mode pressed wrong buttons.** 35 requests on drawn windows, offline: Holo was right in 11 when they were in Thai and in 21 when the same requests were in English. For controls in sight on English-labelled windows it was 4 of 14 against 14 of 14. The weak spot is a Thai request on an English screen, not pointing. Holo cannot translate them first either: 5 of 30 right. Its own certainty does tell: below 0.5 it was wrong in 28 of 34 clicks, above it in 3 of 29.

**What changed.** `Planner.guessed` reads that certainty (`ChatProvider.tokens`, `local_vlm.sureness`; Fairy's own engine, JSON replies, a list of controls on the screen) and does not press below `SURE`. It asks the model chosen under "ตัวช่วยเมื่อคุมจอติด" (`control_helper`, off until chosen, `freefall/helper.py`), else it stops and says so. That model gets text only, at most 3 times per task: the program's name, the request, the steps done, and the names of buttons, menus, check boxes and radio buttons. Never a picture, list items, links, tabs, fields or Fairy's own window. `Planner.reached` proves the end from Windows' own state before the slow picture check.

Three more causes came out of the real window. A missing app in a longer request ("เปิดแอปนาฬิกา แล้ว...") was ignored and the job went on in the window in front; now it is told and nothing is pressed. Repeated texts used up the scan's 12 texts, so Calculator's heading was missed. Buttons and check boxes that are switched on are now listed as `[selected]`.

**The folder `freefall-0.3.0`.** Fairy does not read it; `fairy/freefall/core/` is a copy (32 of 37 files the same, 5 slightly changed). Its Live ideas are now in Fairy too: Gemini Live gives a whole job to the control model with `screen_task`, gets a `[Fairy]` note with the checked result, "หยุด" stops the job, a session goes on when Google closes the connection, and a repeated call is not run twice. New setting "ปุ่มผู้ช่วยสดใช้" (`live_engine`): this PC, or Gemini Live, which asks before every start.

**Live evidence.** Fairy's real window with a copy of the user's data, started with the live button. A program on this PC played Gemini's part: no Google, microphone or sound. Read back from Windows:

| Request | Result |
|---|---|
| Calculator, 1250 x 12 | 15,000 in 3.2 s |
| Calculator to scientific mode | right in 16.1 s, no wrong press (before: a wrong first press each time) |
| Calculator to programmer / standard mode | right in 23.2 / 9.7 s, before the last two changes |
| Clock, which is not installed | told in 1.2 s, nothing pressed |
| Paint, choose the eraser | right in 14.1 and 10.0 s, reported as done |
| The same with no helper chosen | stopped after 6.9 s, nothing pressed, told why |

The helper was Groq (`qwen/qwen3.8-27b`), 2 to 3 questions per job. This key allows 100 a day, so roughly 33 to 50 such jobs. OpenAI answered with a rate limit and Gemini's text model was unavailable.

The Settings page was rendered off-screen in both themes and looks right. **Not verified:** the real Gemini Live service with `screen_task`; other apps. An earlier run ended with "Freefall หยุดการส่งคีย์หรือเมาส์ระหว่างตรวจสิทธิ์ควบคุม"; its cause was not found. Without a list of controls (games, drawings) the certainty is not used.

**Tests.** All 228 modules were run: 212 pass. 16 fail or hang in the same tests as the code from before: `test_chat_history`, `test_code_page`, `test_command_language`, `test_continuity`, `test_desktop`, `test_duplex`, `test_guess`, `test_home_iot`, `test_image_wiring`, `test_mind_app`, `test_objects`, `test_phone_control`, `test_phone_fit`, `test_phone_remote`, `test_project_tasks`, `test_window_live`. The 27 related modules were run again after the last edit. `test_play_goal` showed that an open playlist could pass as playing; with music reading switched on, a play request is checked with Windows again. Ruff: 33 notes, as before.

The user then chose Groq under "ตัวช่วยเมื่อคุมจอติด"; it is set in their Fairy. One question with made-up buttons came back right in 0.5 s. Groq reported 10 of 100 questions left and all 100 back in 21 h 36 min.

Next exact task: send "เปิดเครื่องคิดเลข แล้วเปลี่ยนเป็นโหมดวิทยาศาสตร์" from the user's own Fairy window, with their own settings. After that, 20 real requests in ordinary apps, counting right, wrong and withheld presses.

## Requests that go through several programs (2026-12-23, Claude Code)

"เปิดเครื่องคิดเลข คำนวณ 1250 คูณ 12 แล้วเปิด Notepad ..." ended with "no program window": everything after "เปิด" was read as the app's name. The app named first is now opened when more words follow (`leading_app`). `drive` runs one program after another (`steps.legs`), puts the calculator's result into the next part, and uses the existing verified way to type into a new Notepad tab. A failure stops before the next program.

Three timing faults showed up live and are fixed: `Invoke` waited 0.5 s a press, so nine presses outlasted the 5 s limit; after a result Calculator has only CE, no C; Notepad was read while it still restored its tabs. Windows also refused the second change of the front window in a request, so open programs were started again; `bring_front` now sends an empty, tagged mouse event first (4 of 4 changes, before 2 of 4) and waits up to 2.6 s.

Live with the user's hands off: Calculator showed 15,000 and a new Notepad tab held exactly "ค่าใช้จ่ายทั้งปี 15000", read back through UI Automation, in 2 runs (8.3 and 6.8 s). A run between them stopped when Notepad lost the front; that was before the window fix. The last run used the open Notepad window. Those runs were started by a script, not from Fairy's window; from the window requests still failed, see the next paragraph. No model takes part in this request.

This PC reports input about 18 times a second with nobody touching it (source unknown). Fairy's takeover hooks do not see it, but anything using `GetLastInputInfo` never sees an idle PC. "เปิด Spotify แล้วกดเล่นเพลง sunflower" also ended with an error in the user's Fairy at 14:42, perhaps disturbed by these runs; playing a song that is not on the screen needs a search first and is not built.

Real window (2026-12-23, `MainWindow` with a copy of the user's data, request typed into the chat box and Enter): Fairy was blind there. Each UI Automation call queues behind the animating window, one scan took 4.1 s against a limit of 0.6 s, and one miss stopped all reading of that app for 60 s, so the model guessed from the picture. `uia.py` now sets a shorter thread switch interval (about 1 s a scan), allows 2.5 s, starts with short pauses, and lists windows through Win32. `freefall/song.py` is new: Spotify's own search, the top result's play button, confirmed by Windows; no model.

Passed in the real window: "shape of you" 2.2 s, "sunflower" 2.1 s (top result), Calculator to a new Notepad tab 9.8 s. Not passed: "เปลี่ยนเป็นโหมดวิทยาศาสตร์" in Calculator, which needs the model: once done but reported as unverified, once "150000" was typed when that mode was already on. The user's empty `error` answers did not come back; `errors.log` now records them.

Always test control mode through the window (`tools/real_window.py 55 "request"`, hands off the mouse): scripts without it hid all of this. Next exact task: the user repeats the song and the Notepad request; then requests that need the model, such as changing a mode.

## Gemini Live could not have worked; now connects (2026-12-23, Claude Code)

First run with a real account. Automatic choice picked `gemini-3.5-transcribe-live`, a speech-to-text model that refuses pictures (error 1007). It now skips such models and takes `gemini-live-1`, else the newest stable Live model. Pictures and sound use the current `video` and `audio` fields, answers are always audio with a transcript, context compression is on (sessions with pictures are otherwise limited to 2 minutes), and pictures are capped at 1 a second. The consent text says that Google may use data sent with a free key.

Live evidence, with a picture drawn by a script and no screen, sound or real click: `gemini-live-1` did 9 of 10 Thai requests in two runs, first action in 0.6 to 2.1 s, and asked before a permanent delete both times. In the miss it said that it had pressed Play and had pressed nothing, so its own words are no evidence; Live has no independent check of the result yet. `gemini-4-live` did 4 of 4, then the 50 s script limit ended the run.

Real main screen, allowed by the user, no microphone: the first run opened Spotify and then waited, because Live models answer one turn and stop. The worker now sends a fresh picture before each tool result, pushes an open request on (at most 8 times) until the model calls `task_done`, and accepts that for music only when Windows says that something plays. `click_control` also finds "Play Liked Songs" by what stands beside a button. The second run played Liked Songs 4.4 s after the request, confirmed by Windows (one run). Closing by itself was checked with a drawn picture only: 3 of 3, 4.7 to 7.5 s.

Not tested: microphone, the start from Fairy's own window, other apps on the real screen, a session over 2 minutes. Only music has a check that does not rely on the model.

Next exact task: the user starts Live in Fairy and asks for Liked Songs by typing, then by voice.

## Playing a named playlist works live (2026-12-23, Claude Code)

With the user's Fairy closed, the real drive loop ran with the real Holo on the real Spotify. First result: presses worked, but Holo chose the search box and a podcast in 2 of 2 runs, and went on clicking while something played. Names now decide first (`steps.play_button`, `Planner.play_line`): the one Play button of the named thing, else the one list with that name, then done once Windows says that something new plays. Holo is asked when names do not decide, with English names for Thai interface words, and it still checks the result. An app's main window is preferred over a pinned mini player.

Live after the change: Liked Songs three times, Chill and Japan once each, 5 of 5 undisturbed runs, 7 to 9 s. Three other runs were cut by mouse or keyboard input, as designed. In these runs names decided every click, so they say nothing about Holo's own choices; on its own it was wrong both times. Requests that names cannot decide remain weak.

Next exact task: the user repeats it from Fairy's own window; then measure requests that names cannot decide.

## No named control in Spotify could be pressed (2026-12-23, Claude Code)

Two more live runs with Holo ended without a click. Cause of the first: `invoke_exact` asked Windows which control is at a point, and Spotify (Chromium) answers with its outer frame. A read-only probe found 0 of 26 listed controls, and each miss ended the whole task. It now finds the control by role, name and rectangle in the bulk read (`_by_place`), and leaves the click to the mouse when it cannot. Anything else over the control still stops the task.

The second run: three replies of the model were refused; what they held was not logged. The likely cause, not proven, is that Holo copied `near` into its answer. Such descriptive fields are now ignored, and a refused reply is logged by field names and kinds, never its text.

The media check has its own thread, a 2 s limit and no cover picture; earlier versions of it sometimes hung.

Live evidence: real drive loop, real Spotify, scripted model: Play next to Liked Songs pressed and confirmed by Windows in 4 of 4 runs, about 4.6 s each. Holo itself has not been tried since.

Next exact task: the same request with Holo; if it fails, read "reply refused" in windows-control.log.

## Play requests stopped after one click (2026-12-23, Claude Code)

User's live runs with Holo: the search chain (click, type, Enter) finished in 28 s. "เปิด Spotify กดเล่นเพลย์ลิสที่ถูกใจ" stopped after at most one click, three times: the step splitter counted "play the playlist" as one click. One run clicked in the Claude window, because no window was named.

Changed, for every app: "กดเล่น <something>" stays a goal for the model; controls that share a name are listed with what stands beside them (`near=`, `label_twins` in `fairy/agent.py`); a play goal is checked against the media state Windows reports (only while the music setting is on); a named known app that is not open gives an error instead of using another window; "ใน YouTube กด..." is understood.

Evidence: controlled tests, and read-only on the real Spotify window, where the four "Play" buttons of the home page got the right labels. Not tested: Holo finishing the Spotify request, since the user's Fairy held the graphics card.

Next exact task: after a restart, send "เปิด Spotify กดเล่นเพลย์ลิสที่ถูกใจ" and compare the reply with what plays.

## Send did nothing in Control mode (2026-12-23, Claude Code)

Control mode used the chat filter, which wants an app name or a word such as "button", so typed orders like "กดเล่น" and "กดค้นหา แล้วพิมพ์ ..." were refused with only a small hint. `desktop_control.ordered` now accepts words that start with something to do. Speech has a shorter list, because the microphone also hears the room. A refusal says that nothing was sent. Controlled tests only; not yet repeated in the user's own window. Fairy still starts in Chat mode.

## Control mode aimed at Fairy itself (2026-12-23, Claude Code)

The user's first trial mostly failed. A typed request leaves Fairy's own window in front, and nothing moved to another program, so the loop read and clicked Fairy. `face_target` in `fairy/freefall/drive.py` now shows the program named in the request, else the window used last (never Fairy, minimized or pinned windows), or says that there is none.

Also: `apps.launch` shows an open program instead of starting it again; the Settings shortcut no longer drops later steps; "เปิด X ค้างไว้: ..." and "เปิด X กด..." are split; a box is preferred over a button of the same name when text comes next; "YES." counts as a yes; an unverified run lists the steps it did.

Evidence: the real loop with real UI Automation on throwaway windows, a stand-in for Fairy in front and a scripted model. Before: no click reached the program. After: both steps reached it. File Explorer stayed at one window when opened again. Not tried: Holo with Spotify or YouTube after this change.

Next exact task: after a restart, repeat the YouTube search chain and "เปิด Spotify กดเล่นเพลย์ลิสที่ถูกใจ" with Holo and record which step stops.

## Crowded screens and multi-step requests (2026-12-23, Claude Code)

Causes found: the UI Automation scan kept only the first 45 controls from the top left and 14 levels deep, threw away a scan that ran out of time, and a small local model lost its place in a chain because its history held only coordinates.

- `fairy/uia.py` reads the window in one cached call (`_Cached`), up to 400 controls and 60 levels; `screen_state` still gives the model 36, best goal match first. The old walk is the fallback and keeps partial results.
- `fairy/freefall/steps.py` splits plain chains (open first, then click / type / press Enter). For local models `Planner` works on one step at a time, uses the control with the exact name without asking the model, and lets the usual check judge the whole goal at the end. Single-step requests and cloud models are unchanged.

| Holo-3.1-4B.Q5_K_S, drawn screens | Before | After |
|---|---|---|
| Crowded screen, 110 buttons | 1/10 | 10/10 |
| Right next step in a chain | 4/17 | 16/17 |

Real UI Automation, no mouse, on a throwaway 166-control window: 1/5 named buttons pressed before, 5/5 after. Not tried: the whole loop with a real model in the user's apps, and other phrasings of chains. Known miss: a synonym (เซฟ for a button named บันทึก).

Next exact task: with the microphone off, run "เปิด Notepad แล้วพิมพ์สวัสดี" and one click in a busy web page through Control mode, and record the result with UI Automation evidence.

## Qwen3-VL 2B compared with Holo 4B (2026-12-23, Claude Code)

Same drawn screens in `tools/click_bench.py`, one model at a time on a free RTX 3050 4 GB:

| | Holo-3.1-4B.Q5_K_S | Qwen3VL-2B-Instruct-Q4_K_M (JSON) |
|---|---|---|
| Thai labels listed by Windows | 28/30, 0 wrong, 2 no click, 3.5 s | 24/30, 6 wrong, 1.5 s |
| Picture only | 14/20 (Thai 0/6), 6.1 s | 13/20 (Thai 0/6), 2.0 s |

Holo stays the automatic choice: it made no wrong clicks when Windows lists the controls. Qwen is installed and can be chosen by hand, but `auto` action format sends it the line format; the JSON format above is a setting. A game or another model on the same card makes either one unusable (about 1 token/s was seen).

## Screen control has its own model (2026-12-23, Claude Code)

Control mode (`MainWindow.control_only`) resolves its model from the `control_model` preference (`fairy/control_model.py`): `auto` (smallest installed Holo 3 that reads pictures, else the chat model), `same`, or `<provider>|<model>`. `select_input_mode` swaps `self.profile` and unloads the other local model. The chat's `provider` preference and `profiles` rows are never written from control mode. `ผู้ช่วยสด` enters control mode when Windows control is allowed, the Chat button during a live session continues as live chat, and turning it off returns to the earlier mode.

Real engine on the RTX 3050 4 GB with throwaway settings: Gemma to Holo ready in 9.7 s, back to Gemma in 9.5 s, no `llama-server` left. Microphone, real clicks and a cloud control model were not tried. Gemini in control mode uses Freefall, not Gemini Live, unless `live_engine` is set to it (added later the same day, see the top).

Three tests fail the same way on the code from before this change: `test_duplex` (local pointing frame), `test_window_live` (ready message) and `test_home_iot` (pending screen task).

Next exact acceptance: restart Fairy, press `ผู้ช่วยสด`, say "เปิด Notepad แล้วพิมพ์สวัสดี", check the text in Notepad, turn it off and confirm the model shown is Gemma again.
## Local model pointing measured and fixed (2026-12-23, Claude Code)

`tools/click_bench.py` asks a local model to point at labelled buttons on drawn 1920x1080 screens through the real Drive planner. It never moves the mouse. RTX 3050 4 GB:

- Holo-3.1-4B.Q5_K_S answers were thrown away: 0/8 before. Causes: the prompt offered element numbers when none were listed, the close-up prompt offered `move`, and Gemma 3/4 and Qwen 3.6+ were read as pixels instead of the 0-1000 grid.
- Its picture reader ran on the CPU: 16 s a picture, about 2 s on the card with the same 23/33 model layers.
- Controls listed by Windows, Thai labels: Holo 10/10, gemma-4-E2B Artemis Q3 9/10. Picture only: see CHANGELOG. Thai labels that must be read from the picture still fail with Holo 4B, also at 1920 px.

These are drawn screens, not full tasks in real apps. Next exact acceptance: choose Holo-3.1-4B.Q5_K_S, turn on screen control, and count 20 real button requests in Notepad, Explorer and a browser.

## Windows control architecture

[Thai implementation and handoff](docs/FAIRY_CONTROL_PLAN_TH.md). Drive uses UIA identifiers and transient parent paths, WinEvent wakeups, local patch detection, bounded recovery, process-scoped shortcuts and an optional loopback crop model. Fixed COM lifetime for repeated Qt activations. Selected tests passed 14/14 modules. Isolated real UIA button callbacks passed 6/6 across two screens and 9/9 at three Qt scales on the primary. Secondary unavailable for scaling rerun. Next measure model selection separately from dispatch on a disposable grid and verify actual Windows DPI.

## Click targeting across Drive providers

UIA rectangles now survive snapshot parsing. Drive rechecks bounded targets, attempts native activation, uses optional local OCR hints, requests detail crops for ungrounded downscaled single clicks and checks for unchanged click regions. Agent and Gemini Live share bounded hit testing. See [Thai click guide](docs/CLICK_ACCURACY_TH.md).

Nine integration modules and eight additional targeting tests passed, including negative origins, zoom round trips, edge clicks and overlap rejection. Windows OCR read a generated Example image. Launcher environment check passed. Next measure real hit, miss and abstention counts on a disposable two-monitor fixture at 100%, 125% and 150% per model.

## Windows keyboard navigation

Chat and Freefall Drive share standalone shortcut matching. Drive routes 11 navigation commands without vision. App-specific keys check the foreground process and pin the HWND. Results report dispatch only. See [Thai usage](docs/WINDOWS_SHORTCUTS_TH.md).

Environment check, lint on touched Python files, seven targeted modules and the additional simulated Live voice to Win+Left test passed. The 22 Thai and English navigation examples matched. Whole-tree Ruff still reports 34 lint findings and 159 files needing formatting. Next verify real tab changes in a disposable browser window and rejection in Notepad.

## Windows app discovery

Windows catalog grew from 150 to 153 entries here. Thai direct-launch resolution matched 152 IDs and mapped chrome to Google Chrome. English also routes Settings separately. This was a lookup test only. Environment check, scoped Ruff lint, six test modules (apps, desktop_control, desktop_fastpath, desktop_routes, freefall, gemini_live) and two Freefall brain launch tests passed. Repository-wide Ruff reports 34 lint findings and 159 files needing formatting. Next verify a newly added portable app shortcut with a disposable window.

## Two-monitor Drive targeting

Detected two 1920×1080 monitors and a 1280 capture cap. For a foreground window on one monitor, Drive now uses a 1280×720 view of that monitor instead of a combined 1280×360 view. Frame geometry follows the capture through zoom and dispatch. Verified Windows control centers override quantized click points. Literal named-button requests support Thai and English, with duplicate names blocked.

84 tests across four selected modules passed before the direct-name change. Three focused checks passed afterwards, including the new Thai unique and duplicate cases and the secondary-display regression. Scoped lint and launcher passed. A disposable Windows window was localized correctly on both physical monitors. Real clicks stopped before injection because the fixture could not acquire foreground focus. No measured full-task hit rate.

## Opensky 0.9.9 integration in Fairy Drive

Local JSON vision can request up to three native close-ups per task. Each request checks the current region and maps one permitted reply back through the original display. The browser fallback requires a unique title, a visible focused document and matching physical viewport dimensions. Shared-mouse Drive revalidates eligible DOM buttons, links and tabs through an existing local CDP connection. Native UIA selection and focus now check actual state. Live local speech overlaps decoding with the end pause, drops superseded results and publishes only after endpoint confirmation. Gemini Live rejects uploads invalidated during interruption or tool completion.

133 tests passed across eight selected modules. Scoped Ruff and launcher check passed. Installed Holo-3.1-4B.Q5_K_S chose OK from a supplied synthetic close-up and translated it to the correct desktop button. Model-initiated zoom was tested with a scripted provider. The guarded editor was obscured twice; a repositioned test editor stopped on desktop_takeover. Real browser, microphone latency and full-task hit rate remain unverified.

## Opensky click review and speech-time pointing

Adapted Opensky 0.9.9 patch comparison to Freefall Drive coordinate clicks lacking a named UIA hit. Local Live voice with automatic screen reading enabled holds one allowed monitor frame at speech begin, then builds an overview and marked magnification for a recognized screen question. Existing single-window sharing takes precedence. Five selected test modules passed, followed by eight focused tests after final changes. Scripted desktop evaluations passed 8/8. Scoped Ruff and launcher check passed. These tests simulated voice events and image targets. Real microphone timing, mixed-DPI accuracy and additional capture latency remain unmeasured.

Shared-mouse Drive now reads checkbox state for exact Thai or English on/off requests and verifies the native result. A real disposable Qt child checkbox passed on/on/off with two changes; the initial top-level checkbox fixture did not activate. Editor smoke and five controlled modules (UIA, Freefall brain, duplex, Co-Pilot and Gemini Live), scoped lint and launcher passed. Physical microphone interruption and the 100-task acceptance run remain outstanding.

## Duplicate controls in named rows

UIA observations preserve named data/list/tree-item ancestors, include them in Freefall prompts, and check row identity on refresh and before native invocation. When the goal names a visible peer row explicitly, a verified button in the wrong row is rejected. Six controlled modules passed across two runs, as did scoped lint and launcher check. The installed Holo model picked the correct Edit target on five synthetic two/three-row screens with Thai text requests and varying order and width. First response 18.4 s, later responses 3.30–4.74 s; these are local model request times, not measured voice or end-to-end latency. The editor smoke lost foreground before input. Apps without accessible row names and unrestricted visual clicks remain outside this row guard.

## Direct Windows controls in shared-mouse Drive

Verified single left clicks now dispatch by role to UIA Invoke, Select, Toggle or SetFocus. A lost identity or uncertain result stops dispatch. Four controlled modules passed 73 tests, plus an additional chat-to-tab integration test. Scoped lint and launcher check passed. Two interactive attempts stopped before action because the test window could not be confirmed as active and unobscured; live tab and checkbox state changes remain unverified.

## Window under the pointer

Drive checks the physical pixel against the pinned foreground HWND and its children before clicking, again at mouse-down, and before UIA button invocation. Separate top-level popups may require a new observation. Selected suites passed 51 tests including an overlay appearing after hover. Guarded editor smoke, scoped lint and launcher check passed. The installed Holo-3.1-4B.Q5_K_S selected OK correctly on two synthetic images with swapped button order and UIA hints, without posting input. The reported real task has not been reproduced.

## Click target selection

Shared-mouse UIA invocation now consumes the button verified immediately before dispatch. Ambiguous marked controls trigger re-observation. The 50 tests in three Freefall modules passed, including a new conflicting-button regression. Owned Windows editor click and typing smoke, scoped lint and launcher check passed. Real model hit rate remains unmeasured.

## Windows pointer placement

Freefall SendInput now uses the center of each addressable pixel interval and rejects points outside the current virtual desktop before injection. Verified every pixel at eight axis sizes including 1920, 3840 and 65536, with negative desktop origins. The three selected Freefall modules passed 49 tests across runs. The guarded real Windows editor smoke passed click, Thai/English typing and Ctrl+A. Launcher and scoped lint/format checks passed. Live model targeting on mixed-DPI monitors remains unmeasured.

## Screen coordinate accuracy

Freefall now rejects a screenshot before model transmission if its foreground does not match the observed window, and pins numbered control coordinates to the originating model turn. The controlled Freefall suite passed 47 tests. Normalized mapping test covers a negative monitor origin and downscaled frame. This is mathematical coverage, not an interactive mixed-DPI validation. Real VLM click accuracy is not yet measured.

## Groq Cloud provider

Added Groq Cloud as a first-class cloud provider with its fixed OpenAI-compatible endpoint, separate Windows Credential Manager profile, API key field, model discovery, image input and existing cloud-consent path. Mocked catalog and image-stream requests plus Qt provider settings tested. Selected provider, UI and Freefall suite passed 43 tests. Launcher and scoped Ruff passed. No user key supplied or real Groq call performed.

## Realtime audio/video Live Co-Pilot

Live Co-Pilot now starts a Gemini BidiGenerateContent audio/video session when Gemini is selected and cloud sharing is accepted. It discovers a compatible Live model from the authenticated model catalog when the chat model is not a Live model. Local phrase worker is stopped before cloud microphone starts. Audio streams in 40 ms blocks through a bounded queue; mic and frame delivery wait for setup acknowledgement. Incoming interruption or tool cancellation cancels the active tool task and invalidates its frame. Tool mutations require a new observation; risky targets and known unsafe input are blocked. Input transcripts appear in the live HUD. Local/offline sessions retain phrase-based recognition. Selected regression suite passed 53 cases; final discovery, user interruption and cloud-button tests passed 3. Launcher and targeted Ruff passed. No authenticated cloud audio session or real microphone latency measurement performed.

## Deterministic calculator and Gemini latency

Added a deterministic Calculator lane for short integer arithmetic. Live Co-Pilot routes recognized expressions to Freefall, opens Calculator if needed, verifies the actual foreground app, invokes known UIA buttons with cancellation checks and verifies the displayed number before reporting success. Unsupported expressions use normal planning; an attempted action with uncertain result stops without fallback. Corrected Gemini control reasoning settings for Helium (minimal) and Gemini 3/4 (low); legacy Gemini retains none. Selected suite passed 65 cases; final auto-launch and native calculator routing tests also passed. Scoped Ruff and launcher check passed. Native arithmetic tests use controlled UIA fixtures; live Calculator arithmetic and Gemini API latency remain unmeasured.

## Hybrid target selection and step verification

Hybrid Freefall/Open Skydive milestone adds numbered UIA controls to line-mode as well as JSON, re-identifies named targets before acting, rejects substantial frame changes for ambiguous coordinate clicks, waits for a post-action capture, and rejects an identical action while the unchanged screenshot remains. Recoverable pre-action stale errors abandon the current plan and re-observe. Deliberate mode uses a separate individual-action verifier; unknown or negative results stop without retry. Selected suite passed 56 tests and final focused rerun passed 3. Launcher and scoped lint passed. Real editor smoke twice stopped before input because the editor was obscured or unavailable. No actual VLM accuracy or latency comparison.

## Full Access step confirmations

Full Access no longer opens Freefall step confirmation dialogs. Generic low-risk unknown-focus confirmations for plain Enter and printable text are automatically accepted after checking foreground ownership, held inputs and known sensitive focus. Other confirm-level actions stop with a localized status instead of opening a dialog. Explicit safe Calculator closure remains supported. Manual confirmation remains available with Full Access off. Cloud sharing consent is independent. Local preferences verified enabled. Selected suite passed 40 tests; final focused rerun of Enter, text, risky Enter and close passed 4 tests. Launcher and lint passed.

## Continuous Live microphone

Live Co-Pilot now uses an indefinite listening deadline and maps wake-only rearm requests back to listening while the session is active. Replies, short silence, stop-speaking, and quiet periods do not end listening. The UI hides the finite countdown. Spoken end-listening, mic toggle, settings mic-off and Live toggle end the mode. Mic errors retry within existing limits and clear the Live indicator on terminal failure. Controlled worker and UI tests cover quiet periods, rearm, playback stop and voice end. Selected suite passed 46 tests; targeted Ruff and launcher check passed. Real mic endurance is pending.

## Expanded Windows application discovery

Windows application discovery combines Start-menu AppsFolder and registry App Paths, and accepts explicit local executable paths. Native Windows launcher avoids shell interpretation for verified .exe paths. The machine reported 151 catalog entries and 28 App Paths entries (some overlap). A missing explicit app request returns missing instead of sending input to a model-selected window. Selected tests passed 45 cases, then registry fallback was added and checked with a focused catalog run. Launcher check passed. Unregistered portable apps need their executable path.

## Direct Windows launch fix

Fixed Live Co-Pilot/Freefall converting simple launch commands to a generic model task. Direct named launches use Windows Start-menu activation without model or keyboard input in Drive mode; compound launch requests open the known app and verify the foreground before continuing. Calculator window verification checks the child process in ApplicationFrameHost to distinguish it from a browser title. Actual Thai command opened Calculator and verified the real process. First attempt opened the window but verification failed on the host, fixed on rerun. Earlier selected regression run passed 68 tests; final targeted rerun after hosted-window and compound-command coverage passed 42 tests, with a logging diagnostic. Launcher check passed.

## Open Skydive integration

Adapted Open Skydive's native close and UIA invocation concepts. Explicit named closure of a matching foreground app in Full Access Drive uses WM_CLOSE and waits up to 1.5 seconds for window destruction, with no provider call. Save dialogs remain untouched. Shared mouse mode attempts exact name, position and process-matched InvokePattern for a unique enabled button; unsupported patterns fall back, but uncertain COM outcomes stop rather than double click. A second coordinate mutation is refused on the same observation frame. Selected suite passed 68 tests, scoped Ruff and launcher check passed. Real disposable Qt button invoked once without pointer injection and WM_CLOSE destroyed the same owned window. No live VLM or latency comparison run.

## Local VLM Windows control

Implemented Freefall Local JSON action adapter with strict field validation, Holo-family auto detection and override, normalized element IDs, bounded one-frame/short textual feedback, local JSON sampling, DPI initialization before Qt, capture size/speed presets, bounded adaptive settle and foreground change retention. Full Access skips Alt+F4 confirmation only for an explicit Calculator closure with verified installed Calculator process path. Other risky closings require consent and the confirmed command can execute. Freefall Guide and Dry-run preview one planning turn and emit no native input. Selected suite passed 46 tests and launcher check passed. Guarded Windows editor smoke passed earlier in this work; two subsequent runs stopped safely with desktop_takeover (one before dispatch, one during dispatch). Standard local endpoints 1234, 11434 and 8080 did not respond; Holo inference and latency were not measured. Native DXGI capture, complete pointer-free background action, upstream LiveAgent integration and real microphone benchmarks are still open.

## Live Co-Pilot speech submission and shared mouse

Live final transcripts submit even with an existing draft or missing begin event. Failed submission keeps the transcript. A saved shared-mouse preference skips physical mouse-move takeover in both Freefall hook and Co-Pilot timer. Physical clicks, keys and changed foreground still stop unsafe input. The user preference is enabled in the local DB. 46 selected tests passed (a logging stream diagnostic occurred in the run); focused transcript and settings tests, Windows editor smoke, targeted lint and launcher check also passed. Real microphone and concurrent physical cursor trials remain pending.

## Freefall in Live Co-Pilot

Live Co-Pilot routes recognized Windows action requests to Freefall Brain. The existing mic starts in listening mode and can use a shorter endpoint and earlier local-ASR preview. Speech onset holds a screen job or cancels active input. Corrections wait for the worker to release the screen. Windows capture associates frames with the foreground handle. Six selected modules passed 58 tests, followed by an 8-test integration rerun and real guarded Windows editor smoke. The launcher and targeted lint passed. No real microphone-to-hosted-model latency or Thai word error rate measured. Next run consented live-mic correction trials.

Full Access uses existing saved Windows control and start-prompt preferences. Six targeted settings and Brain tests passed on Windows Qt offscreen, including toggling at two window sizes.

## Realtime responsiveness milestone

Chat now records numeric observation and first provider chunk durations. Contiguous equal-height displays use one capture call. Disjoint displays retain masking. Live rejects frames when foreground ownership changes during capture. Windows selected suite passed 33 tests across test_freefall, test_freefall_brain, test_gemini_live and test_window_live. Targeted Ruff and launcher check passed. No production latency comparison or hosted voice test performed. Next measure first input and first changed frame as specified in ROADMAP.md.

## Freefall Brain in Fairy chat (2026-12-21)

The chat button and explicit prefixes run the supplied Freefall 0.3.0 planning and execution code in Fairy. The earlier input-only integration is described below. No new dependencies. Python 3.12 on Windows passed 29/29 selected modules, 17/17 isolated desktop and phone cases, and a subsequent 5/5 Brain integration run including bounded prose retries and Qt approval acceptance and refusal. The launcher check and targeted Ruff checks passed. Offscreen Qt smoke passed at 1366×768 and 1920×1080 at 100% and 150%. The owned Windows editor initially failed the focus guard, then passed after waiting for Qt activation with real click, Brain typing Thai and English, and Ctrl+A. The smoke uses controlled screen frames, model replies and approval. No cloud or mixed-DPI trial. Full suite limitations below remain. Next run the button against a consented vision provider on Calculator and check 8 + 5 = 13.

## Freefall 0.3.0 Windows integration (2026-12-21)

Replaced the local Windows-MCP subprocess, hooks shim and runtime packaging with an in-process Windows port from the supplied Freefall 0.3.0 source (MIT). The port uses tagged SendInput, physical takeover hooks, an exclusive session, monitor bounds, guarded foreground checks and the Live change gate before JPEG encoding. Fairy retains Qt, permissions, UIA/CDP observation, model planning, voice, storage, browser and external MCP integrations. No Freefall account, extra service or cloud migration. The Windows app now requires Pillow and uiautomation. No model or conversation data was migrated.

Verification on Python 3.12.10 and Windows:
- 28/28 selected modules via tools/run_tests.py using canonical TEMP and TMP casing, including the 14 new Freefall cases. Additional desktop/phone subset 17/17 with credential reads mocked. Default sandbox credential access failed in a phone integration case.
- Scripted desktop evaluations 8/8, no wrong or repeated inputs. Qt offscreen with fake credentials at 1366×768 and 1920×1080 at 100% and 150% passed. Start Fairy.cmd -Check, pip check, Python syntax and scoped Ruff passed.
- Real disposable Qt editor passed click, Thai/English input and Ctrl+A. Other runs stopped on an obscured window or missing focus. The last run verified text and selection then reported desktop_takeover at the final lease check. This does not establish the cause of the interruption.
- Full test discovery stopped early after multiple failures and timeouts including camera_questions, code_page and desktop. Repository-wide Ruff found 17 lint issues and 126 files needing formatting, including files outside this change. No .git directory or git executable was available for a commit.

Next exact acceptance: on an idle desktop, run the disposable editor check again and deliberately take over while it types. Verify no further characters arrive and the next turn can start. Then verify a fresh Notepad tab, repeated calculator digits, mixed DPI, and a consented Gemini Live session. No authenticated cloud or end-to-end model speed benchmark was run.

## Slow-Snapshot Auto-Skip (`>2.5s` → Vision Mode), Calculator Display Pinning & Safe Close-Window Guidance (2026-12-18)

Built (see CHANGELOG):
- `fairy/agent.py`: added `_SLOW_SNAPSHOT_APPS` auto-skip cache (`SLOW_SNAPSHOT_SECONDS=2.5`, `SLOW_SNAPSHOT_TTL=300.0`) in `Agent.observe()` so heavy Electron/IDE/game apps where `Windows-MCP Snapshot` stalls (`6–7s`) automatically switch on subsequent turns to fast `~0.23s` Vision + OCR mode (`self.look = True`) while retaining `self.bounds`, pinned `"Display is ..."` readouts in `screen_state()` so Windows Calculator results are never dropped by `MAX_ELEMENTS`, and added `never use alt+f4` close-window guidance in `SYSTEM`.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `compileall -q fairy tests` + 14-module suite (`test_screen_control_stress`, `test_agent`, `test_agent_upgrades`, `test_uia`, `test_desktop_engine`, `test_desktop_control`, `test_desktop_session`, `test_control_bench`, `test_providers`, `test_local_llm`, `test_gemini_live`, `test_window_live`, `test_voice_speed`, `test_worker_signals`) — `215/215` passed (`10.37s`).
Not verified live: live auto-skip transition on a heavy Electron/IDE window and live Calculator multi-step + close-window run after restarting Fairy.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, run a multi-step command on a heavy app (e.g., Electron/VS Code/Chrome) and a Calculator calculation + close command to confirm ~1–2s turn latency, accurate `"Display is ..."` verification, and zero blocked `alt+f4` retries.

## Frontier GUI-Agent Internals (`desktop_engine.py`): Sub-Goal Checklist, 120x120px Pixel Diff, Foreground Wait & `ms-settings:` Fast-Path (2026-12-18)

Built (see CHANGELOG):
- `fairy/desktop_engine.py` (100% Qt-free), wired into `fairy/agent.py` and `fairy/desktop_control.py`: added `TaskChecklist` (`Sub-goals:` state machine), <3ms Win32 BitBlt `120×120px` region crop `pixel_diff` around clicks (confirming visual hits on Paint/YouTube/Canvas even when UIA stays unchanged), `wait_for_foreground()` replacing blind sleeps after `open_app`, and whitelisted `ms-settings:` 0-model-call URI fast-path for Windows Settings pages.
Controlled (`.venv`, PySide6 6.11.3, offscreen): 11-module suite (`test_desktop_engine`, `test_screen_control_stress`, `test_agent`, `test_agent_upgrades`, `test_desktop_control`, `test_desktop_session`, `test_uia`, `test_control_bench`, `test_gemini_live`, `test_window_live`, `test_voice_speed`) — `185/185` passed (8.5s).
Not verified live: live `ms-settings:` instant jump and live 120×120px pixel diff confirmation on Paint/YouTube after restarting Fairy.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, test `"เปิด Windows Settings แล้วไปที่หมวด Display"` (should open in ~0.1s) and multi-step Paint/Notepad commands.

## Faster Voice End-of-Speech Response & Stronger Background Noise Rejection (2026-12-18)

Built (see CHANGELOG):
- `fairy/voice_worker.py` & `fairy/voice_audio.py`: tightened VAD (`vad_mode=3` armed / `2` push-to-talk, `window=0.30`), cut trailing end-of-speech commit wait from `25 → 14` frames (`~400ms` faster response), and balanced the quiet-room gate (`210 / 310` with `3.2x / 4.0x` ambient ratio) to block distant background noise while keeping desk-distance pickup responsive.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_voice`, `test_voice_speed`, `test_duplex` — `49/49` passed (8.0s).
Not verified live: live desk-distance voice command speed and background-noise rejection on `Microphone (DM30 USB Microphone)` after restarting Fairy.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, speak a short command from normal desk distance, and verify faster execution with background room noise ignored.

## Skydive Real-Time Gemini Live Upgrades: Playbook Injection, UIA `click_control`, 5-Step Chains & Instant Post-Action Frame (2026-12-18)

Built (see CHANGELOG):
- `fairy/gemini_live.py`, `fairy/live_bridge.py`, `fairy/window_live.py`: added `click_control` (fast direct UIA click by label), expanded `chain_actions` up to 5 validated safe steps (including `open_app` + `click_control`), injected top verified `desktop_playbooks` into Live `systemInstruction` via `build_live_playbook_context()`, and added `_force_frame` event waking `_screen_loop` immediately after every mutating action to cut inter-step WebSocket latency.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_gemini_live`, `test_window_live`, `test_desktop_trainer`, `test_worker_signals` — all passed.
Not verified live: live Gemini Live WebSocket session using `click_control`, 5-step `chain_actions`, and instant post-action frame push.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, open Live Session (requires Gemini API key + explicit cloud consent), and test a voice command such as `"เปิด Notepad แล้วพิมพ์สรุปสั้น ๆ"` to confirm near-real-time multi-step execution.

## Adaptive Quiet-Room USB Mic Threshold & 6x Safe ASR Gain Boost (2026-12-18)

Built (see CHANGELOG):
- `fairy/voice_audio.py`: adapted `plausible_speech()` for measured quiet rooms (`0 < ambient < 120`, lowering floor `350 → 140` and peak `600 → 200`) and expanded `prepare_speech_pcm()` safe gain boost (`peak >= 220`, up to `6x`) so desk-distance USB microphones transcribe cleanly without holding the mic against the mouth.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_voice`, `test_voice_speed`, `test_duplex` — `49/49` passed (6.8s).
Not verified live: live desk-distance speech transcription on `Microphone (DM30 USB Microphone)` after restarting Fairy.
Next exact acceptance: restart Fairy via `Start Fairy.cmd` and speak naturally from desk distance (~30–50 cm) to confirm reliable transcription without holding the mic to the mouth.

## Visual Click Verification: Green Last-Click Target Ring & Auto-Look (2026-12-18)

Built (see CHANGELOG):
- `fairy/vision.py` & `fairy/agent.py`: drew a high-contrast green target ring + crosshair (`draw_last_click`) at `self.last_point` on screenshots and auto-attached a verification screenshot after 2 consecutive unchanged clicks (`_unchanged_clicks >= 2`) so the AI immediately sees whether its click hit or missed.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_screen_control_stress`, `test_agent`, `test_agent_upgrades`, `test_uia` — `96/96` passed (0.86s).
Not verified live: live visual correction after a missed click on Paint / YouTube.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, run a visual Paint or YouTube task, and verify the AI adjusts cleanly when a click lands off-target.

## Set-of-Mark (SoM) Visual Badges, Thai→EN UI Token Mapping & Compact State Diff (2026-12-18)

Built (see CHANGELOG):
- `fairy/vision.py` & `fairy/agent.py`: added Set-of-Mark (`draw_marks`) red numbered `[id]` badges on attached screenshots, `THAI_UI_MAP` (40+ Thai→EN UI button mappings in `goal_tokens()` for `★` highlighting), compact `describe()` label truncation, and 1-line `State diff:` summaries between turns (preserving KV-Cache prefix immutability).
Controlled (`.venv`, PySide6 6.11.3, offscreen): 11-module suite (`test_screen_control_stress`, `test_agent`, `test_agent_upgrades`, `test_uia`, `test_desktop_control`, `test_desktop_session`, `test_providers`, `test_local_llm`, `test_control_bench`, `test_desktop_trainer`, `test_train_cycle`) — `208/208` passed (6.95s).
Not verified live: live Set-of-Mark badge accuracy on Paint drawing & YouTube home click after restarting Fairy.
Next exact acceptance: restart Fairy via `Start Fairy.cmd` and test Thai Paint drawing (`"เปิดโปรแกรม Paint เลือกสีน้ำเงินแล้ววาดรูปสี่เหลี่ยมตรงกลางหน้ากระดาษ"`) and YouTube home video selection.

## Disable Slow Hidden Thinking in `tool_turn()` & Gemini Screen Control (2026-12-18)

Built (see CHANGELOG):
- `fairy/providers.py`: defaulted `Provider.GEMINI` `control`/`desktop` turns to `reasoning_effort="none"` and forwarded `reasoning_effort` + `Provider.FAIRY` `enable_thinking=False` inside `tool_turn()` (with 400/422 fallback retry), eliminating the 38–42s per-step hidden thinking stall observed in `windows-control.log` on `gemini-3.5-flash`.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_providers`, `test_agent`, `test_screen_control_stress` — `81/81` passed.
Not verified live: live per-step model latency on `gemini-3.5-flash` after restarting Fairy.
Next exact acceptance: restart Fairy via `Start Fairy.cmd` and run a multi-step screen task on `Google Gemini` to confirm per-step latency drops from ~40s to ~1–3s.

## VRAM-Aware Local Engine Architecture (`--no-mmproj-offload` & Context Cap) (2026-12-18)

Built (see CHANGELOG):
- `fairy/local_llm.py`: automatically keeps `mmproj` on system RAM (`--no-mmproj-offload`) when `model + mmproj > 80%` of NVIDIA VRAM and caps default context to `4096` when `model > 70%` of VRAM, preventing Vulkan OOM crashes when running 4B–7B vision models (`Qwen2.5-VL-7B-IQ3_XS`, `Gemma-4-E4B`) on 4 GB VRAM laptops.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_local_llm` — `13/13` passed (0.58s).
Not verified live: live `Qwen_Qwen2.5-VL-7B-Instruct-IQ3_XS` screenshot turn on RTX 3050 4 GB after restarting Fairy.
Next exact acceptance: restart Fairy via `Start Fairy.cmd` with `Qwen_Qwen2.5-VL-7B-Instruct-IQ3_XS` selected and run a screenshot-assisted screen-control command to confirm zero OOM `"ตอบไม่สำเร็จ"` errors.

## Universal Screen-Control Hardening (All Apps) & `control_bench` Fixes (2026-12-18)

Built (see CHANGELOG):
- `fairy/agent.py`: rejected typing into non-editable UI controls (`NON_EDITABLE_ROLES`) with `Closest elements:` text-box recovery hints, prevented `RISKY` false-positives on harmless `tab item`/`document`/`text` titles while keeping `SECRET` strict on all roles, and added a `0.35s` settle wait after live `open_app()` launches.
- `fairy/desktop_control.py`: routed multi-step `"เปิดโปรแกรม <app> เลือก/วาด/แก้..."` prompts to `Command("agent", ...)` instead of `Command("missing", ...)`.
- `fairy/control_bench.py` & `tools/train_cycle.py`: fixed transient UIA `COMError` in `windows()`, saved fast-path `basic` steps as verified playbooks, printed per-task live status, and tightened saturation & failure reporting.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_screen_control_stress`, `test_agent`, `test_agent_upgrades`, `test_desktop_control`, `test_desktop_session`, `test_uia`, `test_control_bench` — `158/158` passed.
Not verified live: live multi-app chat run (Paint drawing + Calculator → Notepad edit) after restarting Fairy.
Next exact acceptance: restart Fairy via `Start Fairy.cmd` and run `"เปิดโปรแกรม Paint เลือกสีน้ำเงินแล้ววาดรูปสี่เหลี่ยมตรงกลางหน้ากระดาษ"` and multi-app Notepad/Calculator edits.

## Loop-Until-Saturated Training Mode, Rate-Limit Cooldown & Skip-Trained (2026-12-17)

Built (see CHANGELOG):
- `fairy/control_bench.py` & `tools/train_cycle.py`: added `--until-saturated` (`--saturate`), `--skip-trained`, `--cooldown`, and `--max-rounds` (default `5`) so training automatically skips verified goals, rests between tasks, backs off on `provider:rate_limit`, and stops cleanly once all tasks pass or 2 consecutive rounds make no new progress.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_control_bench`, `test_train_cycle`, `test_desktop_trainer` — `58/58` passed (0.55s).
Not verified live: live `Train Fairy.cmd --saturate` run on an idle desktop.
Next exact acceptance: run `.\Train Fairy.cmd --saturate --cooldown 5` on an idle desktop to finish the remaining unverified tasks without hitting rate limits.

## Expanded 33-Task Multi-Platform, Paint Drawing & Full-Calculator Training Curriculum (2026-12-17)

Built (see CHANGELOG):
- `fairy/control_bench.py`: expanded from 14 → **33 tasks** across 4 levels (`basic`, `intermediate`, `complex`, `platforms`) and added `chrome` & `paint` UIA verification + `"Don't save"`/`"ไม่บันทึก"` cleanup — covering full Calculator (arithmetic, %, Scientific `2^10`, `sqrt`, history-to-Notepad), Paint drawing (rectangle, red circle, brush line), Google Chrome, YouTube, Facebook, Instagram, Spotify, Settings (`Display`, `Personalization`), and safe draft-only message composition.
- `fairy/storage.py`: increased `save_desktop_playbook` cap (`keep=1000`).
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_control_bench`, `test_train_cycle`, `test_desktop_trainer` — `55/55` passed (0.41s).
Not verified live: full 33-task `--level platforms --train` run against live Chrome/YouTube/Facebook/Instagram/Spotify/Paint windows.
Next exact acceptance: run `Train Fairy.cmd --level platforms` (or `Train Fairy.cmd` for all 33 tasks) on an idle desktop and inspect `desktop_trainer --stats`.

## One-Click Continuous Training Launcher & Free Colab QLoRA Notebook (2026-12-17)

Built (see CHANGELOG):
- `Train Fairy.cmd` & `tools/train_cycle.py`: 1-click runner that reads the user's configured `Profile` from `Storage`, enforces explicit cloud confirmation when online, runs `control_bench --level all --train`, prints `--stats`, and writes sanitized `desktop_sft.jsonl` under `%LOCALAPPDATA%/Fairy AI/exports/`.
- `tools/colab_qlora_trainer.ipynb`: free Google Colab T4 (16 GB VRAM) Unsloth QLoRA training & `.gguf` (`q4_k_m`) export notebook.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_train_cycle` (3/3 OK), `test_desktop_trainer` (17/17 OK), `test_control_bench` (35/35 OK) — `55/55` passed (0.38s).
Not verified live: full `Train Fairy.cmd` run on an idle desktop and Colab T4 QLoRA export.
Next exact acceptance: double-click `Train Fairy.cmd` on an idle desktop to collect verified playbooks and generate `exports/desktop_sft.jsonl`, then optionally run `tools/colab_qlora_trainer.ipynb` on Google Colab Free.

## Fix On-Screen YouTube Home/Ordinal Video Routing (2026-12-17)

Built (see CHANGELOG):
- `fairy/play_media.py`: stopped `wanted()` from hijacking on-screen/home-feed YouTube requests (e.g. `"เปิดคลิปวิดีโอหน้าแรกของ YouTube"`, `"เปิดคลิปแรกของ YouTube"`, `"กดเล่นคลิป..."`) as literal YouTube search queries, ensuring they route to `Command("agent", ...)` screen control instead of opening an unrelated search result tab.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_play_media`, `test_desktop_control`, `test_desktop_session`, `test_agent` — `88/88` tests passed (5.9s).
Not verified live: live YouTube home-page click via `Agent` after restarting Fairy.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, open YouTube home, and run `"เปิดคลิปวิดีโอหน้าแรกของ YouTube"` to verify Fairy enters screen control and clicks the first video on screen.

## Continuous Screen-Control Training System: Playbooks, 3-Tier Curriculum & SFT Export (2026-12-17)

Built (see CHANGELOG):
- `fairy/desktop_learning.py` (100% Qt-free): expanded `TASKS`, `TASK_HINTS`, and `EXAMPLES` with `"multi_app"` (evaluated first when cross-app transitions or 2+ apps appear), `"edit"`, `"media"`, and `"settings"`, preserving backward compatibility for `"search"`, `"text"`, `"navigate"`, and `"general"`.
- `fairy/desktop_trainer.py` (100% Qt-free): added frozen `PlaybookRecord`, multi-layer secret/PII scrubbing & rejection (`contains_secret`, `sanitize_text`), `infer_app_hint`, `build_playbook` (strips volatile pixel coordinates, drops failed/non-action steps, rejects any playbook touching passwords/tokens/risky targets), `retrieve_playbooks` + `format_playbook_guidance` (Thai/English overlap, app/family match, +25% verified bonus, compactness), atomic ChatML `export_sft_jsonl(..., verified_only=True)`, and CLI (`python -m fairy.desktop_trainer --stats` / `--export <path.jsonl>` / `--include-live`).
- `fairy/control_bench.py`: expanded benchmark to a 14-task 3-tier curriculum (`6 basic`, `4 intermediate`, `4 complex`, adding `settings` UIA window verification), added `--level`, repeatable `--task`, headless `--list`, and `--train` (`record_verified_runs` records verified playbooks strictly when UIA `checked is True`, never trusting model `"done"` alone).
- `fairy/storage.py`, `fairy/agent.py`, `fairy/worker.py`, `fairy/window.py`: added parameterized `desktop_playbooks` SQLite table (`save_desktop_playbook` casefolded upsert + auto-prune, `desktop_playbooks`, `delete_desktop_playbooks`, `clear_workroom`), wired `playbook_hint` once into `Agent.guidance` in `Agent.__init__` (keeping `system_prompt()` 100% immutable across turns for KV-Cache prefix reuse), timed `ChatWorker.desktop_elapsed`, and wired consent-gated playbook retrieval + live post-run playbook saving in `MainWindow`.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_desktop_trainer` (17/17 OK), `test_control_bench` (35/35 OK), `test_agent` (54/54 OK), `test_agent_upgrades` (5/5 OK), `test_uia` (19/19 OK), `test_desktop_control` (25/25 OK), `test_desktop_session` (3/3 OK), `test_screen_control_stress` (11/11 OK), `test_worker_signals` (2/2 OK) — 171/171 primary tests passed across 9 modules (9.8s, 0 skipped), plus `test_routines` + `test_wow_wiring` (9/9 OK), `test_backup` (4/4 OK), `python -m fairy.control_bench --list --level all` (14 tasks JSON OK), `python -m fairy.desktop_trainer --stats` / `--export` + temp `Storage` E2E loop OK, `py_compile` across 228 `fairy/` + 211 `tests/` files OK, and `strings.py` 1,279 keys with 0 parity errors.
Not verified live: live desktop execution of `--level all --train` against real Windows apps with a live local/cloud model and subsequent QLoRA fine-tuning run on exported ChatML JSONL.
Next exact acceptance: on an idle Windows desktop, run `.\.venv\Scripts\python.exe -m fairy.control_bench --provider <PROVIDER> --model <MODEL> --level all --train` (adding `--cloud` if online) followed by `.\.venv\Scripts\python.exe -m fairy.desktop_trainer --stats` and `--export playbooks.jsonl` to verify live UIA-checked playbook capture, few-shot reuse in Fairy chat, and clean SFT JSONL export.

## 1280px Vision Screenshot Compression & CDP Fast-Observe Wiring (2026-12-17)

Built (see CHANGELOG):
- `fairy/vision.py`: lowered `MAX_WIDTH` (`1920` → `1280`) and JPEG `QUALITY` (`72` → `64`), cutting image pixel count by ~56% and upload/token overhead while preserving the full 10-column pointing grid.
- `fairy/browser_cdp.py` & `fairy/agent.py`: added `cdp_snapshot()` (with 30s module-level miss backoff so non-CDP Chrome pays 0.00s after one 150ms probe) and wired it into `Agent.observe()` between UIA and Windows-MCP Snapshot for near-instant (`~0.04s`) DOM reading when Chrome/Edge runs with `--remote-debugging-port=9222`.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_browser_cdp` (12/12 OK), `test_screen_control_stress` (11/11 OK), `test_agent` (54/54 OK), `test_agent_upgrades`, `test_uia` (19/19 OK) — 5/5 modules passed (4.0s).
Not verified live: live vision turn latency drop on 1280px screenshots and live Chrome `--remote-debugging-port=9222` CDP observation.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, run a vision-assisted screen task on YouTube/Chrome, and verify lower model latency on screenshot turns.

## Full Top-5 Long-Function Refactor (`settings`, `window`, `island`, `agent`, `desktop_control`) (2026-12-17)

Built (see CHANGELOG):
- `fairy/settings.py`: split `Settings.__init__()` (663 → 154 lines) into `_build_core_sections()`, `_build_ui_sections()`, and `_build_companion_sections()`.
- `fairy/window.py`: extracted `_send_while_busy()` and `_try_local_command()` out of `MainWindow.send()` (506 → 408 lines).
- `fairy/island.py`: extracted `_build_details_panel()` (146 lines) out of `FairyIsland.__init__()` (353 → 208 lines).
- `fairy/agent.py`: split `Agent.run_step()` (250 → 77 lines) into `_step_open_app()`, `_step_click_or_hover()`, and `_step_type()`.
- `fairy/desktop_control.py`: extracted `_decode_screenshot()` out of `execute()`.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_layout_fit.SettingsTests` (4/4 OK), `test_agent` (54/54 OK), `test_agent_upgrades`, `test_screen_control_stress` (11/11 OK), `test_desktop_control`, `test_island_gap`, `test_island_pixels`, `test_island_play`, `test_island_quiet`, `test_island_confirm`, `test_worker_signals`.
Not verified live: full visual check after restarting Fairy.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, verify Settings, Island, and multi-step screen control work cleanly.

## Per-App UIA Cache, Click Snapshot Age & Idle Timer/Import Optimization (2026-12-17)

Built (see CHANGELOG):
- `fairy/uia.py`: added `_app_key(title)` so slow/heavy apps (e.g. `Google Chrome`, `Microsoft Edge`) are cached across tab-title changes, eliminating repeated `0.60s` UIA `TimeoutError`s every time a web page navigates.
- `fairy/agent.py`: raised `CLICK_SNAPSHOT_AGE` from `2.0s` → `6.0s` so normal 3–4s model replies do not trigger an extra redundant `~0.9s` `Windows-MCP Snapshot` right before clicking.
- `fairy/window.py` & `fairy/island.py`: removed eager `live_bridge` import from `window.py` startup, relaxed `takeover_timer` (`120ms` → `180ms`), `island.sleep_timer` (`2000ms` → `4000ms`), and `island.watch` (`1200ms` → `2000ms`) to cut idle background CPU wakeups by ~40%.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_screen_control_stress` (11/11 OK), `test_uia`, `test_agent` (54/54 OK), `test_island_gap`, `test_island_pixels`, `test_island_confirm`, `test_window_live`, `test_gemini_live` — 8/8 modules passed.
Not verified live: live multi-step Chrome/YouTube latency after restart.
Next exact acceptance: restart Fairy via `Start Fairy.cmd` and run `"เปิด YouTube แล้วค้นหา lo-fi hip hop จากนั้นกดเล่นคลิปวิดีโอแรก"` to confirm zero repeat UIA timeouts on tab changes and no redundant pre-click snapshot.

## Swarm Project-Wide Polish: Backup UI, Browser CDP, Island Inline Approve, `window_live` & Chat MCP Bridge (2026-12-17)

Built (4 parallel Swarm tracks + coordinator integration, see CHANGELOG):
- **Track 1 (`fairy/backup.py`, `fairy/window_tools.py`, `fairy/strings.py`, `docs/PROJECT_STATE_ARCHIVE.md`):** 1-click credential-free `.zip` backup (`sqlite3.Connection.backup()` + `manifest.json` + zip-slip validation) wired into `+` → `ขั้นสูง & ปลั๊กอิน ▸ สำรองข้อมูล (Backup .zip)…` and `Ctrl+K`; removed unused `fairy/audio_duck.py` and `tests/test_audio_duck.py`; archived 2,685 historical lines from `PROJECT_STATE.md`.
- **Track 2 (`fairy/browser_cdp.py`):** 100% Qt-free loopback-only (`127.0.0.1`) Chrome/Edge DevTools Protocol client (`discover_tabs`, `CDPClient.list_elements` with YouTube `a#video-title` & main-content prioritization, `click`, `type_text`, `navigate` with `public_url` validation, `scroll`, secret-field blocking).
- **Track 3 (`fairy/island.py`):** inline Approve/Deny confirmation bar (`ask_confirmation` / `clear_confirmation`, `✓ อนุมัติ` / `✕ ยกเลิก`, Escape-to-deny, idempotent resolution, zero impact on idle/collapsed geometry).
- **Track 4 (`fairy/window_live.py`, `fairy/window.py`):** extracted Gemini Live WebSocket controller out of `window.py` (-102 lines), routed Gemini Live confirmations through Dynamic Island inline approve bar when visible, and wired `wire_chat_mcp(window, worker)` into `MainWindow` so enabled external MCP servers work from chat with explicit user approval.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_backup` (4/4), `test_browser_cdp` (12/12), `test_island_confirm` (7/7), `test_window_live` (5/5), `test_gemini_live` (7/7), `test_screen_control_stress` (11/11), `test_island_gap`, `test_island_pixels`, `test_island_play`, `test_island_quiet`, `test_wow_wiring`, `test_worker_signals` — 12/12 modules passed; `strings.py` 1,279 keys, 0 parity errors.
Not verified live: live `.zip` backup export on user profile, live Chrome `--remote-debugging-port=9222` tab control, and live external MCP tool approval in chat.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, test `+` → `ขั้นสูง & ปลั๊กอิน ▸ สำรองข้อมูล (Backup .zip)…` (or `Ctrl+K`), verify inline Island Approve/Deny during Gemini Live confirmation, and test an enabled stdio MCP server from chat.

## 1-Click Backup/Export Engine, Unused Audio Ducking Cleanup & Docs Archive (2026-12-17)

Built:
- `fairy/backup.py` (100% Qt-free, Python 3.12+): added `export_backup()` (live `sqlite3.Connection.backup()` + `PRAGMA quick_check(1)` + atomic zip write with `fairy.sqlite3` and credential-free `manifest.json`), `inspect_backup()` (strict zip-slip/path-traversal/symlink/SQLite-magic/manifest validation), and `default_backup_name()`.
- `tests/test_backup.py`: added 4 regression tests covering live SQLite backup counts, credential-free manifest, zip-slip/symlink rejection, and corrupt/tampered archive rejection.
- Cleanup & archive: removed unused `fairy/audio_duck.py` and `tests/test_audio_duck.py`, and archived pre-`2026-12-16` entries from `PROJECT_STATE.md` (2,685 lines) into `docs/PROJECT_STATE_ARCHIVE.md`.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_backup` (4/4 OK, 0.4s), `test_voice` (OK, 3.1s) — 2/2 modules passed.
Next exact acceptance: wire `export_backup()` into Settings / Quick Tools UI when Track 2/UI integration lands, and export a live backup archive from a populated profile.

## Non-Mutating Snapshot Reuse, Transient Preempt Retry & Dynamic Island Speed Pill (2026-12-17)

Built (see CHANGELOG):
- `fairy/agent.py`:
  - Reused the cached screen observation `(snapshot, front, others, elements)` on non-mutating turns (`look`, `zoom`, invalid JSON, `done` verification retries, `stuck` pushbacks, repeat nudges) instead of re-calling `Windows-MCP Snapshot` (`~0.7s` saved per non-mutating turn), while always reading fresh live screen state after any actual input.
  - Added a 1-shot `0.35s` settle + status recheck retry inside `_mouse_mcp` for transient `CONTROL_PREEMPTED` / `waiting_for_idle` hiccups (never retrying on genuine human takeover).
- `fairy/island.py`:
  - Added a 1-click Speed pill (`⚡ ปกติ` / `⚡ เร็วสุด` / `🐢 ช้า`) right beside `pause` and `stop` on Dynamic Island during desktop control (wired to `window_tools.cycle_copilot_speed`), and extended the sleek 2px amber progress bar to render cleanly in both collapsed and expanded Island states.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_screen_control_stress` (11/11 OK), `test_agent` (54/54 OK), `test_island_gap`, `test_island_pixels`, `test_island_play`, `test_island_quiet`, `test_copilot`, `test_copilot_guide`, `test_worker_signals`.
Not verified live: live Island speed button click and 2px amber progress bar during a multi-step desktop run.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, start a multi-step screen-control task, hover/expand Dynamic Island to toggle `⚡ เร็วสุด` mid-run, and observe the 2px amber progress bar + faster non-mutating turns.

## Skydive-Speed Harness Upgrades: KV-Cache Prefix, Smart Routine Recall & Full Gemini Live Tool Bridge (2026-12-17)

Built (see CHANGELOG):
- `fairy/copilot_guide.py`, `fairy/agent.py`, `fairy/window.py`:
  - Synced `MouseTakeoverGuard` with every physical mouse-moving MCP call (`Click`, `Move`, `Drag`, `Type`, `Scroll`) via `desktop_mouse_busy` / `desktop_mouse_done` (`begin_fairy_action()` / `end_fairy_action()`), so slow AI clicks/typing (>0.55s) or OS mouse glides can NEVER trigger false-positive `"คุณขยับเมาส์เอง"` cancellations; re-anchors cleanly after the action finishes while still catching real human mouse movement immediately between steps.
- `fairy/agent.py`:
  - Kept the full `system_prompt()` (Rules + Goal + Guidance + Background) 100% immutable across turns so Ollama, llama.cpp, OpenAI, and Gemini reuse KV-Cache prefix prefill across multi-step runs, while compacting older screen turns and trimming `Other windows:` to 5 entries so small models stay fast and focused.
- `fairy/routines.py` & `fairy/window.py`:
  - Expanded `routines.keep()` & `routines.describe()` to support `open_url` (public `https://` only), single-control `click(name)`, and `scroll`.
  - Added `routines.match_saved(prompt, rows)` (Thai/English normalization + high-threshold fuzzy match) and wired it into `MainWindow` so repeating a saved desktop task naturally triggers the fast replay path (still guarded by `preview_plan` user confirmation).
- `fairy/gemini_live.py` & `fairy/live_bridge.py`:
  - Expanded the Gemini Live WebSocket tool declarations, strict validator, and MCP executor with `open_url` (public `https://` only), `open_app`, and `chain_actions` (1–3 validated safe UI sub-steps in a single WebSocket tool call), blocking dangerous hotkeys/schemes inside chains.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_screen_control_stress`, `test_gemini_live`, `test_routines`, `test_agent` (54/54 OK), `test_agent_upgrades`, `test_desktop_session`, `test_worker_signals` — 7/7 modules passed (7.3s).
Not verified live: live KV-Cache speedup measurement on local Ollama/LM Studio and live `chain_actions` / `open_app` / `open_url` over Gemini Live WebSocket.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, save a desktop routine (`"บันทึกขั้นตอนชื่อ ..."`), repeat it naturally to verify fast replay confirmation, and test Gemini Live WebSocket with `"เปิด YouTube แล้วค้นหาเพลงชิล ๆ"`.

## Deep Screen-Control Stability & Continuity Audit + Fixes (2026-12-17)

Built (see CHANGELOG):
- `fairy/copilot_guide.py`, `fairy/agent.py`, `fairy/window.py`: fixed the #1 cause of screen-control runs abruptly cancelling after step 1 — `MouseTakeoverGuard` previously compared the stationary physical OS cursor against Fairy's requested target `(x, y)`, so any UIA-only click/type (`try_internal` without moving the physical mouse) or >180 ms Windows-MCP click immediately false-triggered mouse takeover and called `stop_response()`. Rebuilt `MouseTakeoverGuard` around a resting physical cursor anchor (`SETTLE_SECONDS = 0.65`, `DEFAULT_THRESHOLD_PX = 75`) and separated UIA-only `"uia_click"` events from physical mouse moves so stationary mice never false-trigger while real human mouse movement still hands control back immediately.
- `fairy/uia.py`: fixed `UIA scan failed: TimeoutError` repeating on every step without caching — `Internal.snapshot()` now checks/populates `self._slow[title]` (via fast Win32 `GetForegroundWindow` / `GetWindowTextW`) on outer `asyncio.timeout` or COM failures so slow Chrome/Electron/game windows skip UIA in 0.00 s after the first timeout.
- `fairy/copilot_guide.py`, `fairy/agent.py`, `fairy/window.py`:
  - Synced `MouseTakeoverGuard` with every physical mouse-moving MCP call (`Click`, `Move`, `Drag`, `Type`, `Scroll`) via `desktop_mouse_busy` / `desktop_mouse_done` (`begin_fairy_action()` / `end_fairy_action()`), so slow AI clicks/typing (>0.55s) or OS mouse glides can NEVER trigger false-positive `"คุณขยับเมาส์เอง"` cancellations; re-anchors cleanly after the action finishes while still catching real human mouse movement immediately between steps.
- `fairy/agent.py`:
  - Fixed YouTube/web ordinal clicks ("กดเล่นคลิปวิดีโอแรก") accidentally clicking left-sidebar channels or top navigation bars: `screen_state()` now reserves 3/4 of the remaining `MAX_ELEMENTS` budget for main-viewport elements (`x >= 240, y >= 150`, sorted top-to-bottom / longer titles first), `look_at_screen()` automatically attaches a screenshot on visual/ordinal goals even in Fast mode, and `SYSTEM` explicitly instructs picking main-content video cards over sidebar/channel links.
  - Fixed 20-second `open_app` stalls/crashes on already-open apps (e.g. HoYoPlay): `run_step` now checks `front` and `self.last_others` first (returning immediately if already focused or calling `App(mode="switch")` if open in background), and turns `desktop_launch_unverified` / `desktop_launch_failed` into recoverable tool messages instead of crashing the Agent loop.
  - Fixed `self.shot_bytes` storage so the Windows OCR fallback (`ocr_elements.scan_png_elements`) actually runs when `< 3` interactive UIA controls are found on custom-rendered/canvas apps.
- `fairy/desktop_session.py`: broadened Thai follow-up recognition (`_EDIT_TH`) to catch natural edit/click follow-ups like `"เปลี่ยนข้างหลังที่เขียนว่า 2026 เป็น 2027"` and `"กด Start Game ปุ่มสีเหลือง"` while active.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_screen_control_stress`, `test_uia`, `test_agent`, `test_agent_upgrades`, `test_desktop_session`, `test_copilot`, `test_copilot_guide`, `test_worker_signals` — 8/8 modules passed (12s).
Not verified live: live multi-step execution on Chrome, Notepad, and HoYoPlay after restarting Fairy.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, run a multi-step command in Notepad/Chrome/HoYoPlay (e.g., type text → `"เปลี่ยนข้างหลังที่เขียนว่า ... เป็น ..."` or `"กด Start Game ปุ่มสีเหลือง"`), and verify continuous execution without false mouse-takeover cancellations or 20-second stalls.

## App-Agnostic Continuous Desktop Control & Natural Follow-Up Routing (2026-12-17)

Built (see CHANGELOG):
- `fairy/desktop_session.py` (100% Qt-free):
  - `DesktopSession(ttl_seconds=300.0)` + `foreground_window_title()`: automatically captures the active Windows foreground app title via `GetForegroundWindow` / `GetWindowTextW` (ignoring Fairy itself) and maintains 5-minute task continuity across turns.
  - `is_desktop_followup()` & `followup_command()`: stress-tested across 8+ app categories (Browsers/YouTube, Notepad/Word/Docs, Excel/Sheets, Spotify/VLC, File Explorer, Dialogs/Settings/Forms, Chat app navigation, English cross-app) — covering ordinal selection, clipboard (`ก๊อปปี้`, `วาง`, `เลือกทั้งหมดแล้วลบ`, `ย้อนกลับการแก้`), form fills/toggles (`กรอก 500 ลงช่องนี้`, `ติ๊กถูกช่องนี้`, `เปิดสวิตช์อันนี้`), tab/folder actions (`ปิดแท็บนี้`, `รีเฟรชหน้านี้`, `สร้างโฟลเดอร์ใหม่`), and media controls (`เพลงถัดไป`, `ปิดเสียง`), while explicitly blocking risky actions (`ลบไฟล์ถาวร`, `ส่งข้อความ`, `โอนเงิน`, `ชำระเงิน`).
- `fairy/window.py`: wired `self.desktop_session` into `MainWindow.send()` and `finalize()`.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `tests.test_desktop_session` (56/56 cross-app positive cases + 9/9 negative/safety cases OK), `test_agent` (54/54 OK), `test_agent_upgrades` (5/5 OK), `test_copilot_guide`, `test_worker_signals` — 5/5 modules passed (6s).
Not verified live: live multi-turn follow-up commands across Chrome, Excel, Word, Spotify, and File Explorer.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, test natural follow-ups across any open app (`"ลองเปิดอันที่ 2 ดูหน่อย"`, `"ก๊อปปี้ตรงนี้หน่อย"`, `"ติ๊กถูกช่องนี้"`, `"เพลงถัดไป"`), and confirm seamless continuation on the foreground window.

## Fixed Audio Ducking Volume Restore after Speaking (2026-12-17)

Built (see CHANGELOG):
- `fairy/voice_ui.py`: fixed volume staying ducked for 60 s after speaking when continuous follow-up (`voice_follow == "1"`) was active — now ducks only during active wake/speech (`wake`, `begin`, `barge_in`, `speaking`), restores **immediately** on `final` and `"review"` (as well as `"armed"`/`"paused"`/`"off"`/`stop()`), and adds a `duck_timer` safety auto-restore so apps never stay stuck quiet if no speech follows a wake call.
- `fairy/audio_duck.py`: kept the highest original session volume per PID so browsers with multiple audio sessions restore cleanly.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_audio_duck`, `test_duplex`, `test_voice`, `test_copilot` — 4/4 modules passed (16s).
Not verified live: real YouTube/Spotify playback volume immediately returning to 100% after finishing a spoken sentence.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, play YouTube/Spotify, speak to Fairy, and verify music volume restores immediately once you finish speaking.

## In-chat Flowchart + Visual Plan Table triggers & Quick Tools shortcut (2026-12-17)

Built (see CHANGELOG):
- `fairy/persona.py`: expanded `DRAWING_WORDS` & `FLOW_WORDS` with Thai/English planning terms (`แผนงาน`, `แผนตาราง`, `ตารางแผน`, `โรดแมป`, `ไทม์ไลน์`, `โครงสร้าง`, `ผังความคิด`, `roadmap`, `timeline`, `workflow`, `mindmap`, `plan table`), added `PLAN_TABLE_WORDS` + `FLOW_AND_TABLE_HINT` (guides the model to output BOTH a visual ` ```flow ` diagram and a concise Markdown plan table), and added a multi-branch decision example to `DRAWINGS`.
- `fairy/strings.py` & `fairy/window_tools.py`: added `วาดผังงาน / แผนตาราง (Flowchart)` (`tool_flowchart`) to `+` → `สร้างงาน & ช่วยทำ ▸` and `Ctrl+K` Command Palette.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `tests.test_persona_flow`, `test_charts`, `test_wow_wiring`, `test_ux_polish` — 4/4 modules passed.
Not verified live: live multi-branch Flowchart + Markdown table rendering in chat with a local 4B model.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, click `+` → `สร้างงาน & ช่วยทำ ▸ วาดผังงาน / แผนตาราง (Flowchart)` (or ask `"ออกแบบแผนตารางงานโปรเจกต์ 4 สัปดาห์"`), and confirm Fairy renders both a visual Flowchart and a clean plan table in chat.

## Safe 3-Step Action Chaining & Speed-Coupled 2 FPS Gemini Live Boost (2026-12-17)

Built (see CHANGELOG):
- `fairy/copilot_guide.py`, `fairy/agent.py`, `fairy/window.py`:
  - Synced `MouseTakeoverGuard` with every physical mouse-moving MCP call (`Click`, `Move`, `Drag`, `Type`, `Scroll`) via `desktop_mouse_busy` / `desktop_mouse_done` (`begin_fairy_action()` / `end_fairy_action()`), so slow AI clicks/typing (>0.55s) or OS mouse glides can NEVER trigger false-positive `"คุณขยับเมาส์เอง"` cancellations; re-anchors cleanly after the action finishes while still catching real human mouse movement immediately between steps.
- `fairy/agent.py`: added `{"do":"chain","sequence":[...]}` (`MAX_CHAIN = 3`, `SAFE_CHAIN_ACTIONS = {"click", "type", "key", "scroll", "wait"}`) so models can execute 2–3 predictable steps (e.g. `ctrl+l` → `type` + `enter`) in a single turn with a `0.12 * pace` settle gap, stopping immediately on any failure/rejection while preserving all `RISKY`/`SECRET`/`BLOCKED_KEYS` checks.
- `fairy/live_bridge.py` & `fairy/window.py`: added dynamic `fps_fn` (`_gemini_live_fps`) to `GeminiLiveWorker` so Gemini Live runs at `1.0 FPS` in Normal/Slow mode (saving API quota) and automatically boosts to `2.0 FPS` when Co-Pilot Speed is set to `เร็วสุด` (`fast`) — including mid-session when saying `"เร่งหน่อย"`.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_agent_upgrades` (5/5 OK), `test_agent` (54/54 OK), `test_gemini_live` (7/7 OK), `test_copilot_guide` (8/8 OK), `test_worker_signals` — 5/5 modules passed (9s).
Not verified live: live multi-step chained execution on a physical Windows desktop and 2 FPS Gemini Live boost over WebSocket.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, switch Co-Pilot Speed to `เร็วสุด`, run a search/form task to verify 2–3 steps chaining in one turn, and test Gemini Live speed switching (`ปกติ` 1 FPS vs `เร็วสุด` 2 FPS).

## Unified Dynamic Island live voice & Co-Pilot status (zero overlay overlap) (2026-12-17)

Built (see CHANGELOG):
- `fairy/copilot_overlay.py`: removed the duplicate top-center floating HUD pill so `CopilotOverlay` renders ONLY on-screen target rings/boxes/arrows/callout badges at target coordinates and never overlaps Fairy Island.
- `fairy/island.py` & `fairy/window.py`: unified all live mid-task voice & screen-control cues directly inside **Fairy Island** (`set_live_voice()`, `clear_live_voice()`, emerald green `#34D399` live equalizer bars + emerald green rim when actively listening/hearing speech, warm amber `#F59E0B` rim when controlling the screen, live `"🎤 กำลังฟังคุณพูด…"` / `"ได้ยินว่า: ..."` / `"✓ ..."` status with automatic pill expansion and 2.4 s auto-clear).
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_copilot` (8/8 OK), `test_copilot_guide`, `test_island_gap`, `test_island_pixels`, `test_island_play`, `test_island_quiet` — 6/6 modules passed (34s).
Not verified live: visual appearance on a live Windows desktop while speaking mid-task during screen control.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, activate `ผู้ช่วยสด`, run a screen-control task, and confirm Fairy Island glows amber with no overlapping second pill below it — then speak mid-task to see Fairy Island flip emerald green with animated green sound bars and `"ได้ยินว่า: ..."` right inside the Island.

## Faster UIA scanning & smart screenshot skipping in Fast mode (2026-12-17)

Built (see CHANGELOG):
- `fairy/uia.py`: tightened UIA scan caps (`SCAN_SECONDS` 1.5 → 0.6 s, `SCAN_BUDGET` 0.8 → 0.42 s, `SCAN_ELEMENTS` 60 → 45, max walk depth 25 → 14) so large Chrome/YouTube/Electron trees fail fast instead of stalling for 1.5 s before falling back to Windows-MCP Snapshot.
- `fairy/copilot_guide.py`, `fairy/agent.py`, `fairy/window.py`:
  - Synced `MouseTakeoverGuard` with every physical mouse-moving MCP call (`Click`, `Move`, `Drag`, `Type`, `Scroll`) via `desktop_mouse_busy` / `desktop_mouse_done` (`begin_fairy_action()` / `end_fairy_action()`), so slow AI clicks/typing (>0.55s) or OS mouse glides can NEVER trigger false-positive `"คุณขยับเมาส์เอง"` cancellations; re-anchors cleanly after the action finishes while still catching real human mouse movement immediately between steps.
- `fairy/agent.py`: in Fast Co-Pilot mode (`pace <= 0.5`), `look_at_screen()` skips redundant auto-screenshots whenever at least 1 clickable control is already found (only attaching a screenshot when the model explicitly requests `look`/`zoom` or `count == 0`), keeping model turn latency at ~0.9–1.2 s instead of 3.3–4.0 s.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_uia`, `test_agent`, `test_agent_upgrades` (4/4 OK), `test_copilot_guide` — 4/4 modules passed.
Not verified live: live `windows-control.log` step timing comparison on Chrome/YouTube after restarting Fairy.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, switch Co-Pilot Speed to `เร็วสุด` (or say `"เร่งหน่อย"`), run a multi-step Chrome/YouTube task, and confirm lower screen-read and per-step latency.

## Automatic per-app audio ducking during voice conversations (2026-12-17)

Built (see CHANGELOG):
- `fairy/audio_duck.py` (100% Qt-free): added `AudioDucker` using Windows Core Audio (`pycaw` `ISimpleAudioVolume`) to lower all other active Windows apps to 20% volume while Fairy is listening/transcribing/speaking (skipping Fairy's own PID, child `voice_worker` PID, and muted apps), with idempotent `duck()`/`restore()`, exact original volume restoration, and an `atexit` safety net.
- `fairy/voice_ui.py` & `fairy/strings.py`: wired `_sync_ducking()` into `Voice.set_state()` and `ducker.restore()` into `Voice.stop()`, plus added the `ลดเสียงโปรแกรมอื่นอัตโนมัติเวลาเรียกและคุยกับ Fairy` (`voice_duck`, default ON `"1"`) toggle in Voice Options.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `tests.test_audio_duck` (2/2 OK), `test_duplex`, `test_voice`, `test_copilot`, `test_worker_signals` — 5/5 modules passed (17s).
Not verified live: real YouTube/Spotify playback volume ducking and restoration on physical speakers when calling `"แฟรี่"`.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, play YouTube or Spotify, say `"แฟรี่"` to verify the music automatically lowers to 20% while talking and restores back to full volume once Fairy returns to standby.

## Fairy Island clear Listening vs. Screen-Control visual cues (2026-12-17)

Built (see CHANGELOG):
- `fairy/island.py`:
  - Distinct high-contrast rim aura colors in `aura_for()`: bright emerald green (`#34D399`) whenever Fairy is actively listening/transcribing, and bright amber (`#F59E0B`) whenever Fairy is controlling the screen (`desktop_*` or `worker.desktop`).
  - Allowed live mic equalizer bars in `ActivityDots.paintEvent()` to stay visible while `voice.state == "listening"` even during an active desktop-control worker so the user sees live voice input mid-task.
  - Updated `Island.sync()` status text to explicitly label screen control (`คุมจอ · ...` / `Control · ...`) and append `· 🎤 ฟังอยู่` (`· 🎤 Listening`) whenever the microphone is listening simultaneously.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `test_island_gap`, `test_island_music`, `test_island_pixels`, `test_island_play`, `test_island_quiet`, `test_copilot` — 6/6 modules passed (40s).
Not verified live: visual contrast of emerald green vs. amber rim on a live Windows desktop wallpaper.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, activate `ผู้ช่วยสด`, and verify Fairy Island glows emerald green with live equalizer bars when listening, glows amber with `คุมจอ · ... · 🎤 ฟังอยู่` while controlling the screen, and flips green the instant you speak to interrupt.

## Faster Screen-Control Steps & Floating Co-Pilot Live Mic/Voice HUD (2026-12-17)

Built (see CHANGELOG):
- **Faster per-step screen control** (`fairy/providers.py`, `fairy/agent.py`):
  - Added `"desktop"` to `QUICK_KINDS`, disabled hidden `<think>` chains on `Provider.FAIRY` (`chat_template_kwargs: {"enable_thinking": False}`) and set `effort = "none"` during `Agent.request()` turns (restored in `finally:`) so Qwen3/reasoning models stop wasting 5–15 s thinking on every single click.
  - Lowered `SETTLE` from `1.5` s → `0.85` s and `MAX_ELEMENTS` from `50` → `36` (28% fewer prompt tokens per turn while keeping top goal-ranked `★` controls).
- **Clear Floating Co-Pilot Status + Live Mic/Heard HUD** (`fairy/copilot_overlay.py`, `fairy/voice_ui.py`, `fairy/window.py`):
  - Added a click-through top-center frosted HUD pill (`set_hud`, `clear_hud`, `_paint_hud`) to `CopilotOverlay` showing the live step status alongside a green/cyan glowing mic indicator, 5 animated live audio-level bars, and live heard text (`กำลังฟังคุณพูด…`, `ได้ยินว่า: ...`, `✓ ...`).
  - Fixed `Voice.handle_event()` silently dropping `begin`, `partial`, and `level` events while a worker was busy — now forwards them live to `MainWindow.update_copilot_mic()` so the user sees immediately when Fairy hears their mid-task interruption.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `tests.test_copilot` (8/8 OK), `test_copilot_guide`, `test_agent`, `test_agent_upgrades`, `test_duplex`, `test_providers`, `test_worker_signals` — 7/7 modules passed (19s).
Not verified live: live per-step timing on Qwen3-4B / LM Studio and visual placement of the top-center HUD pill below Fairy Island on a physical display.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, turn on `ผู้ช่วยสด`, run a multi-step screen task, observe faster step transitions and the floating top-center HUD pill, then speak mid-task to confirm the 5 green audio bars and `"ได้ยินว่า: ..."` text appear live on screen.

## Smart Local Audio File Summarizer (MP3 / WAV / M4A / OGG / FLAC / WEBM) (2026-12-17)

Built (see CHANGELOG):
- `fairy/audio_summary.py` (100% Qt-free):
  - `decode_audio_to_pcm16k(path)`: decodes `.wav`, `.mp3`, `.m4a`, `.ogg`, `.flac`, `.webm`, `.aac`, `.wma`, `.opus` locally via stdlib `wave` (fast-path), PyAV (`av`), or `ffmpeg` fallback (capped at 60 min).
  - `split_pcm_chunks(pcm, target_s=28.0)`: splits long recordings at quiet RMS valleys so words are never clipped mid-syllable.
  - `transcribe_pcm()` + `format_transcript_document()` + `read_audio_for_document()`: transcribes locally with Qwen3-ASR (`LocalASR`) first, falling back to `faster-whisper`, outputting clean `[MM:SS]` timestamped transcripts with structured easy-to-understand summary instructions (TL;DR, key points with timestamps, action items, plain-language explanations).
- `fairy/attachments.py`, `fairy/documents.py`, `fairy/drop_magic.py`, `fairy/window_tools.py`, `fairy/strings.py`, `fairy/features.py`:
  - Added `"audio"` as a first-class deferred attachment kind (`AUDIO_SUFFIXES`), integrated into `documents.read_pieces()` for multi-chunk LLM summarization.
  - Added `"audio"` Drop-to-Island Magic chips (`สรุปให้เข้าใจง่าย`, `สรุปประชุม + สิ่งที่ต้องทำ`, `ถอดเสียงละเอียดพร้อมเวลา`).
  - Added `สรุปไฟล์เสียง (MP3 / WAV / M4A)` (`pick_audio_to_summarize`) to `+` → `สร้างงาน & ช่วยทำ ▸` and `Ctrl+K` Command Palette.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `tests.test_audio_summary` (4/4 OK) + `test_drop_magic`, `test_attachments`, `test_documents`, `test_features`, `test_wow_wiring` — 6/6 modules passed.
Not verified live: end-to-end transcription & summarization of a real multi-minute Thai `.mp3`/`.m4a` recording with Qwen3-ASR + local LLM.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, drag any `.mp3`/`.wav`/`.m4a` recording onto chat (or click `+` → `สร้างงาน & ช่วยทำ ▸ สรุปไฟล์เสียง`), click **`สรุปให้เข้าใจง่าย`**, and verify the structured Thai summary with `[MM:SS]` timestamps.

## Skydive-Style Complete Upgrade: Overlay Box/Arrow (`0–1000`), Double-Esc Kill-Switch, 720p Screen-Change Streamer & Gemini Multimodal Live API + Live Audio + Confirmation Gate (2026-12-17)

Built (see CHANGELOG):
- `fairy/copilot_overlay.py`: extended `Callout` with `shape` (`"ring"` | `"box"` | `"arrow"`), `width`/`height`, and optional `from_x`/`from_y` custom A→B arrow geometry (`atan2` rotated arrowhead), plus `norm_to_screen()` and `norm_callout()` (`0..1000` clamping).
- `fairy/copilot_guide.py`: added Qt-free `DoubleEscDetector(window_s=1.0)` for emergency double-Esc kill-switch.
- `fairy/live_stream.py` (100% Qt-free): added 720p Pillow JPEG `ScreenChangeStreamer` with `32x18` grayscale thumbnail diff (`change_threshold=0.015`, `heartbeat_s=8.0`) so frames are only sent when the screen changes.
- `fairy/live_audio.py` (100% Qt-free): added `LiveAudioIO` bidirectional `sounddevice` PCM streamer (`16 kHz` mono int16 mic input + `24 kHz` mono int16 speaker output + instant `flush_output()` on barge-in `interrupted`).
- `fairy/gemini_live.py` (100% Qt-free): added `GeminiLiveClient` WebSocket client (`x-goog-api-key` header only, user-configured model name — no hardcoded IDs) with 8 validated tools (`draw_overlay` with `from_x`/`from_y`, `clear_overlay`, `click_screen`, `drag_screen`, `type_text`, `press_hotkey`, `scroll_screen`, `request_confirmation`), strict `validate_tool_call()`, and `parse_server_message()`.
- `fairy/live_bridge.py`, `fairy/window.py`, `fairy/window_tools.py`, `fairy/strings.py`: wired `GeminiLiveWorker` with bidirectional `LiveAudioIO`, fail-closed `request_confirmation` modal Approve/Deny gate (`confirm_requested` bound slot), `drag_screen`, custom A→B arrow draw, Double-Esc `_emergency_stop_all()`, and explicit cloud consent before connecting.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `tests.test_gemini_live` (7/7 OK), `test_copilot_guide` (8/8 OK), `test_copilot`, `test_worker_signals` — 4/4 modules passed (12s).
Not verified live: live WebSocket audio + video session to `generativelanguage.googleapis.com` with a real user Gemini API key and microphone/speaker.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, configure Google Gemini API key + live model in Settings, launch `Gemini Live สด` from `+` → ตั้งค่าด่วน & ขั้นสูง or `Ctrl+K`, approve the cloud consent dialog, and test live voice + 720p screen streaming, `draw_overlay` A→B arrows, `request_confirmation` approval popup, and Double-Esc emergency stop.

## Screen-control upgrades 1–3: `submit=true`, bilingual `by_names()` & offline Windows OCR fallback (2026-12-17)

Built (see CHANGELOG):
- `fairy/copilot_guide.py`, `fairy/agent.py`, `fairy/window.py`:
  - Synced `MouseTakeoverGuard` with every physical mouse-moving MCP call (`Click`, `Move`, `Drag`, `Type`, `Scroll`) via `desktop_mouse_busy` / `desktop_mouse_done` (`begin_fairy_action()` / `end_fairy_action()`), so slow AI clicks/typing (>0.55s) or OS mouse glides can NEVER trigger false-positive `"คุณขยับเมาส์เอง"` cancellations; re-anchors cleanly after the action finishes while still catching real human mouse movement immediately between steps.
- `fairy/agent.py`:
  - Accepted `"submit": true` as an alias for `"enter": true` in `type` so models can type and submit in a single turn.
  - Upgraded `by_names()` with bilingual Thai↔English UI synonym fallback (`copilot_guide.UI_SYNONYMS`) when an exact match is missing (only accepting unambiguous single-element matches).
  - Wired automatic OCR fallback in `Agent.observe_ready()` when UIA/MCP finds fewer than 3 clickable controls and a screenshot is available.
- `fairy/ocr_elements.py` (100% Qt-free): offline Windows WinRT OCR decoder (`read_png_boxes()`, `scan_png_elements()`, `lines_to_elements()`) converting recognized screen text into deduplicated clickable `Element(cx, cy, "ocr", text)` items for canvas/Electron/custom-drawn apps.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `tests.test_agent_upgrades` (3/3 OK), `test_agent`, `test_copilot_guide`, `test_worker_signals` — 4/4 modules passed.
Not verified live: WinRT OCR clicking inside a real canvas/Electron app where UIA returns fewer than 3 controls.
Next exact acceptance: restart Fairy via `Start Fairy.cmd` and test Thai button clicks on English apps (`"คลิกปุ่มบันทึก"`, `"คลิกตั้งค่า"`) plus a canvas/Electron app to verify OCR fallback elements.

## Coding assistant upgrades: closest-block edit hints, instant syntax check & `/preview` Live Canvas (2026-12-17)

Built (see CHANGELOG):
- `fairy/code_tools.py` (Qt-free):
  - Added `closest_block_hint(flat, old)` so `Workspace.propose_edit()` returns a verbatim numbered, indented snippet of the closest matching block when `old` misses (helping small 2B–4B models recover on the next turn without losing indentation).
  - Added fast, safe in-process `syntax_check(path, text)` using `ast.parse` for `.py` and `json.loads` for `.json` (zero code execution, <5 ms).
- `fairy/coder.py`: runs `syntax_check(change.path, change.after)` immediately after `self.workspace.apply(change)` and surfaces any syntax error right in the tool observation so the model fixes it before running tests.
- `fairy/code_page.py`: added `/preview [file.html]` command (`preview_canvas()`) to preview any workspace `.html`/`.htm`/`.svg` file directly inside Fairy's sandboxed Live Canvas (`CanvasDialog`).
Controlled (`.venv`, PySide6 6.11.3, offscreen): `tests.test_code_upgrades` (3/3 OK), `test_coder` (39/39 OK), `test_code_tools`, `test_worker_signals` — 4/4 modules passed (plus 47/49 in `test_code_page`; the 2 errors are `FileNotFoundError: git` because `git` is not on PATH on this PC).
Not verified live: `/preview index.html` rendering a project HTML file in `CanvasDialog` on a physical display.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, open the Code page on a project folder, test `/preview` on an `.html`/`.svg` file, and run a small-model edit task to confirm instant syntax warnings and block hints.

## Local model auto-unload on model or provider switch (2026-12-17)

Built (see CHANGELOG):
- `fairy/window.py`: added `release_stale_local_model()` called from `load_preferences()` and `load_local_model()`. Whenever Fairy's built-in `llama-server.exe` is running and the user switches to a different local GGUF model or switches away to another provider (LM Studio, Ollama, OpenAI, Claude, Gemini, etc.), it immediately cancels any preload and calls `shared().close()` to release RAM/VRAM (while keeping the warm model untouched when staying on the same local model).
Controlled (`.venv`, PySide6 6.11.3, offscreen): `tests.test_local_unload` (3/3 OK), `test_local_llm`, `test_worker_signals` — 3/3 modules passed.
Not verified live: VRAM release observed in Windows Task Manager when switching from a running GGUF model to LM Studio / another GGUF model.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, load a local GGUF model, then switch to another model or provider in Settings and confirm `llama-server.exe` closes immediately in Task Manager.

## 1-Click Live Co-Pilot Session button (2026-12-17)

Built (see CHANGELOG):
- `fairy/window_tools.py`, `fairy/window.py`, `fairy/strings.py`:
  - Added `live_session_active()`, `sync_live_button()`, and `toggle_live_session()` so a single click turns ON the complete Skydive-style Live Co-Pilot bundle (`copilot_mode`, `voice_duplex`, `voice_tts`, `voice_follow`, `voice_auto` + hands-free mic) while snapshotting prior user preferences and restoring them cleanly when turned OFF (without silently changing `desktop_control` OS permissions).
  - Placed a compact checkable **`ผู้ช่วยสด`** (`Live Co-Pilot`) pill toggle right next to the microphone button under the composer (highlights with glowing accent border `● ผู้ช่วยสด` when active), and decluttered the `+` Quick Tools menu from 17 flat rows down to 6 clean rows (3 direct actions + 2 grouped submenus + `Ctrl+K`).
Controlled (`.venv`, PySide6 6.11.3, offscreen): `tests.test_copilot_guide` (8/8 OK), `test_copilot`, `test_ux_polish`, `test_wow_wiring`, `test_worker_signals`, `test_layout_fit` — 6/6 modules passed (47s).
Not verified live: clicking `ผู้ช่วยสด` on a live Windows display with real microphone hardware.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, click **`ผู้ช่วยสด`** next to the mic button to start the full Live Co-Pilot session in 1 click, test voice barge-in + on-screen guide + live `"เร่งหน่อย"` speed-up, then click **`● ผู้ช่วยสด`** again to confirm everything stops and previous preferences restore cleanly.

## Fairy Live Co-Pilot Phase 2: Guide-Only pointing, Mouse Takeover & Live Speed Control (2026-12-17)

Built (see CHANGELOG):
- `fairy/copilot_guide.py` (100% Qt-free):
  - `guide_target(prompt)`: detects Thai & English guide-only requests (`ปุ่มบันทึกอยู่ตรงไหน`, `ชี้ช่องค้นหาให้หน่อย`, `where is the save button`, `point to settings`, `highlight search box`) without matching click/launch commands.
  - `match_elements(target, elements, limit=3)`: ranks live UIA elements using bilingual Thai↔English UI synonyms and role hints (`button`, `edit`, `menu item`, `tab item`, `hyperlink`).
  - `scan_visible_elements()`: fast read-only UIA scan (0.8 s budget) of the top visible target window (skipping Fairy's own window so users can ask from Fairy chat about apps behind it) without moving or clicking the mouse.
  - `MouseTakeoverGuard` + `current_cursor_pos()`: detects intentional physical mouse movement (`>= 55 px` after a `0.18 s` settle window) via Windows `GetCursorPos` so Fairy hands control back immediately.
  - `SPEED_FACTORS` (`slow=1.6`, `normal=1.0`, `fast=0.35`), `speed_factor()`, and `speed_command()` detecting live mid-task speed phrases (`เร่งหน่อย`, `เร็วกว่านี้`, `ทำเร็ว ๆ`, `ช้าลงหน่อย`, `ความเร็วปกติ`, `speed up`, `slow down`).
- `fairy/agent.py`, `fairy/worker.py`, `fairy/window_tools.py`, `fairy/window.py`, `fairy/strings.py`, `fairy/features.py`:
  - Wired 0-model local `run_copilot_guide()` into `MainWindow.send()` and `model_free_prompt()` (draws glowing violet numbered `Callout` rings for 6 seconds and replies concisely without clicking).
  - Wired 120 ms `takeover_timer` during Co-Pilot desktop-control runs (`_check_mouse_takeover()` cancels active desktop worker, clears overlay, and notifies `"คุณขยับเมาส์เอง — Fairy หยุดและคืนการควบคุมให้แล้ว"`).
  - Wired live `pace` callable (`_copilot_pace`) into `Agent` (`observe_ready` & `glide`) and `ChatWorker` (`run_agent`), intercepted mid-task speed commands in `MainWindow.send()` without cancelling the active worker, and added `ความเร็ว Co-Pilot` (`ปกติ / เร็วสุด / ช้า`) to `+` Quick Tools and `Ctrl+K` Command Palette.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `tests.test_copilot_guide` (7/7 OK), `test_copilot`, `test_agent`, `test_features`, `test_duplex`, `test_context_anchor`, `test_worker_signals` — all passed.
Not verified live: real multi-monitor DPI alignment for guide-only violet rings, physical mouse takeover, and live `"เร่งหน่อย"` pacing during a live multi-step desktop-control run.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, test `"ปุ่มบันทึกอยู่ตรงไหน"` for violet guide-only callouts, run a multi-step Co-Pilot task and say/type `"เร่งหน่อย"` mid-task to verify live speed-up without restarting, and move the physical mouse to verify instant handback.

## Context retention & small-model understanding upgrades (2026-12-17)

Built (see CHANGELOG):
- `fairy/context_anchor.py` (100% Qt-free):
  - `compact_local_turn(role, content, kind)`: preserves bounded summaries (`<= 260` chars, tagged `[หน้าจอ]` / `[งาน]` / `[ไฟบ้าน]`) for local tool turns instead of skipping them from chat history.
  - `rolling_anchor(all_turns, kept_turns)`: automatically summarizes dropped earlier topics (opening goal + up to 2 most recent dropped user turns) whenever a long chat exceeds the history budget.
  - `followup_anchor(prompt, kept_turns)`: detects short Thai/English deictic follow-ups (`อันนั้น`, `ตรงนี้`, `ทำต่อ`, `แก้ให้หน่อย`, `fix it`, `that one`, `continue`) and pins the immediate previous user turn + reply excerpt right next to the model's prompt.
  - `history_budget(model_name, local)`: adapts history char budget (`6_500` for small local 0–4B/tiny/mini models, `10_000` for larger local models, `12_000` for cloud) so prompts do not overflow typical 4K–8K local context windows.
- `fairy/core.py` & `fairy/window.py`: added optional `max_chars=HISTORY_CHARS` parameter to `chat_context()` (backward-compatible) and wired all 4 helpers into `MainWindow.prepare_chat()`.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `tests.test_context_anchor` (6/6 OK) + `test_core`, `test_continuity`, `test_asking`, `test_worker_signals` — 5/5 modules passed.
Not verified live: real multi-turn Thai conversation with a 2B–4B LM Studio / Ollama model after 15+ turns.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, ask about the screen (`"ดูหน้าจอ"`) then immediately ask `"ตรงนั้นแก้ยังไง"`, and test a long 15+ turn chat on a small local model to verify it retains the opening topic.

## Full-Duplex Voice (instant barge-in + streaming TTS + live Co-Pilot voice steering) (2026-12-17)

Built (see CHANGELOG):
- `fairy/duplex.py` (100% Qt-free):
  - `BargeInDetector`: detects sustained human speech (`>= 4` consecutive voiced frames ~120 ms above `max(1350, ambient * 3.0)`) after a 0.35 s playback grace period, rejects low-frequency wind/rumble even on 30 ms frames via `is_low_freq_rumble()` + `mostly_rumble()`, and preserves onset PCM (`take_onset()`) so the first syllable of an interruption is never clipped.
  - `SentenceStream`: incrementally splits streaming Thai/English LLM deltas into clean speakable sentences while stripping Markdown, fenced code blocks, `<think>`/`<thought>` blocks, and `[[CONTROL:...]]`/`[[MCP:...]]` markers.
- `fairy/voice_worker.py`: added `duplex` option, live barge-in during `"speaking"` (immediately sets `interrupt`, clears `speech_queue`, transitions to `"listening"`, preloads onset PCM, emits `barge_in` + `begin`), and seamless `speak_chunk` / `stop_speaking` TTS queue commands.
- `fairy/voice_ui.py`, `fairy/window_tools.py`, `fairy/window.py`, `fairy/strings.py`: wired `stream_delta()` in `show_delta()` and `stop_speaking()` in `stop_response()`, routed spoken `final` events during active workers to Co-Pilot mid-task steering (`send(quick_prompt=value)`), kept mic listening during Co-Pilot tasks when Full-Duplex is enabled, and added the `คุยสดพูดแทรกทันที (Full-Duplex)` toggle to Voice Options, `+` Quick Tools, and `Ctrl+K` Command Palette.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `tests.test_duplex` (10/10 OK), `test_copilot`, `test_wow_wiring`, `test_ux_polish`, `test_worker_signals` (5/5 OK), plus `test_voice`, `test_voice_speed`, `test_busy_voice`, `test_wake_judge`, `test_wake_voice` (all OK).
Not verified live: real headphone vs. speaker barge-in threshold tuning and live TTS sentence-to-sentence cadence on physical audio hardware.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, enable `คุยสดพูดแทรกทันที (Full-Duplex)` from `+`, `Ctrl+K`, or Voice Options (with Wake Word enabled), ask a multi-sentence question to verify sentence-1 streaming TTS, interrupt mid-sentence without saying `"แฟรี่"`, and test voice steering during a Co-Pilot task (`"เปลี่ยนเป็นเปิด Notepad"`).

## Fairy Live Co-Pilot Phase 1.1: Audit, visual polish & steering hardening (2026-12-17)

Built (see CHANGELOG):
- `fairy/copilot_overlay.py`:
  - Added `CANCEL_ONLY_RE` and `strip_steer_prefix(text)` so redirect prefixes (`เปลี่ยนเป็น`, `เอาใหม่`, `switch to`, `instead`) are stripped before routing the new command, while cancel-only phrases (`ไม่ต้องแล้ว`, `ไม่ต้องแล้วครับ`, `never mind`, `cancel it`) return `""` to cancel cleanly without re-sending.
  - Upgraded `format_callout(kind, detail="", language="th", step=0)` to render concise step badges (`ขั้นที่ N · <detail>` / `Step N · <detail>`).
  - Fixed two visual rendering defects caught via offscreen `QImage` inspection: reset `painter.setBrush(Qt.BrushStyle.NoBrush)` before `painter.drawPath(path)` so callout pills render dark frosted instead of solid bright fill, and added Thai font fallbacks (`IBM Plex Sans Thai`, `Leelawadee UI`, `Segoe UI`, `Tahoma`).
  - Added smooth fade-in (140 ms) / fade-out (350 ms) opacity curve and `placed_badges` anti-overlap placement for multi-callout guides.
- `fairy/window.py`:
  - Wired `worker.progress` to bound slot `_on_copilot_progress(text, step, total)` and forced `worker.pointer = True` when Co-Pilot mode is ON so live step numbers/descriptions always appear on screen even if `ai_cursor` is off in Settings.
  - Updated `refresh_controls()` (`can_steer`) so the Send button stays enabled while busy when Co-Pilot mode is ON and the prompt is non-empty.
  - Wired `strip_steer_prefix()` into `send()` mid-task steering so cancel-only phrases cancel cleanly with `pending_steer = None`.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `tests.test_copilot` (7/7 OK), `test_features`, `test_wow_wiring`, `test_ux_polish`, `test_worker_signals`, `test_layout_fit` — 6/6 modules passed; offscreen visual render verified dark frosted pills, anti-overlap stacking, and viewport-edge clamping.
Not verified live: real multi-monitor 150% DPI callout alignment and live voice mid-task steering on physical display.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, enable `โหมดผู้ช่วยสด (Co-Pilot)` from `+` or `Ctrl+K`, run a multi-step screen task to inspect the dark frosted step badges live, click Send mid-task with `"เปลี่ยนเป็นเปิด Notepad"` to verify instant redirection, and test `"ไม่ต้องแล้ว"` to verify clean cancellation.

## Speech-to-text speed & Thai/English accuracy optimizations (2026-12-17)

Built (see CHANGELOG):
- `fairy/local_asr.py`: scaled Qwen3-ASR CPU threads via `asr_threads()` (4..8 physical cores instead of hardcoded 4), increased batch size `-b 512 -ub 512`, removed `BELOW_NORMAL_PRIORITY_CLASS`, enabled `"cache_prompt": True` so `VOCABULARY` KV state is reused across utterances, and expanded `VOCABULARY` with core Thai/English Fairy commands (`แฟรี่`, `Fairy`, `หยุด`, `พักก่อน`, `ทำต่อ`, `ถึงไหนแล้ว`, `สรุปวันนี้`, `วาดรูป`, `ทำสไลด์`, `YouTube`, `Spotify`, `Chrome`, `Notepad`, `MCP`, etc.).
- `fairy/voice_audio.py` & `fairy/voice_worker.py`: added `prepare_speech_pcm(pcm, ambient, pad_ms=140)` to trim excess leading/trailing silence and gently normalize quiet speech (without clipping short 1-word commands or amplifying pure room noise), wired into `Conversation.finish()`, and raised `part_at` from `2.0` to `2.6` s so short commands are not blocked behind a redundant partial decode.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `tests.test_voice_speed` (5/5 OK) + `test_voice`, `test_busy_voice`, `test_wake_judge`, `test_wake_voice`, `test_thai_speech` — 6/6 modules passed.
Not verified live: real microphone latency and Thai word-error-rate comparison on the user's voice.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, test short commands (`"หยุด"`, `"ถึงไหนแล้ว"`, `"เปิดยูทูป"`, `"สรุปวันนี้"`) on the real microphone and compare end-of-speech latency and Thai accuracy.

## Fairy Live Co-Pilot Phase 1: Skydive-style screen overlay & mid-task steering (2026-12-17)

Built (see CHANGELOG):
- `fairy/copilot_overlay.py`: click-through always-on-top `CopilotOverlay` drawing glowing target rings, connector beacons, and dark frosted Thai/English action badges (`show_action`, numbered `show_callouts`, auto-hide timer, `motion` toggle respected), plus Qt-free helpers (`Callout`, `is_steer_request`, `format_callout`).
- Mid-task steering (`fairy/window.py`): when Co-Pilot mode is enabled (`copilot_mode == "1"`) or the user sends an explicit redirect phrase (`เปลี่ยนเป็น...`, `เอาใหม่...`, `switch to...`, `instead...`), `MainWindow.send()` cancels the active worker, shows a switching notice, and runs the new prompt automatically in `finalize()` via `_run_pending_steer()`. Also wires `worker.cursor_event` to `_on_copilot_cursor` (bound QObject method) when Co-Pilot mode is on, and cleans up in `finalize()` / `closeEvent()`.
- Toggle & UI (`fairy/window_tools.py`, `fairy/strings.py`): opt-in `โหมดผู้ช่วยสด (Co-Pilot)` toggle in both the `+` Quick Tools menu and `Ctrl+K` Command Palette.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `tests.test_copilot` (4/4 OK), plus `test_features`, `test_wow_wiring`, `test_ux_polish`, `test_worker_signals`.
Not verified live: real multi-monitor 150% DPI callout alignment during a live desktop-control run, and live voice mid-task steering.
Next exact acceptance: launch Fairy via `Start Fairy.cmd`, enable `โหมดผู้ช่วยสด (Co-Pilot)` from `+` or `Ctrl+K`, run a multi-step screen task to see live action callout rings/badges on screen, and send `"เปลี่ยนเป็นเปิด Notepad"` mid-task to verify seamless redirection.

## Live feature self-awareness (2026-12-17)

Built (see CHANGELOG): `fairy/features.py` (Qt-free detector `asks_about_features`, live-status Markdown `guide_markdown(store, language)`, and on-demand `context_note` injected in `MainWindow.prepare_chat()` only when the user asks what Fairy can do), updated `desktop_control.model_capabilities()` with Fairy's full built-in assistant summary, updated `brevity.WANTS_MORE` so short-mode never truncates feature answers, guarded `research.decide()` so asking `"มีฟีเจอร์ใหม่ล่าสุดอะไรบ้าง"` never triggers a public web search, added local fallback in `MainWindow.send()` when no model is configured yet, and added `"ฟีเจอร์ทั้งหมดของ Fairy"` to the `+` Quick Tools menu and `Ctrl+K` Command Palette.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `tests.test_features` (6/6 OK) + `test_control_awareness`, `test_brevity`, `test_research`, `test_research_upgrades`, `test_wow_wiring`, `test_ux_polish`, `test_worker_signals` — 8/8 modules passed.
Not verified live: asking `"เธอมีฟีเจอร์อะไรบ้าง"` with a real 2B-4B local GGUF model to check phrasing and length.
Next exact acceptance: launch Fairy via `Start Fairy.cmd`, ask `"เธอมีฟีเจอร์อะไรบ้าง"` in chat/Island (both with a local model and via `+` → ฟีเจอร์ทั้งหมดของ Fairy), and confirm the answer lists all real features with accurate ON/OFF states.

## Fairy Live Canvas, Drop-to-Island Magic & Ctrl+K Command Palette (2026-12-16)

Built (see CHANGELOG):
- Fairy Live Canvas (`fairy/canvas.py`, `tests/test_canvas.py`):
  - Qt-free `Artifact(kind, title, code)`, `extract_artifact(text)` (extracts the last substantial `html`/`htm`/`svg` fenced code block `>= 20` non-whitespace chars and `<title>` with `"HTML Preview"`/`"SVG Preview"` defaults), and `build_document(artifact)` (dark-friendly HTML5 wrapper + strict `CSP_META`: `default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data:;` injected for fragments, full HTML, and SVG).
  - Sandboxed `CanvasDialog(parent, artifact)` with `SandboxPage` allowing only `data:` and `about:blank` (blocking external network & `file://` navigation, popups, JS dialogs), off-the-record `QWebEngineProfile` cancelling downloads and denying permissions, idempotent `shutdown()`, Thai/English Reload/Copy/Save `.html`/Close actions, and read-only `QPlainTextEdit` fallback when WebEngine is unavailable.
- Drop-to-Island Magic (`fairy/drop_magic.py`, `tests/test_drop_magic.py`):
  - 100% Qt-free `DropAction(label, prompt, glyph)`, `classify_files(paths)` (`"image"`/`"document"`/`"code"`/`"mixed"`), and `suggest_actions(paths, language="th")` returning 2–3 tailored Thai/English 1-click actions (`[]` when empty).
- Ctrl+K Command Palette (`fairy/palette.py`, `tests/test_palette.py`):
  - `PaletteItem(category, title, subtitle, glyph, handler, keywords="")`, pure Qt-free `filter_items(items, query)` (case-insensitive substring/token matching with prefix-first ranking), and modal `CommandPalette(parent, items)` (`minSize 520x420`, Up/Down navigation keeping focus in `search_input`, single-fire Enter/click execution, Esc reject, safe icon fallback).
- Wiring & strings (`fairy/window_tools.py`, `fairy/strings.py`, `fairy/window.py`, `tests/test_wow_wiring.py`):
  - Added Thai/English string keys `palette_open`, `palette_hint`, `canvas_open`, `canvas_none`, `tool_palette`, `tool_canvas`.
  - Extended `fairy/window_tools.py` with `build_palette_items` + `open_palette` (all sidebar routes, Quick Tools, top 15 recent chats), `latest_canvas_artifact` + `open_last_canvas`, `refresh_drop_suggestions` (prefill-only chips in `drop_magic_bar`, never auto-sends, hidden when cleared), and added Command Palette + Live Canvas entries to Quick Tools `+`.
  - Minimal `fairy/window.py` wiring (+14/-1 lines): `Ctrl+K` `QShortcut` -> `open_palette`, hidden `drop_magic_bar` under `attached_bar` refreshed in `refresh_attachments()`, and 1-line `open_palette`/`open_canvas` delegators.
Controlled (`.venv`, offscreen, `PYTHONPATH=tests`):
- `python tools/run_tests.py test_canvas test_drop_magic test_palette test_wow_wiring test_ux_polish test_layout_fit test_nav_order test_worker_signals`: **8/8 modules passed** (46s total: `test_canvas` 0.5s, `test_drop_magic` 0.1s, `test_palette` 0.5s, `test_wow_wiring` 4.2s, `test_ux_polish` 3.2s, `test_layout_fit` 31.4s, `test_nav_order` 4.2s, `test_worker_signals` 1.1s).
- String catalog parity check: 1,241 keys checked — 0 missing/empty `(th, en)` entries, 0 placeholder mismatches; Qt-free imports verified for `fairy.canvas` and `fairy.drop_magic`.
Not verified live: interactive rendering of a model-generated HTML/SVG widget in Live Canvas on a physical display, live `Ctrl+K` keyboard flow, or dragging real `.py`/`.pdf` files into the live window.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, press `Ctrl+K` to jump to pages/chats/tools, attach a `.py` or `.pdf` file to try the 1-click Drop Magic chips, and ask Fairy to generate a small HTML/SVG widget then open `+` -> Live Canvas.

## Unified tool router & chat MCP bridge (2026-12-16)

Built (see CHANGELOG):
- Unified tool routing & small-model intent classifier (`fairy/routing.py`, `tests/test_routing_unified.py`):
  - Added `"briefing"`, `"image"`, `"browse"`, and `"mcp"` to `KINDS` and `Route.explain()` with Thai labels (`"สรุปประจำวัน"`, `"วาดรูปด้วย AI"`, `"เบราว์เซอร์ของ Fairy"`, `"เครื่องมือ MCP ภายนอก"`).
  - Extended `Context` with backward-compatible defaults (`image_on=False`, `browser_on=False`, `mcp_servers=()`) and wired `briefing.wants_briefing`, gated `imagegen.image_goal`, gated `desktop_control.browse_goal`, and gated explicit MCP server matching (`_mcp_server()` with word-boundary checks) into `candidates()` while preserving existing precedence and `forced`/`attachments` guards.
  - Added pure small-model intent classification helpers: `available_tools(ctx)`, `intent_prompt(text, ctx, recent="")` (compact prompt listing only enabled tools + prompt-injection guard), `parse_intent(reply, allowed)` (strips closed & unclosed `<thought>`/`<think>` blocks, defaults safely to `"CHAT"`), and `async def classify_intent(provider, text, ctx, recent="")` (streams up to 80 chars via `aclosing`, returns `"CHAT"` on `FairyError`/`TimeoutError`/empty, preserves `asyncio.CancelledError`).
- Chat MCP bridge & `ChatWorker` wiring (`fairy/mcp_bridge.py`, `fairy/worker.py`, `tests/test_mcp_bridge.py`):
  - Added 100% Qt-free `fairy/mcp_bridge.py`: `MCP_MARK`/`MCP_PREFIX`, `parse_mcp_call()` (validates JSON dict args, defaults omitted args to `{}`), `capabilities_note()` (concise tool list + `[[MCP: server.tool {"key":"value"}]]` syntax + approval reminder), `execute_mcp_call()` (checks server existence & `enabled` before prompting, always gates on explicit `approve("mcp", f"{server}.{tool}", detail, True)`, executes via `mcp_client.run_tool(..., approved=True)` with untrusted output fencing), plus `followup_prompt()` and `format_failure()`.
  - Wired optional backward-compatible `mcp_registry=None, mcp_approve=None` into `ChatWorker.__init__` and mirrored `CONTROL_MARK` prefix hold-back in `ChatWorker.stream_answer` for `[[MCP:`, passing `allow_markers=False` on the follow-up stream to prevent recursion loops and emitting clear Thai notices on refusal/error.
Controlled (`.venv`, offscreen, `PYTHONPATH=tests`):
- `python tools/run_tests.py test_routing test_routing_unified test_mcp_client test_mcp_bridge test_tool_check test_briefing test_imagegen test_worker_signals`: 8/8 modules passed (`test_routing` 2.8s, `test_routing_unified` 0.5s, `test_mcp_client` 0.3s, `test_mcp_bridge` 0.7s, `test_tool_check` 3.2s, `test_briefing` 0.3s, `test_imagegen` 1.2s, `test_worker_signals` 1.2s); 27 new tests OK (21 in `test_routing_unified` + 6 in `test_mcp_bridge`), plus 16/16 existing `test_routing` OK.
- Qt-free check: `fairy.mcp_bridge` imports cleanly with `PySide6` absent.
Not verified live: `MainWindow.send` wiring `mcp_registry` + approval dialog into `ChatWorker`, or a real local model invoking a live external MCP server from chat.
Next exact acceptance: wire `MainWindow.send` to pass `mcp_registry` + approval dialog into `ChatWorker` and exercise a live local MCP server tool call from chat.

## Web-research upgrades: direct keyless APIs, safe redirects, snippet fallback, Thai tokenization & compact evidence (2026-12-16)

Built (see CHANGELOG):
- Direct keyless public API sources & Thai-aware tokenization (`fairy/research_direct.py`, `tests/test_research_direct.py`):
  - `thai_tokens(text)`: Windows ICU word segmentation via `fairy.thai_text` with compound-stem fallback, multi-syllable Thai filler stripping (preserving city names like `หาดใหญ่`), English technical/numeric token preservation (`rtx`, `5070`, `3.12`, `llama.cpp`), and filtering of empty/1-char noise.
  - `direct_sources(client, prompt)`: bounded HTTPS-only JSON fetches (`follow_redirects=False`, 5s timeout, byte limit, never raises or leaks raw error bodies) returning verified `Source` objects for Weather (Open-Meteo with Thai city map -> `date_kind="published"`), Exchange rates (Frankfurter with Thai currency map + ISO codes -> `date_kind="published"`), and PyPI/npm package versions (strict `^[A-Za-z0-9][A-Za-z0-9._-]{0,60}$` validation on input and response `name`, excluding `ollama`/`llama.cpp`/`python` -> `date_kind="release"`).
- Core research upgrades (`fairy/research.py`, `tests/test_research_upgrades.py`):
  - Safe redirect following in `read_public()`: keeps `follow_redirects=False` and manually follows up to `MAX_REDIRECTS = 2` hops while re-validating `public_url()`, DNS public IP pinning (`getaddrinfo` rejecting loopback/private/link-local/multicast/site-local), loop detection, and `robots.txt` on every hop.
  - Search snippet fallback: added `SearchHit(str)` retaining title/snippet metadata across Brave, Tavily, Serper, SearXNG, DuckDuckGo, and Bing (and snippet preservation in `keyless()`). When `len(sources) < target` after `open_pages()` (including 403/timeout), `fill_snippets()` fills remaining slots with `date_kind="snippet"` after `public_url()`, `answers()`, and domain/fingerprint dedup checks.
  - Thai-aware `query_words()` / `answers()`: delegates to `research_direct.thai_tokens` (with fallback to `thai_text.word_breaks`) and filters `STOP_WORDS` so unspaced Thai queries like `"ราคาทองคำแท่งวันนี้กี่บาท"` match pages cleanly.
  - Direct sources integration in `Research.run()`: calls `await optional(research_direct.direct_sources(client, prompt))` for instant verified answers without web scraping in non-deep modes, falling back cleanly on error.
  - Compact Markdown `evidence_prompt()`: replaced raw JSON dump with compact `[i] title (date, kind) | url\ntext` blocks (~30%+ smaller prompt overhead for 2B–4B local models) while preserving all untrusted-evidence fencing, source metadata, and citation/link prohibitions.
Controlled (`.venv`, offscreen, `PYTHONPATH=tests`, zero live network):
- `python tools/run_tests.py test_research test_research_direct test_research_upgrades test_search_channels test_search_depth test_search_question test_sources_inline test_worker_signals`: 8/8 modules passed (`test_research` 1.5s, `test_research_direct` 0.3s, `test_research_upgrades` 1.0s, `test_search_channels` 1.2s, `test_search_depth` 0.2s, `test_search_question` 1.9s, `test_sources_inline` 0.2s, `test_worker_signals` 1.2s).
- `python -m unittest -v tests.test_research_direct tests.test_research_upgrades`: 23/23 tests OK (13 direct + 10 upgrade tests).
Not verified live: real Open-Meteo, Frankfurter, PyPI/npm, DuckDuckGo/Bing HTML responses, or a real 2B–4B local model answering from compact Markdown evidence.
Next exact acceptance: run live Thai queries in Fairy (`"สภาพอากาศกรุงเทพวันนี้"`, `"100 เยน กี่บาท"`, `"PySide6-Essentials เวอร์ชันล่าสุด"`, and `"ราคาทองคำแท่งวันนี้กี่บาท"`) and verify instant direct API sources, Thai matching/snippet fallback, and grounded Thai answers.

## Screen-control upgrades for small local models, deterministic shortcut fast-paths & UIA `[control]` extras (2026-12-16)

Built (see CHANGELOG):
- Small-model agent upgrades (`fairy/agent.py`, `tests/test_agent_small_model.py`):
  - Smarter `parse_action()`: strips `<thought>...</thought>` / `<think>...</think>` blocks before JSON scanning, accepts `"action"`/`"tool"` aliases for `"do"`, coerces numeric string `"id"` and `"ids"` elements to ints (leaving booleans and non-numeric strings untouched), and resolves single-`"name"` `click`/`type` safely via `by_names()` + full `run_step()` safety gates (`RISKY`/`SECRET`, stale/repeat/tab checks) and readable `label()`.
  - Goal-aware element ranking & highlighting: `goal_tokens()` (Thai & English stopwords/prefix/suffix stripping) and `element_relevance()` prioritize matching controls when trimming to `MAX_ELEMENTS` in `screen_state()` and highlight them with `★` in `describe()`.
  - Compact text-only system prompt (`SYSTEM_TEXT_ONLY`): automatically selected via `Agent.system_prompt()` / `provider_sees()` when `not provider.sees()` (or `can_see is False` / `self.blind`), omitting vision-only actions/rules (`look`, `cell`, `zoom`, `"image":true`, `screenshot`) and adding 3 concise few-shot JSON examples (`open_app`, `click` by `id`, `type`+`enter`, `done`).
  - Smart recovery hints (`closest_elements()`): appends up to 3 closest safe elements (excluding `RISKY`/`SECRET` controls, preferring editable controls for `type`) when `click` or `type` fails on an unknown/ambiguous `id` or `name` or missing text target.
- Deterministic 0-model-call shortcut fast-paths (`fairy/desktop_control.py`, `tests/test_desktop_fastpath.py`): added 10 standalone Thai/English shortcuts (`ctrl+t`, `ctrl+w`, `f5`, `alt+left`, `alt+right`, `ctrl+c`, `ctrl+v`, `ctrl+z`, `win+down`, `win+up`) guarded against `QUESTION`, trailing `?`/`？`, and `MORE_STEPS`, while preserving `screen_control_on` permission gating and Windows-MCP takeover/pause checks.
- Direct UI Automation `[control]` extras installed into `.venv`: `uiautomation==2.0.29`, `pycaw==20260927`, `pywin32==312` (`comtypes==1.5.0`, `psutil==7.2.2`); verified `import uiautomation, pycaw, win32com` OK.
Controlled (`.venv`, offscreen, `PYTHONPATH=tests`):
- `python -m fairy.desktop_evals`: 8/8 scripted cases passed (`wrong_inputs: 0`, `repeated_inputs: 0`).
- `python tools/run_tests.py test_agent test_agent_small_model test_desktop_evals test_desktop_control test_desktop_fastpath test_uia test_sysfast test_beat test_routing test_guess test_tolerant`: 11/11 modules passed (16s total); plus `tests.test_agent_persistence`, `tests.test_asking`, `tests.test_continuity`, `tests.test_desktop_routes` all OK.
Not verified live: a real 2B-4B local GGUF model driving a multi-step desktop task, live shortcut fast-paths (`เปิดแท็บใหม่`, `รีเฟรช`), or direct UIA clicks against real Windows apps.
Next exact acceptance: launch Fairy with a real 2B-4B local model, run a multi-step desktop task (verify valid JSON on turn 1, `★` targeting, and self-correction), test `เปิดแท็บใหม่` and `รีเฟรช` 0-model-call fast-paths, and verify direct UIA clicks without moving the mouse.

## Option 2 + 3 milestone: General MCP, Daily Briefing, Code Page upgrades, PySide6-Addons & window_tools extraction (2026-12-16)

Built (see CHANGELOG):
- Core packaging (`pyproject.toml`, `THIRD_PARTY_NOTICES.md`): promoted `PySide6-Addons` into core dependencies so fresh installs via `Start Fairy.cmd` include `QtMultimedia` sound effects, quit firework, and QtWebEngine browser out of the box.
- Daily Briefing (`fairy/briefing.py`, `Storage.all_project_notes`): Qt-free local Markdown summary combining today's scheduled reminders/jobs, upcoming `inner.py` events (next 3 days), saved project notes, active goal/project/event memories, and yesterday/today diary entries. Triggered via `"สรุปวันนี้"` / `"daily briefing"` or Quick Tools `+` menu, with zero cloud calls.
- Code Page upgrades (`fairy/coder.py`, `fairy/code_page.py`): `/compact` slash command folds earlier session turns into one compact recap; `Ctrl+V` clipboard image paste attaches bounded JPEGs (up to 3) to the next coding turn; gated `web` search action reuses `research.Research` when online & consented and fences results as untrusted data.
- General MCP stdio support (`fairy/mcp_client.py`, `fairy/mcp_ui.py`): Qt-free JSON-RPC 2.0 stdio client and `mcp_servers.json` registry (opt-in per server, no `shell=True`, explicit approval gate before tool execution, timeout + clean subprocess termination, untrusted output fencing), plus `McpDialog` accessible from Quick Tools `+`.
- Refactor (`fairy/window_tools.py`): extracted Quick Tools menu, Daily Briefing runner, and MCP dialog wiring out of `fairy/window.py` (net reduction in `window.py`).
Controlled (`.venv`, PySide6 6.11.3, offscreen): `tests.test_code_v2`, `tests.test_briefing`, `tests.test_mcp_client`, `tests.test_worker_signals`, `tests.test_ux_polish` — 13/13 OK; `tests.test_coder` & `tests.test_code_extras` — 2/2 modules OK; string catalog check 1,235 entries, 0 missing keys.
Not verified live: a real third-party npm/python MCP server (tested against a controlled local Python stdio MCP server), pasting a real screenshot into Code Page with a vision model, or running `/compact` on a 20-turn live coding session.
Next exact acceptance: restart Fairy via `Start Fairy.cmd`, click `+` → "สรุปประจำวัน" and "จัดการ MCP Server ภายนอก…", add one local MCP server and press "ทดสอบ", then open Code Page, paste a screenshot with `Ctrl+V`, and run `/compact`.

## UX polish & startup fix: Quick Tools menu, Settings live search, distinct icons, optional QtMultimedia (2026-12-16)

Built (see CHANGELOG): `+` Quick Tools menu button in the chat composer (`fairy/window.py`), live search + scrollable left index (`INDEX_WIDTH = 254`) + distinct section icons in Settings (`fairy/settings.py`), 4 new vector icons in `fairy/icons.py` (`teach`, `cube`, `bench`, `wrench`) wired in `fairy/nav_order.py`, and guarded optional `PySide6.QtMultimedia.QSoundEffect` import in `fairy/effects.py` so a fresh `PySide6-Essentials` `.venv` starts cleanly without `PySide6-Addons`.
Controlled (`.venv`, PySide6 6.11.3, offscreen): `Start Fairy.cmd -Check` OK; `tools/run_tests.py` 11/11 modules pass (`test_ux_polish`, `test_nav_order`, `test_layout_fit`, `test_wheel_guard`, `test_titles`, `test_companion`, `test_holo_windows`, `test_ar_screen`, `test_worker_signals`, `test_imagegen`, `test_phone_server`); `tools/ui_snapshots.py --themes dark` generated 38 screenshots and `main-chat-dark-1366x768-1x.png` + `settings-provider-dark-1x.png` were visually inspected (caught and widened `INDEX_WIDTH` from 236 to 254 so `วาดรูป (AI สร้างภาพ)` clears the scrollbar).
Not verified: light theme snapshots, 150% DPI scaling live on physical screen, full `test_desktop` run.
Next exact acceptance: launch Fairy via `Start Fairy.cmd`, click `+` in the chat composer to try prefilling tools, open Settings and search `"วาดรูป"` / `"ไมค์"`, and inspect dark + light themes on the real screen.

## Audit bug fixes: worker-thread Qt signals, AR shutdown, imagegen and phone server (2026-12-16)

Fixed (see CHANGELOG): replaced 10 cross-thread `QThread` signal connections using bare `lambda` slots in `fairy/window.py` (voice window, deck, translation, AR, memory learning, folder index, chat auto-titling), `fairy/companion.py` and `fairy/camera/holo.py` with bound `QObject` methods so UI and SQLite run on the Qt main thread; guarded `holo_windows.LIVE` with `LIVE_LOCK`; widened `MainWindow.closeEvent` to wait for all `QThread` children (covering `ArWorker`); required HTTPS for remote endpoints and `trust_env=False` in `fairy/imagegen.py` and shielded ComfyUI `/interrupt` errors during cancellation; replaced `assert` in `fairy/phone_server.py` and returned 400 (not 413) for empty/odd uploads; fixed two broken escapes in `README.md`.
Controlled (system Python 3.12, no `.venv` / no `PySide6` installed in this checkout): `tests.test_imagegen`, `tests.test_phone_server`, `tests.test_phone_tls`, `tests.test_worker_signals` — 38/38 OK; AST syntax check clean on all modified modules.
Not verified: Qt GUI test modules (112 skipped without `.venv`/`PySide6`), `ruff` (not installed in system Python), live `test_desktop` crash re-check.
Next exact acceptance: create `.venv` via `Start Fairy.cmd -Check`, install `.[dev]`, run `ruff check` and `python tools/run_tests.py test_desktop test_titles test_memory test_companion test_holo_windows test_ar_screen` to confirm the Qt thread/shutdown fixes under real PySide6.

---

Older entries (before 2026-12-16) have been archived to [docs/PROJECT_STATE_ARCHIVE.md](docs/PROJECT_STATE_ARCHIVE.md).
