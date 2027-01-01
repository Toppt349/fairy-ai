# Roadmap

## 0.5.8

Next, verify an in-place upgrade from 0.5.7 on a clean Windows test profile and confirm saved preferences, custom lines and offline gallery playback.

125 targeted tests passed across 12 modules. All 524 staged app files matched the tracked sources. The packaged Python runtime loaded 0.5.8 and the eye artwork. Chrome played the staged offline gallery. No in-place install was performed on the development machine.

## Context-sensitive Fairy personality

Next, review the Thai examples in [the persona guide](docs/FAIRY_PERSONALITY_TH.md) with the selected local model, especially ambiguous praise, sarcasm and terse repair requests.

121 tests passed across 10 focused modules, including Qt integration. Ruff passed on the modified Python files. Repository-wide checks still report 18 lint findings and 305 files needing formatting. Live model responses and a new installer were outside this test run.

## Fairy eye and motion gallery

Next, build a clean Windows installer and verify that Fairy Island opens the packaged motion gallery with networking disabled. Investigate the board resume test separately.

86 focused tests passed. Qt on Windows rendered at 26, 42, 160 and 320 px. Chrome loaded 59 previews locally and verified playback on the published site. The full suite was stopped after a board resume error (desktop_game_silent). Repository-wide Ruff reported 18 existing lint findings and 305 files needing formatting.

## Guided website presentation

Next, validate the guided tour in mobile Safari on physical hardware and update the site installer links and preview for the next desktop release.

Four static tests, scoped Ruff and JavaScript syntax checks passed. Chrome verified CRT centering at seven widths from 320 to 1920 pixels, autoplay through all four chapters, manual controls and demo interactions. Mobile checks used emulation.

## Interactive Fairy eye

Next, verify the eye trajectory and frame pacing on physical Android and iOS devices while changing orientation and opening the mobile browser toolbar.

Three site tests, scoped Ruff and JavaScript syntax checks passed. Chrome checked six responsive widths, touch emulation, mouse tracking, pause and reduced motion. One 120-frame synthetic scroll comparison at 1280 x 800 measured 9 then 4 frames over 25 ms. This is a local sample, not a device guarantee.

## Fairy AI website

For the next release update both installer links, file size and version in site/index.html, refresh the browser preview and publish the site tree to gh-pages after uploading the release.

Two static site tests, scoped Ruff and Node syntax checks passed. Chrome checks covered six viewports from 320 to 1920 pixels, motion controls, pointer interaction and model switching. GitHub Pages deployment succeeded. Live Chrome verified assets, navigation and the cloud explanation.

## 0.5.7 released

Reproduce tests.test_boards.Resuming.test_a_game_that_was_left_goes_on_after_moves_of_the_user with a bounded simulation clock, fix the draughts resume stall, then run the full regression suite and a clean Windows upgrade.

Release checks covered 25 modules. In 24 completed modules, 448 tests passed and three audio tests were skipped. The additional test_boards module was stopped after 157 seconds while stalled on draughts resume. Six packaged-runtime UI checks passed and all 353 staged application files matched source. Release-specific Ruff checks passed. Repository-wide checks reported 18 lint issues and 305 files needing formatting.

## GitHub workspace update

After publication, run the full Windows regression suite from a clean checkout before tagging a release.

All 63 changed Python files compiled. All 49 tests in test_code_speed, test_chess_resume, test_chess_engine and test_elevenlabs_voice passed. The full Windows suite is pending.

## Model picker styling

Completed model picker styling and keyboard navigation checks for dark and light themes.

Four focused native Windows tests passed, including small and wide layouts. Three installed offscreen tests passed. Both theme previews, scoped Ruff and launcher check passed. Next, verify a long model library at 150% Windows scaling.

## Quick model switching in chat

Completed the shared quick model menu for chat and coding. The dedicated screen-control model settings remain separate.

Passed 90 tests across test_code_page, test_layout_fit and test_ux_polish. Two installed Windows tests verified local and saved profile switching with model loading mocked, plus layout at 800x600, 900x600, 1366x768 and 1920x1080. Launcher check passed. Next, confirm an actual local inference after switching from a configured provider.

## Read completed answers aloud

Completed manual playback for chat and coding, including single-answer switching and busy microphone handling.

Passed 134 tests across test_code_page, test_busy_voice, test_chat_history and test_voice. Three installed Windows tests used a mocked speech launch. Verified installed offscreen chat layouts at 800x600, 1366x768 and 1920x1080. Next, listen to a long Thai reply with the configured voice and verify stop on the physical audio device.

## Thinking popup focus recovery

Installed dismissal on focus changes and cancellation of interrupted drags without overwriting the saved level. Five focused tests passed on both native Windows and offscreen Qt. Verified four installed-app cases switching to a second Qt window and selecting again in chat and coding with and without a drag. Scoped Ruff and launcher check passed. Next, test Alt+Tab to an external application on a mixed-DPI desktop.

## Thinking popup corners

Hid the reused action menu that painted a square under the top-left corner. Installed the fix. Three focused Windows tests, scoped Ruff and launcher checks passed. Installed Qt offscreen captures verified all four corners in both themes at 800x600, 1366x768 and 1920x1080. Next, check the popup across monitors with different DPI settings.

## Animated thinking slider

Completed the shared animated thinking control. Coding speed stays independent of the selected thinking level.

Windows verification passed 83 tests across test_liquid, test_code_design and test_code_page. Three focused tests also passed against the installed app with controlled data. Launcher environment check passed. Next, verify popup positioning across two monitors with different DPI settings and confirm reasoning changes with a live model.

## Coding workspace, composer and speed

Completed coding workspace and speed controls. A short 2B CUDA benchmark (four GPU layers, three measured 96-token responses per case) showed medians of 22.90 tok/s with tuned n-gram and 28.07 without. Drafting remains experimental and disabled for small weights. No measured 35B speedup is claimed.

183 tests passed across six modules in targeted runs, including separate normal and constrained memory cases. Installed checks passed 14/14 offscreen and four additional engine tests passed. On the Windows desktop 13/14 passed with a two-pixel mismatch in the Dynamic Island position check. Start Fairy -Check and scoped lint passed with the existing duplicate voice key excluded. Next compare Standard, Fast and Turbo on identical tasks with the selected 35B model while the engine is idle.

## Coding task duration and continuation

Completed unlimited coding jobs, deadline selection, history-based resume and duplicate read checks. Verified the installed settings page at 800, 900, 1366 and 1920 px. The 15-minute boundary was simulated.

148 tests passed across test_code_page, test_settings_page, test_coder and test_code_design. 11 installed tests and Start Fairy -Check passed. Next run a local model against a disposable project for more than 15 real minutes and verify cancellation after batch rollover.

## Coding workspace and compact approvals

Completed project navigation and compact coding approvals. Full Access resets on stop, mode change, session change or project change. The global chat approval dialog keeps its existing permissions.

122 tests passed across test_code_page, test_code_design, test_coder and test_liquid. After extending wrapping to long chat text, 10 installed Qt tests passed, including the 800 px overflow regression. Start Fairy -Check passed. Next verify Full Access revocation during a live multi-step local model task at 150% display scale.

## Code page thinking selector

Verified the installed code page with Thai and English labels at widths 800, 900, 1366 and 1920, including the running state. 68 tests across three modules passed. Two installed Qt tests, scoped Ruff and Start Fairy -Check passed. Next verify switching levels between live coding tasks with the selected model.

## Manual thinking level

