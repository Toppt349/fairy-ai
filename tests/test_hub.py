"""Searching Hugging Face and GitHub, and installing what was chosen. Replies are made up."""

import hashlib
import io
import tempfile
import unittest
import zipfile
from pathlib import Path

import httpx

from fairy.engine_update import latest_engine
from fairy.hub import fit, likely_bytes, repo_files, search
from fairy.model_files import (
    Catalog,
    DownloadError,
    Engine,
    Library,
    RemoteFile,
    discard_partials,
    install_engine,
    install_files,
    load_catalog,
)

SHA = "a" * 64
REVISION = "b" * 40


def sibling(name, size=1000, sha=SHA):
    record = {"rfilename": name, "size": size}
    if sha:
        record["lfs"] = {"sha256": sha}
    return record


def serving(payload, status=200):
    seen = []

    def route(request):
        seen.append(request)
        return httpx.Response(status, json=payload)

    return httpx.MockTransport(route), seen


def repo_reply(*siblings, **extra):
    return {
        "id": "org/model-GGUF",
        "sha": REVISION,
        "gated": False,
        "cardData": {"license": "apache-2.0"},
        "siblings": list(siblings),
        **extra,
    }


class SearchTests(unittest.TestCase):
    def test_search_sends_only_the_words_and_reads_the_list(self):
        transport, seen = serving(
            [
                {
                    "id": "org/a-GGUF",
                    "downloads": 5,
                    "likes": 2,
                    "gated": False,
                    "tags": ["gguf", "license:mit"],
                },
                {"id": "org/locked", "gated": "manual", "tags": []},
                {"id": "../evil"},
                "junk",
            ]
        )
        found = search("  qwen ไทย ", transport)
        self.assertEqual([r.id for r in found], ["org/a-GGUF", "org/locked"])
        self.assertEqual((found[0].license, found[0].gated, found[0].downloads), ("mit", False, 5))
        self.assertTrue(found[1].gated)
        url = seen[0].url
        self.assertEqual((url.host, url.path), ("huggingface.co", "/api/models"))
        self.assertEqual(url.params["search"], "qwen ไทย")
        self.assertEqual(url.params["filter"], "gguf")
        self.assertNotIn("authorization", seen[0].headers)

    def test_the_order_is_sent_and_the_update_date_is_read(self):
        record = {"id": "org/a-GGUF", "tags": [], "lastModified": "2026-12-10T08:30:00.000Z"}
        for order in ("downloads", "likes", "lastModified", "createdAt"):
            transport, seen = serving([record])
            found = search("qwen", transport, sort=order)
            self.assertEqual(seen[0].url.params["sort"], order)
        self.assertEqual(found[0].updated, "2026-12-10")

    def test_an_unknown_order_falls_back_to_downloads(self):
        transport, seen = serving([])
        search("qwen", transport, sort="evil&x=1")
        self.assertEqual(seen[0].url.params["sort"], "downloads")

    def test_the_newest_can_be_browsed_without_words_but_popular_cannot(self):
        transport, seen = serving([])
        search("  ", transport, sort="lastModified")
        self.assertEqual(len(seen), 1)
        self.assertNotIn("search", seen[0].url.params)
        transport, seen = serving([])
        self.assertEqual(search("  ", transport, sort="downloads"), [])
        self.assertEqual(seen, [])

    def test_empty_words_send_nothing(self):
        transport, seen = serving([])
        self.assertEqual(search("   ", transport), [])
        self.assertEqual(seen, [])

    def test_failures_have_codes(self):
        for status, payload, code in (
            (429, {}, "rate"),
            (500, {}, "network"),
            (200, {}, "protocol"),
        ):
            with self.assertRaises(DownloadError) as caught:
                search("x", serving(payload, status)[0])
            self.assertEqual(caught.exception.code, code)

    def test_files_are_pinned_to_the_revision(self):
        transport, seen = serving(
            repo_reply(
                sibling("model-Q4_K_M.gguf", 2000),
                sibling("mmproj-F16.gguf", 300),
                sibling("mtp-model.gguf"),
                sibling("README.md"),
            )
        )
        found = repo_files("org/model-GGUF", transport)
        self.assertEqual(seen[0].url.params["blobs"], "true")
        self.assertEqual(
            (found.revision, found.license, found.gated), (REVISION, "apache-2.0", False)
        )
        self.assertEqual([c.label for c in found.models], ["model-Q4_K_M.gguf"])
        self.assertEqual([c.label for c in found.vision], ["mmproj-F16.gguf"])
        item = found.models[0].files[0]
        self.assertEqual(
            item.url,
            f"https://huggingface.co/org/model-GGUF/resolve/{REVISION}/model-Q4_K_M.gguf",
        )
        self.assertEqual((item.bytes, item.sha256), (2000, SHA))

    def test_unsafe_unverifiable_and_incomplete_files_are_left_out(self):
        transport, _ = serving(
            repo_reply(
                sibling("../x.gguf"),
                sibling("C:/x.gguf"),
                sibling("a/CON/..gguf"),
                sibling("nohash.gguf", sha=None),
                sibling("big-00001-of-00002.gguf"),
                sibling("two/all-00002-of-00002.gguf", 20),
                sibling("two/all-00001-of-00002.gguf", 10),
            )
        )
        found = repo_files("org/model-GGUF", transport)
        self.assertEqual([(c.label, c.bytes) for c in found.models], [("two/all (2 ไฟล์)", 30)])
        self.assertTrue(found.models[0].files[0].name.endswith("00001-of-00002.gguf"))

    def test_a_bad_repo_name_sends_nothing(self):
        transport, seen = serving({})
        for name in ("..", "a/../b", "a/b/c", "a b/c", ""):
            with self.assertRaises(DownloadError):
                repo_files(name, transport)
        self.assertEqual(seen, [])

    def test_the_size_of_the_usual_file_is_guessed_from_the_name(self):
        self.assertEqual(likely_bytes(""), 0)
        self.assertEqual(likely_bytes("270M"), 167_400_000)
        # The files these guesses stand for are 4.9 GB and 3.4 GB.
        self.assertAlmostEqual(likely_bytes("8B") / 1e9, 4.9, delta=0.3)
        self.assertAlmostEqual(likely_bytes("E4B") / 1e9, 3.4, delta=0.3)

    def test_fit_is_a_rough_guide(self):
        gib = 1 << 30
        self.assertEqual(fit(2 * gib, 4 * gib, 16 * gib), "gpu")
        self.assertEqual(fit(6 * gib, 4 * gib, 16 * gib), "mixed")
        self.assertEqual(fit(30 * gib, 4 * gib, 16 * gib), "big")
        self.assertEqual(fit(2 * gib, None, 16 * gib), "mixed")


