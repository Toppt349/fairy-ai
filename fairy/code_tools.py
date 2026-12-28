"""What the coding mode may do to a project folder, and the rules that keep it inside that folder.

Every path is resolved against the chosen folder and must stay inside it. Secret files (keys, .env,
password stores) can be neither read nor written, the version-control folder cannot be written, and
nothing is deleted. A change is only a proposal until it is applied; applying saves the old file first
so it can be undone. Commands run without a shell, with a time limit and a trimmed environment.
"""

import asyncio
import difflib
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from .attachments import SECRET_NAME
from .local_asr import ProcessJob

IGNORED = {
    ".git", ".venv", "venv", "env", "node_modules", "__pycache__", ".mypy_cache", ".ruff_cache",
    ".pytest_cache", "dist", "build", ".idea", ".vscode", ".tox", "target",
}  # fmt: skip
KEY_FILE = re.compile(
    r"(^|[\/])\.env($|\.)|\.(pem|pfx|p12|key|kdbx|keystore|jks)$|(^|[\/])id_(rsa|dsa|ecdsa|ed25519)",
    re.I,
)
NAMED_FILE = re.compile(r"(^|[\/])(credentials|secrets?)(\.[\w]+)?$", re.I)
CODE_SUFFIXES = frozenset(
    ".py .pyi .js .ts .tsx .jsx .java .kt .c .h .cpp .hpp .cs .go .rs .rb .php .swift .sh .bat .cmd .ps1 .md".split()
)  # Source code is not a secret even when its name says "credentials" or "tokens"
MAX_READ_BYTES = 400_000
MAX_READ_LINES = 250
MAX_READ_CHARS = 12_000
MAX_LIST = 200
MAX_SEARCH = 40
MAX_OUTPUT = 8_000
COMMAND_SECONDS = 120

SAFE_COMMANDS = [
    re.compile(pattern, re.I)
    for pattern in (
        r"^(?:python(?:\.exe)?|py)(?: -3)? -m (?:unittest|pytest|ruff|compileall|pyflakes|mypy)\b",
        r"^(?:pytest|ruff|mypy|flake8)\b",
        r"^git (?:status|diff|log|show|rev-parse|ls-files|blame)\b",
        r"^git branch(?: (?:-a|-r|-v|-vv|--all|--list|--show-current))*$",  # Listing only
        r"^npm (?:test|run test|run lint|run build)\b",
        r"^(?:cargo (?:test|check|clippy)|go (?:test|vet|build)|dotnet (?:test|build))\b",
    )
]
# Flags that write files, change files or run another program: ask first.
WRITING_FLAG = re.compile(
    r"^-o|^--?(?:fix|fix-only|unsafe-fixes|add-noqa|no-index|ext-diff|textconv|output|output-file|"
    r"outputdir|target-dir|basetemp|cache-dir|log-file|junit-?xml|[\w-]*-report|install-types|exec|"
    r"toolexec|vettool|trace|(?:cover|cpu|mem|block|mutex)profile)(?:=.*)?$",
    re.I,
)
# A drive, root or home path, or "..", alone, after "=" or glued to a short flag.
OUTSIDE_PATH = re.compile(r"[A-Za-z]:[\\/]|(?:^|=|^-\w)[\\/~]|\.\.[\\/]|(?:^|[=\\/])\.\.$")
# Never run, even if the user would agree: these are for the user to do themselves.
REFUSED = re.compile(
    r"\bformat(?:\.com)?\s+(?:/\S+\s+)*[a-z]:|\b(?:diskpart|shutdown|restart-computer|bcdedit|cipher /w|reg (?:delete|add)|"
    r"rd /s|rmdir /s|del /s|rm -rf|remove-item .*-recurse|mkfs|dd if=)\b|:\(\)\{",
    re.I,
)
WARNED = re.compile(
    r"\b(?:del|rm|rmdir|rd|move|mv|pip install|pip uninstall|npx|pnpx|(?:npm|pnpm|yarn|bun) (?:install|i|ci|add|exec|x|"
    r"dlx|update|publish)|git (?:push|reset|checkout|clean|rebase|"
    r"merge|commit)|curl|wget|invoke-webrequest|powershell|cmd|setx|taskkill|kill)\b",
    re.I,
)
# Code written into the command itself (python -c, node -e): nobody can tell from its words what it does.
INLINE_CODE = re.compile(r"\s-(?:[a-z]{0,3}c|p?e|p(?=\s+[\"'])|-eval|-print)(?![\w-])", re.I)
# Windows starts .cmd files, such as npm's, through its shell, which would act on these signs.
SHELL_SIGNS = re.compile(r"[&|<>^%!\"]")


