"""Settings > AI models > Roles: what each job says it uses is what Fairy uses."""

import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtWidgets import QApplication

from fairy import control_model, setup_ai
from fairy.core import DEFAULT_ENDPOINTS, Profile, Provider
from fairy.local_llm import shared
from fairy.model_files import Installed, load_catalog
from tests import test_desktop as desktop

GEMMA, SMALL, HOLO = "gemma-4-E4B-it", "gemma-4-E2B-it", "Holo-3.1-4B"


class RolesTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setStyle("Fusion")

    window = desktop.DesktopTests.window

    def setUp(self):
        desktop.DesktopTests.setUp(self)
        self.store.set_preference("control_model", "auto")
        self.library = shared().library  # Of the temporary folder
        exe = self.library.engine_dir(load_catalog().engine) / "llama-server.exe"
        exe.parent.mkdir(parents=True)
        exe.write_bytes(b"MZ")
        for name, stand_in in (("fairy.window.preload", None), ("fairy.voice_audio.can_hear", True)):
            held = patch(name, return_value=stand_in)
            held.start()
            self.addCleanup(held.stop)

    def add(self, name, size=8, eyes=True):
        path = Path(self.folder.name) / f"{name}.gguf"
        path.write_bytes(b"GGUF" + b"x" * size)
        sees = path.with_name(f"{name}-mmproj.gguf")
        sees.write_bytes(b"GGUF")
        return self.library.add_existing(path, sees if eyes else None)

    def talk(self, provider, model):
        self.store.save_settings(Profile.checked(provider, DEFAULT_ENDPOINTS[provider], model), "th", "dark")

    def open(self, section="roles"):
        window = self.window()
        window.open_settings(section=section)
        return window, window.settings_page

    def keys(self, box):
        return [box.itemData(i) for i in range(box.count())]

    def pick(self, box, value):
        box.setCurrentIndex(box.findData(value))
        box.activated.emit(box.currentIndex())

    def text(self, role):
        return role.state.text().replace("\u200b", "")

    def test_automatic_names_the_model_that_control_really_uses(self):
        for name in (GEMMA, HOLO):
            self.add(name)
        self.talk(Provider.FAIRY, GEMMA)
        window, page = self.open()
        self.assertEqual(self.text(page.roles.eyes_role).count(HOLO), 1)
        window.select_input_mode(True)
        self.assertEqual(window.profile.model, HOLO)

    def test_automatic_says_when_the_chat_model_has_to_do_it(self):
        self.add(GEMMA)
        self.talk(Provider.FAIRY, GEMMA)
        window, page = self.open()
        self.assertIn(window.t("role_eyes_instead", name=GEMMA), self.text(page.roles.eyes_role))
        self.assertIn("GB", page.roles.eyes_role.act.text())  # What is missing can be fetched
        # The same model, but chosen by the user: nothing stands in for anything
        self.pick(page.control_model, f"Fairy|{GEMMA}")
        page.apply_now()
        self.assertIn(window.t("role_uses", name=GEMMA), self.text(page.roles.eyes_role))

    def test_automatic_says_when_pictures_of_the_screen_would_leave(self):
        self.talk(Provider.GROQ, "big-one")
        window, page = self.open()
        told = self.text(page.roles.eyes_role)
        self.assertIn(window.t("role_eyes_instead", name="big-one"), told)
        self.assertIn(window.t("role_eyes_online", provider=Provider.GROQ), told)

    def test_a_choice_that_is_gone_stays_until_the_user_changes_it(self):
        self.add(HOLO)
        self.store.set_preference(control_model.KEY, "Fairy|deleted")
        self.store.set_preference(control_model.GUIDE, "deleted-too")
        window, page = self.open()
        self.assertEqual(page.control_model.currentText(), window.t("role_gone", name="Fairy · deleted"))
        self.assertIn(HOLO, self.text(page.roles.eyes_role))  # What is used instead
        page.plan_preview.click()
        page.save_now()
        self.assertEqual(self.store.preference(control_model.KEY), "Fairy|deleted")
        self.assertEqual(self.store.preference(control_model.GUIDE), "deleted-too")

    def test_a_download_shows_up_without_opening_the_settings_again(self):
        self.add(GEMMA)
        self.talk(Provider.FAIRY, GEMMA)
        window, page = self.open()
        self.assertNotIn(f"Fairy|{HOLO}", self.keys(page.control_model))
        window.downloads.model(lambda progress, cancelled: self.add(HOLO))
        desktop.until(lambda: window.downloads.worker is None)
        self.assertIn(f"Fairy|{HOLO}", self.keys(page.control_model))
        self.assertIn(HOLO, self.text(page.roles.eyes_role))
        self.assertEqual(page.control_model.currentData(), "auto")
        self.assertEqual(self.store.profile(Provider.FAIRY).model, GEMMA)
        window.downloads.model(lambda progress, cancelled: self.add("another"))
        desktop.until(lambda: window.downloads.worker is None)
        self.assertIn("Fairy|another", self.keys(page.roles.chat))

    def test_the_model_to_talk_with_is_picked_here(self):
        for name in (GEMMA, SMALL, HOLO):
            self.add(name)
        self.talk(Provider.LM_STUDIO, "tiny")
        window, page = self.open()
        self.assertEqual(self.keys(page.roles.chat), [f"Fairy|{GEMMA}", f"Fairy|{SMALL}", "LM Studio|"])
        self.pick(page.roles.chat, f"Fairy|{SMALL}")
        self.assertEqual((window.profile.provider, window.profile.model), (Provider.FAIRY, SMALL))
        self.pick(page.roles.chat, "LM Studio|")
        self.assertEqual((window.profile.provider, window.profile.model), (Provider.LM_STUDIO, "tiny"))
        self.assertEqual(self.store.profile(Provider.FAIRY).model, SMALL)

    def test_a_service_without_a_key_is_refused_and_the_old_one_stays(self):
        self.talk(Provider.GROQ, "big-one")  # Its key is not here
        self.talk(Provider.LM_STUDIO, "tiny")
        window, page = self.open()
        self.pick(page.roles.chat, "Groq Cloud|")
        self.assertTrue(page.status.property("danger"))
        self.assertEqual(page.roles.chat.currentData(), "LM Studio|")
        self.assertEqual(page.provider.currentData(), Provider.LM_STUDIO)
        self.assertEqual(page.finish(), "")
        self.assertEqual(window.chat_provider(), Provider.LM_STUDIO)

    def test_what_is_missing_is_fetched_only_after_a_yes(self):
        self.talk(Provider.LM_STUDIO, "tiny")
        with patch("fairy.voice_audio.can_hear", return_value=False):
            window, page = self.open()
            with patch.object(window, "confirm", return_value=False) as asked:
                for role in (page.roles.hear_role, page.roles.guide_role, page.roles.eyes_role):
                    asked.reset_mock()
                    self.assertRegex(role.act.text(), r"\d GB")
                    role.act.click()
                    self.assertIn("GB", asked.call_args.args[1])
                    self.assertIn("huggingface.co", asked.call_args.args[1])
        self.assertIsNone(window.downloads.worker)
        self.assertEqual(setup_ai.saved(), {})

    def test_a_yes_fetches_that_part_and_leaves_the_chat_alone(self):
        self.talk(Provider.LM_STUDIO, "tiny")
        window, page = self.open()
        new = Installed(SMALL, Path("e2b.gguf"), None, True)
        self.addCleanup(setup_ai.forget)
        with patch.object(window, "confirm", return_value=True), patch("fairy.local_task.setup_ai.run", return_value=new) as run:
            page.roles.guide_role.act.click()
            desktop.until(lambda: window.downloads.worker is None)
        self.assertEqual(run.call_args.args[2], {"chat": "e2b"})
        self.assertEqual(window.chat_provider(), Provider.LM_STUDIO)

    def test_the_recommended_values_never_touch_an_online_service(self):
        for name in (GEMMA, SMALL, HOLO):
            self.add(name)
        self.talk(Provider.GEMINI, "gem")
        self.store.set_preference(control_model.HELPER, "Google Gemini")
        self.store.set_preference("live_engine", "gemini")
        self.store.set_preference(control_model.KEY, "Google Gemini|")
        self.store.set_preference(control_model.GUIDE, GEMMA)
        window, page = self.open()
        page.roles.best.click()
        kept = [self.store.preference(k) for k in ("provider", control_model.HELPER, "live_engine", control_model.KEY)]
        self.assertEqual(kept, ["Google Gemini", "Google Gemini", "gemini", "Google Gemini|"])
        self.assertEqual(self.store.preference(control_model.GUIDE), "")
        self.assertIn(window.t("role_guide"), page.status.text())  # Says what it changed
        page.roles.best.click()
        self.assertEqual(page.status.text(), window.t("roles_best_same"))

    def test_the_recommended_values_find_a_model_to_talk_with_when_there_is_none(self):
        self.add(HOLO, 2)
        self.add(GEMMA, 90)
        self.add(SMALL, 9)
        self.talk(Provider.FAIRY, "deleted")
        window, page = self.open()
        page.roles.found_card(100)  # Bytes: the small one fits, with room to spare
        page.roles.best.click()
        self.assertEqual(window.profile.model, SMALL)
        self.assertIn(SMALL, page.status.text())



if __name__ == "__main__":
    unittest.main()