def zipped(*names):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name in names:
            archive.writestr(name, b"x")
    return buffer.getvalue()


def remote(body, name, url):
    return RemoteFile(name, url, len(body), hashlib.sha256(body).hexdigest())


class InstallTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.library = Library(Path(folder.name))
        self.zip = zipped("llama-server.exe")
        engine = Engine(
            "b1", "vulkan", "MIT", remote(self.zip, "e1.zip", "https://github.com/e1.zip")
        )
        self.catalog = Catalog(engine, load_catalog().models)
        self.bodies = {"e1.zip": self.zip, "m.gguf": b"GGUF-model", "eyes.gguf": b"GGUF-eyes"}
        self.transport = httpx.MockTransport(
            lambda r: httpx.Response(200, content=self.bodies[r.url.path.rsplit("/")[-1]])
        )

    def file(self, name):
        return remote(self.bodies[name], name, f"https://huggingface.co/o/m/{name}")

    def test_a_chosen_model_is_installed_with_the_engine(self):
        added = install_files(
            self.library,
            self.catalog,
            "org/m",
            REVISION,
            (self.file("m.gguf"),),
            self.file("eyes.gguf"),
            transport=self.transport,
        )
        self.assertTrue(added.owned)
        self.assertEqual(added.path.read_bytes(), b"GGUF-model")
        self.assertEqual(added.mmproj.name, "eyes.gguf")
        self.assertIn(REVISION, str(added.path))
        self.assertTrue(self.library.engine_exe(self.catalog.engine).is_file())
        self.library.remove(added.name, delete_files=True)
        self.assertFalse(added.path.exists() or added.mmproj.exists())

    def test_unfinished_searched_downloads_can_be_cleared(self):
        part = self.library.folder / "models" / "org" / "m" / REVISION / "m.gguf.part"
        other = self.library.folder / "models" / "org" / "m" / "mine" / "m.gguf.part"
        for path in (part, other):
            path.parent.mkdir(parents=True)
            path.write_bytes(b"x")
        self.assertEqual(discard_partials(self.library, self.catalog), 1)
        self.assertEqual((part.exists(), other.exists()), (False, True))

    def test_update_and_roll_back_the_engine(self):
        engine = self.catalog.engine
        install_engine(self.library, engine, transport=self.transport)
        self.bodies["e2.zip"] = zipped("llama-server.exe", "new.dll")
        new = Engine(
            "b2",
            "vulkan",
            "MIT",
            remote(self.bodies["e2.zip"], "e2.zip", "https://github.com/e2.zip"),
        )
        install_engine(self.library, new, transport=self.transport)
        self.assertEqual(self.library.builds("vulkan"), ["b2", "b1"])
        self.assertIn("b2-vulkan", str(self.library.engine_exe(engine)))
        self.library.use_build("b1")
        self.assertIn("b1-vulkan", str(self.library.engine_exe(engine)))
        self.library.use_build("b999")  # Not installed: the tested one is used
        self.assertIn("b1-vulkan", str(self.library.engine_exe(engine)))
        self.library.use_build("../x")
        self.assertIn("b1-vulkan", str(self.library.engine_exe(engine)))

    def test_a_failed_update_keeps_the_old_engine(self):
        engine = self.catalog.engine
        install_engine(self.library, engine, transport=self.transport)
        self.bodies["e2.zip"] = b"not the promised file"
        new = Engine(
            "b2", "vulkan", "MIT", RemoteFile("e2.zip", "https://github.com/e2.zip", 21, SHA)
        )
        with self.assertRaises(DownloadError):
            install_engine(self.library, new, transport=self.transport)
        self.assertIn("b1-vulkan", str(self.library.engine_exe(engine)))
        self.assertEqual(self.library.builds("vulkan"), ["b1"])


