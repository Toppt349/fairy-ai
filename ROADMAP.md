# Roadmap

### Hologram mode (2026-12-06)

Done: full-screen projection look, glowing hands, tags, four movable cards, floating real windows (move, scale, close, press named buttons). Next, in this order:
typing into a card (needs a clear focus and consent design), file and folder cards with confirm and undo, translated text over camera text, AR notes, rotating 3D-looking object cards, sound cues.
Left on purpose: true depth (a webcam has none) and any deleting by hand.

### Hand magnet (2026-12-06)

Done: cursor settles on nearby controls. Left on purpose: dragging files and folders by hand (needs a confirm and undo design), a ring drawn on the
locked control, desktop icons (they are not in the top window's tree), full-screen camera background.

### AR (2026-12-06)

Done: ring and label over a control or text on another window; AR window over the camera with Thai labels and "point at the cup".
Left on purpose: AR glasses or a phone camera, 3D anchoring, arrows that follow a moving window (the ring is a snapshot), reading text inside the camera
picture. Next: real-hardware pass (see PROJECT_STATE), then maybe pick the monitor holding the target window for the OCR fallback.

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

### Screen control (2026-12-05)
- Next: replace the Windows-MCP `Snapshot` text with a direct UI Automation scan of the foreground window (only interactive
  controls, short IDs) and measure the token and latency drop; test internal control on real apps and a browser box.

### Phone (2026-11-29)

- Live acceptance with a real phone on the home Wi-Fi: certificate warning, home-screen app, a screen task, the
  screen view. Later, only if asked: voice, approvals on the phone, use away from home.

### Audit follow-ups (2026-11-29)

- Source copy: private GitHub remote `origin` (set up 2026-11-29). Push only when the user asks.
- Split `MainWindow.send` further when its routing next changes (about 300 lines remain).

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

Next for live hand diagnostics, rehearse angled index pinch, ring right-click and fist drag on the physical webcam at 15 and 30 fps, with brief occlusion. Use the observed losses and unintended actions to decide which gesture thresholds need tuning.

Next for the portable launcher, run first and second launch on a clean Windows x64 machine with no Python, including the WinGet prompt, then make and verify one edit in the copied checkout.

Next for screen control, run `python -m fairy.control_bench --repeat 3` on a quiet machine with a second model (the NVIDIA model passed 11 of 12 runs after the fixes in PROJECT_STATE.md), and add benchmark tasks that are not Calculator or Notepad (a browser form, Settings).

Next, measure adaptive desktop timing with a reversible task in a real Windows app. Include a fast screen change, a loading screen and cancellation during loading. Record input count, snapshot time and model time separately. Then add held-out layouts and benchmark at least two local models before deciding whether a reviewed fine-tuning dataset is warranted. Physical webcam tilt and latency verification remain pending.

| Phase | Milestone | Status |
| --- | --- | --- |
| 0 | Initialize Git, document architecture and security, provide quality checks and handoff files | Complete |
| 1 | Native Thai desktop app, guided setup, local/cloud text adapters, switching, streaming, cancellation and persistent history | First functional milestone complete. Live LM Studio verified. Authenticated cloud, live Ollama and Windows 10 validation remain open. |
| 2 | User-provided Fairy eye, event-driven mascot and independent Fairy Island with settings and resource measurements | Native Island, the supplied eye, real status transitions and reduced motion implemented. Layered mascot, configurable overlay and optional fullscreen hiding implemented. Physical mixed-monitor, fullscreen and GPU attribution validation remain open. |
| 3 | Permissioned tool registry, scoped Windows UI automation, cancellation and verified results | Windows-MCP adapter and deterministic route verified on the real desktop: Chrome, Calculator, Paint, missing Edge, switching, and Notepad typing confirmed through UI Automation. Live physical takeover, MCP process reuse and broader target plans remain. |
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

Free-form screen requests run through a checked step-by-step agent for local and online models; live multi-step runs on an idle desktop remain to be measured. Fairy now opens any installed Start menu app by Thai or English name, verified by the app's window. Browser searches are verified by the window title. Notepad typing is verified on the real desktop. A cold Windows-MCP start costs about 5.5 s per turn and each UI tree read about 5 s. One MCP process is now kept for two idle minutes. Warm turns skip that start, and an app launch takes about 4 s. Next, interrupt a typing turn with physical input to confirm takeover, including on a kept session.

The selected model receives Fairy's desktop permissions and Windows-MCP installation status. Natural status questions query the live tools directly. Next, confirm the new zero-step recovery on an idle real desktop and repeat the physical takeover check.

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
- **A packaged app (phase 8).** Not needed while development is fast. Points to settle: Windows-MCP runs on its own Python 3.14 with `mcp_shim.py`, the voice extras make the environment large (about 592 MB), user data must live in the user's data folder so updates keep it, and an unsigned build triggers SmartScreen. Until then a desktop shortcut to `Start Fairy.cmd` does the job.
- **A resource-saving mode for local models.** Send fewer past messages, cap reply length, read fewer pieces of big files and send smaller screenshots, with a one-switch setting and a before and after measurement using the new token counts.
| 8 | Hand-gesture control of the real desktop (opt-in, rehearsal first) | Gesture state machine, SendInput output, coordinator with Windows-MCP, HUD, Island, voice commands implemented and tested with a fake mouse. Real cursor trials, the global stop key in use, 30 pictures a second, mixed DPI and several monitors remain open. |

## Fairy's room and beat dance

- Built 2026-12-11, to be accepted live: beat-synced eye, Fairy's room (activity, diary, stickers), model search order and download folder. Ideas not built: a diary written by the model in Fairy's voice, more stickers, a room that looks like a room, non-GGUF model formats.

## Character animation

- Stage 1 (the eye dozes, wakes, glitches, sways, squashes): built 2026-12-11, to be accepted on the real screen.
- Stage 2 (a floating eye that drifts around the screen with no gravity, can be thrown, hides for full-screen apps): built 2026-12-11 ("orb" setting, off by default), to be accepted on the real screen. Perching on windows was dropped.
