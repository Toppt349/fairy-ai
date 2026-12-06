import tempfile
import threading
import unittest
import unittest.mock
from pathlib import Path
from types import SimpleNamespace

import httpx

from fairy.local_llm import EngineError, LocalEngine, pick_device, server_args
from fairy.model_files import Library, load_catalog

LISTING = """Available devices:
  Vulkan0: AMD Radeon(TM) Graphics (8151 MiB, 7743 MiB free)
  Vulkan1: NVIDIA GeForce RTX 3050 Laptop GPU (3962 MiB, 2846 MiB free)
"""


class Process:
    def __init__(self, args, dead=False, **options):
        self.args, self.options = args, options
        self.code = 1 if dead else None

    def poll(self):
        return self.code

    def kill(self):
        self.code = -9

    def wait(self):
        return self.code


class Job:
    def attach(self, process):
        pass

    def close(self):
        pass


class EngineTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.catalog = load_catalog()
        self.library = Library(self.folder / "Fairy AI")
        exe = self.library.engine_dir(self.catalog.engine) / "llama-server.exe"
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b"MZ")
        self.path = self.add("โมเดล ของฉัน", "one.gguf")
        self.add("other", "two.gguf")
        self.started = []
        self.dead = 0  # How many of the next processes exit at once
        self.health = 200
        self.engine = LocalEngine(
            self.library,
            self.catalog,
            spawn=self.spawn,
            run=lambda *args, **options: SimpleNamespace(stdout=LISTING),
            transport=httpx.MockTransport(lambda _: httpx.Response(self.health)),
            job=Job,
        )
        self.addCleanup(self.engine.close)

    def add(self, folder, name):
        path = self.folder / folder / name
        path.parent.mkdir(parents=True)
        path.write_bytes(b"GGUF")
        self.library.add_existing(path)
        return path

    def spawn(self, args, **options):
        process = Process(args, dead=self.dead > 0, **options)
        self.dead -= 1
        self.started.append(process)
        return process

    def fails(self, code, *args):
        with self.assertRaises(EngineError) as caught:
            self.engine.ensure(*args)
        self.assertEqual(caught.exception.code, code)
        return caught.exception

    def test_picks_the_nvidia_card(self):
        self.assertEqual(pick_device(LISTING), "Vulkan1")
        self.assertIsNone(pick_device("Available devices:\n  Vulkan0: AMD Radeon (1 MiB)\n"))

    def test_server_arguments(self):
        model = self.library.find("one")
        args = server_args(Path("llama-server.exe"), model, 5000, "Vulkan1", False)
        text = " ".join(args)
        for part in (
            "--host 127.0.0.1 --port 5000",
            "-np 1 -c 8192 --jinja --reasoning off --no-ui --offline",
            "--sleep-idle-seconds 600",
            "--device Vulkan1",
        ):
            self.assertIn(part, text)
        self.assertNotIn("--mmproj", args)
        cpu = " ".join(server_args(Path("x.exe"), model, 1, None, True))
        self.assertIn("--device none -ngl 0 --no-mmproj-offload", cpu)

    def test_thai_path_with_spaces_is_one_argument(self):
        self.engine.ensure("one")
        self.assertIn(str(self.path), self.started[0].args)

    def test_key_travels_only_in_the_environment(self):
        with unittest.mock.patch.dict("os.environ", {"LLAMA_ARG_HOST": "0.0.0.0"}):
            running = self.engine.ensure("one")
        process = self.started[0]
        self.assertEqual(process.options["env"]["LLAMA_API_KEY"], running.key)
        self.assertNotIn("LLAMA_ARG_HOST", process.options["env"])
        self.assertFalse(any(running.key in part for part in process.args))
        self.assertNotIn(running.key, repr(running))
        self.assertTrue(running.url.startswith("http://127.0.0.1:"))
        self.assertTrue(running.url.endswith("/v1"))
        self.assertEqual(running.device, "NVIDIA GeForce RTX 3050 Laptop GPU")

    def test_same_model_is_reused(self):
        first = self.engine.ensure("one")
        self.assertEqual(self.engine.ensure("one"), first)
        self.assertEqual(len(self.started), 1)
        self.assertTrue(self.engine.running("one"))
        self.assertFalse(self.engine.running("two"))

    def test_other_model_closes_the_first(self):
        self.engine.ensure("one")
        self.engine.ensure("two")
        self.assertEqual(self.started[0].poll(), -9)
        self.assertTrue(self.engine.running("two"))

    def test_restarts_after_the_engine_dies(self):
        self.engine.ensure("one")
        self.started[0].code = 1
        self.assertIsNone(self.engine.status())
        self.engine.ensure("one")
        self.assertEqual(len(self.started), 2)

    def test_plain_retry_on_the_card_before_the_cpu(self):
        self.dead = 1
        self.assertNotEqual(self.engine.ensure("one").device, "CPU")
        self.assertIn("-fa", self.started[0].args)
        self.assertNotIn("-fa", self.started[1].args)
        self.assertNotIn("--cache-type-k", self.started[1].args)

    def test_falls_back_to_cpu_once(self):
        self.dead = 2
        self.assertEqual(self.engine.ensure("one").device, "CPU")
        self.assertIn("none", self.started[2].args)

    def test_both_failing_is_a_start_error(self):
        self.dead = 4
        self.fails("start", "one")
        self.assertEqual(len(self.started), 4)
        self.assertIsNone(self.engine.status())

    def test_cancel_kills_the_process_and_next_call_works(self):
        self.health = 503  # Still loading
        cancel = threading.Event()
        timer = threading.Timer(0.3, cancel.set)
        timer.start()
        self.addCleanup(timer.cancel)
        self.fails("cancelled", "one", cancel)
        self.assertEqual([p.poll() for p in self.started], [-9])
        self.health = 200
        self.engine.ensure("one")
        self.assertTrue(self.engine.running("one"))

    def test_missing_engine_and_missing_model(self):
        self.path.unlink()  # The user's own file was moved
        self.fails("model", "one")
        (self.library.engine_dir(self.catalog.engine) / "llama-server.exe").unlink()
        self.fails("engine", "two")
        self.assertEqual(self.started, [])


if __name__ == "__main__":
    unittest.main()
