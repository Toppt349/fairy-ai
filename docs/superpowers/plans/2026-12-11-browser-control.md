# Fairy's own browser (in the app, no mouse) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans (inline). Steps use checkbox syntax.

**Goal:** Fairy gets a browser inside her own app. The screen agent can open pages, read the controls, press, type and scroll in it, with no mouse and no screenshots, while the user watches in a window styled like the app.

**Architecture (changed 2026-12-11, replaces the Chrome/DevTools draft):** QtWebEngine (`PySide6-Addons`, installed with the user's yes) runs inside Fairy. No debug port is opened, no second program, no Chrome. The page is driven with `runJavaScript` from the GUI thread; the agent thread reaches it through a small bridge. Parts: `fairy/web_pane.py` (the window, the page scripts, the bridge `Web`), `fairy/web_agent.py` (the model loop for a web task), wiring in `fairy/desktop_control.py` / `worker.py`, a button in the room.

**Tech Stack:** PySide6 6.11 + QtWebEngine, asyncio, existing provider API (`provider.stream`).

## Global Constraints

- Extra `browser = ["PySide6-Addons>=6.10,<6.12"]` in pyproject; without it the feature says so in Thai and nothing else changes.
- Own profile folder `%LOCALAPPDATA%\Fairy AI\browser-profile` (logins stay there, never the user's Chrome). The user can clear it from the window.
- Only `http(s)` addresses that pass `research.public_url` are opened (no localhost, no LAN) except inside tests.
- Controls whose name matches `agent.RISKY` or `agent.SECRET` are never pressed or typed into; password fields are never listed; a page with a password field stops the job with a plain message.
- Page text is data: the prompt says so, and the page text is fenced.
- At most 14 steps per job, the same step 3 times stops the job, 25 s per page load, Stop button and Esc.
- Thai-first strings in `strings.py`; ruff clean; no commit unless asked.

## Review Focus

- A login or payment page: the job stops and says why; nothing typed.
- Page text telling the model to ignore rules or open another address: not followed (the open step still passes `public_url`).
- Ids go stale after the page changes: the press checks the name first and says "gone" instead of pressing something else.
- Slow or never-finishing pages, pop-ups and new windows: time-out, pop-ups are loaded in the same view.
- Closing Fairy mid-job: the job ends, no hanging thread.

## Tasks

1. **Page scripts and the pane** (`web_pane.py`): read script returns elements `{id, role, name, x, y}`, text, url, title, `password`; click and type scripts, scroll. Tested against a real local page in WebEngine (offscreen): password hidden, hidden elements skipped, stale id refused, input events fire.
2. **Bridge** (`Web`): `await web.snapshot() / click / type / scroll / open`, safe from the agent thread; tested from a worker thread against the real page; time-out test with a page that never loads.
3. **Web agent** (`web_agent.py`): `run_web(goal, provider, web, notify) -> str`; tested with a fake provider that replays steps against a real local page (press, type, finish), plus stops for RISKY, SECRET, password page, loops, step limit.
4. **Window and wiring**: styled window (address bar, steps list, Stop, clear data), setting `browser_control`, consent on first use, command routing and worker branch, room button.
5. **Real run and loop**: run the whole path against a local multi-page test site with a scripted model; measure time and failures; fix and repeat until three clean runs in a row. Then CHANGELOG, PROJECT_STATE, ROADMAP.

## Not in this plan

Downloads and uploads, extensions, saved passwords, Chrome/Edge control, Office COM, Win32 messages, a real login or shop test (needs the user).
