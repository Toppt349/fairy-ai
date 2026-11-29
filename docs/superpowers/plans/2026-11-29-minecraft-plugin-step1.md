# Minecraft Plugin Step 0–1 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Prove that a Mineflayer bot can join a local 26.1.2 server, follow its owner and stop.

**Architecture:** A throwaway-sized Node script in `plugins/minecraft/` plus one small pure module for reading the owner's chat commands. Nothing in `fairy/` changes.

**Tech Stack:** Node.js (26.13.1 present), mineflayer 4.39.0, mineflayer-pathfinder 2.4.5, `node --test`.

**Spec:** `docs/superpowers/specs/2026-11-29-minecraft-plugin-design.md`

## Global Constraints

- The bot connects to `127.0.0.1` only.
- Orders are accepted from the configured owner name only.
- No Mojang or Microsoft password is asked for or stored.
- The server and its world live in `%LOCALAPPDATA%\Fairy AI\minecraft-server`, outside the repository.
- The user reads and accepts the Minecraft EULA themself.
- Downloads and installs need the user's yes first.
- Do not start while the coding benchmark is running.
- If the libraries do not work with 26.1.2, stop and report. Do not switch version or add ViaProxy without the user's choice.

## Review Focus

- Owner is out of the bot's view when told to follow: the bot says it cannot see them and stays put.
- Another player types "ตามมา": nothing happens.
- Server closes or the script is stopped with Ctrl+C: the process exits, no bot left.
- Owner name differs only in upper/lower case: still the owner.
- "stop" while already still: no error.

---

### Task 0: Local server (with the user)

**Files:** none in the repository.

- [x] **Step 1:** After the user's yes, install Java 25 (`winget install EclipseAdoptium.Temurin.25.JRE`; confirm the package id with `winget search Temurin` first). Check: `java -version` prints 25.
- [x] **Step 2:** After the user's yes, download the official 26.1.2 server (60 417 480 bytes) from `https://piston-data.mojang.com/v1/objects/97ccd4c0ed3f81bbb7bfacddd1090b0c56f9bc51/server.jar` into the server folder. Check: SHA-1 equals `97ccd4c0ed3f81bbb7bfacddd1090b0c56f9bc51`.
- [x] **Step 3:** Run `java -Xmx2G -jar server.jar nogui` once. It stops and writes `eula.txt`.
- [x] **Step 4:** The user reads the EULA and sets `eula=true`.
- [x] **Step 5:** In `server.properties` set `online-mode=false`, `server-ip=127.0.0.1`. Start the server. Check: `netstat -ano | findstr 25565` shows only `127.0.0.1:25565`.
- [x] **Step 6:** The user creates a 26.1.2 installation in the launcher and joins `127.0.0.1`. Check: they can walk in the world.

### Task 1: Owner commands

**Files:**
- Create: `plugins/minecraft/package.json`, `plugins/minecraft/commands.js`
- Test: `plugins/minecraft/commands.test.js`
- Modify: `.gitignore` (add `node_modules/`), `THIRD_PARTY_NOTICES.md`

**Interfaces:**
- Produces: `ownerCommand(sender: string, owner: string, message: string): 'follow' | 'stop' | null`

- [x] **Step 1:** Write the failing test.

```js
const test = require('node:test')
const assert = require('node:assert')
const { ownerCommand } = require('./commands')

test('owner orders', () => {
  assert.equal(ownerCommand('Me', 'me', 'ตามมา'), 'follow')
  assert.equal(ownerCommand('me', 'me', ' Follow '), 'follow')
  assert.equal(ownerCommand('me', 'me', 'หยุด'), 'stop')
  assert.equal(ownerCommand('me', 'me', 'stop'), 'stop')
})

test('everything else is ignored', () => {
  assert.equal(ownerCommand('other', 'me', 'ตามมา'), null)
  assert.equal(ownerCommand('me', 'me', 'อย่าตามมา'), null)
  assert.equal(ownerCommand('me', 'me', 'hello'), null)
})
```

- [x] **Step 2:** `node --test plugins/minecraft/` fails: cannot find `./commands`.
- [x] **Step 3:** Implement with an exact match on the trimmed, lower-cased message.
- [x] **Step 4:** `node --test plugins/minecraft/` passes.
- [x] **Step 5:** After the user's yes, `npm install --save-exact mineflayer@4.39.0 mineflayer-pathfinder@2.4.5` in `plugins/minecraft`; record both MIT licences in `THIRD_PARTY_NOTICES.md`.

### Task 2: Join, follow, stop

**Files:**
- Create: `plugins/minecraft/spike.js`
- Modify: `PROJECT_STATE.md`, `CHANGELOG.md`, `ROADMAP.md`

**Interfaces:**
- Consumes: `ownerCommand`
- Produces: `node spike.js --owner <name> [--port 25565]`, one JSON object per line: `{"event":"joined"|"following"|"distance"|"stopped"|"error"|"end", ...}`

- [x] **Step 1:** Write the script: username `Fairy`, `auth: 'offline'`, host fixed to `127.0.0.1`, version `26.1.2`; follow with pathfinder `GoalFollow(entity, 3)` and digging and block placing turned off; print the distance to the owner every second; on `end`, `kicked` or `error` print and exit with a non-zero code.
- [ ] **Step 2:** Live check, each result written down from the printed lines: bot joins; owner says "ตามมา" and walks 30 blocks, distance returns to 4 or less within 10 seconds; owner says "หยุด" and walks away, bot position stays unchanged for 10 seconds; Ctrl+C removes the bot from the server's player list. (2026-11-29: join, follow and stop passed; Ctrl+C not tried, only a forced kill.)
- [ ] **Step 3:** Try the five Review Focus cases and note each outcome.
- [x] **Step 4:** Record results and the next acceptance task (step 2: measure frame rate and model reply time with the game, server, bot and model together) in the project documents.
