import hashlib
import io
import tempfile
import unittest
import zipfile
from collections import namedtuple
from pathlib import Path

import httpx

from fairy.model_files import (
    Catalog,
    DownloadError,
    Engine,
    Library,
    RemoteFile,
    discard_partials,
    download,
    install,
    load_catalog,
    missing,
    unpack_engine,
)

BODY = b"0123456789"


def remote(body=BODY, name="file.bin", url="https://huggingface.co/r/file.bin"):
    return RemoteFile(name, url, len(body), hashlib.sha256(body).hexdigest())


def zipped(*names):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name in names:
            archive.writestr(name, b"x")
    return buffer.getvalue()


class Server:
    """A pretend file host that records what was asked."""

    def __init__(self, body=BODY, ranges=True):
        self.body, self.ranges, self.seen = body, ranges, []
        self.transport = httpx.MockTransport(self.route)

    def route(self, request):
        self.seen.append(request)
        asked = request.headers.get("range")
        if asked and self.ranges:
            start = int(asked.removeprefix("bytes=").removesuffix("-"))
            total = len(self.body)
            return httpx.Response(
                206,
                content=self.body[start:],
                headers={"Content-Range": f"bytes {start}-{total - 1}/{total}"},
            )
        return httpx.Response(200, content=self.body)


class TempCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.library = Library(self.folder / "Fairy AI")


class DownloadTests(TempCase):
    def setUp(self):
        super().setUp()
        self.target = self.folder / "models" / "file.bin"
        self.part = self.target.with_name("file.bin.part")

    def partial(self, data):
        self.part.parent.mkdir(parents=True, exist_ok=True)
        self.part.write_bytes(data)

    def fails(self, code, server, **options):
        with self.assertRaises(DownloadError) as caught:
            download(remote(), self.target, transport=server.transport, **options)
        self.assertEqual(caught.exception.code, code)
        self.assertFalse(self.target.exists())

    def test_downloads_and_reports_progress(self):
        seen = []
        download(
            remote(), self.target, lambda *step: seen.append(step), transport=Server().transport
        )
        self.assertEqual(self.target.read_bytes(), BODY)
        self.assertEqual(seen[-1], (10, 10))
        self.assertFalse(self.part.exists())

    def test_resumes_with_range(self):
        self.partial(BODY[:4])
        server = Server()
        download(remote(), self.target, transport=server.transport)
        self.assertEqual(server.seen[0].headers["range"], "bytes=4-")
        self.assertEqual(self.target.read_bytes(), BODY)

    def test_server_ignoring_range_restarts(self):
        self.partial(b"zzzz")
        download(remote(), self.target, transport=Server(ranges=False).transport)
        self.assertEqual(self.target.read_bytes(), BODY)

    def test_unsatisfiable_range_starts_over_once(self):
        self.partial(BODY[:4])

        def route(request):
            if "range" in request.headers:
                return httpx.Response(416)
            return httpx.Response(200, content=BODY)

        download(remote(), self.target, transport=httpx.MockTransport(route))
        self.assertEqual(self.target.read_bytes(), BODY)

    def test_cancel_keeps_the_part(self):
        self.partial(BODY[:4])
        self.fails("cancelled", Server(), cancelled=lambda: True)
        self.assertEqual(self.part.read_bytes(), BODY[:4])

    def test_short_reply_keeps_the_part(self):
        self.fails("network", Server(BODY[:6]))
        self.assertEqual(self.part.read_bytes(), BODY[:6])

    def test_server_error_is_a_network_failure(self):
        with self.assertRaises(DownloadError) as caught:
            transport = httpx.MockTransport(lambda _: httpx.Response(503))
            download(remote(), self.target, transport=transport)
        self.assertEqual(caught.exception.code, "network")

    def test_wrong_hash_is_deleted(self):
        self.fails("hash", Server(b"9876543210"))
        self.assertFalse(self.part.exists())

    def test_too_much_data_is_refused(self):
        self.fails("size", Server(BODY + b"extra"))
        self.assertFalse(self.part.exists())

    def test_oversized_stale_part_starts_over(self):
        self.partial(b"x" * 25)
        server = Server()
        download(remote(), self.target, transport=server.transport)
        self.assertNotIn("range", server.seen[0].headers)
        self.assertEqual(self.target.read_bytes(), BODY)

    def test_complete_part_needs_no_request(self):
        self.partial(BODY)
        server = Server()
        download(remote(), self.target, transport=server.transport)
        self.assertEqual(server.seen, [])
        self.assertEqual(self.target.read_bytes(), BODY)

    def test_finished_file_is_not_fetched_again(self):
        self.target.parent.mkdir(parents=True)
        self.target.write_bytes(BODY)
        server = Server()
        download(remote(), self.target, transport=server.transport)
        self.assertEqual(server.seen, [])

    def test_redirect_outside_the_list_is_refused(self):
        for location in ("https://example.com/x", "http://huggingface.co/x"):
            seen = []

            def route(request, location=location, seen=seen):
                seen.append(str(request.url))
                return httpx.Response(302, headers={"Location": location})

            with self.assertRaises(DownloadError) as caught:
                download(remote(), self.target, transport=httpx.MockTransport(route))
            self.assertEqual(caught.exception.code, "host")
            self.assertEqual(len(seen), 1)

    def test_allowed_redirect_is_followed(self):
        def route(request):
            if request.url.host == "huggingface.co":
                return httpx.Response(302, headers={"Location": "https://cdn.xethub.hf.co/x"})
            return httpx.Response(200, content=BODY)

        download(remote(), self.target, transport=httpx.MockTransport(route))
        self.assertEqual(self.target.read_bytes(), BODY)


