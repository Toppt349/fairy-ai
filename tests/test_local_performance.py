import io
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

import httpx

from fairy.core import DEFAULT_ENDPOINTS, Message, Profile, Provider
from fairy.local_llm import LocalEngine, server_args
from fairy.local_settings import EngineSettings, load_settings, save_settings
from fairy.model_files import Installed, Library, load_catalog
from fairy.providers import ChatProvider
from tests.test_local_llm import LISTING, Job, Process

MODEL = Installed("one", Path("one.gguf"), None, False)


def args_for(settings, cpu=False):
    return " ".join(server_args(Path("s.exe"), MODEL, 1, "Vulkan1", cpu, settings))


class SettingsTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.library = Library(Path(folder.name))

    def test_balanced_is_the_default_and_matches_the_old_behaviour(self):
        settings = load_settings(self.library)
        self.assertEqual(settings, EngineSettings())
        text = args_for(settings)
        self.assertIn("-c 8192", text)
        self.assertIn("--sleep-idle-seconds 600", text)
        self.assertNotIn("--fit-target", text)
        self.assertNotIn("-ngl", text)
        self.assertNotIn(" -t ", text)
        self.assertTrue(settings.low_priority)

    def test_modes(self):
        fast = EngineSettings(mode="fast")
        self.assertIn("--fit-target 256", args_for(fast))
        self.assertIn("--sleep-idle-seconds 1800", args_for(fast))
        self.assertFalse(fast.low_priority)
        saving = EngineSettings(mode="saving")
        self.assertIn("-c 6144", args_for(saving))
        self.assertIn("--fit-target 1536", args_for(saving))
        self.assertIn("--sleep-idle-seconds 120", args_for(saving))

    def test_small_card_defaults_compress_the_cache(self):
        text = args_for(EngineSettings())
        for part in ("-fa on", "--cache-type-k q8_0", "--cache-type-v q8_0", "--cache-reuse 256"):
            self.assertIn(part, text)
        full = args_for(EngineSettings(kv_cache="f16"))
        self.assertIn("-fa on", full)
        self.assertNotIn("--cache-type", full)
        plain = args_for(
            EngineSettings(flash_attn=False)
        )  # No flash attention, so no compressed cache
        self.assertNotIn("-fa", plain)
        self.assertNotIn("--cache-type", plain)

    def test_manual_values_win_over_the_mode(self):
        text = args_for(EngineSettings(mode="saving", context=16384, gpu_layers=20, threads=6))
        for part in ("-c 16384", "-ngl 20", "-t 6"):
            self.assertIn(part, text)
        cpu = args_for(EngineSettings(gpu_layers=20), cpu=True)
        self.assertIn("-ngl 0", cpu)
        self.assertNotIn("-ngl 20", cpu)

    def test_saved_and_loaded(self):
        chosen = EngineSettings("fast", "cpu", 0, 4096, 8)
        save_settings(self.library, chosen)
        self.assertEqual(load_settings(self.library), chosen)

    def test_bad_files_and_values_fall_back(self):
        path = self.library.root / "engine_settings.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        for text in ("{", "[]", '{"mode": "turbo", "context": -5, "threads": "x", "extra": 1}'):
            path.write_text(text, encoding="utf-8")
            self.assertEqual(load_settings(self.library), EngineSettings(), text)
        path.write_text('{"gpu_layers": true, "device": "gpu"}', encoding="utf-8")
        self.assertEqual(load_settings(self.library), EngineSettings(device="gpu"))


class Talking(Process):
    def __init__(self, args, **options):
        super().__init__(args, **options)
        self.stdout = io.BytesIO(
            b"load_tensors: offloaded 3/36 layers to GPU\n"
            b"load_tensors: offloaded 21/36 layers to GPU\n\xff\n"
        )


class EngineStatsTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.catalog = load_catalog()
        self.library = Library(self.folder / "Fairy AI")
        exe = self.library.engine_dir(self.catalog.engine) / "llama-server.exe"
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b"MZ")
        model = self.folder / "one.gguf"
        model.write_bytes(b"GGUF")
        self.library.add_existing(model)
        self.started = []
        self.engine = LocalEngine(
            self.library,
            self.catalog,
            spawn=self.spawn,
            run=lambda *a, **k: SimpleNamespace(stdout=LISTING),
            transport=httpx.MockTransport(lambda _: httpx.Response(200)),
            job=Job,
        )
        self.addCleanup(self.engine.close)

    def spawn(self, args, **options):
        process = Talking(args, **options)
        self.started.append(process)
        return process

    def test_load_time_and_layers_are_reported(self):
        self.assertIsNone(self.engine.stats())
        self.engine.ensure("one")
        for _ in range(100):
            if self.engine.stats().layers == (21, 36):
                break
            time.sleep(0.01)
        stats = self.engine.stats()
        self.assertEqual(stats.layers, (21, 36))
        self.assertGreaterEqual(stats.load_seconds, 0)
        self.assertIn("NVIDIA", stats.device)
        self.engine.close()
        self.assertIsNone(self.engine.stats())

    def test_changed_settings_restart_the_engine(self):
        self.engine.ensure("one")
        self.engine.ensure("one")
        self.assertEqual(len(self.started), 1)
        save_settings(self.library, EngineSettings(context=4096))
        self.engine.ensure("one")
        self.assertEqual(len(self.started), 2)
        self.assertIn("4096", self.started[1].args)

    def test_chosen_device_is_respected(self):
        save_settings(self.library, EngineSettings(device="cpu"))
        self.assertEqual(self.engine.ensure("one").device, "CPU")
        self.assertEqual(len(self.started), 1)

    def test_speeds_come_from_the_last_reply(self):
        self.engine.ensure("one")
        self.engine.note_timings({"prompt_per_second": 120.5, "predicted_per_second": 18.0})
        stats = self.engine.stats()
        self.assertEqual((stats.read_speed, stats.write_speed), (120.5, 18.0))
        self.engine.note_timings({"prompt_per_second": "?", "predicted_per_second": None})
        self.assertEqual(self.engine.stats().read_speed, 120.5)


class ProviderTimingTests(unittest.IsolatedAsyncioTestCase):
    async def test_stream_hands_the_timings_to_the_engine(self):
        seen = []
        engine = SimpleNamespace(
            library=SimpleNamespace(find=lambda _: MODEL),
            ensure=lambda name, cancel: SimpleNamespace(
                url="http://127.0.0.1:5/v1", key="k", device="CPU"
            ),
            note_timings=seen.append,
        )
        body = (
            'data: {"choices":[{"delta":{"content":"a"},"finish_reason":"stop"}],'
            '"timings":{"predicted_per_second":9}}\n\ndata: [DONE]\n\n'
        )
        profile = Profile.checked(Provider.FAIRY, DEFAULT_ENDPOINTS[Provider.FAIRY], "one")
        transport = httpx.MockTransport(lambda _: httpx.Response(200, text=body))
        api = ChatProvider(profile, transport=transport, engine=engine)
        async for _part in api.stream([Message("user", "hi")]):
            pass
        self.assertEqual(seen, [{"predicted_per_second": 9}])


if __name__ == "__main__":
    unittest.main()