def release(tag, name=None, digest="sha256:" + SHA, url=None):
    name = name or f"llama-{tag}-bin-win-vulkan-x64.zip"
    url = url or f"https://github.com/ggml-org/llama.cpp/releases/download/{tag}/{name}"
    asset = {"name": name, "size": 10, "digest": digest, "browser_download_url": url}
    return {"tag_name": tag, "assets": [asset]}


class LatestEngineTests(unittest.TestCase):
    def test_the_newest_usable_build_wins(self):
        transport, seen = serving(
            [
                release("v9.0", "nightly-tag.txt"),
                release("b102", digest=None),
                release("b101", url="https://example.com/x.zip"),
                release("b99"),
                release("b100"),
            ]
        )
        engine = latest_engine(load_catalog(), transport)
        self.assertEqual(
            (engine.build, engine.variant, engine.file.sha256), ("b100", "vulkan", SHA)
        )
        self.assertEqual(seen[0].url.host, "api.github.com")

    def test_nothing_usable_is_an_error(self):
        for payload, status, code in (([], 200, "protocol"), ({}, 403, "rate")):
            with self.assertRaises(DownloadError) as caught:
                latest_engine(load_catalog(), serving(payload, status)[0])
            self.assertEqual(caught.exception.code, code)


if __name__ == "__main__":
    unittest.main()
