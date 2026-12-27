# Redesigning Fairy's UI and Fairy Island: ground rules

Read this before changing how the main window or Fairy Island looks or moves. It lists what must survive a redesign, how to
see the result, and the problems already found. Keep it current: a redesign step that changes one of these rules updates
this file in the same commit.

## The calm look: design A (2026-12-23, the user's choice)

The audit of every window with pictures and the three directions it offered is `docs/ui-audit/fairy-ui-audit.html`. The user chose A,
"calm and clear". It is built in stages; 1 to 5 are done, 6 is in `ROADMAP.md`.

- Flat: one quiet ground (`shell`), cards one step lighter (`surface`), one accent. No gradients, light spots or ripples. Glass is
  still a choice in Settings (`card_style`: off, clear, frosted). The older preference `glass_style` is ignored, because the old
  Settings saved it together with everything else, chosen or not.
- One filled accent button in a view: the thing to do next. The rest are plain. Words on every ground are at least 4.5:1 in both
  themes (`tests/test_look.py`). Notes are 13 px or more.
- `appearance.qt_palette` gives Qt the theme's colours too, so a control without a style of its own is never black on black
  because Windows is in the other theme.
- An on/off choice is `widgets.Toggle` everywhere, never a tick box.
- The menu has four daily entries and "เครื่องมืออื่น", which opens the other eleven (remembered in `nav_more`). The open page's
  entry always shows. There is no "หน้าแรก" entry: "แชตกับ Fairy" without an open conversation is the greeting.
- The home page is the eye, the greeting, the message box and six things to try. The status cards are gone: what they said is in the
  strip along the foot of the window on every page (model and where it runs, memory, microphone, camera, live helper, Island).
  The microphone and the camera must stay in that strip at every window size.
- One message box (`MainWindow.place_composer` moves it between the greeting and the chat). Its words and the keyboard stay in it.

- Settings is a page, not a dialog: it takes the place of the sidebar and the open page (`MainWindow.area`), the title bar and the
  strip at the foot stay. Seven sections (`Settings.PAGES`), each a few cards; words at the left edge of a row, what one sets at the
  right edge, a hairline between rows (`widgets.FormRows`). What is seldom needed is folded (`Settings.FOLDED`).
- Nothing in Settings needs a Save button. A switch, list or slider is saved when it is changed, a typed field when it is left, all of
  it when the page is left (`save_now`). What cannot be saved is said in red under the title, and in the strip after leaving. A model is
  used only once it is complete; a home connection is on only when nothing it needs is missing.
- Everything about models is one page, Settings > โมเดล AI, with five tabs (`Settings.TABS`): หน้าที่ (which AI does which job), what
  is on this PC, finding a new one, เชื่อมต่อ (online services and other apps), speed. No other window chooses, installs or tunes a model: the model's name in the strip, the menu,
  the Island and the "ใช้โมเดลในเครื่อง" button all lead here (`choose_model`). The page scrolls as a whole, with no list that scrolls
  inside it. The keyboard starts on the tabs.
- หน้าที่ (`roles.Roles`) has one row for each job: what it is for in plain words, the choice, and what is really used now. That last line
  asks the function the program itself uses (`control_model.resolve` and its like), never a copy of its rule. What a job lacks is
  offered in its row, with the size, and asked first. A choice whose model is gone stays and says so.
- What Fairy may do on the PC is one question (`Settings.access`) over three stored permissions. Only a pick there, a quick action or
  a yes to a question writes them. A combination that is none of the four choices is shown as "กำหนดเอง (ค่าเดิม)" and stays.
- A label beside a field has a fixed room and wraps in it (`Settings.fit_labels`). Qt breaks Thai at spaces only, so these labels go
  through `thai_text.word_breaks`; `test_no_field_is_cut_at_the_edge_of_its_card` measures all of them at 800 px.
