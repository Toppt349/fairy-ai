# Minecraft Plugin Step 4 Implementation Plan

> **For agentic workers:** execute inline (superpowers:executing-plans). Steps use checkbox syntax.

**Goal:** A Minecraft page in the app with the plugin switch, its own chat and a stop button.

**Spec:** `docs/superpowers/specs/2026-11-29-minecraft-plugin-design.md` (4.1, 4.4, step 4)

## Global Constraints

- Off by default. Switching off, leaving, or closing Fairy leaves no bot behind.
- `127.0.0.1` only. A game message goes to a model only when the selected model is local; with an online model
  only the known phrases work (no consent screen yet).
- Game chat is shown as plain text. Stop never waits for a model.
- Thai first. Existing chats, the database schema and other pages do not change.
- shortcut: the Minecraft chat lives until Fairy closes; save it when the user asks for history.

## Review Focus

- Stop pressed while joining or while the model translates.
- The server closes while the page is connected.
- Switch off while connected. Close Fairy while connected.
- A player name with spaces or an empty one.
- Rich-text or markup in a game message.

---

### Task 1: Page and worker

**Files:** create `fairy/minecraft_page.py`, `tests/test_minecraft_page.py`; modify `fairy/minecraft.py`
(`Session.stop`, `source`, no model), `fairy/window.py`, `fairy/nav_order.py`, `fairy/strings.py`,
`tests/test_desktop.py`, `tests/test_nav_order.py`

- [x] Tests first, watch them fail, implement, watch them pass.

### Task 2: Look and live check

- [ ] Offscreen pictures in dark and light; then the user tries the page with the real server.