def is_secret(relative: str) -> bool:
    """Keys, .env files and password stores, and data files whose names look like they hold secrets."""
    relative = relative.replace("\\", "/")
    name = relative.rsplit("/", 1)[-1]
    if KEY_FILE.search(relative):
        return True
    if Path(name).suffix.lower() in CODE_SUFFIXES:
        return False  # Source code is not a secret even when it is called credentials.py
    return bool(NAMED_FILE.search(relative) or SECRET_NAME.search(name))


class WorkspaceError(Exception):
    """A refusal that is explained to the model: outside, secret, git, missing, ambiguous, binary, big."""

    def __init__(self, code, detail=""):
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code, self.detail = code, detail


@dataclass(frozen=True)
class Change:
    """A proposed change to one file. Nothing is written until it is applied."""

    path: str  # Relative to the folder
    before: str
    after: str
    new: bool = False

    @property
    def diff(self) -> str:
        lines = difflib.unified_diff(
            self.before.splitlines(),
            self.after.splitlines(),
            "(new file)" if self.new else f"a/{self.path}",
            f"b/{self.path}",
            lineterm="",
            n=3,
        )
        return "\n".join(lines)

    @property
    def counts(self) -> tuple[int, int]:
        """(lines added, lines removed)."""
        added = removed = 0
        for line in self.diff.splitlines():
            if line.startswith("+") and not line.startswith("+++"):
                added += 1
            elif line.startswith("-") and not line.startswith("---"):
                removed += 1
        return added, removed


def normalize_command(command: str) -> str:
    return " ".join(command.strip().split())


def is_safe_command(command: str) -> bool:
    """Checks that stay inside the project and ask to change nothing, so they may run without asking."""
    text = normalize_command(command)
    if re.search(r"[|&;<>`$]|\n", text):
        return False
    if not any(pattern.search(text) for pattern in SAFE_COMMANDS):
        return False
    words = [word.strip("\"'") for word in text.split()[1:]]
    if re.search(r"\bruff(?:\.exe)? format\b", text, re.I) and not {"--check", "--diff"} & set(
        words
    ):
        return False
    return not any(
        WRITING_FLAG.search(word)
        or OUTSIDE_PATH.search(word)
        or (word and is_secret(re.split(r"[:=]", word)[-1]))
        for word in words
    )


def is_risky_command(command: str) -> bool:
    """What even full auto asks about: it deletes, installs, goes online, changes git, leaves the project or carries code."""
    text = normalize_command(command)
    return bool(WARNED.search(text) or INLINE_CODE.search(text)) or any(
        OUTSIDE_PATH.search(word.strip("\"'")) for word in text.split()
    )


def runs_code(command: str) -> bool:
    """Whether a safe command can execute the project's own code (tests, builds, plugins)."""
    return not re.match(r"(?:git|ruff)\b", normalize_command(command), re.I)


