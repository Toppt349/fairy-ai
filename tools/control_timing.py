"""Where the time goes in screen control: the model, reading the screen, or the actions.

Reads %LOCALAPPDATA%\\Fairy AI\\windows-control.log (or the file given) and prints the mean and worst time of each part.
    .\\.venv\\Scripts\\python.exe tools\\control_timing.py [log file]
"""

import os
import re
import statistics
import sys
from pathlib import Path

PARTS = {
    "freefall": re.compile(r"Freefall \w+ finished in ([\d.]+)s"),
    "model": re.compile(r"Agent model answered in ([\d.]+)s"),
    "screen": re.compile(r"Agent read the screen in ([\d.]+)s"),
    "windows-mcp": re.compile(r"Windows-MCP (?!ControlStatus|session)\w+ returned in ([\d.]+)s"),
}
UIA = re.compile(r"UIA (\w+): (\S+)")


def summarize(lines):
    times = {name: [] for name in PARTS}
    uia = {"without the mouse": 0, "mouse": 0}
    for line in lines:
        for name, pattern in PARTS.items():
            if match := pattern.search(line):
                times[name].append(float(match[1]))
        if match := UIA.search(line):
            uia["without the mouse" if match[2] in {"invoke", "select", "toggle", "value"} else "mouse"] += 1
    return times, uia


def report(times, uia):
    rows = []
    for name, values in times.items():
        if values:
            rows.append(
                f"{name:12} n={len(values):3}  mean {statistics.mean(values):5.2f}s  worst {max(values):5.2f}s"
            )
        else:
            rows.append(f"{name:12} no lines")
    rows.append(f"UI Automation: {uia['without the mouse']} without the mouse, {uia['mouse']} fell back to the mouse")
    return "\n".join(rows)


def main(argv):
    path = Path(argv[1]) if len(argv) > 1 else Path(os.environ.get("LOCALAPPDATA", ".")) / "Fairy AI" / "windows-control.log"
    lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    print(report(*summarize(lines)))


if __name__ == "__main__":
    main(sys.argv)
