import re
import tempfile
import unittest
from pathlib import Path

from fairy.model_files import Library, load_catalog


def gguf(folder: Path, name: str = "mine.gguf") -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / name
    path.write_bytes(b"GGUF" + b"\0" * 16)
    return path


class TempCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.library = Library(self.folder / "Fairy AI")


class CatalogTests(TempCase):
    def test_catalog_is_pinned(self):
        catalog = load_catalog()
        model = catalog.models[0]
        files = [(catalog.engine.file, catalog.engine.build)]
        files += [(item, model.revision) for item in (model.file, model.mmproj)]
        for item, pin in files:
            self.assertRegex(item.sha256, re.compile(r"^[0-9a-f]{64}$"))
            self.assertGreater(item.bytes, 0)
            self.assertTrue(item.url.startswith("https://"))
            self.assertIn(pin, item.url)
        self.assertEqual(catalog.engine.file.bytes + model.file.bytes, 3_388_677_106)


class LibraryTests(TempCase):
    def test_add_existing_keeps_the_file_in_place(self):
        path = gguf(self.folder / "โมเดล ของฉัน")
        added = self.library.add_existing(path)
        found = Library(self.library.root).find(added.name)
        self.assertEqual((found.path, found.owned, found.mmproj), (path, False, None))
        self.assertEqual(list(self.library.root.rglob("*.gguf")), [])

    def test_rejects_a_file_that_is_not_gguf(self):
        path = self.folder / "bad.gguf"
        path.write_bytes(b"MZ not a model")
        with self.assertRaises(ValueError):
            self.library.add_existing(path)
        self.assertEqual(self.library.models(), [])

    def test_same_name_twice_gets_a_number(self):
        first = self.library.add_existing(gguf(self.folder / "a"))
        second = self.library.add_existing(gguf(self.folder / "b"))
        self.assertEqual((first.name, second.name), ("mine", "mine (2)"))

    def test_adding_the_same_file_again_updates_it(self):
        path = gguf(self.folder / "a")
        mmproj = gguf(self.folder / "a", "eyes.gguf")
        self.library.add_existing(path)
        self.library.add_existing(path, mmproj)
        self.assertEqual([(m.name, m.mmproj) for m in self.library.models()], [("mine", mmproj)])

    def test_missing_file_is_not_listed(self):
        path = gguf(self.folder / "a")
        self.library.add_existing(path)
        path.unlink()
        self.assertEqual(self.library.models(), [])
        self.assertIsNone(self.library.find("mine"))

    def test_broken_registry_reads_empty_and_is_kept(self):
        registry = self.library.root / "models" / "installed.json"
        registry.parent.mkdir(parents=True)
        registry.write_text("{not json", encoding="utf-8")
        self.assertEqual(self.library.models(), [])
        self.assertEqual(registry.with_suffix(".bad").read_text(encoding="utf-8"), "{not json")

    def test_record_uses_the_pinned_folder(self):
        model = load_catalog().models[0]
        target = self.library.target(model, model.file)
        self.assertEqual(
            target.relative_to(self.library.root).as_posix(),
            f"models/{model.repo}/{model.revision}/{model.file.name}",
        )
        gguf(target.parent, target.name)
        installed = self.library.record(model, vision=False)
        self.assertEqual((installed.name, installed.owned), (target.stem, True))


if __name__ == "__main__":
    unittest.main()