Verified manual effort payloads with controlled responses. Actual reasoning use depends on model and available context. Eight focused test modules passed, plus scoped Ruff and Start Fairy -Check. Next compare latency across all four budgets on identical long Thai prompts.

## Local search answer recovery

Completed local search recovery with controlled streams. No live news replay or edits to conversation records. 71 tests in four modules, scoped Ruff and Start Fairy -Check passed. Next verify a long Thai evidence response under the live model.

## Adaptive GPU use

The same-build Qwen4 benchmark with 32 prompt and eight generated tokens measured 20.48 combined tokens/s on CUDA and 10.69 on Vulkan. Single runs are sensitive to caching. The installed app passed concurrent voice and model checks. All 211 targeted tests passed. Next measure sustained coding throughput and frame times during fullscreen gameplay. Fullscreen load and CUDA failure were simulated.

## Local coding response recovery

Validated the four-file flow against controlled length and missing-end events. The original finish reason was not recorded, so the live cause remains unconfirmed. All 141 tests across five related modules passed, plus scoped Ruff and Start Fairy -Check. Next compare with a live Qwen4 coding session on a disposable four-file fixture.

## Local model startup compatibility

Confirmed installed local engine selection and a Thai answer with the selected Qwen4 model. The two weight shards total 23.9 GB on a 16 GB PC. All 93 tests across five local engine and provider modules passed, as did Start Fairy -Check. Existing duplicate voice_barge_in key in strings.py remains a Ruff F601 finding. Next measure time to first token with a full local chat prompt.

## Open discussion

Shared open discussion guidance is deployed. No conversation was sent to a provider in verification. All 43 targeted tests passed. Next evaluate nonjudgmental responses to synthetic personal questions in a fresh local chat.

## Restored locked Japanese voice

Restored the original locked Japanese soft preset for user listening tests. Six voice test modules passed. Next compare the five-minute phrase by ear in live mode before further EQ changes.

## Short high vowels

Completed short vowel pitch correction and generated Fairy-five-minutes-soft.wav. Six voice test modules passed. Next listen to the short and extended five-minute samples for Thai vowel clarity.

## Consistent soft Japanese speech

Completed Japanese voice consistency check across restarts. Six voice test modules passed. Next verify Thai intonation through live speaker playback with mixed questions and statements.

## Optional CUDA reference voice

Completed and installed the CUDA reference worker. Short uncached phrases still run slower than real time. Six voice modules ran 132 tests with 129 passes and three skips. Scoped Ruff checks and Start Fairy -Check passed. Next verify the matched clips by ear and measure playback underruns with a long Thai reply on physical speakers while the live mic is active.

## Continuous local speech

Streaming prefetch installed and tested. Next profile per-graph DirectML latency for uncached short replies and verify live output gaps through speakers without reducing the 20 steps. Six voice test modules passed with three skips.

## Stable local reference speech

Completed installed pitch and repeat-render checks. Four voice test modules passed. Next listen to Fairy-jp-steady.wav and test a long live reply through speakers for vowel brightness, short greetings and Thai question endings. Profile uncached inference separately before changing the renderer.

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

Next run a physical-microphone test in local Live Control with speakers on. Say two Thai requests while the first is decoding, interrupt playback, then stop while a request is queued. Check each intended action runs once and none runs after stop. Then compare the same dense test screen with two configured local vision models and check a real RoChess practice drag. No live model comparison or physical microphone test yet.

23 focused workspace modules had 388 passes and 3 skips. Installed runtime had 86 passes and 2 skips, including a Qt dialog check at 1000x700, 1366x768 and 1920x1080. Skips require separate PCM fixtures. Synthetic Thai calculator and stop requests produced two ordered finals on installed local ASR. No live clicks or microphone recording. Next verify a two-request interruption with a physical mic.

## 2026-12-31 - Chess outside Roblox

Use practice boards for the next interactive checks. Confirm one accepted Chess.com move after a midgame resume and one accepted RoChess drag. The capture replay ran with mouse and scroll actions blocked.

94 focused workspace tests passed (84 across four modules and 10 board tests), 27 installed tests passed. Read-only Chess.com replay matched 64/64 squares with three legal replies in both runtimes. Next verify an accepted move on Chess.com against a bot and a long diagonal in RoChess practice. No live moves tested.

Next check long diagonal and file drags after relaunch on a RoChess practice board. Compare the actual release point with the square centre and verify that the game accepted the move. 119 simulated drags stayed within two pixels per axis. 80 workspace and 24 installed tests passed.

Next test a selected-only first pawn move as White and Black in RoChess bot practice after relaunch. Check one completion and verified=True. Simulated marker patterns passed in both orientations, with 88 workspace and 45 installed tests passing.

Next verify Stockfish on the real practice board after relaunch. Confirm two consecutive Stockfish choices match the verified moves and cancellation closes the child process. 86 workspace and 7 installed tests passed. Underpromotion and pre-resume repetition history remain limitations.

Next relaunch Fairy and verify a spoken continuation from d4 Nf6 against Vortex through two more turns. The one-move practice check passed using Fairy's own drag. Workspace 79 tests and installed 69 passed.

Next verify Fairy's own Roblox drag after a voice order in a practice game. Check for Drag and verified=True in the control log and the opponent response. Computer Use successfully dragged d7-d5 on a live board. 67 installed tests passed.

Next verify live microphone input in Control with a fresh RoChess practice game. Look for Voice chess submitted=True, Game chess starting with Roblox=True, then a visible legal reply and the following turn. 84 workspace tests and two installed checks passed with simulated voice input.

Next RoChess verification after 68 installed tests passed. Relaunch Fairy and use a fresh practice game with Roblox in front. Verify one command as Black after e4 results in e5, a changed board and a second legal response. The local replay stopped before actual mouse input.

Next for streaming ElevenLabs TTS, mic echo & wake-word fixes (since 2026-12-30, workspace): with the real microphone ON and loudspeakers active, ask a multi-sentence Thai question using ElevenLabs and confirm Fairy begins speaking sentence 1 while the reply is still streaming, finishes the full reply without self-interruption, and stays quiet during ambient room speech/silence until "Fairy" / "แฟรี่" is spoken.

Next for optional ElevenLabs TTS voice (since 2026-12-30, workspace): open Voice Options, select ElevenLabs with a valid Voice ID and authorized API key, confirm cloud consent, click "ลองเสียง" to verify live Thai/English 24 kHz playback and barge-in interruption, then verify Offline mode falls back to local TTS without network requests.

Next chess check after 24 installed tests passed. After the current game ends, relaunch Fairy and speak “เล่นหมากรุกต่อ ฝั่งตรงข้ามเล่นก่อน” against a computer after e4. Confirm side=-1 turn=-1 in the control log and a legal Black reply before waiting. Then stop, resume midgame and check that “เล่นต่อ” does not toggle media.

Next chess check after 22 selected tests passed in the workspace. Against a computer, start as Black after White's e4, stop midway, restart Fairy and request “เล่นหมากรุกต่อจากเดิม”. Verify the next legal reply and that no new-game control was used. Repeat with a flipped board.

Next for board games on more sites (since 2026-12-30, in version 0.5.6), with the user's yes: a chess page against the computer in front, "เล่นหมากรุกให้จบ", then "เล่นหมากรุกอีกรอบ". After that the games the user names next, each with rules of its own.

Next for games in the live session (since 2026-12-30, in version 0.5.6), with the user's yes: a session with Gemini Live in Control mode, a simple game in the browser in front, say "เล่นเกมนี้ให้จบ". One job must run until the end. Then "เล่นอีกรอบ" on the same tic-tac-toe page: a second whole game.

