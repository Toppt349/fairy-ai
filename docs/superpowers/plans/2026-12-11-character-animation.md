# Character animation (the eye comes alive on the desktop) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give Fairy's original eye more life: sleeping, waking, glitching, swaying to music and squashing on landing (Stage 1, inside the Island and the main window), then a free-floating eye on the desktop that can be tossed and perches on windows (Stage 2).

**Architecture:** A pure, Qt-free state machine (`fairy/eye_acts.py`) turns time and events into a `Body` (extra eyelid, glitch, squash, sway, tilt), like `eye_life.Life` already turns time into a `Pose`. `AnimatedEye.paintEvent` draws it on top of the existing layers. Stage 2 adds a pure physics module, a window-edge reader and one transparent window that holds an `AnimatedEye`.

**Tech Stack:** Python 3.12, PySide6, `unittest`, ctypes for `EnumWindows` (no new dependency).

**Spec:** this plan is the spec; the idea comes from the user's request to make the character "animate like Capri" (conversation 2026-12-11). Capri is only an inspiration: its art and code are not copied (see memory `capri-inspiration-and-license`, PolyForm Noncommercial).

## Global Constraints

- The original layered eye artwork is not redrawn or replaced; effects are drawn from the existing layers (`eye_layers`, `island_layers`).
- Every new user-visible string goes in `fairy/strings.py` as `(thai, english)`; Thai first.
- Nothing runs when `main.motion_enabled` is false (setting off or quality "Eco"): `Body` stays at rest and the orb stays hidden.
- No new dependencies. CPU: the effects use the existing `live` timer (33/50 ms, 100 ms while a local model answers); the orb's own timer is 16 ms only while it moves.
- New settings go through `store.preference` and `Toggle` in `settings.py`: `eye_acts` ("1"), `eye_sleep_minutes` ("5"), `orb` ("0": off until the user turns it on).
- No commit unless the user asks. Run `.\.venv\Scripts\python.exe -m ruff check .` and the unit tests named in each task.

## Review Focus

- Mixed-DPI and several monitors: the orb must stay inside some screen's `availableGeometry` and land on windows of the screen it is on.
- A full-screen game or video: the orb hides (or stays under it), never covers it or steals focus.
- The perch window closes, minimizes or moves while she sits on it: she falls or follows, never floats.
- A monitor is unplugged while the orb is on it: she is moved onto a remaining screen.
- Flashing: glitch never flashes more than 3 times a second and is off when motion is reduced.
- Waking after a long gap (sleep/hibernate) is one calm frame, not a replay (as `Life.step` already does).

---

## Stage 1: the eye in the Island and the main window

### Task 1: The pure state machine

**Files:**
- Create: `fairy/eye_acts.py`
- Test: `tests/test_eye_acts.py`

**Interfaces:**
- Produces: `@dataclass(frozen=True) class Body` with `lid: float` (0 open, 1 shut, extra to the blink), `glitch: float` (0..1), `squash: tuple[float, float]` (x, y factors, 1.0 at rest), `sway: float` (-1..1 sideways), `tilt: float` (degrees), `rest: bool` property; `class Acts` with `step(now: float, idle_seconds: float, playing: bool, busy: bool) -> Body`, `poke(kind: str, now: float)` for kinds `"error"`, `"land"`, `"wake"`, `"toss"`, and `state: str` in `awake, drowsy, asleep, waking`.

- [ ] **Step 1: Write the failing tests** in `tests/test_eye_acts.py`:
  - `test_stays_awake_while_busy_or_recently_used`: `idle_seconds=279` with sleep after 300 → `state == "awake"` (she starts nodding off 20 s before: ruling, 299 would be drowsy); `busy=True` with `idle_seconds=9999` → awake.
  - `test_falls_asleep_then_wakes_on_activity`: stepping with `idle_seconds=301` for 40 s reaches `asleep` with `lid >= 0.8`; then `idle_seconds=0` reaches `awake` within 1.5 s and `lid` falls monotonically.
  - `test_waking_has_a_small_pop`: during `waking` some frame has `squash[1] > 1.03`.
  - `test_glitch_after_error_is_short_and_never_flashes_fast`: `poke("error")` → `glitch > 0` for 0.3–0.7 s then 0; sampled at 60 Hz, the number of rises of `glitch` across 0.5 in any 1 s window is ≤ 3.
  - `test_music_sways_gently`: `playing=True` for 10 s → `abs(tilt) <= 6`, `sway` crosses zero at least 4 times; `playing=False` eases back to `Body()`.
  - `test_land_squashes_then_settles`: `poke("land")` → `squash[1] < 0.9` within 0.1 s, then `== 1.0 ± 0.01` after 1.2 s.
  - `test_long_gap_is_one_frame`: a 1 h gap between two `step` calls changes no value by more than one ordinary frame.
