import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from fairy.code_tools import (
    REFUSED,
    Change,
    Workspace,
    WorkspaceError,
    is_risky_command,
    is_safe_command,
    is_secret,
    runs_code,
)


class WorkspaceCase(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        base = Path(self.directory.name)
        self.root, self.data = base / "project", base / "data"
        self.root.mkdir()
        files = {
            "a.py": "def add(a, b):\n    return a - b\n\n\ndef twice(x):\n    return x * 2\n",
            "sub/b.py": "print('b')\n",
            "fairy/credentials.py": "NAME = 'code'\n",
            ".env": "API_KEY=secret\n",
            "id_rsa": "private",
            "secrets.json": "{}",
            ".git/config": "[core]\n",
            "node_modules/x.js": "x\n",
            "notes.txt": "hello needle world\n",
        }
        for name, text in files.items():
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8", newline="")
        (self.root / "image.bin").write_bytes(b"\x00\x01\x02" * 100)
        self.work = Workspace(self.root, self.data)

    def refused(self, code, call, *args, **kwargs):
        with self.assertRaises(WorkspaceError) as error:
            call(*args, **kwargs)
        self.assertEqual(error.exception.code, code)


class PathRuleTests(WorkspaceCase):
    def test_nothing_outside_the_folder_can_be_reached(self):
        for path in (
            "..",
            "../x.py",
            "sub/../../x",
            "C:/Windows/win.ini",
            "C:\\Windows",
            "/etc/passwd",
            "~/x",
            "\\\\server\\share",
        ):
            with self.subTest(path):
                self.refused("outside", self.work.resolve, path)
        self.assertEqual(
            self.work.resolve("sub/../a.py").name, "a.py"
        )  # Going up and down inside is fine

    def test_secret_files_cannot_be_read_written_listed_or_searched_but_code_named_credentials_can(
        self,
    ):
        for path in (".env", "id_rsa", "secrets.json"):
            with self.subTest(path):
                self.refused("secret", self.work.read, path)
                self.refused("secret", self.work.resolve, path, write=True)
        listing = self.work.listing(".", 3)
        self.assertNotIn(".env", listing)
        self.assertNotIn("id_rsa", listing)
        self.assertNotIn("secrets.json", listing)
        self.assertNotIn("node_modules", listing)
        self.assertNotIn(".git", listing)
        self.assertIn("a.py", listing)
        self.assertIn("fairy/credentials.py", listing)
        self.assertIn("NAME", self.work.read("fairy/credentials.py"))
        self.assertNotIn(
            "secret", self.work.search("secret")
        )  # .env and secrets.json are not searched
        self.assertFalse(is_secret("tokens.py") or is_secret("src/env.py") or is_secret("notes.md"))
        self.assertTrue(
            is_secret("passwords.csv") and is_secret("a/b/server.pem") and is_secret(".env.local")
        )

    def test_the_version_control_folder_and_ignored_folders_cannot_be_written(self):
        self.refused("git", self.work.resolve, ".git/config")
        self.refused("git", self.work.resolve, ".git/hooks/pre-commit", write=True)
        self.refused("ignored", self.work.propose_write, "node_modules/new.js", "x")
        self.refused("ignored", self.work.propose_write, "__pycache__/x.py", "x")


class ReadingTests(WorkspaceCase):
    def test_listing_reading_and_searching(self):
        self.assertIn("sub/", self.work.listing("."))
        self.assertIn("sub/b.py", self.work.listing("sub"))
        text = self.work.read("a.py")
        self.assertIn("    1| def add(a, b):", text)
        self.assertIn("lines 1-6 of 6", text)
        self.assertEqual(self.work.read("a.py", 5, 6).count("\n"), 2)
        self.assertEqual(self.work.search("NEEDLE"), "notes.txt:1: hello needle world")  # Any case
        self.assertEqual(self.work.search("no such text here"), "(no matches)")
        self.refused("short", self.work.search, "a")
        self.refused("notfolder", self.work.listing, "a.py")

    def test_binary_missing_and_huge_files_and_long_reads_are_limited(self):
        self.refused("binary", self.work.read, "image.bin")
        self.refused("missing", self.work.read, "nope.py")
        (self.root / "huge.txt").write_text("x" * 450_000)
        self.refused("big", self.work.read, "huge.txt")
        (self.root / "long.txt").write_text("\n".join(f"line {n}" for n in range(1, 1000)))
        part = self.work.read("long.txt")
        self.assertIn("lines 1-250 of 999", part)
        self.assertNotIn("line 400", part)
        many = Workspace(self.root, self.data)
        for number in range(250):
            (self.root / f"f{number}.py").write_text("x")
        self.assertIn("more entries not shown", many.listing(".", 1))


class ChangeTests(WorkspaceCase):
    def test_lines_without_the_indentation_of_the_place_are_moved_in(self):
        change = self.work.propose_edit("a.py", "return a - b", "if a > b:\n    return a\nreturn a + b")
        self.assertIn("    if a > b:\n        return a\n    return a + b\n", change.after)
        right = self.work.propose_edit("a.py", "return a - b", "a += 1\n    return a + b")  # Fits as it is
        self.assertIn("    a += 1\n    return a + b\n", right.after)

    def test_an_edit_needs_text_that_appears_exactly_once(self):
        change = self.work.propose_edit("a.py", "return a - b", "return a + b")
        self.assertEqual(change.counts, (1, 1))
        self.assertIn("-    return a - b", change.diff)
        self.assertIn("+    return a + b", change.diff)
        self.assertIn(
            "return a - b", (self.root / "a.py").read_text()
        )  # A proposal changes nothing
        self.refused("nomatch", self.work.propose_edit, "a.py", "return a * b", "x")
        self.refused("nomatch", self.work.propose_edit, "a.py", "    1| ", "x")
        shown = next(line for line in self.work.read("a.py").split("\n") if "return a - b" in line)
        change = self.work.propose_edit("a.py", shown, shown + "\n# end")  # With its line number
        self.assertIn("    return a - b\n# end\n", change.after)
        self.refused("ambiguous", self.work.propose_edit, "a.py", "return", "yield")
        self.refused("same", self.work.propose_edit, "a.py", "return a - b", "return a - b")
        self.refused("empty", self.work.propose_edit, "a.py", "", "x")
        self.refused("missing", self.work.propose_edit, "nope.py", "a", "b")

    def test_applying_keeps_the_files_line_endings_and_can_be_undone(self):
        crlf = self.root / "win.py"
        crlf.write_bytes(b"one\r\ntwo\r\nthree\r\n")
        change = self.work.propose_edit("win.py", "two", "TWO")
        self.work.apply(change)
        self.assertEqual(crlf.read_bytes(), b"one\r\nTWO\r\nthree\r\n")
        bom = self.root / "bom.py"
        bom.write_bytes(b"\xef\xbb\xbfx = 1\n")
        self.work.apply(self.work.propose_edit("bom.py", "x = 1", "x = 2"))
        self.assertEqual(bom.read_bytes(), b"\xef\xbb\xbfx = 2\n")
        self.assertEqual(self.work.undo(), "bom.py")
        self.assertEqual(bom.read_bytes(), b"\xef\xbb\xbfx = 1\n")
        self.assertEqual(self.work.undo(), "win.py")
        self.assertEqual(crlf.read_bytes(), b"one\r\ntwo\r\nthree\r\n")
        self.refused("nothing", self.work.undo)

    def test_new_files_are_created_and_undo_removes_them_and_existing_ones_become_edits(self):
        change = self.work.propose_write("pkg/new.py", "x = 1\n")
        self.assertTrue(change.new)
        self.assertEqual(change.counts, (1, 0))
        self.work.apply(change)
        self.assertEqual((self.root / "pkg" / "new.py").read_text(), "x = 1\n")
        self.assertEqual(self.work.undo(), "pkg/new.py")
        self.assertFalse((self.root / "pkg" / "new.py").exists())
        replace = self.work.propose_write("sub/b.py", "print('c')\n")
        self.assertFalse(replace.new)
        self.assertEqual(replace.counts, (1, 1))
        self.refused("same", self.work.propose_write, "sub/b.py", "print('b')\n")
        self.refused("notfile", self.work.propose_write, "sub", "x")
        self.refused("big", self.work.propose_write, "big.py", "x" * 200_001)
        self.assertTrue(
            list((self.data / "checkpoints").glob("*"))
        )  # Old copies are kept outside the project

    def test_the_diff_of_a_change_object(self):
        change = Change("x.py", "a\nb\n", "a\nc\nd\n")
        self.assertEqual(change.counts, (2, 1))
        self.assertTrue(change.diff.startswith("--- a/x.py"))


class CommandTests(WorkspaceCase):
    def test_only_plain_tests_and_checks_may_run_without_asking(self):
        for command in (
            "python -m unittest discover -s tests",
            "python -m pytest -q",
            "pytest",
            "ruff check .",
            "git status",
            "git diff HEAD~1",
            "npm test",
            "cargo test",
            "go test ./...",
        ):
            with self.subTest(command):
                self.assertTrue(is_safe_command(command))
        for command in (
            "pip install requests",
            "git push",
            "git commit -am x",
            "python -m unittest && del a.py",
            "python -m unittest | more",
            "git diff --output=x",
            "del a.py",
            "curl http://x",
            "powershell -c 1",
            "python script.py",
            "npm install",
        ):
            with self.subTest(command):
                self.assertFalse(is_safe_command(command))

    def test_a_check_that_writes_or_leaves_the_project_asks_first(self):
        for command in (
            "git diff --no-index C:/other/.env empty",
            "git diff ../other/a b",
            "git show HEAD:.env",
            "git diff --ext-diff",
            "git branch -D main",
            "git branch feature",
            "ruff check --fix .",
            "ruff check --unsafe-fixes .",
            "ruff format .",
            "python -m ruff format",
            "go build -o out.exe",
            "go test -exec calc ./...",
            "go test -coverprofile=c.out",
            "dotnet build --output out",
            "pytest ../outside",
            "pytest --basetemp=data",
            "pytest --junitxml=r.xml",
            "python -m unittest discover -s ..",
            "python -m unittest discover -s../x",
            "python -m unittest discover -sC:/x",
            r"python -m compileall \\server\share",
            "mypy --install-types",
            "ruff check ~/x",
        ):
            with self.subTest(command):
                self.assertFalse(is_safe_command(command))
        for command in (
            "git diff HEAD~1..HEAD",
            "git log main...feature --oneline",
            "git branch -a",
            "git branch --show-current",
            "ruff format --check .",
            "ruff check --output-format=concise src/credentials.py",
            "go test ./...",
            "pytest tests/test_a.py::test_b -q",
        ):
            with self.subTest(command):
                self.assertTrue(is_safe_command(command))

    def test_full_auto_still_asks_before_what_leaves_the_project_or_carries_code(self):
        for command in (
            "python -c \"import shutil; shutil.rmtree('C:/Users/me/Pictures')\"",
            "python -c \"import shutil, os; shutil.rmtree(os.path.expanduser('~'))\"",
            'python -Bc "print(1)"',
            "node -e \"require('fs').rmSync('x')\"",
            "node -p \"require('fs').rmSync('x')\"",
            "python tidy.py D:\\photos",
            "python tidy.py '..\\other' --all",
            "python tidy.py --folder=/home",
            "C:\\Users\\me\\Downloads\\setup.exe",
            "del notes.txt",
            "pip  install x",
            "npm ci",
            "npx some-package",
            "yarn add x",
        ):
            with self.subTest(command):
                self.assertTrue(is_risky_command(command))
        for command in (
            "python main.py --port 8000",
            "python tools/build.py --out dist --check",
            "npm start",
            "npm run dev -- -p 3000",
            "node server.js",
        ):
            with self.subTest(command):
                self.assertFalse(is_risky_command(command))

    def test_only_commands_that_never_run_project_code_are_pure_reads(self):
        for command in ("git status", "git diff", "ruff check ."):
            self.assertFalse(runs_code(command), command)
        for command in ("pytest", "python -m ruff check", "npm test", "cargo check", "mypy ."):
            self.assertTrue(runs_code(command), command)

    def test_a_file_that_is_not_utf8_is_left_alone(self):
        path = self.root / "old.txt"
        path.write_bytes("สวัสดี x".encode("cp874"))
        self.refused("encoding", self.work.propose_edit, "old.txt", "x", "y")
        self.refused("encoding", self.work.propose_write, "old.txt", "y")

    def test_the_users_own_edits_are_never_overwritten(self):
        path = self.root / "a.py"
        change = self.work.propose_edit("a.py", "a - b", "a + b")
        mine = path.read_text(encoding="utf-8") + "# mine\n"
        path.write_text(mine, encoding="utf-8", newline="")
        self.refused("changed", self.work.apply, change)
        self.work.apply(self.work.propose_edit("a.py", "a - b", "a + b"))
        mine = path.read_text(encoding="utf-8") + "# later\n"
        path.write_text(mine, encoding="utf-8", newline="")
        self.refused("changed", self.work.undo)
        self.assertEqual(path.read_text(encoding="utf-8"), mine)
        fresh = self.work.propose_write("fresh.py", "x")
        (self.root / "fresh.py").write_text("user", encoding="utf-8")
        self.refused("changed", self.work.apply, fresh)

    def test_dangerous_commands_are_refused_outright(self):
        for command in (
            "format c:",
            "format /q d:",
            "shutdown /s",
            "rm -rf /",
            "rd /s /q C:\\x",
            "del /s *.py",
            "reg delete HKCU\\x",
            "diskpart",
        ):
            with self.subTest(command):
                self.refused("refused", self.work.run, command)

    def test_tidying_code_is_not_formatting_a_disk(self):
        for command in ("ruff format .", "npm run format", "prettier --check format.js"):
            self.assertIsNone(REFUSED.search(command), command)

    def test_a_command_runs_in_the_folder_without_a_shell_and_without_secret_variables(self):
        code, output = self.work.run('python -c "print(40 + 2)"')
        self.assertEqual((code, output), (0, "42"))
        code, output = self.work.run('python -c "import os; print(os.path.basename(os.getcwd()))"')
        self.assertEqual(output, "project")
        # No shell: an operator is only an argument, nothing after it runs.
        code, output = self.work.run('python -c "print(1)" && echo second')
        self.assertNotIn("second", output)
        os.environ["FAIRY_TEST_API_KEY"] = "leak"
        self.addCleanup(os.environ.pop, "FAIRY_TEST_API_KEY", None)
        code, output = self.work.run(
            "python -c \"import os; print(os.environ.get('FAIRY_TEST_API_KEY', 'absent'))\""
        )
        self.assertEqual(output, "absent")
        # Fairy keeps NumPy small for herself; the user's program may use every thread
        self.assertIn("OPENBLAS_NUM_THREADS", os.environ)
        code, output = self.work.run("python -c \"import os; print('OPENBLAS_NUM_THREADS' in os.environ)\"")
        self.assertEqual(output, "False")

    def test_failures_timeouts_missing_programs_and_long_output_are_reported(self):
        code, output = self.work.run('python -c "import sys; sys.exit(3)"')
        self.assertEqual(code, 3)
        code, output = self.work.run('python -c "import time; time.sleep(5)"', seconds=1)
        self.assertEqual(code, -1)
        self.assertIn("stopped after 1 seconds", output)
        self.refused("notfound", self.work.run, "no-such-program-xyz --version")
        code, output = self.work.run("python -c \"print('x' * 20000)\"")
        self.assertLess(len(output), 8200)
        self.assertIn("middle cut", output)
        self.assertEqual(
            self.work.interpreter(), sys.executable
        )  # No project virtual environment here

    def test_a_time_limit_ends_the_programs_a_command_started_too(self):
        (self.root / "slow.py").write_text(
            "import subprocess, sys\nprint('begun', flush=True)\n"
            "subprocess.run([sys.executable, '-c', 'import time; time.sleep(20)'])\n"
        )
        begun = time.monotonic()
        code, output = self.work.run("python slow.py", seconds=2)
        self.assertLess(time.monotonic() - begun, 10)
        self.assertEqual(code, -1)
        self.assertIn("begun", output)

    def test_a_program_a_finished_command_opened_stays_open(self):
        (self.root / "opens.py").write_text(
            "import subprocess, sys\nnone = subprocess.DEVNULL\n"
            "subprocess.Popen([sys.executable, 'later.py'], stdin=none, stdout=none, stderr=none)\n"
        )
        (self.root / "later.py").write_text("import time\ntime.sleep(1)\nopen('later.txt', 'w').close()\n")
        self.assertEqual(self.work.run("python opens.py")[0], 0)
        until = time.monotonic() + 10
        while not (self.root / "later.txt").exists() and time.monotonic() < until:
            time.sleep(0.05)
        self.assertTrue((self.root / "later.txt").exists())

    def test_tools_such_as_npm_are_found_and_never_get_signs_their_shell_would_act_on(self):
        tools = Path(self.directory.name) / "tools"
        tools.mkdir()
        (tools / "fairytool.cmd").write_text("@echo off\necho ran %1\n")
        with patch.dict(os.environ, {"PATH": f"{tools};{os.environ['PATH']}"}):
            self.assertEqual(self.work.run("fairytool test"), (0, "ran test"))
            for command in ("fairytool test && echo second", 'fairytool "a&echo second"', "fairytool %PATH%"):
                self.refused("shell", self.work.run, command)


if __name__ == "__main__":
    unittest.main()
