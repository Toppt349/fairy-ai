# Roadmap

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
| 8 | Plugins, MCP, shared workflows, installer, updates and backup/migration | Planned |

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
- **Design follow-ups (2026-11-22).** The Code page, sidebar and Model tests page were redesigned; still to check: light theme, 150% scaling, narrow windows, and the same polish for Home, Chat, Memory and Usage if the user wants it.
- **Training the models (started 2026-11-22).** Built: a fixed six-case eval (`python -m fairy.evals`) and opt-in local collection of good/bad coding examples with redaction. Also built: `fairy.evalgen` (generated tasks, verified runs of a strong model, 22 good examples so far). Next, in order: generate hundreds more and read the provider's terms on training with its outputs; use `/collect on` on real projects and review the labels; add more eval cases (more files, bigger bugs, Thai-only tasks, refusing secrets); a converter from the saved examples to a trainer's chat format; then, on a stronger or rented GPU, LoRA on a 7–14B coding model, tuning the Thai/English speech recogniser to the user's voice and words, and a character voice. Never train on anything that was not redacted and allowed.
- **Code page (built 2026-11-22).** A dedicated page with step cards, plan, inline diff approval, modes, file tree, slash commands, `@` mentions and saved sessions; a 4B local model fixed a planted bug through it. Still to do: a human run, 150% scaling check, a larger model on multi-file work, collapse repeated lines in the report, an OS-level sandbox and a stop key.
- **Coding mode, next steps (phase 5).** Stages 1 to 3 are built (read and explain, approved diffs, tests and approved commands; see PROJECT_STATE.md). Still to do: run it with a real model and record how well it works, add a stop key, show the diff next to a project tree, and consider a sandboxed shell. The original plan was: **A coding mode like Claude Code or Codex.** Reuse the checked step-by-step loop and native tool calling with new tools: read and search files only inside a folder the user picks, edit files with a diff the user approves first, run commands and tests with confirmation, then repeat edit, test and read the result. Keep secret files out of reach and give it a stop key like screen control. Build in stages: read and explain a project, then approved edits, then tests. Small local models such as `gemma-3-4b-it` are expected to be weak at multi-file work, so judge it with a larger or online model, with the usual cloud consent. Open question for the user: help with Fairy's own project or small general scripts, and local or online model first.
- **A packaged app (phase 8).** Not needed while development is fast. Points to settle: Windows-MCP runs on its own Python 3.14 with `mcp_shim.py`, the voice extras make the environment large (about 592 MB), user data must live in the user's data folder so updates keep it, and an unsigned build triggers SmartScreen. Until then a desktop shortcut to `Start Fairy.cmd` does the job.
- **A resource-saving mode for local models.** Send fewer past messages, cap reply length, read fewer pieces of big files and send smaller screenshots, with a one-switch setting and a before and after measurement using the new token counts.