- [ ] **Step 2: Run to see it fail.** `.\.venv\Scripts\python.exe -m unittest tests.test_eye_acts` → ImportError.
- [ ] **Step 3: Implement `Body` and `Acts`.** Reuse the damped-spring idea of `eye_motion.Spring` (import it) for squash and glitch; sleep timings: drowsy at `sleep_after - 20 s`, asleep at `sleep_after`, wake 0.6 s; sway period 1.9 s.
- [ ] **Step 4: Run the tests** → all pass; `ruff check fairy/eye_acts.py tests/test_eye_acts.py` clean.

### Task 2: Draw it in `AnimatedEye`

**Files:**
- Modify: `fairy/eye_motion.py` (`AnimatedEye.__init__`, `live`, `react`, `paintEvent`)
- Test: `tests/test_eye_life.py` (add `ActsPaintTests`)

**Interfaces:**
- Consumes: `Acts`, `Body` from Task 1.
- Produces: `AnimatedEye.acts: Acts`, `AnimatedEye.body: Body`; `react("error")` also `acts.poke("error")`.

- [ ] **Step 1: Failing tests:** with `motion_enabled = True`, after stepping `acts` to asleep a grabbed `AnimatedEye` image differs from the awake one (lid drawn); with `motion_enabled = False` the image equals the resting image and `body.rest` is true; the `resting` shortcut in `paintEvent` is skipped only when `body` is not rest.
- [ ] **Step 2: Run, see them fail.**
- [ ] **Step 3: Implement.** In `live`, call `self.acts.step(now, idle, playing, busy)`; `idle` = seconds since the last input (use `QApplication` event filter timestamp kept on `main`, add `main.last_input` if missing: `monotonic()` updated by a lightweight event filter on mouse/key). In `paintEvent`: extra lid = `max(pose.blink, closed*0.75, body.lid)`, apply `body.squash`, `body.sway`, `body.tilt` in the same `translate/scale` block that already handles `pop`; glitch = draw `outer` twice more shifted ±`2*glitch`% of width at opacity 0.35 using `QPainter.CompositionMode_Plus` tinted red/cyan (no new art).
- [ ] **Step 4: Run** `tests.test_eye_life tests.test_eye_acts` and `tests.test_desktop` (the Island uses the eye) → pass.

### Task 3: Settings, strings and the music signal

**Files:**
- Modify: `fairy/settings.py`, `fairy/strings.py`, `fairy/window.py` (`playing_track` is the music signal; expose `main.music_playing`)
- Test: `tests/test_settings*.py` if present, else `tests/test_eye_acts.py::SettingsTests`

- [ ] **Step 1: Failing test:** `eye_acts="0"` keeps `Body` at rest even when idle for an hour; `eye_sleep_minutes="1"` sleeps after 60 s.
- [ ] **Step 2–4:** Implement the two settings (`Toggle` plus a minutes slider 1–30), read them every 2 s like `MusicState.refresh`; strings `eye_acts`, `eye_sleep_minutes` (Thai first). Run the tests.

### Task 4: Snapshots and Stage 1 sign-off

**Files:**
- Modify: `tools/ui_snapshots.py` (or create `tools/eye_snapshots.py` if that file does not suit)
- Modify: `CHANGELOG.md`, `PROJECT_STATE.md`, `ROADMAP.md`