class InstallTests(TempCase):
    def setUp(self):
        super().setUp()
        self.zip = zipped("llama-server.exe", "ggml.dll")
        url = "https://github.com/o/r/engine.zip"
        engine = Engine("b1", "vulkan", "MIT", remote(self.zip, "engine.zip", url))
        self.catalog = Catalog(engine, load_catalog().models)

    def test_unsafe_zip_is_refused(self):
        folder = self.folder / "engine" / "b1"
        for names in (("llama-server.exe", "../evil.exe"), ("C:/evil.exe",), ("readme.txt",)):
            archive = self.folder / "a.zip"
            archive.write_bytes(zipped(*names))
            with self.assertRaises(DownloadError) as caught:
                unpack_engine(archive, folder)
            self.assertEqual(caught.exception.code, "archive")
            self.assertFalse(folder.exists())
        self.assertFalse((self.folder / "engine" / "evil.exe").exists())

    def test_no_space_sends_no_request(self):
        server = Server(self.zip)
        usage = namedtuple("usage", "total used free")
        with self.assertRaises(DownloadError) as caught:
            install(
                self.library,
                self.catalog,
                False,
                transport=server.transport,
                free=lambda _: usage(0, 0, 1000),
            )
        self.assertEqual(caught.exception.code, "space")
        self.assertEqual(server.seen, [])

    def test_install_with_own_file_fetches_only_the_engine(self):
        server = Server(self.zip)
        own = self.folder / "own.gguf"
        own.write_bytes(b"GGUF")
        steps = []
        installed = install(
            self.library,
            self.catalog,
            False,
            lambda *step: steps.append(step),
            transport=server.transport,
            existing=own,
        )
        self.assertEqual((installed.path, installed.owned), (own.resolve(), False))
        self.assertEqual(len(server.seen), 1)
        self.assertEqual(steps[-1], (len(self.zip), len(self.zip)))
        self.assertTrue(self.library.engine_exe(self.catalog.engine).is_file())
        self.assertEqual(list(self.library.root.rglob("*.zip")), [])
        left = [item.name for item, _ in missing(self.library, self.catalog, False)]
        self.assertEqual(left, [self.catalog.models[0].file.name])

    def test_bad_own_file_downloads_nothing(self):
        server = Server(self.zip)
        bad = self.folder / "bad.gguf"
        bad.write_bytes(b"nope")
        with self.assertRaises(ValueError):
            install(self.library, self.catalog, False, transport=server.transport, existing=bad)
        self.assertEqual(server.seen, [])

    def test_missing_lists_vision_only_when_asked(self):
        plain = [item.name for item, _ in missing(self.library, self.catalog, False)]
        seeing = [item.name for item, _ in missing(self.library, self.catalog, True)]
        self.assertEqual(len(plain), 2)
        self.assertEqual(seeing[2:], [self.catalog.models[0].mmproj.name])

    def test_discard_partials_touches_only_catalogue_files(self):
        model = self.catalog.models[0]
        target = self.library.target(model, model.file)
        part = target.with_name(target.name + ".part")
        other = self.library.folder / "models" / "someone" / "other.part"
        for path in (part, other):
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"x")
        self.assertEqual(discard_partials(self.library, self.catalog), 1)
        self.assertEqual((part.exists(), other.exists()), (False, True))

    def test_installs_into_the_chosen_folder_and_remembers_it(self):
        chosen = self.folder / "ไดรฟ์ อื่น"
        self.library.set_folder(chosen)
        again = Library(self.library.root)
        self.assertEqual(again.folder, chosen.resolve())
        own = self.folder / "own.gguf"
        own.write_bytes(b"GGUF")
        install(again, self.catalog, False, transport=Server(self.zip).transport, existing=own)
        self.assertTrue(again.engine_exe(self.catalog.engine).is_relative_to(chosen.resolve()))
        self.assertFalse((self.library.root / "engine").exists())
        model = self.catalog.models[0]
        self.assertTrue(again.target(model, model.file).is_relative_to(chosen.resolve()))

    def test_changing_folder_keeps_installed_models_listed(self):
        own = self.folder / "own.gguf"
        own.write_bytes(b"GGUF")
        self.library.add_existing(own)
        self.library.set_folder(self.folder / "elsewhere")
        self.assertEqual([m.name for m in self.library.models()], ["own"])

    def test_unusable_folder_choice_falls_back(self):
        self.library.root.mkdir(parents=True)
        for text in ("", "relative/path"):
            self.library.choice.write_text(text, encoding="utf-8")
            self.assertEqual(self.library.folder, self.library.root)


if __name__ == "__main__":
    unittest.main()