- The search also knows what a card was called before (`Settings.ALSO`, strings `search_also_*`).
- A row says in words how a model would run on this PC ("น่าจะลงการ์ดจอ"), with a coloured dot as a second sign, and has one
  button. What seldom matters is behind "…". Choosing a file opens under its own row (`Models.open`), and there the one filled button
  says how much will be downloaded.
- A download is never tied to a page. Its line stands above the cards on every tab, and its percentage in the strip on every page.
- Rows that come and go inside a card are `models_page.Rows` and `Row`: Qt's form layout measures wrapped words at the wrong width
  when its rows change, and these say their true height.
- The Tab key goes down every section, one row after the other. Make a row where it stands; rows that are made later go through
  `models_page.tab_through`. `test_settings_page` walks all sections.
- "กลับ" and Escape lead back to the page before. Everything that shows a page or a chat (`navigate`, `new_chat`, the Island's
  `open_chat`) closes Settings first.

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
  conversations (the menu scrolls instead), and soft fades at the top and bottom of the menu say when there is more to
  scroll to (at 150 % the last entry fades out instead of looking cut). Since design A the menu is short by itself; under
  620 px the list keeps three rows and its search box hides (Ctrl+K searches the chats).
- (Not a problem after all: the island's reply card looked scrolled in the first pictures only because the tool had not
  finished the reply; a finished reply starts at its first line. The tool now finishes it.)
- Fixed: the status line kept the length that fitted the open pill after the pill closed, so long words were cut at the
  left edge (“ได้รับคำตอบแล้ว”). It is shortened again whenever the pill opens or closes.

## Island design language (2026-12-24)

- Black in both themes (`island_view.INK`), with the soft corner of phones (`soft_rect`), over any wallpaper or browser tab.
- Closed it says as little as it can: a picture first, words only for what must be read. Everything is still said in words to a
  screen reader (`status_text`).
- Open it shows one card for the situation, never all controls at once: a small coloured line (what is going on), a large line
  (the sentence), then buttons of 36 px or more with names.
- The rim takes a colour only when something matters, and the light runs around it while Fairy works: red after an error, amber
  while it controls the screen, needs a permission or the camera is live, green while it listens and when a reply is done, cyan
  while it works. Priority: error, permission, listening, control, work, hand, camera, complete.
- A reply that completes sends one soft band of light across the pill (950 ms), never with reduced motion or Eco.
- While it opens the eye reaches its place before the words beside it appear.
- Nothing runs while idle: every movement is a spring that stops when settled.

## Chat page (2026-11-24)

- On a wide window the messages and the message box share one centred reading column (`READING_WIDTH`, 920 logical
  pixels, growing with the text scale); a narrow window uses its whole width; on the home page the greeting, the message
  box and the suggestions share a column of `HOME_WIDTH` (760).
- Fairy's reply shows three bouncing dots until its first words (no blank line under them; still dots with reduced
  motion), removed when the words arrive or the turn ends.
- Re-drawing the chat hides the old messages at once (they could show under the new ones for a frame).

## Home page (2026-11-24)

- Things to try include Fairy's own tools (today's news, music on YouTube, explaining the screen, counting fingers with
  the camera) next to the writing help; a click only fills in the message box. They stand in two columns.
- The strip at the foot follows the camera's real state (on/off; pictures stay on the PC).

## Settings (2026-11-24, as a page 2026-12-23)

- The page opens on the section chosen last time (`settings_section`; names saved by older versions still work), with the keyboard
  in the section's first control. Entries of the index take focus by Tab only: with a focus ring one looked like a second chosen
  section.
- The search shows only the cards with the words looked for, opens a folded one, and shows all of a section found by its own name.
- Long form rows put the field under the label.
- The web section says the search-service keys are optional and what works without them.
- A long caption of a switch takes a second line. This was tried and undone in November because the lines overlapped. The
  cause: Qt's form layout never makes a field taller than its size hint unless the field may grow (`Settings.lay_out_rows`).
- A new language or theme builds the open page again (`reopen_settings`) and keeps the section, the place and the focus.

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