def syntax_check(path: str, text: str) -> str:
    """Fast, safe in-process syntax check for .py and .json files (never executes code)."""
    low = (path or "").lower()
    if low.endswith(".py"):
        try:
            compile(text, path, "exec", dont_inherit=True)  # Unlike `ast.parse`, sees a `return` outside a function
        except SyntaxError as err:
            line = f" line {err.lineno}" if err.lineno else ""
            return f"Syntax error in {path}{line}: {err.msg}"
    elif low.endswith(".json"):
        try:
            json.loads(text)
        except json.JSONDecodeError as err:
            return f"JSON syntax error in {path} line {err.lineno} col {err.colno}: {err.msg}"
    return ""


LINE_NUMBER = re.compile(r"^ *\d+\| ?", re.M)  # As `Workspace.read` puts it before every line


def closest_block_hint(flat: str, old: str, max_lines: int = 8) -> str:
    """Return a verbatim numbered snippet from `flat` closest to `old` so small models fix mismatches in 1 turn."""
    file_lines = flat.splitlines()
    old_lines = [ln.strip() for ln in old.splitlines() if ln.strip()]
    if not file_lines or not old_lines:
        return ""
    wanted = old_lines[0]
    best_idx = -1
    best_ratio = 0.0
    for idx, line in enumerate(file_lines):
        stripped = line.strip()
        if not stripped:
            continue
        ratio = difflib.SequenceMatcher(None, wanted, stripped).ratio()
        if ratio > best_ratio:
            best_ratio = ratio
            best_idx = idx
    if best_idx < 0 or best_ratio < 0.45:
        return ""
    span = min(max_lines, max(3, len(old_lines) + 2))
    start = max(0, best_idx - 1)
    end = min(len(file_lines), start + span)
    snippet = "\n".join(f"{i + 1}: {file_lines[i]}" for i in range(start, end))
    return f" The closest lines in this file (copy exact indentation without line numbers):\n{snippet}"


