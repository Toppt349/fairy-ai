# Architecture

## First desktop milestone

```text
MainWindow or Settings
  → RequestWorker running asyncio off the Qt UI thread
  → ChatProvider and the selected HTTP endpoint
  → Qt signals for deltas, cancellation and final outcome
  → MainWindow and transactional SQLite persistence
```

- `core.py` defines immutable models, normalized error codes, endpoint validation and bounded conversation context.
- `providers.py` normalizes two wire formats into model ID lists and asynchronous text deltas. LM Studio, OpenAI and custom endpoints use Chat Completions SSE. Ollama uses the native streaming chat API. The user chooses a model at runtime.
- `worker.py` owns each network request's asyncio loop and cancels the running asyncio task from Qt. Qt widgets and the SQLite connection remain on the main thread. Live text paints on demand with a short coalescing timer.
- `storage.py` writes the human message and an active response record in one transaction. It updates the response on completion, cancellation or error, and marks any still-active response as interrupted on the next launch. A process lock serializes runs using the same data location.
- `model_files.py` holds the pinned catalogue (`assets/local_engine.json`), the model library, folder scanning and the
  verified, resumable downloader. `local_llm.py` runs `llama-server` on loopback with a new key at each start, passed in
  the environment, inside a job object; `local_settings.py` stores the performance choices. All three are Qt-free.
  `ChatProvider` asks the engine for its address when a request is sent. After a rest the engine has put its model away:
  `LocalEngine.wake` loads it again when the user begins to type or speak (`MainWindow.wake_local_model`). `hub.py` (Hugging Face search) and
  `engine_update.py` (GitHub builds) read metadata only; their files go through the same verified downloader.
  `models_page.py` and `speed_page.py` are the cards of Settings > AI models for all of this. `local_task.Job` runs one
  piece of slow work in a thread that belongs to the main window; `MainWindow.downloads` is the one download at a time,
  so it goes on when the page is left and stops when Fairy closes.
- `packaging/launcher.cs` is `Fairy.exe`: it runs `python -m fairy.start` from the packed runtime. `start.py` needs only the standard
  library, so it can still say why the rest did not load.
- `packaging/fairy.iss` is the installer: its own four pages over the Inno Setup window, with the pictures that
  `packaging/art.py` draws at build time for five screen scales. It copies the program, then runs `python -m fairy.setup_ai`
  from it, which fetches the chosen models with the same verified downloader and prints its progress. What was chosen is in
  `setup.json` in the data folder until all of it is there; `local_task.Downloads.setup` goes on with it when Fairy starts.
- `credentials.py` uses the current user's Windows Credential Manager and keys each record to a hash of its provider and normalized endpoint.
- `window.py`, `settings.py`, `widgets.py`, `appearance.py` and `strings.py` implement the native shell, onboarding, accessibility names, appearance and localization. The default look is flat; glass (a static gradient and tinted surfaces) is a choice (`card_style`).

## Deployment and design decisions