Next for the pictures of each step (since 2026-12-29, in version 0.5.6), with Fairy started from this folder and the user's yes: "เก็บภาพทุกขั้นไว้ตรวจ" with one real job of a few presses, once on each monitor, then look at the red circles in `control-steps` in Fairy's data folder (the dry run worked on the real main monitor on 2026-12-30). With "ขยับเมาส์ระหว่าง AI ทำงานได้" on, push the mouse into a corner: it must stop. Not begun: a fast layer for games in real time (`FastLayer` in `profiles.py` is only its outline; ask first).

Next for speed (since 2026-12-29, in version 0.5.6), with Fairy started from this folder: Control mode while a video plays in the browser, then `windows-control.log`: after a line "writes slowly" the next `model_first_chunk_ms` should be near 2,000 again.

Next for presses that never came (since 2026-12-29, in version 0.5.6), with Fairy started from this folder and the user's yes: "กด" with the name of a YouTube video longer than 60 characters, then look in `windows-control.log` for "was not found again".

Next for work that goes on to its end (games, quizzes, stories, since 2026-12-28, in version 0.5.5), with Fairy restarted from this folder and the user's yes: on the real screen in Control mode a quiz page with "ทำแบบทดสอบนี้ให้จบ", then a simple web game with "เล่นเกมนี้ให้จบไปเลย". It must stop at the end by itself; stop one of them halfway with a click.

Next for Fairy's own time on the Island (since 2026-12-28, in version 0.5.5), with Fairy restarted from this folder: Settings > the page with the Island's switches > "ดูท่าของ Fairy ทีละท่า", ten presses, one for each scene. Then move the mouse, circle it fast three times, and leave the PC alone for the minutes set for sleeping. The user says which scenes stay, and whether they come too often or too rarely (`Whims` in `idle_acts.py`).

Next for the six jobs of 2026-12-28 (settings, code page, uninstalling, Live Co-Pilot on the Island, own voice, screen control; in version 0.5.5), with Fairy restarted from this folder:
1. Own voice, with loudspeakers and the real microphone: ask for a long answer and stay silent; she must finish. Then speak over her after three seconds; she must stop. Then clap during a screen job; it must go on. The same once with Gemini Live.
2. Island > "เพิ่มเติม" > "ผู้ช่วยสด", say "เปิดเครื่องคิดเลข", then end it with the green switch.
3. Settings > "โมเดล AI" > "หน้าที่": the line under "มองจอและกดปุ่ม" names the model that then really controls the screen.
4. Note the free disk space, uninstall a model that can be downloaded again right after chatting with it, and compare.
5. Screen control on real programs: Calculator "กดปุ่ม 7 แล้วกดปุ่ม 8", Notepad "กดเมนูไฟล์ แล้วกดบันทึกเป็น".
6. Code page, on a small test project in "ถามก่อนแก้": a change to two files, "ตรวจทีละไฟล์", undo one; the other stays.
7. Outside tools, with the user's yes to the download by `npx`: + > "ตั้งค่าด่วน & ขั้นสูง" > "จัดการ MCP Server ภายนอก", add `@modelcontextprotocol/server-filesystem` with one test folder, switch it on, then ask in the chat for a file in that folder. The window must name the tool before anything is read.

Next for thinking, summaries and looking back in a chat (since 2026-12-27, in version 0.5.3): in the running program, in a real long chat, "ที่แนะนำไปตอนแรกชื่ออะไร"; then the same question about it in a new chat; then "คิดให้ดีก่อนตอบ ..." with thinking off, and a long article with "สรุปเป็น 3 ข้อ". Then, with the graphics card free, `gemma-4-E4B-it-Q4_K_M` on the same made-up questions, to see whether it is worth switching to.

Next for spoken orders (an app opens while its order is still being said, since 2026-12-25): say "เปิด Notepad แล้วพิมพ์ว่าพรุ่งนี้ประชุมสิบโมงเช้า" to the running program with the real microphone. If that is right, let "เปิดเพลง... ใน Spotify" start Spotify early too.

Next for the helper of screen control on this PC (since 2026-12-27, in version 0.5.3): on the real screen in Control mode, with YouTube in front, "อยากดูว่าเมื่อวานดูอะไรไปบ้าง", "กลับไปหน้าหลัก", then "วันนี้เหนื่อยจัง", which must press nothing. Then the same through the local Live Co-Pilot.

Next for browser tabs (middle click, closing by name, since 2026-12-27, in version 0.5.3): on the real screen in Control mode, with YouTube in front, "เปิดวิดีโอแรกในแท็บใหม่", then with the mouse resting on a video and in Gemini Live "เปิดวิดีโอนี้ในแท็บใหม่", then "ลบแท็บนี้ทิ้ง" and "ปิดแท็บ YouTube" with two YouTube tabs open.

Next for the speed of screen control (steps planned on this PC, no check after a visible change, since 2026-12-27, in version 0.5.3): on the real screen in Control mode, with YouTube in front, "ไปหน้าประวัติ แล้วเลือกวิดีโอแรก", typed and then spoken in Gemini Live. With the user's yes, a smaller Holo file that fits the card whole.

Next for requests after the name (sent when they end, since 2026-12-27, in version 0.5.3): with a real voice, microphone on and mode "คุมจอ", "แฟรี่", then "เปิดเครื่องคิดเลข" without touching anything.

Next for work that goes on by itself (games, quizzes, one button again and again, since 2026-12-27, in version 0.5.3): with the user's yes, on the real screen "เล่น XO ไปเรื่อยๆ" on playtictactoe.org, stopped with a click, then a quiz page with "ทำแบบทดสอบนี้ให้จบ".

Next for hand control (the crash after switching it on is corrected since 2026-12-27, in version 0.5.4): with the real camera, switch hand control on and off ten times from the Island.

Next for version 0.5.5 (published 2026-12-28): press update in the installed Fairy, and see that the chats, the settings and the chosen voice are still there.

Next for the assistant's voice and the speech switch (since 2026-12-27, in version 0.5.3): with Fairy restarted, call her by name, ask something, and press "ปิดเสียง" on the Island while she speaks; then say "Fairy" and "เปิดเสียงพูด". The user heard three strengths and chose the middle one, which is the one in the app.

Next for the reading voice (Young clear, since 2026-12-27, in version 0.5.3): with Fairy restarted, listen to one long reply on the user's loudspeakers with the voice on and off, then switch it on where it is missing and let it download. Later, if asked: offer it on the installer's page.

Next for speech close to the microphone (2026-12-27, in version 0.5.3): with the mouth almost on the microphone, dictate three sentences with the microphone button and three in the live assistant. Every one must appear, also after a breath into the microphone first.

Next for the model that hears (chosen in the install window and offered by the microphone button since 2026-12-27, in version 0.5.3): on a PC without it, press the microphone, say yes, wait for the 1.62 GB, then dictate one sentence.

Next for version 0.5.2 (2026-12-26): press update in the installed Fairy, and see that the chats, the settings and the models are still there.

Next for windows (to the front, to another monitor, side by side, since 2026-12-25): on the real screen in Control mode, "เปิด Spotify" while it is closed, "ดึง Spotify ขึ้นมา" from the taskbar, "ย้าย Spotify ไปจอ 2" and "แบ่งจอ Chrome กับ Spotify". Then pull Fairy's own window down over the taskbar: she must come back above it.

Next for what floats over the screen (in the look of the Island since 2026-12-25): look at the camera box, the label during screen control, the frame around a button, the translation bar and the hand display on the real screen, also at 150% scaling.

