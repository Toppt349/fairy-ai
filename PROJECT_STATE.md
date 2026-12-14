# Project state

Short on purpose: current state, how to work, and what is open. All older notes are in [docs/history/PROJECT_STATE-archive.md](docs/history/PROJECT_STATE-archive.md); search it (`rg <word>`), do not read it whole. Keep this file under about 100 lines: when you add a section, move the oldest one to the top of the archive.

## Now (2026-12-14)

- Version 0.3.0 is on `main` and released at https://github.com/Toppt349/fairy-ai/releases/tag/v0.3.0.
- Run the app with `Start Fairy.cmd`; checks and commands are in [README.md](README.md); history per change is in [CHANGELOG.md](CHANGELOG.md).

## Releasing

1. Raise `__version__` in `fairy/__init__.py`. Installed copies are told only about a higher number.
2. `.venv\Scripts\python.exe tools\build_installer.py` needs Inno Setup 6, Windows-MCP (`uv tool install windows-mcp`) and `%LOCALAPPDATA%\Fairy AI\fairy-eye.png` (private, not in Git; keep a backup).
3. Commit, push, then create a GitHub release `v<version>` with the installer attached. Ask the user before publishing.

## Tests

- `.venv\Scripts\python.exe -m ruff check .`
- Run test modules one at a time (175). `test_chat_history`, `test_effects` and `test_intro` need `PYTHONPATH=tests`. `test_code_page` takes about 260 s.
- `test_desktop_setup_chat_switch_cancel_and_history` can fail (island expanded after a reply); it also failed on the previous commit. Cause unproven, probably the test window not being in front.

## Open: not yet tried for real

- Another PC: a 0.2.0 copy sees the update, 0.3.0 installs, eye and screen control work.
- Interrupting a typing turn with mouse or keyboard stops Windows-MCP, also on a kept session.
- Real microphone: Thai and English wake words, mixed dictation, noise, interruption.
- Azure voice with a real key; phone microphone in Thai; inner life with a real model.
- Image generation with ComfyUI or Automatic1111; Fairy's browser on a real site.
- Web search with Brave, Tavily and SearXNG; the Gemma grounding time limit.
- Island at 150 % scaling, mixed-DPI monitors, fullscreen, Narrator.

## Latest work

## Version 0.3.0 released with the eye picture (2026-12-14, Claude Code)

The installer and portable copy now pack the building PC's `fairy-eye.png` (`app/fairy-eye.png`, never in Git). The user chose to publish such a build on the public GitHub release after being told that anyone can then download the picture and that it looks like HoYoverse's character design. This replaces the older "not included" notes below. Checks: ruff clean; mascot, portable and update tests OK; the staged copy loads the picture on a clean profile. One desktop test (`test_desktop_setup_chat_switch_cancel_and_history`, island expanded after a reply) fails here and on the previous commit; it passed earlier the same night, cause unproven.
Next exact acceptance: on a PC with 0.2.0 start Fairy, see the update notice, install 0.3.0, check the eye and ask for one screen-control task.

## Special days, model search, phone set 1, inner life, online voice (2026-12-13, Claude Code)

Built (see CHANGELOG). Checks: ruff clean; every test module run on its own (175), then the failing ones fixed or rerun with `PYTHONPATH=tests` (three modules import siblings by bare name). One outdated Island music test was already failing before this work and now matches the sound-bar design.
Not verified: a real phone microphone with Thai speech, a real special day, live model search with the new page, the follow-up and tastes with a real model, Azure speech with a real key.
Next exact acceptance: enter an Azure Speech key in the voice window, press Try and compare; say "เย็นนี้ฉันต้องพรีเซนต์งาน" to a real model, send one more message and read whether the follow-up sounds natural.
