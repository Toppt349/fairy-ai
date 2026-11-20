# Project state

Updated 2026-11-21. Phase 0 and the first functional Phase 1 milestone are implemented.

## Working

- `Start Fairy.cmd` opens a native Windows chat window. The default interface is Thai, with English and light and dark themes available in settings.
- Model discovery and manual model IDs support LM Studio, Ollama, OpenAI and OpenAI-compatible chat endpoints. Text streams off the UI thread. The user can stop receiving a response or switch models.
- Conversation search, reopening, deletion, Markdown responses and interrupted response states are backed by local SQLite. The app separates provider credentials from history and asks for consent before sending history to a remote endpoint.
- The shell uses static glass styling. Native background blur and transparency controls are pending.

## Verification

- On Windows 11 build 26300, Python 3.12, Ryzen 7 4800H and PySide6 Essentials 6.11.3, the launcher opened the main window. One idle sample measured **697 ms** to a visible window title, **88.3 MiB** working set, **44.1 MiB** private memory and no measurable CPU-time change over five seconds. This is a single local observation of the desktop process, excluding the separate model server.
- `python -m unittest discover -s tests -v` with `FAIRY_LM_MODEL` ran **12 tests**. The live desktop test discovered and streamed a Thai reply from LM Studio using `gemma-3-4b-it`, then verified the saved response after reopening the database.
- The suite also exercised model switching, cancellation, history lookup, credential storage, session consent and provider errors. OpenAI-compatible SSE and native Ollama NDJSON used controlled test responses. `pip check`, Ruff lint and format checks passed.
- Captured and inspected the Thai welcome page and setup dialog. The host has a 1920×1080 display. Window-size checks exercise smaller and larger geometry on that host.

## Validation still open

- Authenticated live OpenAI, live Ollama and live llama.cpp tests need those servers or credentials. Windows 10, multiple monitors, DPI above 100% and low-memory behavior need separate environments or manual runs. GPU/VRAM, frame-time and inference-overhead benchmarks remain open.
- Match the Phase 2 mascot to the user's original Fairy eye image. The attachment supplied for Phase 1 contained the specification.

## Manual acceptance checks

1. Launch through `Start Fairy.cmd` from Explorer. Check dragging the title bar, minimizing, maximizing, restoring, resizing and using Tab, Ctrl+N and Ctrl+Enter.
2. In model settings, discover models from an active server. Send two prompts in the same conversation, switch models, stop a long response, close and reopen the application, and search for a phrase from the conversation.
3. For an authorized cloud test, use a development API key and nonsensitive text. Decline transmission first and verify no turn is created. Then allow it and verify a streamed response. Reopen the app and confirm consent is requested again.
4. Repeat at 1366×768 and 1920×1080, with Windows scaling above 100% where available. Record OS version, scaling and measurements in this file.

## Exact next task

Build Phase 2's independent native Qt Fairy Island window and expose a functional show/hide setting. Connect its collapsed status to the real idle, waiting, streaming and final chat events. Verify that bounded hover expansion does not steal focus or block clicks outside the painted region, including secondary monitors and DPI scaling. Add the user's original eye asset as a replaceable local file when supplied, then measure the overlay's idle cost with and without animation.
