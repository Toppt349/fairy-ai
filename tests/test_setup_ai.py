"""The AI picked in the install window: what is fetched, what a cut-off leaves, and how Fairy goes on."""

import contextlib
import hashlib
import io
import json
import os
import re
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import httpx
from test_model_download import zipped

from fairy import setup_ai, voice_audio
from fairy.local_task import Downloads
from fairy.model_files import (
    Catalog,
    DownloadError,
    Engine,
    Library,
    Model,
    RemoteFile,
    Speech,
    load_catalog,
)

ALL = {"chat": "e4b", "eyes": True, "voice": True}


class Host:
    """Pretend file hosts for a small catalogue. `cut` files end half way, once."""

    def __init__(self):
        self.bodies, self.asked, self.cut = {}, [], set()
        self.transport = httpx.MockTransport(self.answer)
        model = [
            Model(
                f"o/{key}",
                key * 10,
                "MIT",
                self.file(f"{key}.gguf"),
                self.file(f"{key}-mm.gguf"),
                key,
            )
            for key in ("e2b", "e4b", "holo")
        ]
        engine = Engine("b1", "vulkan", "MIT", self.file("engine.zip", zipped("llama-server.exe")))
        speech = Speech("o/ear", "r1", "MIT", (self.file("config.json"), self.file("model.bin")))
        self.catalog = Catalog(engine, tuple(model), speech)

    def file(self, name, body=None):
        body = body or b"GGUF" + name.encode() * 50
        url = f"https://huggingface.co/{name}"
        self.bodies[url] = body
        return RemoteFile(name, url, len(body), hashlib.sha256(body).hexdigest())

    def answer(self, request):
        url = str(request.url)
        self.asked.append(url.rsplit("/", 1)[1])
        body = self.bodies[url]
        start = int(re.search(r"\d+", request.headers.get("range", "0"))[0])
        if url in self.cut:
            self.cut.discard(url)
            return httpx.Response(200, content=body[: len(body) // 2])
        headers = {"Content-Range": f"bytes {start}-{len(body) - 1}/{len(body)}"}
        return httpx.Response(206 if start else 200, content=body[start:], headers=headers)


class SetupCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name) / "Fairy AI"
        patch = mock.patch.dict(os.environ, {"LOCALAPPDATA": folder.name, "FAIRY_STT_MODEL": ""})
        patch.start()
        self.addCleanup(patch.stop)
        self.library, self.host = Library(), Host()

    def run_plan(self, plan, **options):
        return setup_ai.run(
            self.library, self.host.catalog, plan, transport=self.host.transport, **options
        )


class RunTests(SetupCase):
    def test_everything_is_fetched_and_listed(self):
        told, steps = [], []
        chat = self.run_plan(
            ALL, tell=lambda *line: told.append(line), progress=lambda *step: steps.append(step)
        )
        self.assertEqual(chat.name, "e4b")
        self.assertEqual({m.name for m in self.library.models()}, {"e4b", "holo"})
        self.assertTrue(all(m.owned and m.mmproj.is_file() for m in self.library.models()))
        self.assertEqual(self.library.speech(self.host.catalog.speech).name, "r1")
        self.assertEqual(
            list(dict.fromkeys(line[0] for line in told)), ["engine", "chat", "eyes", "voice"]
        )
        for part in ("engine", "chat", "eyes", "voice"):
            last = [line for line in told if line[0] == part][-1]
            self.assertEqual(last[1], last[2])
        self.assertEqual(steps[-1][0], steps[-1][1])
        self.assertNotIn("e2b.gguf", self.host.asked)
        self.assertEqual(setup_ai.wanted(self.library, self.host.catalog, ALL), [])

    def test_only_what_was_picked(self):
        self.assertIsNone(self.run_plan({"chat": "", "eyes": False, "voice": True}))
        self.assertEqual(self.host.asked, ["config.json", "model.bin"])
        self.host.asked.clear()
        self.assertIsNone(self.run_plan({"chat": "", "eyes": True, "voice": False}))
        self.assertEqual(self.host.asked, ["engine.zip", "holo.gguf", "holo-mm.gguf"])

    def test_a_cut_off_is_resumed(self):
        url = next(u for u in self.host.bodies if u.endswith("/e4b.gguf"))
        self.host.cut.add(url)
        with self.assertRaises(DownloadError):
            self.run_plan(ALL)
        self.assertEqual(self.library.models(), [])  # Half a model is not offered
        self.assertEqual(self.run_plan(ALL).name, "e4b")
        self.assertEqual(self.host.asked.count("engine.zip"), 1)

    def test_a_strange_plan_does_nothing(self):
        for plan in ({}, {"chat": "gpt"}, {"chat": None, "eyes": 0}):
            self.assertEqual(setup_ai.wanted(self.library, self.host.catalog, plan), [])
        self.root.mkdir(parents=True)
        for text in ("", "[1]", "{"):
            setup_ai.plan_file().write_text(text)
            self.assertEqual(setup_ai.saved(), {})


class InstallerTests(SetupCase):
    """What the installer reads from the helper."""

    def call(self, *args):
        real = setup_ai.run

        def run(*given, **options):
            return real(*given, **options, transport=self.host.transport)

        said = io.StringIO()
        with (
            mock.patch.object(setup_ai, "run", run),
            mock.patch.object(setup_ai, "load_catalog", lambda: self.host.catalog),
            mock.patch.object(setup_ai, "PAUSE", 0),
            contextlib.redirect_stdout(said),
        ):
            code = setup_ai.main(["--stop", str(self.root.parent / "stop"), *args])
        return code, said.getvalue().splitlines()

    def test_lines_the_installer_understands(self):
        code, lines = self.call("--chat", "e4b", "--eyes")
        self.assertEqual(code, 0)
        self.assertTrue(
            all(re.fullmatch(r"(engine|chat|eyes) \d+ \d+ \d+", line) for line in lines)
        )
        self.assertEqual(setup_ai.saved(), {"chat": "e4b", "eyes": True, "voice": False})

    def test_waits_for_the_network_and_goes_on(self):
        self.host.cut.add(next(u for u in self.host.bodies if u.endswith("/e4b.gguf")))
        code, lines = self.call("--chat", "e4b")
        self.assertEqual((code, lines.count("wait")), (0, 1))

    def test_gives_up_when_the_network_stays_away(self):
        self.host.transport = httpx.MockTransport(lambda _: httpx.Response(503))
        with mock.patch.object(setup_ai, "WAITS", 2):
            code, lines = self.call("--chat", "e4b")
        self.assertEqual((code, lines), (1, ["wait", "wait", "error network"]))
        self.assertTrue(setup_ai.saved())  # Fairy goes on with it

    def test_later(self):
        (self.root.parent / "stop").touch()
        self.assertEqual(self.call("--chat", "e4b"), (2, []))
        self.assertTrue(setup_ai.saved())

    def test_models_go_beside_a_program_on_another_drive(self):
        beside = self.root.parent / "D drive"
        self.call("--voice", "--folder", str(beside))
        self.assertTrue(
            self.library.speech(self.host.catalog.speech).is_relative_to(beside.resolve())
        )
        self.call("--voice", "--folder", str(self.root.parent / "elsewhere"))
        self.assertEqual(self.library.folder, beside.resolve())  # A choice made before stays


class FairyStartTests(SetupCase):
    """Fairy's first start after the installer."""

    def setUp(self):
        super().setUp()
        self.said, self.used, self.jobs, self.mode = [], [], [], "auto"
        self.main = SimpleNamespace(
            store=SimpleNamespace(preference=lambda key: self.mode),
            t=lambda key, **_: key,
            answering=lambda: False,
            settings_page=None,
            profile=SimpleNamespace(model=""),
            use_local_model=self.used.append,
        )
        engine = SimpleNamespace(library=self.library, catalog=self.host.catalog)
        patch = mock.patch("fairy.local_task.shared", lambda: engine)
        patch.start()
        self.addCleanup(patch.stop)
        self.downloads = mock.Mock(spec=Downloads, worker=None, main=self.main)
        self.downloads.start = lambda *job: self.jobs.append(job)
        self.downloads.say = lambda text, tone="muted": self.said.append(text)
        for name in (
            "setup", "setup_ready", "setup_trouble", "model_ready", "trouble", "hearing", "offer",
        ):  # fmt: skip
            setattr(self.downloads, name, getattr(Downloads, name).__get__(self.downloads))

    def test_the_model_that_hears_is_fetched_only_after_a_yes(self):
        self.main.confirm = mock.Mock(return_value=False)
        self.downloads.hearing()
        self.assertEqual((self.jobs, setup_ai.saved()), ([], {}))
        self.main.confirm.return_value = True
        self.downloads.hearing()
        self.assertEqual(setup_ai.saved(), {"voice": True})  # Goes on after a restart
        self.assertEqual((len(self.jobs), self.said), (1, ["local_setup_on"]))

    def test_the_model_that_hears_joins_what_is_left(self):
        setup_ai.save({"chat": "e4b", "eyes": False, "voice": False})
        self.main.confirm = lambda *_: True
        self.downloads.hearing()
        self.assertEqual(setup_ai.saved(), {"chat": "e4b", "eyes": False, "voice": True})

    def test_offline_or_busy_nobody_is_asked_about_hearing(self):
        self.main.confirm = mock.Mock()
        self.mode = "offline"
        self.downloads.hearing()
        self.mode, self.downloads.worker = "auto", object()
        self.downloads.hearing()
        self.main.confirm.assert_not_called()
        self.assertEqual(
            self.said, ["hearing_missing local_offline", "hearing_missing local_busy"]
        )

    def test_without_a_plan_nothing_happens(self):
        self.downloads.setup()
        self.assertEqual((self.jobs, self.said), ([], []))

    def test_the_model_the_installer_fetched_is_used_at_once(self):
        self.run_plan(ALL)
        setup_ai.save(ALL)
        self.downloads.setup()
        operation, then, _ = self.jobs[0]
        then(operation(None, lambda: False))
        self.assertEqual((self.used, self.said), (["e4b"], []))
        self.assertFalse(setup_ai.plan_file().exists())

    def test_what_is_left_is_fetched_and_said(self):
        setup_ai.save({"voice": True})
        self.downloads.setup()
        self.assertEqual(self.said, ["local_setup_on"])
        self.jobs[0][1](None)
        self.assertEqual(self.said[-1], "local_setup_done")

    def test_stopped_by_the_user_it_does_not_come_back(self):
        setup_ai.save(ALL)
        self.downloads.setup()
        self.jobs[0][2]("local_error_network")
        self.assertTrue(setup_ai.saved())
        self.jobs[0][2]("local_error_cancelled")
        self.assertEqual(setup_ai.saved(), {})

    def test_offline_or_busy_it_waits(self):
        setup_ai.save(ALL)
        self.mode = "offline"
        self.downloads.setup()
        self.mode, self.downloads.worker = "auto", object()
        self.downloads.setup()
        self.assertEqual(self.jobs, [])
        self.assertTrue(setup_ai.saved())


class CatalogueTests(SetupCase):
    def test_every_file_is_pinned(self):
        catalog = load_catalog()
        self.assertEqual([m.key for m in catalog.models], ["e2b", "e4b", "holo"])
        groups = [(m.revision, (m.file, m.mmproj)) for m in catalog.models]
        voices = [(v.revision, v.files) for v in (catalog.speech, catalog.reading)]
        for revision, files in (*groups, *voices):
            self.assertRegex(revision, r"^[0-9a-f]{40}$")
            for item in files:
                self.assertRegex(item.sha256, r"^[0-9a-f]{64}$")
                self.assertTrue(item.url.startswith("https://huggingface.co/"))
                self.assertTrue(item.url.endswith(f"/{revision}/{item.name}"))

    def test_the_fetched_whisper_is_the_one_loaded(self):
        self.assertEqual(voice_audio.speech_name(), "turbo")
        self.run_plan({"voice": True})
        patch = mock.patch("fairy.model_files.load_catalog", lambda: self.host.catalog)
        patch.start()
        self.addCleanup(patch.stop)
        here = self.library.speech(self.host.catalog.speech)
        self.assertEqual(voice_audio.speech_name(), str(here))
        (here / "model.bin").write_bytes(b"half")
        self.assertEqual(voice_audio.speech_name(), "turbo")
        with mock.patch.dict(os.environ, {"FAIRY_STT_MODEL": "small"}):
            self.assertEqual(voice_audio.speech_name(), "small")

    def test_whether_anything_here_hears(self):
        def hears(cached=None, **env):
            with (
                mock.patch.dict(os.environ, {"FAIRY_ASR_ROOT": "off", **env}),
                mock.patch("fairy.model_files.load_catalog", lambda: self.host.catalog),
                mock.patch("huggingface_hub.try_to_load_from_cache", lambda *_: cached),
            ):
                return voice_audio.can_hear()

        self.assertFalse(hears())
        self.assertTrue(hears("C:/cache/model.bin"))
        self.assertTrue(hears(FAIRY_STT_MODEL="small"))
        with mock.patch("fairy.local_asr.LocalASR.installed", return_value=object()):
            self.assertTrue(hears(FAIRY_ASR_ROOT="D:/FAIRY"))
            self.assertFalse(hears())  # Switched off by the user
        self.run_plan({"voice": True})
        self.assertTrue(hears())

    def test_the_plan_is_plain_json(self):
        setup_ai.save(ALL)
        self.assertEqual(json.loads(setup_ai.plan_file().read_text()), ALL)


if __name__ == "__main__":
    unittest.main()