Next for the first order of screen control (a resting model wakes at the first key or word, and holds less RAM, since 2026-12-25): one order in the running program after eleven minutes of rest. Then the answers that need the web (11 to 25 s to the first word): measure the search, the reading of pages and the model apart.
Next for the installer (new window with recommended models, built and tried with stand-in downloads since 2026-12-25): the user opens it once on the real screen and lets it fetch the models for real. The new version number is 0.5.0.

Next for PCs where Fairy does not open: Smart App Control blocked the 0.5.2 installer on another PC on 2026-12-27, because it is not signed. The user decides how Fairy gets a signature (see "Smart App Control" in PROJECT_STATE.md). On a PC without it, she says herself why she cannot start.

Next for sums, search, files and spoken words (built and measured with the local model since 2026-12-25): the user's own trial in the running program with a real folder, a real video and an Excel file. Then, with the user's yes to spend the requests, the same new questions with Gemini.

Next for a version 1.0 (after 0.4.0 of 2026-12-25): the user's own trial of the installed program, screen control that finishes jobs of several steps, stage 6 of the new look, and a second AI test after those.

Next for the speed of screen control (Holo leaves 512 MiB of the card free since 2026-12-24): one real job of several steps on the real screen, then one beside a program that uses the card.

Next for the thinking level (it works with the local model since 2026-12-24): try it in the running program, and see what Gemini 3 does with "ปิด" when the user agrees to spend a request.

Next for the local models (the chat model fills the graphics card since 2026-12-24): look at it in the running program, and once beside a program that needs the card's memory too.

Next for memory (changes, real dates, wishes and learning in one go are built since 2026-12-24 and worked with the model on this PC): try them in the running program, and with Gemini. Then ask the user whether old chats may go to the online model, before building a search through all of them. Search by meaning needs a small model to download and helps only beyond about a hundred memories.

Next for screen control (scrolling, Windows settings pages, "เปิดเครื่องคิดเลขคำนวณ ..." and pressed links were right on the real screen on 2026-12-24): the last fault left from the measurement, 125 x 8 once stayed at 0.

Next for the chat, after 15:00 on 2026-12-25 and with the user's yes to spend the requests: ask Gemini five questions one at a time, count the requests (one each) and the seconds to the first word, and see whether 45 s is a good limit. Then let an attached document go to the model on this PC too when the online one is out of requests.

Next for the look (design A, `UI_REDESIGN.md`; stages 1 to 5 are built): 6. the rest (visible arrows in number boxes, "ลองใหม่" on a failed answer in the chat (it says why since 2026-12-24), as the Island has now, route names in English in the Ctrl+K list). Before that, look at stages 1 to 5 on the real screen. The new Dynamic Island is built; look at it on the real screen too. After that, the boxes for music and the camera beside it can get the same look.

Next decide what saved routines ("ทำขั้นตอน ...") should do now that there are two modes: they can be started in neither. Then try in the real window: a question about the screen in Chat mode, "เปิดดครม" and "ใช่" in Control mode, and one order from a paired phone while the PC is in Chat mode.

Next for screen control (weak guesses are no longer pressed since 2026-12-27): on the real screen, the rings and "กด 1440p" (PROJECT_STATE.md), then the four orders of that day ("the second video", pause, new tab, search and play). After that, count over some days how often Fairy says she is unsure although the button was there (`Freefall picker sureness` in the log).

Next, with Fairy restarted and the local live mode on, press Chrome's Back and a bookmark on real sites by voice (test pages passed with made-up speech), then count 20 real requests as right, wrong or withheld. `Freefall refused` in the log gives the reason for each one withheld.

Next record ten new spoken screen orders and count them right or wrong before adding any repair to `tolerant.mend_heard`. The first ten were used to write it.

Next measure model-level selection on a disposable button grid with and without the local crop reader, then rerun the secondary display at 100%, 125%, 150% Windows DPI. 14/14 selected modules passed. Real UIA callbacks passed 6/6 across two screens and 9/9 on the primary at three Qt scales. No model accuracy estimate yet.

Next run a disposable button-grid fixture on both monitors at 100%, 125% and 150% using the same prompts for each available model. Record correct, incorrect and withheld clicks and latency separately. Nine integration modules and eight targeting tests passed with controlled data.

Next verify one Ctrl+Tab transition with two disposable browser tabs, then confirm zero key events with Notepad focused. Record the observed effect separately from dispatch success. Seven targeted modules and a simulated Live Win+Left regression passed.

Next add a disposable local executable shortcut to the Desktop after warming the catalog, request it by Thai voice in Drive and verify the foreground process and window title. Remove the fixture afterward. Six targeted modules and two launch tests passed. Catalog lookup covered 153 names without launching programs.

Next measure physical button hits and cursor error on the primary and secondary monitor using a disposable foreground window, including the case where a window moves between displays during planning.

Next run a disposable browser fixture with an existing loopback CDP session at 100% and 150% scale, verify tab changes block stale requests, and measure spontaneous zoom use and voice endpoint latency in the Thai acceptance matrix.

Next validate Thai pointing questions on two physical monitors by moving from A to B mid-utterance. Measure added click-review time and false stops with animated buttons, then run the existing Thai task matrix.

Checkbox on/on/off verified on a real Windows control. Next exercise Thai voice corrections during dispatch, tab and edit postconditions, and run the representative 100-trial acceptance matrix on an interactive desktop.

## Crowded screens and chains (2026-12-23)

Done on drawn screens and throwaway windows, including a typed request with Fairy in front. The search chain finished live with Holo. Spotify playlists by name finished live. Next: requests that control names cannot decide. Gemini Live played a Spotify playlist on the real screen once; voice and other apps are untested. Later, if needed: synonyms of button names, and chains that scroll or search first.

## Local pointing follow-up (2026-12-23)

- Separate control model: done. Next say "เปิด Notepad แล้วพิมพ์สวัสดี" to `ผู้ช่วยสด` with a real microphone, confirm the text, turn it off and confirm Gemma is back. Then measure 20 real button requests with Holo 4B in ordinary apps.
- Choose the button with a second local model when Holo is unsure; the cloud helper comes last: done, tried with Paint, Notepad and Calculator. Next restart Fairy and run the 20 requests above, counting right, wrong and withheld presses.
- Gemini Live hands jobs to the control model: done against a stand-in on this PC. Next one consented minute with the real service: one job, "หยุด" in the middle of a second one.
- Local live mode queues requests and answers aloud: done with made-up speech in the real window. Next the user gives two requests in a row and then "หยุด" with the real microphone.
- Orders in everyday words in the local live mode, and going on locally when Gemini Live's quota is used up: done with made-up sentences and stand-ins (2026-12-25). Next ten such orders and some ordinary talk with the real microphone, counting right, wrong and missed; the switch is seen the next time the quota really runs out.
- Thai labels that Windows does not name: try Windows' Thai OCR pack or a larger model.

## Thai Windows control acceptance plan

1. Ground same-name controls in their named UIA row. Implemented for list, data and tree items with accessible names. Next validate on an interactive foreground app with a reorderable file list.
2. Verify requested state after semantic actions. Begin with a checkbox already on versus off, selected tab and focused edit. Record missed transitions and extra activations.
3. Exercise spoken corrections before dispatch and during a multi-step task. Check that superseded actions never reach Windows after cancellation.
4. Run 20 representative Thai tasks five times each with varied layouts. Include launching, typing, selecting rows, switching tabs, toggling settings, scrolling, canvas targets, multi-step work and interruption. Count a pass only for independently verified final state without manual correction. Report first-click hits, wrong clicks, wrong-window actions, median and p95 speech-to-first-correct-action latency. The target is 90 successful tasks out of 100. Compare Skydive only using the same tasks and starting states.