Use Qt Widgets in a single process with PySide6 Essentials. Qt WebEngine and pywebview/WebView2 were considered as ways to host React. This milestone uses one native event loop and avoids an embedded browser and a JavaScript/Python bridge. A standalone FastAPI server would add a listener and a process lifecycle for calls already available in-process. Revisit the API boundary when external clients need it. See [Qt for Python](https://doc.qt.io/qtforpython-6/gettingstarted.html) and [pywebview installation](https://pywebview.idepy.com/en/guide/installation).

Use HTTPX async and SQLite from Python's standard library. The current lifecycle is one cancellable text request at a time. Evaluate LangGraph against the actual checkpoint, recovery and authorization transitions when the first agent workflow is implemented. [HTTPX async client](https://www.python-httpx.org/async/) · [LangGraph](https://github.com/langchain-ai/langgraph).

## Trust boundaries

- Local profiles normalize localhost to an explicit loopback IP. Remote compatible profiles use HTTPS. The OpenAI preset is pinned to its official base URL. Redirects and environment proxies are disabled.
- Settings' discovery action sends a model list request and its credential only. A separate session consent gates transmission of conversation text to a remote endpoint. Model switches retain history, and a different remote endpoint requires fresh consent.
- The app sends at most 12,000 user/history characters and up to 30 prior messages before trimming. It accepts a current prompt of up to 8,000 characters. These are character limits. Context capacity varies by model.
- Provider error bodies are discarded. Assistant Markdown disables raw HTML, link navigation and resource loading. User text is displayed literally. Chat history is readable by the current Windows user and is stored without application-level encryption.
- Future action tools require typed schemas, scope checks, approval where applicable, audit records and verification separate from the model's text. Phase 1 currently performs text requests and local history operations.

## Native Island and mascot

MainWindow owns a separate top-level Qt tool window. Showing or hovering the Island preserves the active application. Explicit activation enables keyboard entry. Quick chat and cancellation go through MainWindow's regular send and stop methods. Window bounds and the rounded native hit mask track the size transition. Idle geometry is event-driven. The reference asset is decoded to a bounded pixmap and shared across both windows. Preferences use the existing SQLite table.

The Island uses three elapsed-time springs in `spring.py` for opening and resisted drag on two axes. The top-level geometry and native rounded input region follow the painted capsule. Header gestures use global pointer coordinates so the moving window cannot feed its own displacement back into the gesture. Pointer gaze uses the same spring equations and cached layers of the user's image. The Island receives local Qt pointer events and runs frame timers only during movement. Eco and the motion toggle bypass the springs. The visible model and activity come from MainWindow's selected profile and request worker.

The expanded header gives status and the clickable model name a shared text column. The quick switches use a separate native Qt layout and leave a fixed gap before the microphone. The same right-hand slot shows the activity animation while preserving the microphone's keyboard and pointer target. The layout computes the text width from the visible switch count, so enabling hand control cannot place a button under the model link.

The Island silhouette is the union of the capsule, an optional stop bubble and a metaball Bézier neck. The same path drives painting and the native mask, so only visible glass receives input. Press, hover and bubble springs share the Island's motion timer, which stops when every spring settles. Browser-only animation libraries such as Motion, fluidkit and gooey-react were evaluated. They need a DOM, so their techniques are reimplemented with `QPainterPath` and `Spring`. The eye's reaction springs move the whole layered emblem. Its state animations reuse the existing layers, and the glint returns to its original position after each lap.

Design tokens and the stylesheet live in `appearance.py`. Icons are path-drawn in `icons.py` and cached per colour, size and device pixel ratio. Dashboard cards paint their content from live state, so there are no placeholder values. Dialogs are composed from `dialog_header`, `section_card` and `Toggle` in `widgets.py`; `material.style_titlebar` colours the native caption. Thai wrapping relies on zero-width spaces from Windows ICU word boundaries. They exist only in rendered documents; persistence and copy paths use the original text.

## Attached files

The Code page (`code_page.py`, `code_cards.py`) is a second front end for the same `CodeAgent`. `CodeRunner` (a `RequestWorker`) runs the agent on a thread and forwards each event by signal; `CodePage.handle` turns events into cards and approvals come back through an asyncio future, so the agent waits on the user's click inside the card. Sessions are plain event lists saved as JSON and rebuilt into the same cards. `stuck_in_a_loop` in `coder.py` compares each (action, observation) pair with the last one to nudge and then stop a model that repeats itself.

`Voice` can write into any box that offers `text()`, `set()` and `say()` (`Voice.target`); the Code page's `Dictation` is one, so dictation reuses the same voice process and never auto-sends there. Permission modes in `coder.py`: `ask`, `edits`, `auto` (edits plus commands that do not match `WARNED`), `read`; `REFUSED` commands and secret files are refused in every mode.

`evals.py` is the model benchmark: each `Case` is built in a temp folder, run through the same `CodeAgent` in auto mode, and judged by `judge` (the project's tests, an optional hidden snippet, answer keywords, protected files by hash), never by the model's words. `code_examples.py` turns a finished Code page turn into a redacted, labelled JSON example when the user has switched collecting on; both only write under the app data folder.

`code_history.py` draws the Code page's session list from plain summaries of the saved session files (search and grouping never reread them) and leaves every change to `CodePage`. `evalgen.py` builds cases from `Template`s and feeds them to `evals.run_case(keep_events=True)`; `collect` stores each run through `ExampleStore` with the judge's label.

`nav_order.py` holds the two sidebar groups (the daily entries and those under "เครื่องมืออื่น") and the pure ordering logic (a saved flat list of routes applied inside each group); `MainWindow.arrange_nav` puts the existing `NavButton`s into `nav_box` in that order. `bench_page.py` runs the model tests from the UI through a `RequestWorker` subclass and reads the same JSON results as the command line. `code_widgets.py` has the Code page's joined `Segmented` control and `Welcome` screen.

`settings.py` is a page of the main window, not a dialog. `MainWindow.area` holds the sidebar with the pages, and `Settings` on top while it is open. `Settings.PAGES` puts the cards into seven sections. `save_now` stores everything and returns the first thing it could not store; it runs after each change, when a typed field is left (`watch_typing`), and on leaving (`finish`). The signal `applied` makes `MainWindow.apply_settings` use the new values, and `left` closes the page. A change of language or theme builds the page again (`reopen_settings`).

Fairy Vision lives in `fairy/camera/`. `CameraService` is the only place that opens the camera: it asks `Privacy` (ask/always/never, plus an audit trail), starts a `CameraWorker` thread (OpenCV capture kept apart from everything else, one newest-frame slot, preview frames dropped when the window is busy, reconnect then give up honestly) and publishes states and preview images by Qt signals that always go to bound methods of QObjects (a lambda would run in the camera thread). The Vision page, the small camera beside the island (`IslandCamera`, its own top-level window that follows the island) and the chat/voice commands (`router.camera_intent` and `router.reply`, run before the desktop-control and model paths) all go through it. Later phases read `latest_frame()` (fresh frames only).

Routing (Vision phase 5): `routing.route(text, Context)` runs every tool's own check in one fixed order (camera, coding, teach, memory, deck, translate, screen look, PC command, web, chat) and returns the first match with the others in `also`; `voice_command` recognises only the voice-only words that end the talk. `window.send` uses it for the camera branch and stores the result as `last_route`.

Local vision-language model (Vision phase 4): `vlm.VisionLanguageModel` runs three ONNX sessions (vision encoder, token embedding, merged decoder with a key/value cache) with the `tokenizers` library; the picture is fitted into 512x512 with a mask, its 64 feature vectors replace the 64 `<image>` token embeddings, and the answer is decoded greedily. `router.vlm_answer` runs it through `ask_in_background` (a QThread and a local event loop) after the hand and object detectors and before the picture route; `window.send` gives the English answer to the chat model as a bracketed note in the prompt.

Objects (Vision phase 3): `ObjectDetector` (onnxruntime, YOLOX-Tiny, letterboxed 416x416 BGR input, raw output decoded in numpy with per-kind NMS) is the tracker behind the layer `objects`; `ObjectTracker` follows boxes by IoU per kind, smooths them, and calls a thing stable after 3 pictures; `held_by_hands` compares object boxes with hand boxes. Barge-in: while `Conversation` is in `speaking`, `feed` keeps the newest 3.2 s, checks every 0.4 s for a clear call (`level() == "yes"`) and then `enter("listening")`, which sets the playback's interrupt token. Tool awareness: `model_capabilities` describes the tools to the chat model; `ChatWorker.stream_answer` holds back the first words of an answer until it is clear whether it is `[[CONTROL: goal]]`, and if so `run_desktop` runs the same controller as a routed request.

Camera questions: `window.send` asks `camera.router.camera_intent(prompt, live)`; a camera-only question (fingers, gesture, arms) or one that names the camera is answered by `router.run`, which opens the camera through the service (permission, indicator, audit), switches one analysis layer on for the question and off again, reads fresh results and describes them; a view question returns `Answer(picture=True)` and the window attaches one fresh frame as a temporary image for the chat model. Screen control (`agent.Agent.loop`) keeps a failure count that a working step resets, a list of what failed (`lessons`) that goes into pushbacks and the final report, and answers a first “stuck” or a loop with a request for another way before it believes either. Web research (`research.Research.run`) takes from every channel either addresses to open or `Source` objects already read (excerpts, abstracts, repository facts); `keyless` adds the specialist channels by topic.

Phase 2 of Fairy Vision: `VisionAnalysis` (owned by `CameraService`) starts an `AnalysisWorker` only while the camera is live and a layer is on. The worker takes the newest picture from the camera worker (a stamped copy, never a queue), mirrors it, and hands it to an `Analyzer` that creates each MediaPipe tracker lazily, gives back the ones whose layer is off, turns landmarks into fingers, palm side, pinch and movement (`geometry.py`), and raw gesture labels into stable gestures with cooldown (`gestures.py`). Results go to the page by a queued signal; the worker reads a settings snapshot, never SQLite. The wake word is decided by `WakeJudge` (clear, close, said again) from the graded verdicts of the keyword spotter and of the learned voice.

`attachments.py` validates a file at drop time (suffix, magic bytes, size up to 1 GiB, text decoding) and keeps only a path for anything over 32 KB or not plain text. `documents.py` reads on demand, off the Qt thread: text is sampled evenly, Office/OpenDocument/RTF are streamed from the zip with the standard library under an unzip cap, PDF uses an optional lazily imported `pypdf`, and pictures are shrunk to JPEG. `summarize.py` maps each piece to notes with the active provider and folds them, reporting coverage; files that are short together (6,000 characters for a local model, 30,000 online) go to the model whole. `tables.py` adds up CSV and Excel columns, groups and months from every row, and its totals stand before the text. `folder_files.py` counts and lists an attached folder and quotes the files nearest to the question (never those named like secrets). `video_files.py` gives a video as a local transcript and a few still pictures. The window keeps the notes and pictures of the last attached files for the next questions in the same chat, for the same endpoint or a local model only. `worker.py` feeds the notes (or the pictures, via `Message.images`) to the answer and skips web search for such messages. The island shows progress through the worker's `progress` signal.

## Translating the screen

Presentations: `deck_agent` finds the request and makes the deck in small model steps (search terms, outline, one slide at a time) over the evidence `deck_sources.gather` collects from allowed sources (web research, Wikipedia, free-licensed Commons pictures, World Bank, OpenAlex; Wikimedia is read through `research.wikimedia_json/bytes` with `urllib`). `deck_model` cleans what the model wrote into `Slide`/`Deck`; `deck_layout` turns a deck into scenes of plain shapes with measured text; `deck_preview` draws a scene with QPainter and `deck_pptx` writes the same scene with python-pptx. `deck_store` keeps each deck in the app data folder (file, JSON, pictures, contact sheet); a ```deck block in the reply shows the sheet through `rich_text`, and `fairy-deck:` links are handled by `MainWindow.deck_action`. `DeckWorker` runs it in the background.

`memory.py` also holds the categories, `classify`, the first filter `worth_learning`, the learning prompt, `parse_learned`, `accept` and `recall`; `Storage.memory_items` returns `Memory` rows (the table gained `category`, `importance`, `uses`, `last_used`). `MainWindow.learn_from_turn` keeps a `style_wish` at once and otherwise notes the turn in the table `unlearned`; `learn_waiting` (the minute timer) runs one `RequestWorker` for all noted turns after `LEARN_PAUSE` without chat, `memory_learned` stores what `accept` allows and `show_memory_note` announces it. `Storage.add_memory` asks `memory.outdated` which row the new fact replaces; that row stays hidden (`replaced_by`) until `undo_memory` brings it back or `delete_memory` removes both. Wishes also travel in `Persona.wishes`: `instructions()` drops the lines they contradict, and for a model on this PC `ChatProvider.stream` repeats them right before the last message (`Persona.in_the_chat`). `memory_graph.py` (pure) computes the links and each memory's fixed place in the brain; `brain_view.BrainView` draws it in 3D with QPainter and the Memory page hosts it.

`companion.py` holds the pure rules (`blocked`, `directive`, `clean_remark`, interval helpers) and the `Companion` runner: a single-shot `QTimer`, the same hide-windows-and-grab sequence as the screen look, one `RequestWorker` that streams a short remark from a `ChatProvider` labelled "companion", and `MainWindow.say_remark`, which stores it with `Storage.add_remark`, shows it on the island and speaks it. `ChatProvider._alternating` and `chat_context` keep chats that Fairy started valid for every chat template.

`thinking3d.py` holds the twenty 3D thinking pictures (`SHAPES`; `paint` draws the one named by the preference `thinking_shape`, `blocks` being the old one) and `shape_picker.py` the tiles that choose it in settings. The chat bubble (`TypingDots`) shows the same picture until the first words. `loader25d.py` draws the music bars and the thinking blocks from the time alone; `ActivityDots` picks one by `mode`, and both thinking and working are the chosen picture. `media_session.MediaWatcher` polls Windows' media session in a thread and `MainWindow.track_changed` hands the track to the island, which shows the music only when nothing of Fairy's own is going on.

`charts.py` reads a ```chart (JSON) or ```flow (lines) block into a small checked structure and draws it with QPainter into a QImage (cached by block, theme, width and pixel density). `rich_text.show_markdown` swaps each such block for a marker line before `setMarkdown`, then replaces the marker by the picture, turns `[!TIP]`-style quotes into boxes, and polishes; `RenderedMessage` keeps what the pictures say (`drawings`) for copying and redraws them when its width changes. `persona.DRAWINGS` is added to the model's context by `MainWindow.prepare_chat` only when `wants_drawing(prompt)`.

`rich_text.polish` restyles the QTextDocument that `setMarkdown` builds (tables, headings, code, quotes, spacing) from the theme palette. `RenderedMessage.display` calls it, `MainWindow.flush_stream` re-renders the whole reply through it on a timer whose interval grows with the render time, and the island's `ReplyBrowser.finish_markdown` calls it too. `persona.FORMATTING` tells the model when to use tables and lists; `thai_speech.prepare` turns table rows into spoken lists.

Reading aloud: `voice_audio.local_audio` prepares the text once (`thai_speech.prepare`), then `clear_voice.ClearVoice` says whole phrases, Thai and English together (`thai_speech.phrases`, `thai_sounds.Reader`, two ONNX graphs whose weights are the author's `model.pth`). When that voice is missing, switched off or fails, `thai_speech.pieces` goes to the older Piper voice and then to Windows. One voice is loaded at a time and let go after 30 seconds. `ahead` makes the next piece in a thread while one is played.

Whether Fairy speaks is one question, `window_tools.speaks`, and one switch, `set_speech`; the Island's two buttons, the spoken command (`routing.speech_command`) and the settings all use it. `voice_tts` is speech after talking to her, `voice_read_all` after typing too; while speech is off that second wish waits as "later". A live session has its own switch (`live_mute`) and leaves these alone. `speak.onnx` takes `tune`: how high the voice is, and how much of its rise and fall is kept.

The coding mode (`coder.py`, `code_tools.py`, `code_ui.py`) reuses the screen agent's pattern: `CodeAgent` asks the provider for one JSON action per turn (`agent.parse_action`) and carries it out through `Workspace`, which owns every rule about paths, secret files, edits, checkpoints and commands. Changes and non-test commands go through an approval callback; `ChatWorker.run_code` turns it into a signal to the Qt thread (`MainWindow.show_approval`, the `Approval` dialog) and waits on a future answered by `answer_approval`. The closing report is built from what `CodeAgent` recorded, not from the model's text. `MainWindow.coding_request` recognises "โค้ด:" and "code:", and an online model needs a per-folder consent before any file content is sent.

`translating.py` recognises the request and builds and reads the numbered-line prompts. `screen_ocr.py` reads the screen picture with the Windows OCR engine through PyWinRT. `screen_translate.py` runs OCR, picks the lines, asks the model in batches and retries missing lines, off the Qt thread in a `RequestWorker`. `translate_overlay.py` samples the colours around each line and paints the translations in a window that is transparent to input, plus a small bar that follows the lower edge of the Island. `MainWindow.start_translation` ties it together and records the turn through `send(local_text=…)`.

## Looking by itself

`looking.wants_screen()` decides from the words alone (tone marks ignored). `MainWindow.send()` then calls `look_then_send()`, which asks consent for an online model, hides Fairy's windows for 220 ms, takes the picture with `screen_ask`, attaches it as a temporary image and sends the message again with `looked=True`. The persona prompt covers the cases the rules leave out by teaching the model to ask with `ASK:` whether to look.

## Questions to the user

`asking.py` defines the `ASK:` reply format, its parser and the rule against asking twice in a row. The persona prompt teaches models the format; the screen agent has an `ask` action whose `DesktopError("desktop_agent_ask")` carries the same format. `MainWindow.finalize` parses the finished reply, shows buttons under the chat message and on the island (`FairyIsland.show_question`), and remembers the screen goal so an answer continues it. The stored message keeps the ASK lines.

## Tolerance for slips

`tolerant.py` is pure text logic: `variants()` builds corrected readings of a message, and `desktop_control.command()` and `memory.command()` try them only after the strict patterns fail, accepting a reading only when it becomes a clear command. Taught words (`aliases` table) are applied to the text used for routing, never to the chat message. `ChatWorker(recent=…)` passes `tolerant.recap()` of the last turns to `control_intent` and to the agent as background.

## Memory and screen questions

`memory.py` holds the pure rules: command patterns, secret detection, forget matching and choosing which memories fit the model's budget. `Storage` keeps them in the `memories` table. Chat commands are answered locally by `ChatWorker(local_reply=…)`; otherwise `MainWindow.memory_context` puts the chosen memories into `ChatProvider.memory_context`, which `stream()` appends to the instructions as background data. `screen_ask.py` takes the screen picture under the mouse and writes a temporary JPEG that the normal image attachment path reads; the window deletes it when no chip or request needs it. A second `StopHotkey` instance with its own id handles the ask key.

## Token usage

`ChatProvider` records a `usage.Call` for each request (the model's reported counts, else a marked estimate) in `provider.calls`, tagged with `provider.kind`, which `worker.py` sets as the turn moves between chat, file summaries, screen control, web search and routing checks. The Qt thread stores them with `Storage.record_usage` in the `usage` table once a turn ends (the worker thread never touches SQLite). `usage_page.py` paints the Usage page from the aggregation queries; `usage.py` holds the pure helpers.

## Web research

`research.py` owns the question policy, provider registry, HTTPS reader, evidence budget and short in-memory cache. The ordinary cancellable chat worker handles optional model classification and research before invoking the selected provider for synthesis. For a question that leans on the chat (`follows`) a local model writes the search words; for an online model the question before is put in front. A local request that does not fit its context is sent again with less (`providers.lighter`). `sums.py` works arithmetic out before any research: a plain expression by itself, a word problem from the formulas a local model writes; its evaluator accepts numbers, names and a fixed list of functions only. No model-generated URL or tool call is executed. The website reader validates the resolved public address, pins the TLS connection, honors robots rules and revalidates up to two redirects and rejects compressed responses and non-HTML content. It does not load subresources or execute scripts. Only titles, URLs and known dates from retrieved evidence are written with the final response. The Qt view accepts link clicks by checking that response's retrieved URLs.

With a local chat model that model still decides about doubtful questions (`ChatWorker.needs_evidence`); with an online one the rule `research.worth_checking` does, so a question costs one request.

`ChatWorker.answer_or_switch` moves a chat answer from an online model to one on this PC, never the other way. The worker gets a callable (`spare`) that picks the model only when it is needed; `providers.RESTING` remembers in memory which online model is out of requests.

The settings consent covers the current eligible question sent to search services. Existing remote-model consent covers sending chat context and retrieved evidence to the selected inference endpoint. Offline mode permits loopback inference and disables remote discovery and requests.

## Scoped Windows control

The Freefall button and explicit control prefixes select the agent route before local shortcuts. ChatWorker uses Agent.run and freefall/drive.py to run the supplied Freefall Brain, streaming parser, Capturer, SafetyGate and Executor. Fairy supplies a provider adapter, UI Automation context, selected display masking, Qt approvals and a separate screen verification request. The old JSON loop remains available to injected test connections. Saved replay, local shortcuts and Gemini Live have separate transports sharing the Windows session. Gemini Live can hand a whole job to this loop with `screen_task` (`live_bridge.py`, `window_live.py`) and gets the checked result back as a note. When its quota is used up, `window_live.go_on_here` lets the session go on with the local microphone. There, words that the patterns refuse go to `freefall/loose.py`: the small text model of `picker.py` names one of a fixed list of harmless orders, or none, and `voice_ui.carry_out` sends it on. When the local model is stuck, or its own certainty for a click is below `SURE`, `Planner.helped` asks the provider in `control_helper` through `freefall/helper.py`: text only, at most 3 times per run. The selected vision provider receives screenshots on planning and verification turns after cloud permission. A physical takeover or a changed target blocks further input.

`desktop_control.py` recognizes explicit supported commands before the model or web paths. A single `freefall.session.Host` grants an exclusive in-process lease per turn. The Qt-free Windows port uses tagged SendInput events and listen-only hooks for physical takeover. The lock also covers Live and replay. The deterministic plan uses app and UI observation as verification gates. Notepad typing targets the observed editor in a fresh tab. Screenshots remain in the open chat view. In later chat requests, a desktop or game-bot turn keeps the user's own words; a model on this PC also gets each result cut to 300 characters and marked as reference data (`core.add_machine_reply`), while an online model gets only a fixed note, so window titles, screen text and game text stay on the PC. Home, project and screen-reading turns are still excluded.

Orders that Windows can carry out itself never reach the model: opening an app, a window's size (`window_command`), a page of Windows Settings (`settings_command`, a fixed list of `ms-settings:` addresses) and scrolling (`scroll_command`). `freefall.drive.drive_one` reads the same functions, so a step of a longer order takes the same way. Scrolling uses the session's validated wheel input over the pinned window and compares two pictures of it; the pictures stay in memory.

The Notepad route requires an exact Start menu entry and verifies the foreground handle, tab count and editor text independently through a PowerShell UI Automation probe. Freefall routes click, move, drag, scroll, keyboard and Unicode commands through the same validated dispatcher. The session pins the observed foreground handle, rejects a changed monitor layout and checks for takeover during typing and dragging. Pause releases the monitor. Exiting a lease releases pressed inputs and hooks. A partial input failure stops the turn.

The Live bridge uses Freefall ChangeGate before JPEG encoding and requests a fresh frame after actions. It rejects ambiguous control names, missing frames and failed chains. Fairy retains provider selection, cloud consent, UI and voice. The external chat MCP registry is independent.

`agent.py` handles free-form screen requests for any chat provider. It does not depend on native tool calling.
- Each turn the model gets a compact view built from Freefall `Snapshot`: the front window, other windows and up to 36 numbered elements of the front window. It replies with one JSON action; Fairy executes it and observes again.
- `ChatProvider.stream` accepts a system prompt override, so the loop does not inherit the chat persona. `ChatProvider.act` asks for one action through native tool calling (OpenAI-style `tools`, Claude `tool_use`, Ollama tools) and reports when the server does not support it. `Message.images` carries JPEG screenshots in each provider's format; they are never stored. `vision.py` shrinks a Freefall screenshot to a small JPEG.
- The user picks the mode (`MainWindow.control_only`), no model guesses it. Chat mode never controls the PC; it may look at the screen (`should_look`) and run a job in Fairy's own browser. Control mode takes clear orders: a wording that is only `maybe` is refused, or asked back when `guess.read` finds a slip of the keyboard. With only the launch permission, `turn_route` lets control mode open apps and websites and refuses the rest. A phone that may control has no mode buttons: `PhoneBridge.wants_control` picks the mode for its message and `give_back` restores the PC's. In armed mode the voice process wakes on either the built-in English keyword spotter or `wake_voice.py`, which compares a short isolated utterance with MFCC templates learned from the user (DTW, a few milliseconds per check) stored under the Fairy data folder. The agent can be limited to chosen displays (`displays.py`): it passes `display` indices to `Snapshot` and `Screenshot` and refuses points outside them. An optional pointer callback drives `ai_cursor.py`, a click-through overlay in the Qt thread that is fed by a worker signal; its window is left out of screen captures, so its motion never counts as a change of the page; `say` puts the step beside its eye, and only when captures do not see it. `copilot_overlay.py` only points at things (frame, circle or arrow with a label). Everything that floats is painted with `island_view.shell` and `letters`. `tray.py` is the icon beside the clock and its panel: `moment` names what Fairy does in one word for the sign, the words and the buttons, it is asked again at the end of `FairyIsland.sync` and once a second (the microphone changes without telling the Island), and every button calls the command the Island's button calls. `hotkey.py` owns the global stop key through `RegisterHotKey` and a native event filter. The loop refuses risky clicks, secret fields and dangerous shortcuts, rejects non-public URLs, and stops on repeats, bad replies, the step cap and the time cap. The ownership check and pause run before every input.
- The final text is built by Fairy from the executed steps and the front window, not from the model's claim.

Launch-only commands have a separate opt-in and do not use Freefall.
- Exact aliases such as YouTube, Gmail and Google Maps, and validated HTTPS destinations, open via the system browser. The response confirms Windows accepted the dispatch. Offline mode rejects the website route before execution.
- `arrange.py` reads orders such as "ย้าย Chrome ไปจอ 2" and "แบ่งจอ Chrome กับ Spotify" into `Spot`s and lets Windows move the windows. It never asks a model and never uses the mouse.
- `apps.py` reads `shell:AppsFolder` (names and AppUserModelIDs) in a background thread. It resolves a spoken name through exact words, a Thai alias table and strict close-spelling matching, and reports ambiguity.
- The app is started through its AppsFolder ID, as the Start menu does. A browser search instead runs the browser's App Paths executable with a Google results URL.
- Success needs a new or newly focused top-level window that belongs to the app by title or program file. A search needs that window's title to carry the query.
- Typing still launches Notepad through Freefall with an exact Start-menu name.

## Local voice

Dictation keeps one draft owner per utterance. Pressing either microphone selects that editor. A wake event selects the visible Island when the main draft is empty. Partial recognition, user edits, final submission and optional readback retain that choice.

If a supported installation is present (`D:\FAIRY\assets`, `FAIRY` beside the project, or `%LOCALAPPDATA%\Fairy AI\asr\assets`), the dictation decoder starts Qwen3-ASR with the installed llama.cpp engine on CPU. It uses an authenticated loopback-only endpoint with audio encoded from memory. A Windows job object ties the engine process to the lifetime of the voice worker. The engine stays loaded during active follow-ups. Whisper takes over if the installed engine cannot decode or start. The wake word and endpoints of speech still use the existing capture path.

The Qt shell owns the optional voice process through QProcess. The process opens one input stream, runs the PocketSphinx endpointer on 30 ms PCM frames and checks short candidate utterances against a keyword and an unrestricted decoder. Accepted calls activate a bounded conversational listening window. Whisper multilingual INT8 and Silero VAD load on demand. A single background decoder produces provisional and final text while the audio loop continues to capture and accept interruptions. Final decoding reuses the encoder output for language detection and transcription.

In a live session in Control mode, `Voice.open_early` reads the provisional text with `desktop_control.early_launch` and lets `apps.open_ahead` open the installed app an order begins with. `apps.launch` waits for an app on its way, so the finished order starts no second copy.

Only state and recognized text cross the local pipe. The UI protects edited drafts, routes sending through the regular chat consent path. While a job runs, the process keeps waiting for the name; the phrase after it is matched by `routing.busy_command` (stop, status, pause, resume), never typed or sent to a model, and a screen-control job is held until it is understood. Readback uses Windows speech synthesis or a separately installed offline Thai voice. Standalone readback opens only the output device. Disabling voice terminates the interpreter that owns the audio handles. The wake setting always starts off in a new application session.

## Fairy personality

`persona.py` defines the shared identity, communication, humor, and verified status reporting rules. SQLite stores the three explicit style preferences separately from chat history. Each new chat request reads the current personality through the same ChatProvider entry point. The adapters use a system message for compatible chat and Ollama and the top-level system field for Anthropic Messages. Voice uses the same conversation path and applies the preferred form of address to the local wake greeting.

## Translating through the camera

`camera/ar_text.py` watches the camera (`find`) until two readings share half of their words, or takes the best one after 25 s. Each reading is the
sharpest of four pictures, enlarged and sharpened, read by Windows' OCR (`screen_ocr.recognize`, which also says how far the text is turned). The picture
is turned straight, read again, cut to the text, and lines of one sentence are joined into a `Block`. `draw` covers each block with the colour around it
and writes the translation there, larger than 12 px always. `ArView` holds the still and runs it in a `RequestWorker`; closing the window or the camera
cancels it. `MainWindow.translator` picks the model for this and for the screen: the chosen one, but the small Gemma of `freefall/picker.py` for Holo.

## Hand control

`camera/handcontrol.py` turns the hands that Fairy Vision already tracks into mouse `Action`s (a pure state machine: One-Euro
smoothing, an active zone, a cursor frozen where it was aimed while a click is made, short pinch = click, held = drag, a
hysteresis band and cooldowns). `camera/mouse.py` carries them out through SendInput (`WindowsMouse`) or only remembers them
(`DryRunMouse`), always behind `InputCoordinator`, whose owner is `none`, `hand` or `mcp`: Freefall's screen control and
hand control can never move the mouse together, a held button is released whenever the owner changes, and only the user's
open palm (or the page/Island button) gives the mouse back to the hand. `camera/handservice.py` is the opt-in switch: it
starts paused, listens to `vision.result`, asks the analyser for a quick profile while on, registers the global stop key,
and switches off with the camera. `camera/hud.py` is a click-through overlay that paints only what the controller knows.

What makes it steady, and where: `Analyzer.name_hands` keeps the side a hand was first given and its smoothing through a
missed picture. `HandController.follow` aims with the palm plus the fingertip's reach from it, and keeps the reach while thumb
and finger close, so a pinch does not move the cursor. `geometry.Contact` decides that two fingertips touch: a fixed limit,
or a gap that has shrunk to well under what it just was for two pictures, because the model guesses depth badly. `shut`
knows a closed hand by its fingertips near the wrist. A closing fist passes through a pinch, so with "fist = drag" what it
was is decided by what follows. The dead zone is a string that draws the cursor along. `tools/hand_bench.py` measures all of
it with made-up hands (rest, lag, aim, clicks, idle, fists, drags): run it before and after changing any number here.
