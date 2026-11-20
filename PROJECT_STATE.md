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

## Exact next task

Run the Island on two physical monitors with different Windows scaling. Move the main window between monitors during streaming, minimize it, open a fullscreen application, and exercise quick chat, cancellation and keyboard focus. Record placement, activation and hit-test results. Implement optional fullscreen auto-hide and verify that the prior enabled state returns on exit. Repeat the GPU measurements with Windows Performance Recorder if process counters are unavailable.

Run the commands in README.md with FAIRY_LM_MODEL set to an available local chat model. Inspect fairy/island.py for native geometry and input, fairy/mascot.py for the cached asset and fairy/window.py for worker state wiring.
