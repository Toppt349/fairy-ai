import tempfile
import threading
import unittest
import unittest.mock
from pathlib import Path
from types import SimpleNamespace

import httpx

from fairy import local_llm, resource_policy
from fairy.local_llm import EngineError, LocalEngine, hurried, pick_device, server_args
from fairy.local_settings import EngineSettings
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

    def test_turbo_uses_supported_ngram_and_keeps_busy_engine(self):
        self.engine.run = lambda args, **kw: SimpleNamespace(
            stdout="--spec-type ngram-simple --spec-ngram-simple-size-n --spec-ngram-simple-size-m"
            if "--help" in args else LISTING
        )
        with (
            unittest.mock.patch.object(resource_policy, "sample", return_value=resource_policy.Pressure()),
            unittest.mock.patch.object(local_llm, "_file_bytes", return_value=9 << 30),
        ):
            running = self.engine.ensure("one", workload="code_turbo")
            self.assertIn("ngram-simple", self.started[-1].args)
            self.assertTrue(self.engine.draft_active)
            with unittest.mock.patch.object(self.engine, "_confirmed_idle", return_value=False):
                self.assertIs(running, self.engine.ensure("one", workload="code"))
            with unittest.mock.patch.object(self.engine, "_confirmed_idle", return_value=True):
                self.engine.ensure("one", workload="code")
            self.assertNotIn("--spec-type", self.started[-1].args)

    def test_turbo_retries_without_draft_on_startup_failure(self):
        self.dead = 1
        with (
            unittest.mock.patch.object(resource_policy, "sample", return_value=resource_policy.Pressure()),
            unittest.mock.patch.object(self.engine, "_supports_draft", return_value=True),
            unittest.mock.patch.object(local_llm, "_file_bytes", return_value=9 << 30),
        ):
            self.engine.ensure("one", workload="code_turbo")
        self.assertIn("ngram-simple", self.started[0].args)
        self.assertNotIn("--spec-type", self.started[1].args)
        self.assertFalse(self.engine.draft_active)

    def test_small_turbo_keeps_existing_model_without_draft(self):
        running = self.engine.ensure("one", workload="code")
        self.assertIs(self.engine.ensure("one", workload="code_turbo"), running)
        self.assertFalse(self.engine.draft_active)

    def test_cuda_must_be_opted_in_and_falls_back_without_switching_models(self):
        folder = self.library.engine_dir(self.catalog.engine)
        cuda = folder.with_name(folder.name.removesuffix("vulkan") + "cuda-13.5")
        cuda.mkdir()
        binary = cuda / "llama-server.exe"
        binary.touch()
        vulkan = folder / "llama-server.exe"
        self.assertIsNone(resource_policy.cuda_sibling(vulkan, EngineSettings()))
        (cuda / "fairy-enabled").touch()
        self.assertIsNone(resource_policy.cuda_sibling(vulkan, EngineSettings(device="cpu")))
        self.engine.run = lambda args, **kw: SimpleNamespace(
            stdout=LISTING.replace("Vulkan1", "CUDA0") if args[0] == str(binary) else LISTING
        )
        self.dead = 2
        ready = self.engine.ensure("one")
        self.assertEqual([p.args[0] for p in self.started], [str(binary), str(binary), str(vulkan)])
        self.assertTrue(all(str(self.path) in p.args for p in self.started))
        self.assertIs(self.engine.ensure("one"), ready)
        self.assertEqual(len(self.started), 3)

    def test_idle_cleanup_needs_explicit_idle_confirmation(self):
        self.engine.ensure("one")
        for slots, idle in (([], False), ([{}], False), ([{"is_processing": True}], False),
                            ([{"is_processing": False}], True)):
            with unittest.mock.patch("fairy.local_llm.httpx.get", return_value=httpx.Response(200, json=slots)):
                self.assertEqual(self.engine._confirmed_idle(), idle)

    def test_resource_budgets_respect_manual_settings_and_live_load(self):
        def plan(settings, pressure, kind="chat"):
            return resource_policy.plan(settings, pressure, LISTING, "Vulkan1", 22 << 30,
                                        settings.context or 4096, True, True, kind)

        normal = plan(EngineSettings(), resource_policy.Pressure(), "code")
        self.assertEqual((normal.context, normal.cache), (8192, 512))
        self.assertEqual(plan(EngineSettings(), resource_policy.Pressure(), "code_turbo"), normal)
        screen = plan(EngineSettings(), resource_policy.Pressure(), "desktop")
        self.assertEqual(screen.context, 4096)
        voice = plan(EngineSettings(), resource_policy.Pressure(voice=True))
        self.assertGreater(voice.margin, normal.margin)
        self.assertFalse(voice.vision_gpu)
        game = plan(EngineSettings(), resource_policy.Pressure(fullscreen=True, ram=900))
        self.assertEqual((game.context, game.cache, game.idle, game.margin), (4096, 128, 120, 1536))
        manual = plan(EngineSettings(context=16384, keep=-1), resource_policy.Pressure(vram=150))
        self.assertEqual((manual.context, manual.idle), (16384, -1))

    def test_split_weights_count_only_matching_parts(self):
        first = self.folder / "a-00001-of-00002.gguf"
        first.write_bytes(b"abc")
        (self.folder / "a-00002-of-00002.gguf").write_bytes(b"de")
        (self.folder / "a-00002-of-00003.gguf").write_bytes(b"other")
        self.assertEqual(resource_policy.weights(first), 5)

    def test_unsupported_tokenizer_stops_before_gpu_cpu_retries(self):
        import io

        def unsupported(args, **options):
            process = self.spawn(args, **options)
            process.stdout = io.BytesIO(
                b"llama_model_load: error loading model vocabulary: unknown pre-tokenizer type: 'future'\n"
            )
            return process

        self.dead = 1
        self.engine.spawn = unsupported
        self.fails("incompatible", "one")
        self.assertEqual(len(self.started), 1)
        self.engine.spawn = self.spawn
        self.assertIsNotNone(self.engine.ensure("two"))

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

    def test_a_screen_job_puts_the_engine_first_and_then_back(self):
        """With a full processor one short answer took 17 s at low priority and 5 s at this one."""
        above, below = (getattr(local_llm.subprocess, f"{name}_NORMAL_PRIORITY_CLASS", 0) for name in ("ABOVE", "BELOW"))
        self.engine.ensure("one")
        self.assertTrue(self.started[-1].options["creationflags"] & below)
        with unittest.mock.patch.object(local_llm, "_rank") as rank:
            with self.assertRaises(ZeroDivisionError), hurried(self.engine):
                self.assertEqual(rank.call_args.args, (self.started[-1], above))
                self.engine.ensure("two")  # Loaded during the job: first from the beginning
                self.assertTrue(self.started[-1].options["creationflags"] & above)
                1 / 0
            self.assertEqual(rank.call_args.args, (self.started[-1], below))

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

    def test_a_model_pushed_off_the_card_is_loaded_again_when_nobody_asks(self):
        """Another program took the card's memory for a moment: Holo wrote 5 tokens a second from then on, not 23."""

        def answer(speed, wrote=18):
            self.engine.note_timings({"predicted_per_second": speed, "predicted_n": wrote})
            if self.engine.healer:
                self.engine.healer.join(5)
            return len(self.started)

        with unittest.mock.patch.object(local_llm, "QUIET", 0.05):
            self.engine.ensure("one")
            self.assertEqual(answer(5.0), 1)  # On the processor alone, or not known: nothing was pushed off
            self.engine.layers = 30, 33
            self.assertEqual(answer(23.0), 1)
            self.assertEqual(answer(5.0, wrote=2), 1)  # Too short to tell
            self.assertEqual(answer(15.0), 1)
            self.assertEqual(answer(5.0), 2)
            self.assertTrue(self.engine.running("one"))
            self.engine.layers = 30, 33
            self.assertEqual(answer(5.0), 2)  # A busy processor: loading again and again cures nothing

    def test_a_slow_model_is_not_taken_away_from_a_question(self):
        busy = [True, True, False]
        self.engine.transport = httpx.MockTransport(
            lambda request: httpx.Response(200, json=[{"is_processing": busy.pop(0)}] if request.url.path == "/slots" else {})
        )
        with unittest.mock.patch.object(local_llm, "QUIET", 0.05):
            self.engine.ensure("one")
            self.engine.layers = 30, 33
            self.engine.note_timings({"predicted_per_second": 23.0, "predicted_n": 18})
            self.engine.note_timings({"predicted_per_second": 5.0, "predicted_n": 18})
            self.engine.healer.join(10)
        self.assertEqual((busy, len(self.started)), ([], 2))

    def test_same_model_is_reused(self):
        first = self.engine.ensure("one")
        self.assertEqual(self.engine.ensure("one"), first)
        self.assertEqual(len(self.started), 1)
        self.assertTrue(self.engine.running("one"))
        self.assertFalse(self.engine.running("two"))

    def test_it_tells_how_much_the_model_can_hold(self):
        with unittest.mock.patch.object(resource_policy, "sample", return_value=resource_policy.Pressure()):
            held = self.engine.ensure("one").context
        args = self.started[0].args
        self.assertEqual((held, args[args.index("-c") + 1]), (8192, "8192"))

    def test_turbo_reports_the_reduced_context_when_memory_is_tight(self):
        pressure = resource_policy.Pressure(vram=900)
        with unittest.mock.patch.object(resource_policy, "sample", return_value=pressure):
            held = self.engine.ensure("one", workload="code_turbo").context
        args = self.started[0].args
        self.assertEqual((held, args[args.index("-c") + 1]), (4096, "4096"))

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

    def test_two_engines_load_one_after_the_other(self):
        """Both at once fought for the disk and the memory: 37 s for a model that takes 7."""
        second = LocalEngine(
            self.library, self.catalog, spawn=self.spawn, run=lambda *a, **k: SimpleNamespace(stdout=LISTING),
            transport=httpx.MockTransport(lambda _: httpx.Response(200)), job=Job, words=True,
        )
        self.addCleanup(second.close)
        self.health = 503  # The first is still loading
        first = threading.Thread(target=self.engine.ensure, args=("one",), daemon=True)
        other = threading.Thread(target=second.ensure, args=("two",), daemon=True)
        first.start()
        self.wait_for(lambda: self.started)
        other.start()
        other.join(0.5)
        self.assertEqual(len(self.started), 1)
        self.health = 200
        first.join(5)
        other.join(5)
        self.assertTrue(self.engine.running("one") and second.running("two"))

    def test_an_engine_that_waits_for_another_can_be_closed(self):
        second = LocalEngine(
            self.library, self.catalog, spawn=self.spawn, run=lambda *a, **k: SimpleNamespace(stdout=LISTING),
            transport=httpx.MockTransport(lambda _: httpx.Response(200)), job=Job, words=True,
        )
        self.health = 503
        stop, ends = threading.Event(), []

        def load(engine, *args):
            try:
                engine.ensure(*args)
            except EngineError as error:
                ends.append(error.code)

        first = threading.Thread(target=load, args=(self.engine, "one", stop), daemon=True)
        other = threading.Thread(target=load, args=(second, "two"), daemon=True)
        first.start()
        self.wait_for(lambda: self.started)
        other.start()
        other.join(0.3)
        second.close()
        other.join(2)
        self.assertEqual((ends, len(self.started)), (["cancelled"], 1))
        stop.set()
        first.join(5)

    def wait_for(self, ready):
        for _ in range(100):
            if ready():
                return
            threading.Event().wait(0.02)
        self.fail("waited 2 s")

    def test_a_loaded_model_gives_back_the_ram_it_does_not_use(self):
        """Holo held 3.8 GB of RAM with 30 of its 33 layers on the card, and 1.0 GB after this."""
        with unittest.mock.patch("fairy.local_llm.release_unused") as release:
            self.dead = 1
            self.engine.ensure("one")
            self.engine.ensure("one")
            release.assert_called_once_with(self.started[1])  # Not the one that failed, and once
            self.tells("I srv  handle_sleep: server is entering sleeping state")
            self.engine.wake().join(5)
            self.assertEqual(release.call_count, 2)

    def test_the_ram_of_a_real_process_is_given_back(self):
        import subprocess
        import sys

        from fairy.local_llm import release_unused

        code = "import sys; held = bytearray(200 << 20); print(1, flush=True); sys.stdin.read()"
        held = subprocess.Popen([sys.executable, "-c", code], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.addCleanup(held.stdout.close)
        self.addCleanup(held.communicate)
        held.stdout.readline()
        with unittest.mock.patch("fairy.local_llm.ctypes.WinDLL") as library:
            library.return_value.K32EmptyWorkingSet = give = unittest.mock.Mock()
            release_unused(held)
        self.assertEqual(give.call_args.args[0].value, int(held._handle))
        release_unused(held)
        self.assertIsNone(held.poll())  # It goes on

    def tells(self, *lines):
        """The engine writes these lines."""
        self.started[-1].stdout = output = [line.encode() for line in lines]
        self.engine._watch(output)

    def test_a_resting_model_is_woken_once(self):
        """After ten minutes of rest the next order took 8.6 s instead of 2.7: the engine loaded the model again."""
        asked, loaded = [], threading.Event()
        self.addCleanup(loaded.set)

        def answer(request):
            if request.url.path == "/health":
                return httpx.Response(200)
            asked.append((request.url.path, request.headers["Authorization"]))
            loaded.wait(5)
            return httpx.Response(200, json={"tokens": [1]})

        self.engine.transport = httpx.MockTransport(answer)
        self.engine.wake()  # Nothing runs yet
        running = self.engine.ensure("one")
        self.engine.wake()  # Awake
        self.assertEqual((self.engine.asleep, asked), (False, []))
        self.tells("I srv  handle_sleep: server is entering sleeping state")
        self.assertTrue(self.engine.asleep)
        self.engine.wake()
        self.engine.wake()  # Every key pressed asks
        self.wait_for(lambda: asked)
        self.assertEqual(asked, [("/tokenize", f"Bearer {running.key}")])
        self.tells("I srv  handle_sleep: server is exiting sleeping state")
        self.assertTrue(self.engine.asleep)  # Still loading
        self.tells("I load_tensors: offloaded 30/33 layers to GPU")
        self.assertFalse(self.engine.asleep)

    def test_a_new_engine_does_not_rest(self):
        self.engine.ensure("one")
        self.tells("I srv  handle_sleep: server is entering sleeping state")
        self.engine.ensure("two")
        self.assertFalse(self.engine.asleep)

    def test_asking_for_a_resting_model_wakes_it(self):
        self.engine.ensure("one")
        with unittest.mock.patch.object(self.engine, "wake") as wake:
            self.engine.ensure("one")
        wake.assert_called_once_with()

    def test_one_model_wakes_after_the_other(self):
        self.engine.ensure("one")
        self.tells("I srv  handle_sleep: server is entering sleeping state")
        order, loaded = [], threading.Event()
        self.engine.transport = httpx.MockTransport(lambda _: order.append("second") or httpx.Response(200))
        first = threading.Thread(target=lambda: loaded.wait(5) and order.append("first"), daemon=True)
        first.start()
        second = self.engine.wake(first)
        second.join(0.2)
        self.assertEqual(order, [])
        loaded.set()
        second.join(5)
        self.assertEqual(order, ["first", "second"])

    def test_missing_engine_and_missing_model(self):
        self.path.unlink()  # The user's own file was moved
        self.fails("model", "one")
        (self.library.engine_dir(self.catalog.engine) / "llama-server.exe").unlink()
        self.fails("engine", "two")
        self.assertEqual(self.started, [])

    def test_tight_vram_keeps_mmproj_on_cpu_and_caps_default_context(self):
        from unittest import mock

        from fairy.local_llm import (
            card_memory_from_listing,
            context_cap_for_vram,
            mmproj_fits_vram,
            server_args,
        )
        from fairy.local_settings import EngineSettings
        from fairy.model_files import Installed

        vram_4g = card_memory_from_listing("  Vulkan0: NVIDIA GeForce RTX 3050 Laptop GPU (4096 MiB, 3800 MiB free)")
        self.assertEqual(vram_4g, 4096 << 20)

        tight = Installed("qwen-vl", Path("m.gguf"), Path("mm.gguf"), True)
        with mock.patch("fairy.local_llm._file_bytes", side_effect=[int(3.12 * (1 << 30)), int(1.26 * (1 << 30))]):
            self.assertFalse(mmproj_fits_vram(tight, vram_4g))
        small = [int(3.19 * (1 << 30)), 350 << 20]  # Holo 3.1 4B: slow on the CPU, fits in the free margin
        for settings, fits in (
            (EngineSettings(), True), (EngineSettings(mode="fast"), True), (EngineSettings(gpu_layers=30), False),
        ):  # fmt: skip
            with mock.patch("fairy.local_llm._file_bytes", side_effect=small):
                self.assertEqual(mmproj_fits_vram(tight, vram_4g, settings), fits)
        with mock.patch("fairy.local_llm._file_bytes", return_value=int(3.12 * (1 << 30))):
            self.assertEqual(context_cap_for_vram(tight, EngineSettings(), vram_4g), 4096)
            # Gemma looks back through a short window: a larger context costs it next to nothing
            gemma = Installed("gemma-4-E4B-it-Q4_K_M", Path("m.gguf"), Path("mm.gguf"), True)
            self.assertEqual(context_cap_for_vram(gemma, EngineSettings(), vram_4g), 8192)
            # Explicit user context is respected
            self.assertEqual(context_cap_for_vram(tight, EngineSettings(context=8192), vram_4g), 8192)

        args = server_args(
            Path("llama-server.exe"),
            tight,
            8080,
            "Vulkan0",
            False,
            EngineSettings(),
            offload_mmproj=False,
            context_size=4096,
        )
        self.assertIn("--no-mmproj-offload", args)
        self.assertEqual(args[args.index("-c") + 1], "4096")

    def test_the_card_is_filled_but_for_what_reading_pictures_on_it_needs(self):
        from unittest import mock

        from fairy.local_settings import EngineSettings
        from fairy.model_files import Installed

        def target(mode, mmproj, on_card):
            model = Installed("m", Path("m.gguf"), mmproj and Path("mm.gguf"), bool(mmproj))
            args = server_args(Path("s.exe"), model, 1, "Vulkan1", False, EngineSettings(mode), offload_mmproj=on_card)
            return args[args.index("--fit-target") + 1] if "--fit-target" in args else None

        for mode in ("balanced", "fast"):
            self.assertEqual(target(mode, False, True), "256")  # Words only
            self.assertEqual(target(mode, True, False), "256")  # The chat model: its picture part is in RAM anyway
            for size, free in ((350 << 20, "512"), (940 << 20, None), (None, None)):  # Holo, a big or an unknown part
                with mock.patch("fairy.local_llm._file_bytes", return_value=size):
                    self.assertEqual(target(mode, True, True), free)
        self.assertEqual(target("saving", False, True), "1536")
        self.assertEqual(target("saving", True, False), "1536")


if __name__ == "__main__":
    unittest.main()