## Direct Windows controls

Next verify tab selection, checkbox state and edit focus in a disposable foreground window on the interactive desktop, then repeat one named Thai instruction through the installed model.

## Reproduce the reported incorrect clicks

Next reproduce the specific spoken instruction and app in a disposable fixture, recording the parsed goal, expected control and observed selection on synthetic data.

## Click target selection

Next measure first-click hit rate on labeled adjacent buttons and on canvas controls separately, using a disposable app and the selected vision model.

## Windows pointer placement

Next measure requested versus observed cursor positions and actual button hits in a disposable window on two physical monitors with different DPI settings, then repeat with the selected vision model to measure target selection separately.

## Screen coordinate accuracy

Next reproduce the reported incorrect click on a disposable controlled target with the selected provider and gather its screenshot dimensions, input coordinates, monitor DPI and result without logging screen contents.

## Groq Cloud provider

Next test an explicitly consented Groq vision control task with the user's selected model. Groq uses the existing phrase-based voice route; Gemini Live remains the realtime audio/video implementation.

## Realtime audio/video Live Co-Pilot

Next run a consented real Gemini Live session. Verify two spoken commands without chat submission, interrupt mid-action and confirm no old input arrives, then measure audio-to-action latency and session reconnect behavior. Local VLM users still need the local phrase pipeline; upstream Freefall LiveAgent remains separate.

## Deterministic calculator and Gemini latency

Next benchmark the deterministic lane on a disposable Windows Calculator window and compare actual Gemini Helium/Neon latency on identical multi-step screen tasks. Add further deterministic app-specific operations only with verified native targets.

## Hybrid target selection and step verification

Next test named control selection and Deliberate step verification with a running Holo or other vision model on Calculator and Notepad. Compare Fast, Balanced and Deliberate by first action time, action success and duplicate click count. Repeat guarded real editor smoke with an unobscured foreground editor.

## Full Access step confirmations

Next exercise Freefall Full Access on real search input, ordinary typing and an intentionally risky target. Check that no step approval dialog appears and that risky actions stop.

## Continuous Live microphone

Next verify a sustained real microphone session with silence, multiple voice turns, TTS interruption, mic unplug/replug and ending the mode.

## Expanded Windows application discovery

Next validate direct launch of a curated set of the user's installed apps and compound workflows. For software without registry or Start menu entries, allow explicit path or user-assigned alias.

## Direct Windows launch fix

Next test real multi-step spoken commands with a configured model, including Calculator arithmetic and interruption. Simple launch has passed on Windows without the model.

## Open Skydive integration

Next measure first action latency and test exact invocation in Calculator, Notepad and browser controls with a configured local VLM. Expand the pointer-free lane to supported selection and value patterns after testing. Mixed DPI, native GPU capture and full upstream realtime voice remain open.

## Local VLM Windows control

Next exact task: with a running Local VLM endpoint, exercise the JSON action contract on a disposable editor and Calculator, compare actual end-to-end latency and success for the speed presets, then implement and validate a Windows graphics-capture backend, pointer-free UIA background actions and upstream LiveAgent. Full Access Calculator close and other close refusal tests are complete. Real mixed-DPI and live microphone trials are pending.

## Shared mouse follow-up

Next test simultaneous real mouse movement and a guarded disposable editor task, then investigate UI Automation invocation for independent pointer-free supported controls. Windows SendInput retains one physical cursor; mouse clicks and keyboard input remain takeover events.

## Freefall in Live Co-Pilot

Live Co-Pilot voice-to-Freefall integration completed using local speech recognition and the selected Fairy planner. Next compare fast and normal endpoint settings on consented Thai utterances with pauses. Measure first input, interruption latency and task success. The upstream realtime LiveAgent transport is a separate outstanding milestone.

Full Access settings milestone completed. Next verify the saved preference after relaunch on an interactive Windows session.

## Windows realtime control delivery plan

| Stage | Implementation and dependency | Acceptance before rollout |
|---|---|---|
| 1. Establish a baseline and remove redundant capture | Record UI observation and time to first model chunk separately. Capture adjacent equal-height displays in one Windows call. Reject frames captured across a foreground switch. | Controlled tests cover negative origins, gaps and mid-capture focus changes. Completed for these cases. |
| 2. Measure user-visible delay | Measure end of utterance or text submission to first posted action and visible result. Report cold and warm runs separately for the same model and prompt. Include unsuccessful runs. | Run Calculator, Notepad and a changing window at least 30 times per scenario. Report median, p95, completion and wrong-target counts. Candidate warm p95 targets are 1 s for local shortcuts and 3 s for first model-driven action. |
| 3. Integrate upstream Live | Adapt Freefall LiveAgent to Fairy audio, selected displays, existing provider settings and exclusive input lease. Start with a scripted offline realtime backend. Then exercise the provider under explicit cloud consent. | Two consecutive voice turns and an interruption during a pending action. No input from the cancelled turn after takeover. All microphone, socket and hook resources close on every exit path. |
| 4. Improve target accuracy | Prefer a unique current UI Automation target. For pixel actions bind the frame to its display geometry and foreground window. Refresh and replan on ambiguity. | Test duplicate labels, moving targets, negative origins and mixed DPI. At least 95% task completion in the agreed fixture set and zero input into an unauthorized target. |
| 5. Overlap work safely | Prepare the next observation while waiting for the app. Permit local verification of observable results. Run the next mutation only after confirming the current target and preceding outcome. | Test delayed app response, stalled model and provider disconnect. Never repeat an action with an uncertain result automatically. |
| 6. Validate and enable | Compare optional Live path against the baseline on the same Windows setup. Exercise microphone denial, interrupt, restart and provider failure. | Publish measured p50/p95, success rate and sample counts. Enable by default only after the previous acceptance checks. Keep a switch back to the tested path during rollout. |

Next exact task: instrument first posted input and first changed frame with one monotonic clock, then run the controlled latency scenarios in stage 2.

## Freefall Brain in chat (2026-12-21)

The button, streamed planning and verification are integrated. 29 selected modules passed, with 5 Brain tests passing on the final focused run. Next run Calculator from the Freefall button with a consented vision provider, check 8 + 5 = 13 on screen, then check physical takeover and retry on mixed-DPI displays.

### Freefall on Windows (2026-12-21)

The in-process input port is active. 28/28 selected modules and 8/8 scripted desktop cases passed. Full discovery remains incomplete. First repeat the isolated editor run, then interrupt it mid-typing with physical input and verify a new turn works. Follow with Notepad, Calculator, mixed-DPI and explicit-consent Gemini Live tests. Measure input-to-visible-result latency before making speed claims.

### Hologram mode (2026-12-06)

Done: full-screen projection look, glowing hands, tags, four movable cards, floating real windows (move, scale, close, press named buttons). Next, in this order:
typing into a card (needs a clear focus and consent design), file and folder cards with confirm and undo, AR notes, rotating 3D-looking object cards, sound cues.
Left on purpose: true depth (a webcam has none) and any deleting by hand.

### Hand magnet (2026-12-06)

