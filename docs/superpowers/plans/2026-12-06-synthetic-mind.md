# Synthetic mind: traits, drives, closeness, memory strength Implementation Plan

**Goal:** Make Fairy's simulated mind fuller and more human-like in behaviour, while honest that it is a simulation.

**Architecture:** Extend `fairy/mind.py` (pure, no Qt) with slow personality traits and three drives; add `fairy/mind_style.py` (pure) that turns feeling + closeness + traits into a short style note and a speaking-pace factor; add `fairy/memory_care.py` (pure) for memory strength and duplicate finding; wire into `window.py`, `mind_ui.py`, `brain_view.py`. Everything keeps the existing rules: the mind never falls because of the user or while they are away, never changes permissions or facts, can be switched off, reset, and is stored locally in `mind.json`.

**Global constraints:** Thai-first strings as `(thai, english)` in `strings.py`; initiative is OFF by default and needs the user's switch; no memory is deleted without a yes; the other session's files (`persona.py`, `providers.py`, `local_*`, `voice_*` except one pace hook, `character_lines.json`) are not rewritten.

## Review focus
- A tired/sleepy mood must not make answers wrong or refuse work (style note only shortens, never changes facts).
- Old `mind.json` without traits/drives must still load.
- Initiative must never fire while the user is typing/working in fullscreen, more than once per cooldown, or when switched off.
- Duplicate cleanup must keep the more used/important memory and ask first.

### Task 1: Traits and drives in `mind.py`
- Traits `warmth, playfulness, curiosity, directness` (0..1, start 0.5, move at most 0.0005 per event, clamp 0.2..0.8). Warmth scales cheer gain; playfulness scales character-line chance (exposed as `playful_factor`).
- Drives `curiosity`, `social`, `helpful` (0..1). `social` rises 0.1/hour since last message (cap 1), reset by `heard`. `helpful` rises on failed work, falls on success. `curiosity` rises when the user asks something new (new words) – kept simple: +0.02 per message, decays with time.
- `initiative(now, last_nudge, quiet)` returns `"social" | "curious" | None`.
- Tests: `tests/test_mind.py` additions.

### Task 2: `mind_style.py`
- `style_note(feeling, language)` returns a short instruction ("" for normal): sleepy → shorter, calmer; closeness tiers (<0.2 polite, 0.2–0.6 friendly, >=0.6 casual); never says it has real feelings.
- `pace(feeling, base)` returns speaking speed within 0.9..1.1 of base.
- Tests: pure unit tests.

### Task 3: Window wiring
- Append `style_note` to the extras in `prepare_chat`.
- Initiative: preference `initiative_on` default "0"; in `tick_mind`, ask `mind.initiative`; show a short Island notice with a line from `mind_style.NUDGES`; cooldown 4 h kept in memory.
- Strings, settings toggle, `mind_ui` shows traits and drives meters.
- Tests in `tests/test_mind_app.py`.

### Task 4: Memory care
- `memory_care.strength(item, now)` 0..1 from importance, uses, age (never deletes).
- `memory_care.duplicates(items)` pairs with `memory.similar` ≥ threshold; keep more used / more important.
- `brain_view` dims weak memories; command "จัดระเบียบความจำ" asks, then deletes the weaker duplicates.
- Tests.

### Task 5: Verify
- `ruff check .`, targeted tests, full `tools/run_tests.py`, update CHANGELOG/PROJECT_STATE/ROADMAP.
