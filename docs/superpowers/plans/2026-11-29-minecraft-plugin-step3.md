# Minecraft Plugin Step 3 Implementation Plan

> **For agentic workers:** execute inline (superpowers:executing-plans). Steps use checkbox syntax.

**Goal:** A plugin process with all seven commands, a Fairy-side connector, tests with fake bots, and every command tried in the real game.

**Spec:** `docs/superpowers/specs/2026-11-29-minecraft-plugin-design.md` (sections 4.1–4.4)

## Global Constraints

- The bot connects to `127.0.0.1` only. Orders are accepted from the owner name only.
- One task at a time; a new one cancels the old; `stop` never waits for a model.
- Success is what the program measures (distance, log count), never a claim.
- Walking never digs or places blocks. Only logs that belong to a tree (leaves nearby) are dug.
- `say` never sends a server command (no leading `/`, one line).
- No new npm package. No app screen (step 4). Nothing else in `fairy/` changes.
- The CLI uses a local model only.

## Review Focus

- Stop during digging: nothing is dug afterwards.
- Stop while the model is still translating an older message: that message is dropped.
- Server closes: running task ends, Fairy is told, nothing keeps running.
- Logs without leaves (a house): never dug.
- Fairy's process ends: the bot leaves the game.

---

### Task 1: Bot tasks

**Files:** `plugins/minecraft/tasks.js`, `plugins/minecraft/tasks.test.js`

**Interfaces:** `createTasks(bot, {owner, goals, sleep, limits}) -> {status(), follow(), come(), collectWood(count), stop(), say(text)}`

- [x] Tests with a fake bot first, watch them fail, implement, watch them pass.

### Task 2: Plugin process

**Files:** `plugins/minecraft/server.js`, `server.test.js`; delete `spike.js`

**Interfaces:** JSON lines, `initialize`, `tools/list`, `tools/call` (`join, status, follow, come, collect_wood, say, stop`); notifications `notifications/owner_chat {message, stopped}`, `notifications/bot_end {reason}`. `createServer({createBot, write, load}) -> {handle(line), close()}`

- [x] Same RED then GREEN.

### Task 3: Fairy connector

**Files:** `fairy/minecraft.py`, `tests/test_minecraft.py`

**Interfaces:** `parse(text)`, `translate(provider, text)`, `describe(name, result)`, `Plugin(command)`, `Session(plugin, provider).heard(text, stopped)`; `python -m fairy.minecraft --owner <name>`

- [x] Same RED then GREEN.

### Task 4: Live check and documents

- [ ] Each command in the real game, checked from program output; record what was not tried.