class Workspace:
    def __init__(self, root, data_dir):
        self.root = Path(root).resolve()
        if not self.root.is_dir():
            raise WorkspaceError("missing", str(root))
        self.backups = Path(data_dir) / "checkpoints"
        self.applied: list[Path] = []  # Checkpoint folders, newest last

    # -- paths ---------------------------------------------------------------------------------

    def resolve(self, relative, *, write=False) -> Path:
        text = str(relative or ".").strip().replace("\\", "/")
        if re.match(r"^[A-Za-z]:|^/|^~", text):
            raise WorkspaceError("outside", "use a path inside the project folder")
        path = (self.root / text).resolve()
        if not path.is_relative_to(self.root):
            raise WorkspaceError("outside", text)
        rel = path.relative_to(self.root).as_posix()
        if is_secret(rel):
            raise WorkspaceError("secret", rel)
        parts = set(path.relative_to(self.root).parts)
        if ".git" in parts:
            raise WorkspaceError("git", rel)
        if write and (parts & IGNORED):
            raise WorkspaceError("ignored", rel)
        return path

    def relative(self, path: Path) -> str:
        return path.relative_to(self.root).as_posix() or "."

    # -- reading -------------------------------------------------------------------------------

    def listing(self, relative=".", depth=2) -> str:
        base = self.resolve(relative)
        if not base.is_dir():
            raise WorkspaceError("notfolder", relative)
        out = []

        def walk(folder: Path, level: int):
            try:
                entries = sorted(folder.iterdir(), key=lambda p: (not p.is_dir(), p.name.lower()))
            except OSError:
                return
            for entry in entries:
                if len(out) >= MAX_LIST:
                    return
                if entry.name in IGNORED or is_secret(entry.name):
                    continue
                if entry.is_dir():
                    out.append(self.relative(entry) + "/")
                    if level < depth:
                        walk(entry, level + 1)
                else:
                    out.append(f"{self.relative(entry)}  ({entry.stat().st_size} bytes)")

        walk(base, 1)
        more = "\n(more entries not shown)" if len(out) >= MAX_LIST else ""
        return "\n".join(out) + more if out else "(empty)"

    def text(self, path: Path, *, exact=False) -> str:
        """The file's text. `exact` refuses a file that is not UTF-8: writing it back would ruin its letters."""
        if not path.is_file():
            raise WorkspaceError("missing", self.relative(path))
        if path.stat().st_size > MAX_READ_BYTES:
            raise WorkspaceError("big", f"{path.stat().st_size} bytes")
        data = path.read_bytes()
        if b"\x00" in data[:4096]:
            raise WorkspaceError("binary", self.relative(path))
        try:
            return data.decode("utf-8-sig", errors="strict" if exact else "replace")
        except UnicodeDecodeError:
            raise WorkspaceError(
                "encoding", "this file is not saved as UTF-8, so Fairy cannot change it safely"
            ) from None

    def read(self, relative, start=1, end=None) -> str:
        path = self.resolve(relative)
        lines = self.text(path).splitlines()
        start = max(1, int(start or 1))
        end = min(
            len(lines), int(end) if end else start + MAX_READ_LINES - 1, start + MAX_READ_LINES - 1
        )
        body = "\n".join(f"{number:>5}| {lines[number - 1]}" for number in range(start, end + 1))
        if len(body) > MAX_READ_CHARS:
            body = body[:MAX_READ_CHARS] + "\n... (cut: ask for a smaller range)"
        return f"{self.relative(path)} lines {start}-{end} of {len(lines)}\n{body}"

    def search(self, text, relative=".") -> str:
        needle = str(text or "").casefold()
        if len(needle) < 2:
            raise WorkspaceError("short", "search for at least 2 characters")
        base = self.resolve(relative)
        hits = []
        for folder, names, files in os.walk(base):
            names[:] = sorted(n for n in names if n not in IGNORED)
            for name in sorted(files):
                path = Path(folder) / name
                if is_secret(self.relative(path)):
                    continue
                try:
                    content = self.text(path)
                except (WorkspaceError, OSError):
                    continue
                for number, line in enumerate(content.splitlines(), 1):
                    if needle in line.casefold():
                        hits.append(f"{self.relative(path)}:{number}: {line.strip()[:160]}")
                        if len(hits) >= MAX_SEARCH:
                            return "\n".join(hits) + "\n(more matches not shown)"
        return "\n".join(hits) or "(no matches)"

    # -- proposing and applying changes ----------------------------------------------------------

    def propose_edit(self, relative, old, new) -> Change:
        path = self.resolve(relative, write=True)
        before = self.text(path, exact=True)
        flat = before.replace("\r\n", "\n")
        old, new = str(old).replace("\r\n", "\n"), str(new).replace("\r\n", "\n")
        if not old:
            raise WorkspaceError("empty", "the text to replace must not be empty")
        count = flat.count(old)
        if count == 0 and all(LINE_NUMBER.match(line) for line in old.split("\n") if line.strip()):
            # Copied as `read` shows it, with the numbers: the right text all the same
            old, new = LINE_NUMBER.sub("", old), LINE_NUMBER.sub("", new)
            count = flat.count(old) if old.strip() else 0
        if count == 0:
            hint = closest_block_hint(flat, old) or (
                " Nothing like it is in this file, so check the path."
            )
            raise WorkspaceError(
                "nomatch",
                "the text to replace was not found in this file. Copy it exactly from the file, "
                "without the line numbers and the | mark." + hint,
            )
        if count > 1:
            raise WorkspaceError(
                "ambiguous", f"it appears {count} times; include more surrounding lines"
            )
        if old == new:
            raise WorkspaceError("same", "nothing would change")
        rel, at = self.relative(path), flat.index(old)
        after = flat.replace(old, new, 1)
        lead = flat[flat.rfind("\n", 0, at) + 1 : at]
        if lead and not lead.strip() and "\n" in new and rel.endswith(".py") and syntax_check(rel, after):
            # Copied from the first letter on: the lines after the first one lack the indentation of the place
            moved = flat[:at] + re.sub(r"\n(?=[^\n])", "\n" + lead, new) + flat[at + len(old) :]
            after = after if syntax_check(rel, moved) else moved
        return Change(rel, flat, after)

    def propose_write(self, relative, content) -> Change:
        path = self.resolve(relative, write=True)
        if path.is_dir():
            raise WorkspaceError("notfile", relative)
        content = str(content).replace("\r\n", "\n")
        if len(content) > 200_000:
            raise WorkspaceError("big", "write at most 200,000 characters at a time")
        if path.exists():
            before = self.text(path, exact=True).replace("\r\n", "\n")
            if before == content:
                raise WorkspaceError("same", "nothing would change")
            return Change(self.relative(path), before, content)
        return Change(self.relative(path), "", content, new=True)

    def apply(self, change: Change) -> str:
        """Write the change after saving the old file; returns the checkpoint's name."""
        path = self.resolve(change.path, write=True)
        now = self.text(path, exact=True).replace("\r\n", "\n") if path.exists() else None
        if now != (None if change.new else change.before):
            raise WorkspaceError(
                "changed", "the file was edited after this change was proposed; read it again"
            )
        stamp = f"{time.strftime('%Y%m%d-%H%M%S')}-{len(self.applied) + 1}"
        number = 1
        while (self.backups / stamp).exists():  # Never write over an earlier copy
            number += 1
            stamp = f"{stamp.split('+')[0]}+{number}"
        folder = self.backups / stamp
        folder.mkdir(parents=True, exist_ok=True)
        marker = folder / (change.path.replace("/", "__") + (".new" if change.new else ".orig"))
        if change.new:
            marker.write_text(change.path, encoding="utf-8")
        else:
            marker.write_bytes(path.read_bytes())
            (folder / "path.txt").write_text(change.path, encoding="utf-8")
        original = path.read_bytes() if path.exists() else b""
        crlf = b"\r\n" in original and b"\n" not in original.replace(b"\r\n", b"")
        text = change.after.replace("\n", "\r\n") if crlf else change.after
        bom = original.startswith(b"\xef\xbb\xbf")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((b"\xef\xbb\xbf" if bom else b"") + text.encode("utf-8"))
        # For the timeline: where this was, and what was written, so a later edit is never undone over.
        (folder / "root.txt").write_text(str(self.root), encoding="utf-8")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        (folder / "after.sha256").write_text(digest, encoding="utf-8")
        self.applied.append(folder)
        return stamp

    def undo(self) -> str:
        """Put back the file as it was before the latest applied change; returns its path."""
        while self.applied and (self.applied[-1] / "undone").exists():
            self.applied.pop()  # Already undone from the timeline
        if not self.applied:
            raise WorkspaceError("nothing", "no change to undo")
        folder = self.applied[-1]
        new = next(folder.glob("*.new"), None)
        relative = (new or folder / "path.txt").read_text(encoding="utf-8")
        path = self.resolve(relative, write=True)
        expected = (folder / "after.sha256").read_text(encoding="utf-8").strip()
        if path.is_file() and hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            raise WorkspaceError("changed", relative)  # Edited since: that work is not thrown away
        if new is not None:
            path.unlink(missing_ok=True)
        else:
            path.write_bytes(next(folder.glob("*.orig")).read_bytes())
        (folder / "undone").write_text("", encoding="utf-8")
        self.applied.pop()
        return relative

    # -- commands ------------------------------------------------------------------------------

    def interpreter(self) -> str:
        for candidate in (
            self.root / ".venv" / "Scripts" / "python.exe",
            self.root / "venv" / "Scripts" / "python.exe",
        ):
            if candidate.is_file():
                return str(candidate)
        return sys.executable

    async def run_beside(self, command: str) -> tuple[int, str]:
        """`run` in a thread: a stop ends the command, and every program it started, at once."""
        stop = threading.Event()
        try:
            return await asyncio.to_thread(self.run, command, stop=stop)
        finally:
            stop.set()

    def run(self, command: str, seconds: int = COMMAND_SECONDS, stop=None) -> tuple[int, str]:
        """Run one command in the folder with no shell; (exit code, output trimmed to MAX_OUTPUT)."""
        text = normalize_command(command)
        if REFUSED.search(text):
            raise WorkspaceError(
                "refused", "this kind of command is for the user to run, not Fairy"
            )
        args = shlex.split(text, posix=False)
        args = [a[1:-1] if len(a) > 1 and a[0] == a[-1] and a[0] in "\"'" else a for a in args]
        if not args:
            raise WorkspaceError("empty", "no command")
        if args[0].casefold() in {"python", "python3", "py", "python.exe"}:
            args[0] = self.interpreter()
            if args[1:2] == ["-3"]:
                del args[1]
        args[0] = shutil.which(args[0]) or args[0]  # npm is npm.cmd, which Windows does not look for by itself
        if args[0].casefold().endswith((".cmd", ".bat")) and any(SHELL_SIGNS.search(a) for a in args[1:]):
            raise WorkspaceError("shell", 'one command at a time, without & | < > ^ % ! or " in it')
        env = {
            k: v
            for k, v in os.environ.items()
            if not re.search(r"KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL", k, re.I)
        }
        env.pop("OPENBLAS_NUM_THREADS", None)  # Set for Fairy herself, in fairy/__init__.py
        env["PYTHONIOENCODING"] = "utf-8"
        try:
            process = subprocess.Popen(
                args, cwd=self.root, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )  # fmt: skip
        except OSError as error:
            raise WorkspaceError("notfound", f"{args[0]}: {error.strerror or error}") from error
        job, late, until = ProcessJob(), "", time.monotonic() + seconds
        try:
            job.attach(process)
        except OSError:
            pass  # Over already
        while True:
            try:
                printed = b"".join(process.communicate(timeout=0.1))
                break
            except subprocess.TimeoutExpired:
                if not late and (time.monotonic() > until or stop is not None and stop.is_set()):
                    late = f"\n(stopped after {seconds} seconds)"
                    job.close()  # Ends all it started too: one of them would hold the output open
                    process.kill()
        if not late:
            job.release()
        code = -1 if late else process.returncode
        output = (printed.decode("utf-8", errors="replace") + late).strip()
        if len(output) > MAX_OUTPUT:
            output = output[:3000] + "\n... (middle cut) ...\n" + output[-(MAX_OUTPUT - 3000) :]
        return code, output


