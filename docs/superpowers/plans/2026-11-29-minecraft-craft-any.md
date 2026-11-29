# Minecraft: Craft Any Recipe and Smelt

> **For agentic workers:** execute inline (superpowers:executing-plans).

**Goal:** Order any item the game has a recipe or a smelting step for; the bot plans from what it holds, gathers what it knows how to gather, crafts, smelts, and names what it cannot get.

**Spec:** `docs/superpowers/specs/2026-11-29-minecraft-autonomy-design.md` (order of 2026-11-29, item 2)

## Global Constraints

- Recipes come from the game data of the server's version. Smelting and what can be gathered are short written lists.
- Wood of any kind counts as the same (`log`, `planks`).
- An item that cannot be reached is named (`missing:<item>`); nothing is started for it.
- Gathering anything but wood needs a home. The home, health and danger rules do not change.
- One craft at a time with a pause (26.1). A step that adds nothing twice ends the goal.

## Review Focus

- Recipes that go in circles (ingot, block, nugget).
- A recipe with many variants: the one that uses what is held.
- Ore that needs a better pickaxe than the one held.
- Stop while the furnace is working: the furnace window is closed.
- An item with no way to get it.

## Tasks

- [x] `planner.js` reads recipes, tested on made-up books and on the real data.
- [x] `tasks.js`: gather from source blocks, place furnace, smelt.
- [x] Fairy: item names, messages.
- [ ] Live on the server: a recipe with several steps, and iron if reachable.
