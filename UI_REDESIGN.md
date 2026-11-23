# Redesigning Fairy's UI and Fairy Island: ground rules

Read this before changing how the main window or Fairy Island looks or moves. It lists what must survive a redesign, how to
see the result, and the problems already found. Keep it current: a redesign step that changes one of these rules updates
this file in the same commit.

## What must not be lost

**Fairy Island behaviour** (each item has tests in `tests/test_desktop.py`; a redesign keeps them passing or changes them
on purpose, saying so in the commit):

- Opens on hover after a short delay, stays open while the pointer is within a small margin, reverses an in-flight
  collapse when the pointer returns (`test_island_hover_edge_and_live_reversal`, `test_island_hit_region_focus_keyboard_and_persistence`).
- Only the rounded outline takes clicks (the window mask); the main window keeps keyboard focus while the island opens on
  hover; Escape collapses it; the switch hides it and is remembered.
- Spring gestures: press squish, hover glow, header drag that springs home, reduced motion respected
  (`test_island_press_squish_hover_glow_and_reduced_motion`, `test_island_header_drag_springs_home_without_submitting`).
- Opens on the screen of the main window (`test_island_opens_on_the_main_window_screen`).
- Compact thinking indicator; live steps, progress and the stop key during screen control; a step that needs the user
  stays open until they look (`test_island_shows_live_steps_progress_and_the_stop_key_during_screen_control`,
  `test_island_keeps_a_step_that_needs_the_user_open_until_they_look`); the stop bubble only when real work runs.
- The latest reply preview fits the card and keeps code readable (`test_island_finished_reply_fits_and_preserves_code`);
  copy button.
- Voice: standby and busy animation, the listening countdown (60 s with continuous talk), the level bars and the wake
  pulse, voice editing and the microphone control (`test_island_voice_*`, `test_island_shows_the_microphone_wait_level_and_a_wake_pulse`).
- Quick actions change the real settings (`test_island_quick_actions_change_real_settings`).
- The soft reply chime and the wake sound (`tests/test_sounds.py`), both silent when switched off.

**The eye**: the original layered Fairy eye artwork, its gaze following the pointer, blinking and its reactions to
outcomes, with reduced motion respected (`test_eye_reacts_to_outcomes_and_respects_reduced_motion`, `tests/test_mascot.py`).
Restyling around it is fine; replacing the artwork is not.

**Privacy signals** (never weaker after a redesign):

- The camera's visible indicator whenever it is live (the small camera beside the island and the page's status), and the
  × that closes it at once. No camera picture is shown anywhere without the camera being live and allowed.
- The listening state is always visible while the microphone takes requests without the name.
- Screen control shows that it is acting and how to stop it.

**Language and data**: Thai first, every visible string through `fairy/strings.py` or the existing Thai text; the user's
settings, conversations, memories and keys are never touched by design work.

**Settings and controls**: one section at a time in Settings, the rounded drop-down (`widgets.Select`), the wheel guard
(the scroll wheel never changes a control by accident: `tests/test_wheel_guard.py`), the window fitting the screen
(`tests/test_layout_fit.py`).

## How to see the result

`tools/ui_snapshots.py` draws Fairy's own windows (never the desktop or other apps) on the offscreen platform with a
made-up profile, and saves pictures of the home, chat and Vision pages at 1366x768 and 1920x1080, and of the island
idle, open, thinking and with a reply, in both themes:

    .venv/Scripts/python.exe tools/ui_snapshots.py
    .venv/Scripts/python.exe tools/ui_snapshots.py --scale 1.5

Pictures go to `%LOCALAPPDATA%/Fairy AI/UI review/<date-time>/`. Take them before and after each step and compare.
Animations cannot be judged from still pictures: the user looks at the running app for those.

Acceptance that only the user can do: mixed-DPI monitors, full-screen apps, Narrator, the chime's volume on their
speakers and headset, and whether it looks good.

## Problems the snapshots already show (2026-11-24)

- Fixed: Vision page at 1366x768 with 150 % scale ran past the right edge. It now stacks the settings under the
  picture below 860 logical pixels (the page scrolls as a whole), and side by side the page always fits the window with
  only the settings column scrolling (the camera button was below the fold at 1920x1080 150 %). The long switch label
  of the vision model was what pushed the column wider than its room; its explanation is now a wrapped note.
  `test_the_page_fits_any_window_stacking_the_settings_under_the_picture_when_narrow` keeps it so.
- Fixed: sidebar at 1366x768 squeezed the conversation list to a sliver. The list now always has room for four
  conversations (the menu scrolls instead), a window under 820 px tall starts with the “ระบบ” group folded until the
  user folds or unfolds a group themselves (click or Enter on a group title, remembered), the open page's entry stays
  visible inside a folded group, the narrow icon bar shows every entry, and soft fades at the top and bottom of the
  menu say when there is more to scroll to (at 150 % the last entry fades out instead of looking cut).
- (Not a problem after all: the island's reply card looked scrolled in the first pictures only because the tool had not
  finished the reply; a finished reply starts at its first line. The tool now finishes it.)
- Fixed: the status line kept the length that fitted the open pill after the pill closed, so long words were cut at the
  left edge (“ได้รับคำตอบแล้ว”). It is shortened again whenever the pill opens or closes.

