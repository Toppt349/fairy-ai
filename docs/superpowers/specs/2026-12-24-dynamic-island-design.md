# The new Dynamic Island: "เกาะดำลอย"

**Why.** The user asked for an Island that is more beautiful, many times easier to use and close to the one on phones, with the original Fairy eye. On 2026-12-24 they said to plan it and build it without more questions.

**Approaches.** The sample `docs/ui-audit/island-design.html` had three looks: 1 a black floating capsule, 2 one that hangs from the screen edge, 3 one in the theme's colours. The user named none; look 1, the recommended one, is built. It reads the same over every wallpaper, theme and browser tab.
In code there were two ways: a new window beside the old one, or the same `FairyIsland` with new insides. The second is taken: the main window, the voice, the intro and about twenty test files talk to its methods, and those stay.

## What it does

- **Closed**, 38 px high and as wide as its contents. Idle: only the eye (84 px), with a green dot while the microphone waits for the name. Working: moving blocks, or `3/12` with a ring while it controls the screen, and the stop button as a drop of its own. Listening: green bars. Music: the line being sung and bars. Words only for what must be read (a question, a permission, a failure, a notice).
- (Sizes made smaller the same day, after the user saw it on the real screen: 360 px wide, the card for asking 135 px high without a heading, buttons 30 to 38 px.)
- **Open**, 400 px wide (times the size setting), as high as the card needs. One card for each situation (`FairyIsland.scene`): ask, listen, think, reply, control, question, confirm, error. A coloured small line says what is going on, the big line says it in a whole sentence, buttons are 36 px or higher and have names.
- Opens after 0.24 s of pointing, by a click (ready to type), or by a pull down. Closes when the pointer leaves, by Escape, or by a pull up. A click on an open card does not close it.
- The number keys answer a question. A failed answer says so and has "ลองใหม่". The answer (or why it failed) is what the Island opens with for two minutes, or until "ถามต่อ" is pressed or something is typed; after that it opens for a new question, with the last answer one press away.

## Kept

The eye artwork and its movements, the springs, dropping files, the blocks, the hologram setting, the colours that tell of microphone, camera and screen control, the stop key, size, place and distance settings, the soft chime.

## Not in this step

A shadow around the Island: Windows would give the clicks on it to Fairy instead of the browser tab under it.
The boxes for music and the camera stay beside the Island; the switch for the music box stays.

## Plan

1. `island_view.py`: the black palette, the soft corner, the painted parts (closed face, wave, switches).
2. `island.py`: size and movement from contents, the closed face, the outline and rim.
3. `island.py`: the cards by situation; `window.py` hands over the question that was asked.
4. Tests, pictures of every situation, notes.