- [ ] **Step 1:** Render offscreen PNGs of the eye at 20 px (Island) and 160 px (hero) for awake, drowsy, asleep, glitch peak and tilted; look at them.
- [ ] **Step 2:** Measure CPU of the live timer for 30 s with `eye_acts` on and off (state the numbers, offscreen).
- [ ] **Step 3:** Record in the three docs what was verified and what was not (real screen, 150 % scaling, long run).

---

## Stage 2: the floating eye ("orb")

**Ruling (user, 2026-12-11): the orb floats and has no gravity.** She never falls to the floor or perches on a window. She drifts slowly around her screen, bounces softly off its edges, glides when thrown and then slows to her drift. This replaces the earlier plan's gravity, ledges and perching (`ledges.py` is dropped). Started before Stage 1 was tried on a real screen, at the user's request.

### Task 5: Float physics

**Files:** Create `fairy/orb_physics.py`; Test `tests/test_orb_physics.py`

**Interfaces:**
- Produces: `class OrbBody(x, y, size=96, cruise=40.0, rng=None)` with `x, y` (centre), `vx, vy`, `held: bool`; `step(dt: float, area: tuple[int,int,int,int]) -> str | None` returns `"wall"` when it bounced; `throw(vx, vy)`; `area` is `(left, top, right, bottom)`.

- [ ] Tests: unthrown, speed never exceeds `cruise` over 120 s; no downward bias (mean `vy` over 300 s and 5 seeds is within 0.25 of `cruise` of zero); never leaves `area` even when thrown at 4000 px/s into every wall; thrown speed falls to at most 1.05 x `cruise` within 6 s; a bounce loses speed (about 0.6) and returns `"wall"`; `held` bodies do not move; a 0.5 s `dt` is stable (no NaN, inside `area`); over 300 s it visits at least a quarter of a 8 x 6 grid of the area.
- [ ] Implement: the wanted velocity is a slowly turning heading (sum of sines of time) of length `cruise`, plus a push away from edges within 80 px, normalised to `cruise`; velocity eases to it with `1 - exp(-0.9 dt)`; sub-steps of at most 8 ms; walls clamp and reflect with 0.6.

### Task 6: The full-screen check, shared

**Files:** Create `fairy/fullscreen.py`; Modify `fairy/island.py` (`check_fullscreen` uses it); Test `tests/test_orb.py` (first part)

**Interfaces:** Produces `full_screen_app(monitor_of: int, ignore: tuple[int, ...]) -> bool` (foreground window covers the whole monitor of the window `monitor_of`, is not in `ignore`, and is not the desktop or taskbar).

- [ ] Move the island's ctypes check into it unchanged in behaviour; the Island tests still pass.

### Task 7: The orb window

**Files:** Create `fairy/orb.py`; Modify `fairy/window.py` (create `self.orb`, close it on exit), `fairy/settings.py`, `fairy/strings.py`; Test `tests/test_orb.py`

**Interfaces:** Produces `Orb(main)`: frameless, translucent, tool, always-on-top, no focus, clicks pass through everywhere except her disk (a round mask); reads the `orb` setting every 2 s; timer 16 ms (Premium) or 33 ms; holds an `AnimatedEye`; drag moves her, release throws her (velocity from the last 80 ms of pointer samples) and pokes `acts.toss`; double-click brings Fairy's window forward; sleeps slower (cruise x 0.4) while her eye is asleep.

- [ ] Tests (offscreen): setting `orb="0"` never shows her; "1" shows her; motion off hides her; she moves over 1 s and stays inside the screen; a throw sets her velocity and she slows; if her screen disappears she moves to the primary screen; a full-screen app (injected) hides her and she returns when it ends; the mask makes the corner of her window click-through.

### Task 8: Snapshots and sign-off

- [ ] Offscreen picture of the orb on a dark and a light desktop; record controlled results and what was not tried (real dragging, 150 %, two monitors, a real full-screen game, smoothness of slow drift on whole-pixel moves, a long run) in CHANGELOG, PROJECT_STATE, ROADMAP.

## Not in this plan

Sprite-sheet art from an artist, Capri's art or code, beat detection for music (the sway is a fixed gentle tempo), the orb running errands, perching on windows, gravity or speaking its own bubbles, Mac and Linux.
