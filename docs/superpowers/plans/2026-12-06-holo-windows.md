# Hologram phase 1: real program windows as floating cards

**Goal:** In hologram mode, pictures of real program windows float as cards: move them, scale them (two pinching hands, wheel, +/-), close them (×), and pinch-tap a named button on a card to press it in the real window.

**Architecture:** `fairy/camera/holo_windows.py` (find a window by words, picture of one window in a worker thread through `screen_ask.grab_window`, press a named control through UI Automation `Invoke` without the real mouse). `fairy/camera/holo.py` gets `WindowCard`, tap detection in `Grabber`, scaling, keys, notes. `window.py` gets the chat words ("ดึง Chrome ขึ้นโฮโลแกรม"), a one-time consent (`holo_windows_on`), strings.

**Global constraints:** off until the user says yes once; never Fairy's own windows, never a window whose title looks secret (existing `agent.SECRET`), never password boxes, never a control whose name looks risky (`agent.RISKY`: the user does that one by hand); no real mouse is used; nothing saved or sent; pictures only in memory; one picture request per card at a time (a hung program only stalls its own card); max 4 window cards; reduced motion unchanged.

## Review focus
- A tap must not fire at the end of a drag or a carry (moved > 14 px or held > 0.4 s is not a tap).
- Two pinching hands scale the carried card only; scale is clamped (0.4x .. 2.5x).
- A window that closes or hides leaves a "gone" card that disappears by itself after a few seconds, never a stale picture forever.
- A risky button name is refused with a plain note, nothing is pressed.
- Closing the hologram stops every picture thread's follow-up (no emit into a deleted view).

### Task 1: `holo_windows.py` pure + workers (tests with fakes)
- `find_window(query, windows) -> WindowTarget | None` (title match, threshold 0.6, secret titles skipped).
- `smallest_at(controls, x, y)` and `invoke_at(handle, x, y, library) -> "ok"|"risky"|"none"|"failed"`.
- `ShotWorker(target)` emits `(image | None, rect | None)`; `InvokeWorker`.

### Task 2: holo cards, taps, scale, keys, notes
- `Grabber.step(..., on_tap)`; `WindowCard`; `HoloView.add_window(query)`, `remove_card`, `scale_by`, keys W / Delete / +/-.

### Task 3: window wiring, consent, strings, words, tests, snapshot, docs, full run
