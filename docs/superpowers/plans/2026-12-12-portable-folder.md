# Portable Fairy folder

**Goal:** one folder that can be moved or carried on a flash drive; `Fairy.exe` in it starts Fairy with no install.

**How:** a file `portable.txt` beside `Fairy.exe` makes Fairy keep everything in `<folder>\data` (`fairy/paths.py`, the only place that decides). Without the file nothing changes.

1. `fairy/paths.py`; every former `%LOCALAPPDATA%\Fairy AI` / Qt data folder use goes through it.
2. Paths stored inside the data (model list, install folder, preferences) are rewritten when the folder has moved.
3. Windows-MCP with its own Python 3.14 in `<folder>\mcp`.
4. `tools/build_portable.py <target> [--with-data]`: builds the folder; `--with-data` copies (never moves) this PC's Fairy data.

**Not carried:** API keys (Windows Credential Manager, typed again on a new PC), models the user keeps elsewhere (LM Studio), autostart and shortcuts. A portable copy does not self-update or offer uninstall (delete the folder).

**Verify:** unit tests; build a folder, run it, move it, run it again; screen-control session from the bundled Python.