def git_summary(root) -> tuple[str, int] | None:
    """(branch, number of changed files) of the project's git repository, or None when it has none.

    Only two read-only git commands run, without a shell, each with a short time limit.
    """
    root = Path(root)
    if not (root / ".git").exists():
        return None

    def git(*args):
        try:
            done = subprocess.run(
                ["git", "-C", str(root), *args],
                capture_output=True,
                text=True,
                timeout=5,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except (OSError, subprocess.SubprocessError):
            return None
        return done.stdout if done.returncode == 0 else None

    branch = git("rev-parse", "--abbrev-ref", "HEAD") or git(
        "symbolic-ref", "--short", "HEAD"
    )  # The second also works before the first commit
    if branch is None:
        return None
    status = git("status", "--porcelain") or ""
    return branch.strip() or "HEAD", len([line for line in status.splitlines() if line.strip()])


def tree_entries(root, relative="."):
    """(name, is_folder) of what is directly inside a folder, folders first, without anything the rules hide."""
    base = Path(root) / relative
    found = []
    try:
        with os.scandir(base) as entries:
            for entry in entries:
                name = entry.name
                if name in IGNORED or name.startswith(".git") or is_secret(name):
                    continue
                found.append((name, entry.is_dir(follow_symlinks=False)))
    except OSError:
        return []
    return sorted(found, key=lambda row: (not row[1], row[0].casefold()))[:300]
