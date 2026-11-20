# Project state

Updated 2026-11-21. The Phase 2 native Island and mascot milestone is implemented on top of the Phase 1 chat app.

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

## Exact next task

Validate optional fullscreen hiding, Premium backdrop fallback, screen-reader access and placement on physical mixed-DPI monitors. Measure warmed CPU, GPU/VRAM and inference tokens/second across all three UI modes with the same local model, prompt and hardware. Model weights/download management, autonomous plan execution, voice input/output and audio-driven mascot states still require backend capabilities. Keep their controls gated until integrated.

For the next Codex session, start in fairy/eye_motion.py for source-mask coordinates and scheduling, fairy/widgets.py for the cached hero surface, fairy/workspace.py for routing and telemetry, and fairy/island.py for native placement. Run the commands in README.md with FAIRY_LM_MODEL set. Use the original local image and compare a neutral frame with the PNG before changing mask geometry.