## Island design language (first pass, 2026-11-24)

- The rim tells the state by colour, fading in and out with a spring: green when a reply has just finished, red after
  an error, mint while the microphone takes requests without the name, amber while the camera is live; otherwise the
  usual cyan-to-violet rim. The light theme uses deeper tones of the same colours. Priority: error, listening, camera,
  complete.
- The collapsed pill ends in a small presence dot (muted when idle, the state's colour with a soft halo otherwise),
  in place of the old dash; while Fairy works the activity dots take its place as before.
- A reply that completes sends one soft band of light across the pill (950 ms), never with reduced motion or Eco.
- The camera being on is also said in words on the idle pill (“กล้องเปิดอยู่”), not only by colour.
- Nothing new runs while idle: the colour fade is a spring that stops when settled, the shine is one animation.

## Chat page (2026-11-24)

- On a wide window the messages and the message box share one centred reading column (`READING_WIDTH`, 920 logical
  pixels, growing with the text scale); a narrow window uses its whole width; the home page keeps the message box at
  full width under its cards.
- Fairy's reply shows three bouncing dots until its first words (no blank line under them; still dots with reduced
  motion), removed when the words arrive or the turn ends.
- Re-drawing the chat hides the old messages at once (they could show under the new ones for a frame).

## Home page (2026-11-24)

- Things to try include Fairy's own tools (today's news, music on YouTube, explaining the screen, counting fingers with
  the camera) next to the writing help; a click only fills in the message box. The chips wrap onto new lines
  (`widgets.FlowLayout`) instead of running off a narrow page.
- A camera card joins the status cards and follows the camera's real state (on/off; pictures stay on the PC).

## Settings (2026-11-24)

- The section index is 236 px so the longest Thai name fits; its entries take focus by Tab only, and the dialog opens
  with the keyboard in the section's first control (before, the index entry kept a focus ring that looked like a
  second chosen section). The dialog opens on the section chosen last time (`settings_section`).
- The footer says “บันทึกการตั้งค่า” (it saves every section, not only the model).
- Drop-downs follow their column instead of their longest choice and long form rows put the field under the label.
- The web section says the search-service keys are optional and what works without them.
- Tried and undone: letting switches shrink so their words wrap; Qt's form layout then gave them too little height
  and the words overlapped. Switches keep their one-line width.
- The snapshot tool draws Settings at the size it has on a 1366x768 screen (the offscreen screen is only 800x600).

## Code page (2026-11-24)

- The header keeps the project and the controls on one row when they fit and puts the controls on a second row when
  they do not (at 1366x768 150 % the mode buttons were cut to “มก่”, “ได้”).
- The 📁, ＋ and ⎇ marks were not in the app's font (they drew as boxes): the folder button, the new-session button
  and the file tree use drawn icons (`icons.py`: folder, file, branch) instead.
- Without a project the empty file panel is hidden (the history still opens), and the welcome stays at its top instead
  of being scrolled to its end.
- Rule for later work: never use emoji or rare symbols as icons in text; check the snapshots for boxes.

## Statistics pages (2026-11-24)

- Looked at with the snapshot tool (usage, model tests, hardware and activity dialogs, both sizes): the usage page, the
  hardware and activity dialogs already have clear empty states and fit; they were left as they are.
- Model tests: a table with no results showed a header of 18 columns over a blank area; it now shows a short
  explanation (what to press) until there are rows, for both the skills and the coding tables.

## Island play (2026-11-24)

- Sways with the music: while a track plays and the island is shown, Windows' own output level meter
  (`audio_peak.py`, the number a volume mixer's bar shows: no audio is recorded or heard) is read every 40 ms; the pill
  swells a little and its rim glows with the loudness, and the eye bounces on a sudden rise (a beat). Nothing runs when
  no music plays, with reduced motion, in Eco, or when Windows offers no meter.
- Stretches along a fast drag (longer along it, thinner across it) and wobbles back with an underdamped spring.
- The eye looks at what happens: at a file being carried over the island, at the new words of a notice (down), at the
  small camera when it appears (to its side); it never leaves the pointer while it is following it; a slight squint
  while Fairy thinks.
- Drowsy after 3 minutes with no keyboard or mouse use, only when nothing is going on (no task, no listening, no camera,
  not open): the eyelid half closes, the pill shrinks a little and the dot dims; the pointer arriving, input, or the
  camera opening wakes it with a startled bounce. Never with reduced motion.

## How to work

1. One piece at a time (the island, then one page), never the whole window in one change.
2. After each piece: `ruff format`, `ruff check`, the island and layout tests (`tests.test_desktop`, `tests.test_layout_fit`,
   `tests.test_wheel_guard`, `tests.test_mascot`, `tests.test_sounds`, and `tests.test_vision` / `tests.test_camera` when
   the Vision page changes), then the snapshots.
3. Animations: keep the existing timers that stop when settled; nothing animates while idle and hidden; reduced motion
   turns movement off. The PC is a Ryzen 7 4800H with a 4 GB RTX 3050 Laptop and 15 GB of RAM; measure before adding
   continuous effects (blur, particles), which are the first to drop frames.
4. Record what changed and what was checked in `PROJECT_STATE.md` and `CHANGELOG.md`, and commit locally.
