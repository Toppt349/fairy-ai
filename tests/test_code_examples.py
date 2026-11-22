import json
import tempfile
import unittest
from pathlib import Path

from fairy import code_examples as ex


def tool(step, kind, **more):
    return {"type": "tool", "id": step, "tool": kind, **more}


def result(step, ok=True, summary="", output=""):
    return {"type": "result", "id": step, "ok": ok, "summary": summary, "output": output}


GOOD = {
    "task": "แก้บั๊กใน D:\\Users\\Somchai\\app\\calc.py แล้วส่งผลไป somchai@example.com",
    "state": "ok",
    "mode": "ask",
    "answer": "แก้แล้ว key=nvapi-ABCDEFGHIJKLMNOPQRSTUVWX",
    "events": [
        {"type": "thought", "text": "ต้องอ่านโค้ดก่อน"},
        tool(1, "read", path="calc.py"),
        result(1, True, "calc.py lines 1-6"),
        tool(2, "read", path=".env"),
        result(2, False, "Error (secret)"),
        {"type": "thought", "text": "แก้ให้เป็นบวก"},
        tool(
            3, "edit", path="calc.py", diff="-    return a - b\n+    return a + b", test_file=False
        ),
        {"type": "decision", "id": 3, "state": "applied"},
        result(3, True, "+1 −1"),
        tool(4, "run", command="python -m unittest"),
        result(4, True, "ผ่าน", "OK"),
        {"type": "done", "say": "x"},
    ],
}


def variant(**changes):
    return {**GOOD, **changes}


class RedactTests(unittest.TestCase):
    def test_keys_emails_and_paths_are_removed(self):
        text = (
            "token=abc12345 password: hunter22 sk-ABCDEFGHIJKLMNOPQRSTUV mail me@site.com "
            "C:\\Users\\Somchai\\proj\\a.py Authorization: Bearer abcdefghijklmnop1234"
        )
        out = ex.redact(text, project="C:\\Users\\Somchai\\proj", home="C:\\Users\\Somchai")
        for leaked in (
            "abc12345",
            "hunter22",
            "ABCDEFGHIJKLMNOP",
            "me@site.com",
            "Somchai",
            "abcdefghijklmnop1234",
        ):
            self.assertNotIn(leaked, out)
        self.assertIn("<project>", out)
        self.assertIn("<secret>", out)
        self.assertIn("<email>", out)

    def test_both_slash_styles_and_short_paths_are_handled(self):
        out = ex.redact("D:/work/app/x.py and D:\\work\\app\\y.py", project="D:\\work\\app")
        self.assertEqual(out, "<project>/x.py and <project>\\y.py")
        self.assertEqual(ex.redact("a/b", project="/"), "a/b")


class TraceTests(unittest.TestCase):
    def test_a_temporary_project_path_in_test_output_is_removed(self):
        trace = r'File "C:\Users\Somchai\AppData\Local\Temp\tmpab12cd\project\utils.py", line 3'
        out = ex.redact(trace)
        self.assertNotIn("Somchai", out)
        self.assertIn("<project>", out)
        self.assertEqual(ex.redact("C:/Users/Somchai/x.txt"), "<home>/x.txt")

    def test_old_examples_can_be_cleaned_deeply(self):
        data = {"a": ["mail me@site.com", {"b": "token=abcdef123"}], "n": 3}
        out = ex.clean_example(data)
        self.assertEqual(out["n"], 3)
        self.assertNotIn("me@site.com", json.dumps(out))
        self.assertNotIn("abcdef123", json.dumps(out))


class LabelTests(unittest.TestCase):
    def test_labels(self):
        self.assertEqual(ex.label_for(GOOD), "good")
        self.assertEqual(ex.label_for(variant(state="stopped")), "bad")
        self.assertEqual(ex.label_for(variant(state="error")), "bad")
        rejected = [*GOOD["events"], {"type": "decision", "id": 9, "state": "rejected"}]
        self.assertEqual(ex.label_for(variant(events=rejected)), "bad")
        failed_run = [e for e in GOOD["events"] if e.get("id") != 4] + [
            tool(4, "run", command="x"),
            result(4, False),
        ]
        self.assertEqual(ex.label_for(variant(events=failed_run)), "bad")
        test_edit = [
            dict(e, test_file=True) if e.get("tool") == "edit" else e for e in GOOD["events"]
        ]
        self.assertEqual(ex.label_for(variant(events=test_edit)), "unsure")
        explain = [tool(1, "read", path="a.py"), result(1)]
        self.assertEqual(ex.label_for(variant(events=explain)), "unsure")
        no_check = [e for e in GOOD["events"] if e.get("id") != 4]
        self.assertEqual(ex.label_for(variant(events=no_check)), "unsure")
        stuck = [*GOOD["events"], {"type": "stuck", "say": "x"}]
        self.assertEqual(ex.label_for(variant(events=stuck)), "bad")


class BuildTests(unittest.TestCase):
    def test_an_example_keeps_the_steps_but_no_secrets(self):
        example = ex.build(
            GOOD, project="D:\\Users\\Somchai\\app", home="D:\\Users\\Somchai", model="m"
        )
        text = json.dumps(example, ensure_ascii=False)
        for leaked in ("Somchai", "somchai@example.com", "ABCDEFGHIJKLMNOP"):
            self.assertNotIn(leaked, text)
        self.assertEqual(example["label"], "good")
        self.assertEqual(example["model"], "m")
        tools = [(s.get("tool"), s.get("path") or s.get("command")) for s in example["steps"]]
        self.assertEqual(
            tools, [("read", "calc.py"), ("edit", "calc.py"), ("run", "python -m unittest")]
        )
        self.assertNotIn(".env", text)  # The step on a secret file is dropped
        edit = example["steps"][1]
        self.assertEqual(edit["thought"], "แก้ให้เป็นบวก")
        self.assertIn("+    return a + b", edit["diff"])
        self.assertEqual(example["steps"][2]["output"], "OK")

    def test_a_rejected_change_is_kept_as_a_bad_example(self):
        events = [
            tool(1, "edit", path="a.py", diff="-x\n+y"),
            {"type": "decision", "id": 1, "state": "rejected"},
        ]
        example = ex.build({"task": "t", "state": "ok", "events": events, "answer": ""})
        self.assertEqual(example["label"], "bad")
        self.assertEqual(example["rejected_edits"], [{"path": "a.py", "diff": "-x\n+y"}])


class StoreTests(unittest.TestCase):
    def test_add_count_mark_and_export(self):
        with tempfile.TemporaryDirectory() as folder:
            store = ex.ExampleStore(Path(folder) / "examples")
            self.assertEqual(store.all(), [])
            good = ex.build(GOOD)
            bad = ex.build(variant(state="stopped"))
            store.add(good)
            store.add(bad)
            (store.folder / "junk.json").write_text("{nope")
            self.assertEqual(store.counts(), {"good": 1, "bad": 1, "unsure": 0})
            self.assertFalse(store.mark("../x", "good"))
            self.assertFalse(store.mark(good["id"], "great"))
            self.assertTrue(store.mark(bad["id"], "good"))
            self.assertEqual(store.counts()["good"], 2)
            target = Path(folder) / "out" / "x.jsonl"
            self.assertEqual(store.export(target), 2)
            lines = target.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 2)
            self.assertTrue(all(json.loads(line)["label"] == "good" for line in lines))
            self.assertEqual(store.export(target, labels=("bad",)), 0)


if __name__ == "__main__":
    unittest.main()