Done: cursor settles on nearby controls. Left on purpose: dragging files and folders by hand (needs a confirm and undo design), a ring drawn on the
locked control, desktop icons (they are not in the top window's tree), full-screen camera background.

### AR (2026-12-06)

Done: ring and label over a control or text on another window; AR window over the camera with Thai labels and "point at the cup".
Left on purpose: AR glasses or a phone camera, 3D anchoring, arrows that follow a moving window (the ring is a snapshot), reading text inside the camera
picture other than to translate it (2026-12-25). Next: real-hardware pass, with a real box, page and phone screen for the translation (see PROJECT_STATE), then maybe pick the monitor holding the target window for the OCR fallback.

### Synthetic mind (2026-12-06)

Done: traits, wishes, tone note, voice pace, optional own messages, memory strength, duplicate tidy. Left on purpose: memory that summarises
itself while idle (needs a model and the user's yes), tone linked to the speech model's voice style, and any claim that Fairy truly feels.
Next: days of real use to tune how often and what she says on her own.

### Ten AI helpers — left out on purpose (2026-12-06)

- Semantic (meaning-based) folder search: needs an embedding model; the shipped index matches words only.
- Inline source links on by default: `research.clean_web_answer` removes citations on purpose; the link mode is opt-in.
- Automatic switching to a stronger model: it would send the chat to a third party without a click.
- Deleting a single reminder or routine from the list (only "all" and by name for routines), and a Settings page for jobs.
- Saving routines whose steps need an element number or screen position.

### Local engine on 4 GB (2026-12-05)
- Next: run Gemma 4 E2B/E4B and Qwen 3.5 4B on the real card with and without `-fa`/q8_0; record VRAM, first-token time and speed;
  then decide on thinking-safe JSON-schema output for code and screen control.

### Fairy Live Canvas, Drop-to-Island Magic & Ctrl+K Command Palette (2026-12-16)
- Done: sandboxed `fairy/canvas.py` (`extract_artifact`, `build_document` with strict CSP, locked-down `CanvasDialog` + fallback), Qt-free `fairy/drop_magic.py` (file classification + 1-click Thai/English prefill chips in `drop_magic_bar`), and `fairy/palette.py` (`Ctrl+K` `CommandPalette` across sidebar routes, Quick Tools, and top 15 recent chats) wired cleanly via `fairy/window_tools.py` and minimal `fairy/window.py` hooks. Verified 8/8 test modules passed (46s total) and 1,241 string catalog keys checked with 0 parity issues.
- Next: live acceptance — restart Fairy via `Start Fairy.cmd`, press `Ctrl+K` to jump to pages/chats/tools, attach a `.py` or `.pdf` file to try the 1-click Drop Magic chips, and ask Fairy to generate a small HTML/SVG widget then open `+` -> Live Canvas.

### Unified tool router & chat MCP bridge (2026-12-16)
- Done: unified `"briefing"`, `"image"`, `"browse"`, and `"mcp"` into `fairy/routing.py` with backward-compatible `Context` flags and small-model intent classifier helpers (`available_tools`, `intent_prompt`, `parse_intent`, `classify_intent`); added Qt-free `fairy/mcp_bridge.py` and `[[MCP: ...]]` support in `fairy/worker.py` with explicit user approval gating, untrusted output fencing, and recursion guard. Verified 8/8 test modules (27 new tests OK).
- Next: wire `MainWindow.send` to pass `mcp_registry` + approval dialog into `ChatWorker` and exercise a live local MCP server tool call from chat.

### Web research (2026-12-16)
- Done: direct keyless API sources (`fairy/research_direct.py`: Open-Meteo weather, Frankfurter exchange rates, PyPI/npm package versions) and Thai-aware `thai_tokens()`, plus `fairy/research.py` upgrades (safe 2-hop HTTPS redirect following with per-hop DNS pinning & `robots.txt`, `SearchHit(str)` snippet fallback with `date_kind="snippet"`, `direct_sources()` integration, and compact Markdown `evidence_prompt()` for small local models). Verified 8/8 research test modules (23/23 new controlled tests) with zero live network.
- Next: live acceptance with Thai queries in Fairy (`"สภาพอากาศกรุงเทพวันนี้"`, `"100 เยน กี่บาท"`, `"PySide6-Essentials เวอร์ชันล่าสุด"`, and `"ราคาทองคำแท่งวันนี้กี่บาท"`) confirming instant direct API sources, Thai matching/snippet fallback, and grounded Thai answers.

### Screen control (2026-12-17)
- Done: small-model agent upgrades (`fairy/agent.py`: thinking-tag stripping, `"action"`/`"tool"` aliases, string ID coercion, single-name `click`/`type`, Thai/English goal-aware `MAX_ELEMENTS` ranking + `★` highlighting, compact `SYSTEM_TEXT_ONLY` with 3 few-shot examples, and safe `Closest elements:` recovery hints), 10 standalone Thai/English 0-model-call shortcut fast-paths (`fairy/desktop_control.py`), `[control]` UIA extras (`uiautomation`, `pycaw`, `pywin32`) installed in `.venv`, and the Continuous Screen-Control Training System (`fairy/desktop_learning.py` expanded families, `fairy/desktop_trainer.py` secret/PII-scrubbed portable playbooks + retrieval + atomic ChatML SFT JSONL export, `fairy/control_bench.py` 14-task 3-tier curriculum with `--list` and UIA-gated `--train`, and `fairy/storage.py` + `fairy/agent.py` + `fairy/worker.py` + `fairy/window.py` live self-learning playbook loop preserving KV-Cache prefix immutability — verified 171/171 tests across 9 modules).
- Next: live acceptance on an idle Windows desktop — run `python -m fairy.control_bench --provider <PROVIDER> --model <MODEL> --level all --train` across at least one strong teacher model and one 2B–4B local GGUF model, inspect captured playbooks with `python -m fairy.desktop_trainer --stats`, verify few-shot playbook reuse lowers step count/latency in Fairy chat, and export verified trajectories (`python -m fairy.desktop_trainer --export playbooks.jsonl`) to evaluate whether a QLoRA fine-tune improves small-model pass rate on held-out complex desktop tasks.

### Phone (2026-11-29)

- Live acceptance with a real phone on the home Wi-Fi: certificate warning, home-screen app, a screen task, the
  screen view. Later, only if asked: voice, approvals on the phone, use away from home.

### Audit follow-ups (2026-11-29)

- Source copy: private GitHub remote `origin` (set up 2026-11-29). Push only when the user asks.
- Split `MainWindow.send` further when its routing next changes (about 300 lines remain).
- 2026-12-16: Fixed cross-thread worker signal lambdas, `ArWorker` shutdown wait, `imagegen` HTTPS/proxy/cancel handling, and `phone_server` validation; added general stdio MCP client/UI, local Daily Briefing, Code Page `/compact` + clipboard image paste + gated web search, promoted `PySide6-Addons` to core dependencies, and extracted `window_tools.py`. Next: verify live with a real external MCP server and continue splitting `window.py` when adjacent sections change.

### Fairy assistant priorities

Talking during work: test step 1 on the real microphone (stop, status, no false stop, time to stop, free RAM). Step 2
(a second chat slot, presentations in the background) starts after that and after measuring two requests at once on
LM Studio.

Voice, next: on the real microphone, re-teach the wake word, check for false wake-ups, and time end of speech to text with and without the live preview.

1. **Verified cross-app workflows.** The first workflow requests Explorer, checks the local Python dependency against PyPI, and saves a cited report after confirmation. Cancel from Island during the check or save prompt. Next, match the actual Explorer window to the selected path and retrieve version-specific release notes.
2. **Continuous voice with screen context.** A spoken screen question can select one window for follow-ups, and push-to-talk can interrupt a pending voice answer. Next, exercise a Thai question and follow-up with a physical microphone and a vision-capable model, then check a covered window and an interruption while speech is playing.
3. **Project memory and web search.** The app saves the latest confirmed dependency check, its sources and one editable work note for each workspace. Search verification gives official and dated evidence more weight. Next, run a fixed set of Thai and mixed-language queries and record whether the top three citations answer the question or the follow-up.
4. **Smart home.** The first milestone reads a configured Home Assistant temperature sensor or light. Next, connect a real Home Assistant instance, verify both readings and the unavailable case, then design explicit permission and actual state verification for one reversible light command.
5. **Language understanding on small local models.** Reuse user-taught shortcuts in chat, Island and voice and provide matching definitions to local models. Next, run a held-out set of Thai and Thai–English requests, including noisy real microphone transcriptions and quoted commands. Compare routing, glossary recall and latency on two local models before selecting data for any weight tuning.

Later, for a stronger computer: a visible planner, doer and checker team with a model per role. (Per-role models and the web pipeline come after that gate.) The coding controller is built (no screen yet); measured on 14 new cases it passed 33/42 against 26/42 for one agent at about 2.5 times the time; the user decides whether that is enough for a screen. Design: [docs/superpowers/specs/2026-11-28-fairy-team-design.md](docs/superpowers/specs/2026-11-28-fairy-team-design.md).

For continuous confirmations, try “ให้เปิด Chrome ใช่ไหม” with spoken “ใช่” and “ไม่”, then repeat after switching conversations. Verify that the current chat provides context and that a pending action never follows the user to another chat.

Next for the Island header, test the model link, hand pause/resume and push-to-talk while moving between physical monitors at different DPI settings.

Next for hand control, repeat the movements of `tools/hand_bench.py` with a real hand: rehearsal mode on the physical webcam at 15 and 30 fps, with still hand, quick and slow pinches straight and turned, double pinch, right click, fist drag upright and turned, brief occlusion, near and far (the exact list is in PROJECT_STATE.md). Compare losses and unintended actions with its table before changing any threshold.

Next for the portable launcher, run first and second launch on a clean Windows x64 machine with no Python, including the WinGet prompt, then make and verify one edit in the copied checkout.

Next for screen control, run `python -m fairy.control_bench --repeat 3` on a quiet machine with a second model (the NVIDIA model passed 11 of 12 runs after the fixes in PROJECT_STATE.md), and add benchmark tasks that are not Calculator or Notepad (a browser form, Settings).

Next, measure adaptive desktop timing with a reversible task in a real Windows app. Include a fast screen change, a loading screen and cancellation during loading. Record input count, snapshot time and model time separately. Then add held-out layouts and benchmark at least two local models before deciding whether a reviewed fine-tuning dataset is warranted. Physical webcam tilt and latency verification remain pending.

| Phase | Milestone | Status |
| --- | --- | --- |
| 0 | Initialize Git, document architecture and security, provide quality checks and handoff files | Complete |
| 1 | Native Thai desktop app, guided setup, local/cloud text adapters, switching, streaming, cancellation and persistent history | First functional milestone complete. Live LM Studio verified. Authenticated cloud, live Ollama and Windows 10 validation remain open. |
| 2 | User-provided Fairy eye, event-driven mascot and independent Fairy Island with settings and resource measurements | Native Island, the supplied eye, real status transitions and reduced motion implemented. Layered mascot, configurable overlay and optional fullscreen hiding implemented. Physical mixed-monitor, fullscreen and GPU attribution validation remain open. |
| 3 | Permissioned tool registry, scoped Windows UI automation, cancellation and verified results | Freefall now supplies native Windows input. Recheck Calculator, Notepad, physical takeover and mixed-DPI targeting on the new path. |
| 4 | Research, browser tasks, grounded citations, documents, file workspace and selective memory retrieval | First web research milestone implemented. Authenticated broad search, multilingual relevance evaluation and richer document retrieval remain open. |
| 5 | Approved project changes, checkpoint and recovery, Git, build and test reporting | Planned |
| 6 | Optional Thai voice, notification and overlay accessibility improvements | Local wake, dictation, readback and voice controls implemented. Native-speaker wake/false-alarm trials, broader technical vocabulary and room echo tests remain open. |
| 7 | Capability-aware routing, memory pressure management and model benchmarks | Planned |
| 8 | Plugins (a Minecraft bot trial is in `plugins/minecraft`), MCP, shared workflows, installer, updates and backup/migration | Editable Windows checkout launcher implemented. Fresh-machine WinGet, packaged installer, updates and data migration remain open. |

Model search and engine versions are built; accept them live. Earlier: accept it live (ask before each download): own GGUF on the NVIDIA card, load time, tokens a
second in each mode, a screen task, a picture question, stop while loading, and no engine left after closing. Then the
first run with the recommended model. After that, step 2: search and install models from Hugging Face (design in
`docs/superpowers/specs/2026-11-29-managed-local-engine-design.md`).

The next voice task is to benchmark real Thai speakers, accents and room noise on two microphones. The next overlay task is physical mixed-DPI and fullscreen validation. See [PROJECT_STATE.md](PROJECT_STATE.md) for the handoff and acceptance checks.

Free-form screen requests run through a checked step-by-step agent for local and online models; live multi-step runs on an idle desktop remain to be measured. Fairy now opens any installed Start menu app by Thai or English name, verified by the app's window. Browser searches are verified by the window title. Notepad typing is verified on the real desktop. Freefall replaced the subprocess on 2026-12-21. Repeat live acceptance with the new input path.

Direct website shortcuts and YouTube search work through the default browser. Next, say “เปิดยูทูป” and a YouTube search on the approved microphone and verify the browser's destination from the voice entry point.

The live GitHub-release route with local `gemma-3-4b-it` now answers Thai and English questions in 10–19 s with a saved, dated citation. Next for web research, run Brave and Tavily with authorized test keys and SearXNG with a configured instance on the same Thai and English corpus. Compare source relevance, duplicated reporting, publication dates, and behavior when a provider exhausts quota. Browser automation remains a separate milestone.

The Island now follows the main window to a secondary monitor at the same scaling. Redesign round 1 added press compression, hover light, a gooey stop bubble with real elapsed time, and spring eye reactions tied to real states. Round 2 added the design system, ICU Thai word breaking, a collapsible sidebar, the live dashboard and the chat redesign. Round 3 applied the system to Settings, the model, hardware, activity and voice dialogs and the light theme. The accessibility pass fixed names, roles, Tab order and focus visibility using QAccessible and UI Automation. An audible Narrator check and the physical mixed-DPI checks remain. The spring-driven Island and pointer-following eye are implemented. Next, drag the header while moving the main window between physical monitors at different scaling, then verify the anchor, rounded click-through corners and keyboard focus after leaving a fullscreen application.

Retest the wake-word changes with the user's microphone and spoken “แฟรี่”, then evaluate whether enrollment is needed for other pronunciations.

Use the locally installed Qwen3-ASR engine for faster mixed-language dictation when available. Next, compare time from end of speaking to editable text on the user's microphone across first and follow-up turns.

Fairy's persona is active in text and voice chat. Next, verify an authenticated Claude response with an authorized API key and reuse the existing persona reporting rules when the permissioned workflow runtime is integrated.

NVIDIA and Google Gemini discovery and streaming are implemented. Confirm a live Thai chat with an authorized key for each hosted service.

LM Studio discovery and streaming were reverified with a saved server address that omits `/v1`.

Fairy Island stays compact while awaiting a reply and opens a height-limited preview when answer text arrives.

The thinking indicator now uses a small orbital sparkle. Successful text replies use a short optional pixel chime. The next acceptance check is listening at the user's normal speaker and headset volume and checking the transition from dictation to spoken readback.

The latest-reply card now fits short answers and wraps long code lines in a scrollable body. The next accessibility check is to read and scroll a long reply using only the keyboard and Windows Narrator at 150% scaling.

Fairy Island now tolerates small pointer movements past its rounded edge and reverses a collapse when the pointer returns. Next, repeat the hover and fullscreen checks while moving the main window between two physical monitors at different Windows scaling settings.

Done since: memory about the user (explicit commands and a Memory page) and asking about the screen by hotkey, both 2026-11-22. Next for those: try a real vision model on real screenshots, and consider opt-in learning of facts from conversation with a visible notice.

Also done: tolerance for typos, mis-heard words and wrong keyboard layout in commands, conversation context for the tool decision, and teachable words. Next: try them with real microphone transcripts, make tone-less screen-control wording (for example closing a window) tolerant too, and if the user still wants model training, first collect the user's own corrections (opt-in, local) as the data to train or evaluate with.

Voice: the reading voice now says numbers and English terms and has three styles. Next, follow the plan in PROJECT_STATE.md ("a voice close to Fairy"): a blind listening test of the current voice against VachanaTTS, VaniraTTS and, with a GPU, F5-TTS-THAI on the user's speakers, then a tunable "Fairy" preset on the winner. Voice cloning only from a voice the user owns or has permission to use.

Ideas agreed with the user to do later, not started (2026-11-22):
- **Fairy Vision (started 2026-11-22).** Phase 1 (camera, permission, audit, small camera beside the island, chat command) is built and was tried on the real webcam. Phase 2 (MediaPipe hands, gestures, pose, face points, shown on the page) is built and was run on the real camera; its gestures were not yet tried with a real thumb-up or victory. Next, one phase at a time and tested before the next: 3 object detection and tracking (a YOLO model through ONNX Runtime, licence check first), 4 a local vision model (evaluate SmolVLM2 500M and Moondream: licence, size, speed on the 4 GB GPU; cloud only after explicit consent), 5 the full tool router and voice, 6 gesture control (opt-in, stable for several frames, cooldown, never alone for sensitive actions), 7 the finished page and island animations, 8 measurements (CPU, RAM, GPU, FPS, latency) and recovery tests.
- **Vision after phase 5.** Drive the remaining branches of `window.send` from `routing.route` (it is only the specification of their order today); act on “หยุดพูด” while Fairy talks; then phase 6 (gesture control: opt-in, cooldown, confirmation for sensitive actions), 7 (island animations), 8 (measure CPU, RAM, GPU, FPS and latency; psutil is not installed).
- **Vision after phase 4.** Judge the local vision model on real scenes and, if it guesses too much, try the 500M model or a stricter prompt; keep it loaded between questions if 1.4 s matters. Then phase 5 (one router for camera, voice and chat), 6 (gesture control: opt-in, cooldown, confirmation for sensitive actions), 7 (island animations), 8 (measure CPU, RAM, GPU, FPS and latency; psutil is not installed).
- **Vision after phase 3.** Check objects with real things; then phase 4 (a local vision-language model, to be evaluated for size, speed and licence before adoption), phase 5 (one router for camera, voice and chat), phase 6 (gesture control: opt-in, cooldown, confirmation for sensitive actions), phase 7 (island animations), phase 8 (measure CPU, RAM, GPU, FPS and latency; psutil is not installed). Also: make Fairy's marker-based screen control measurable with a Thai/English routing test set run against the user's real model.
- **Follow-ups from the 2026-11-22 round.** Check the camera questions with a real hand and object; run the persistent screen-control loop on real apps and read its reports; try Serper, Exa and Jina with authorized keys; measure the first seconds after a request (the voice process restarts and is deaf to the name); a wake word that adapts to the user's voice beyond the learned templates.
- **Design follow-ups (2026-11-22).** The Code page, sidebar and Model tests page were redesigned; still to check: light theme, 150% scaling, narrow windows, and the same polish for Home, Chat, Memory and Usage if the user wants it.
- **Training the models (started 2026-11-22).** Built: a fixed six-case eval (`python -m fairy.evals`) and opt-in local collection of good/bad coding examples with redaction. Also built: `fairy.evalgen` (generated tasks, verified runs of a strong model, 22 good examples so far). Next, in order: generate hundreds more and read the provider's terms on training with its outputs; use `/collect on` on real projects and review the labels; add more eval cases (more files, bigger bugs, Thai-only tasks, refusing secrets); a converter from the saved examples to a trainer's chat format; then, on a stronger or rented GPU, LoRA on a 7–14B coding model, tuning the Thai/English speech recogniser to the user's voice and words, and a character voice. Never train on anything that was not redacted and allowed.
- **Code page (built 2026-11-22).** A dedicated page with step cards, plan, inline diff approval, modes, file tree, slash commands, `@` mentions and saved sessions; a 4B local model fixed a planted bug through it. Still to do: a human run, 150% scaling check, a larger model on multi-file work, collapse repeated lines in the report, an OS-level sandbox and a stop key.
- **Coding mode, next steps (phase 5).** Stages 1 to 3 are built (read and explain, approved diffs, tests and approved commands; see PROJECT_STATE.md). Still to do: run it with a real model and record how well it works, add a stop key, show the diff next to a project tree, and consider a sandboxed shell. The original plan was: **A coding mode like Claude Code or Codex.** Reuse the checked step-by-step loop and native tool calling with new tools: read and search files only inside a folder the user picks, edit files with a diff the user approves first, run commands and tests with confirmation, then repeat edit, test and read the result. Keep secret files out of reach and give it a stop key like screen control. Build in stages: read and explain a project, then approved edits, then tests. Small local models such as `gemma-3-4b-it` are expected to be weak at multi-file work, so judge it with a larger or online model, with the usual cloud consent. Open question for the user: help with Fairy's own project or small general scripts, and local or online model first.
- **A packaged app (phase 8).** Not needed while development is fast. Points to settle: the voice extras make the environment large (about 592 MB), user data must live in the user's data folder so updates keep it, and an unsigned build triggers SmartScreen. Until then a desktop shortcut to `Start Fairy.cmd` does the job.
- **A resource-saving mode for local models.** Send fewer past messages, cap reply length, read fewer pieces of big files and send smaller screenshots, with a one-switch setting and a before and after measurement using the new token counts.
| 8 | Hand-gesture control of the real desktop (opt-in, rehearsal first) | Gesture state machine, SendInput output, coordinator with Freefall, HUD, Island, voice commands implemented and tested with a fake mouse. Real cursor trials, the global stop key in use, 30 pictures a second, mixed DPI and several monitors remain open. |

## Fairy's room and beat dance

- Built 2026-12-11, to be accepted live: beat-synced eye, Fairy's room (activity, diary, stickers), model search order and download folder. Ideas not built: a diary written by the model in Fairy's voice, more stickers, a room that looks like a room, non-GGUF model formats.

## Character animation

- Stage 1 (the eye dozes, wakes, glitches, sways, squashes): built 2026-12-11, to be accepted on the real screen.
- Stage 2 (a floating eye that drifts around the screen with no gravity, can be thrown, hides for full-screen apps): built 2026-12-11 ("orb" setting, off by default), to be accepted on the real screen. Perching on windows was dropped.
