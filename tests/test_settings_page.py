"""Settings as a page of the main window: seven sections, everything saved by itself (stage 4 of design A)."""

import unittest
from pathlib import Path
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QComboBox, QLabel, QWidget

from fairy import home_iot
from fairy.core import DEFAULT_ENDPOINTS, Profile, Provider
from fairy.local_llm import shared
from fairy.local_settings import load_settings
from fairy.model_files import Installed, load_catalog
from fairy.research import KEY_PROFILES
from fairy.settings import Settings
from tests import test_desktop as desktop
from tests import test_local_llm_ui as local


class SettingsPageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    setUp = desktop.DesktopTests.setUp
    window = desktop.DesktopTests.window

    def open(self, section=None):
        self.store.save_settings(
            Profile.checked(Provider.LM_STUDIO, "http://127.0.0.1:9/v1", "tiny"), "th", "dark"
        )
        window = self.window()
        window.open_settings(section=section)
        return window, window.settings_page

    def test_it_takes_the_place_of_the_sidebar_and_goes_back_to_the_page_before(self):
        window = self.window()
        window.navigate("usage")
        window.open_settings()
        page = window.settings_page
        self.assertTrue(page.isVisible())
        self.assertFalse(window.sidebar.isVisible())
        self.assertTrue(window.model.isVisible())  # The strip at the foot stays
        page.back.click()
        self.assertIsNone(window.settings_page)
        self.assertTrue(window.sidebar.isVisible())
        self.assertIs(window.stack.currentWidget(), window.usage_page)
        # Escape leaves too, and the first press still counts towards the emergency stop.
        window.open_settings()
        QTest.keyClick(window.settings_page, Qt.Key.Key_Escape)
        self.assertIsNone(window.settings_page)
        self.assertTrue(window.esc_detector.press())

    def test_a_chat_asked_for_elsewhere_leaves_the_settings(self):
        window, _ = self.open()
        for go in (window.new_chat, window.island.open_chat, lambda: window.navigate("memory")):
            window.open_settings()
            self.assertIsNotNone(window.settings_page)
            go()
            self.assertIsNone(window.settings_page)

    def test_nothing_is_sent_from_under_the_settings(self):
        window, page = self.open()
        window.input.setPlainText("ยังพิมพ์ไม่เสร็จ")
        QTest.keyClick(page, Qt.Key.Key_Return, Qt.KeyboardModifier.ControlModifier)
        self.assertIsNone(window.worker)
        self.assertEqual(window.input.toPlainText(), "ยังพิมพ์ไม่เสร็จ")

    def test_a_section_saved_by_an_older_version_opens_the_one_that_holds_it_now(self):
        self.store.set_preference("settings_section", "imagegen")
        _, page = self.open()
        self.assertEqual(page.current, "tools")
        self.store.set_preference("settings_section", "gone")
        page = Settings(page.host, self.store, self.vault, Provider.LM_STUDIO, page.host.t)
        self.assertEqual(page.current, "models")

    def test_the_model_in_use_stays_until_another_one_is_complete(self):
        window, page = self.open("provider")
        page.provider.setCurrentIndex(page.provider.findData(Provider.OLLAMA))
        page.provider.activated.emit(page.provider.currentIndex())
        self.assertEqual(page.status.text(), window.t("settings_pick_model"))
        self.assertEqual(window.chat_provider(), Provider.LM_STUDIO)
        page.model.setEditText("qwen3:4b")
        page.model.lineEdit().editingFinished.emit()
        self.assertEqual(window.chat_provider(), Provider.OLLAMA)
        self.assertEqual(window.profile.model, "qwen3:4b")  # In use at once
        # A cloud provider without a key is refused with the reason, and nothing changes.
        page.provider.setCurrentIndex(page.provider.findData(Provider.GROQ))
        page.model.setEditText("some-model")
        page.model.lineEdit().editingFinished.emit()
        self.assertTrue(page.status.property("danger"))
        self.assertEqual(window.chat_provider(), Provider.OLLAMA)

    def test_a_key_goes_to_the_vault_and_out_of_the_field(self):
        window, page = self.open("web")
        name, field = next(iter(page.search_keys.items()))
        slot = KEY_PROFILES[name]
        self.addCleanup(self.vault.delete, slot)
        field.setText("made-up-key")
        field.editingFinished.emit()
        self.assertEqual(self.vault.read(slot), "made-up-key")
        self.assertEqual(field.text(), "")
        self.assertEqual(field.placeholderText(), window.t("key_hint"))

    def test_what_cannot_be_saved_is_told_and_not_kept(self):
        window, page = self.open("web")
        page.searx.setText("ftp://nowhere")
        page.searx.editingFinished.emit()
        self.assertTrue(page.status.property("danger"))
        told = page.status.text()
        page.back.click()
        self.assertEqual(self.store.preference("web_searx"), "")
        self.assertEqual(window.status.text(), told)  # Still told after leaving

    def test_the_home_is_on_only_when_nothing_is_missing_and_the_words_are_kept(self):
        window, page = self.open("home")
        origin = "http://127.0.0.1:8123"
        slot = home_iot.token_slot(origin)
        self.addCleanup(self.vault.delete, slot)
        page.home_enabled.click()
        self.assertEqual(page.status.text(), window.t("home_setup"))
        page.home_endpoint.setText(origin)
        page.home_endpoint.editingFinished.emit()
        self.assertEqual(self.store.preference("home_endpoint"), origin)
        self.assertNotEqual(self.store.preference("home_enabled"), "1")
        page.home_entities["light"].setText("light.desk")
        page.home_token.setText("made-up-token")
        page.home_token.editingFinished.emit()
        self.assertEqual(self.store.preference("home_enabled"), "1")
        self.assertEqual(self.vault.read(slot), "made-up-token")

    def test_language_and_theme_change_the_open_page_itself(self):
        window, page = self.open("language")
        page.language.setCurrentIndex(page.language.findData("en"))
        page.apply_now()
        again = window.settings_page
        self.assertIsNot(again, page)
        self.assertEqual(again.current, "general")
        self.assertEqual(again.heading.text(), "General")
        self.assertIs(again.focusWidget(), again.language)
        again.show_section("appearance")
        again.theme.setCurrentIndex(again.theme.findData("light"))
        again.apply_now()
        self.assertEqual(window.settings_page.colors, window.colors)
        self.assertNotEqual(window.settings_page.colors, again.colors)

    # What Fairy may do on this PC: one question over three stored permissions

    RIGHTS = ("desktop_control", "desktop_launch", "desktop_prompt")
    SHOWN = {  # Every combination an older version could leave behind, and the choice it is shown as
        ("0", "0", "0"): "none", ("0", "0", "1"): "none", ("0", "1", "0"): "open", ("0", "1", "1"): "open",
        ("1", "1", "1"): "ask", ("1", "1", "0"): "free", ("1", "0", "0"): "old", ("1", "0", "1"): "old",
    }  # fmt: skip

    def rights(self):
        return tuple(self.store.preference(key) for key in self.RIGHTS)

    def allow(self, rights):
        for key, value in zip(self.RIGHTS, rights):
            self.store.set_preference(key, value)

    def test_opening_or_saving_something_else_never_changes_what_fairy_may_do(self):
        window = self.window()
        for held, shown in self.SHOWN.items():
            with self.subTest(held):
                self.allow(held)
                window.open_settings(section="desktop")
                page = window.settings_page
                self.assertEqual(page.access.currentData(), shown)
                self.assertGreater(len(page.access_note.text()), 20)
                words = [item.text() for item in page.cards["desktop"].findChildren(QLabel)]
                self.assertIn(window.t("access_hands_note"), words)  # How the user takes the PC back
                page.desktop_cursor.click()
                page.index_buttons["general"].click()
                page.index_buttons["control"].click()
                window.close_settings()
                QTest.qWait(1)  # Qt deletes the closed page, else each save styles all of them
                self.assertEqual(self.rights(), held)
        self.allow(("", "", ""))  # Never set
        window.open_settings(section="desktop")
        self.assertEqual(window.settings_page.access.currentData(), "none")
        window.close_settings()
        self.assertEqual(self.rights(), ("", "", ""))

    def test_from_every_old_combination_each_choice_gives_exactly_what_it_says(self):
        given = {"none": ("0", "0", None), "open": ("0", "1", None), "ask": ("1", "1", "1"), "free": ("1", "1", "0")}
        questions = {"plan_preview": "1", "control_helper": "", "web_consent": "0", "image_auto": "0"}
        for key, value in questions.items():
            self.store.set_preference(key, value)
        window = self.window()
        window.open_settings(section="desktop")
        page = window.settings_page
        box = page.access
        for held, shown in self.SHOWN.items():
            for picked, wanted in given.items():
                with self.subTest(held=held, picked=picked):
                    self.allow(held)
                    page.show_section("desktop")
                    self.assertEqual(box.currentData(), shown)
                    box.setCurrentIndex(box.findData(picked))
                    box.activated.emit(box.currentIndex())
                    self.assertEqual(self.rights(), tuple(held[2] if w is None else w for w in wanted))
                    self.assertEqual(box.currentData(), picked)
                    if shown == "old":  # And back to what it was
                        box.setCurrentIndex(box.findData("old"))
                        box.activated.emit(box.currentIndex())
                        self.assertEqual(self.rights(), held)
                    page.save_now()
                    for key, value in questions.items():  # The other questions stay as they were
                        self.assertEqual(self.store.preference(key), value)

    def test_the_question_follows_a_change_made_on_the_island(self):
        self.allow(("0", "0", "0"))
        window = self.window()
        window.open_settings(section="desktop")
        page = window.settings_page
        window.toggle_desktop_control()
        page.follow_model()  # Once a second
        self.assertEqual(page.access.currentData(), "old")
        page.access.setCurrentIndex(page.access.findData("open"))
        page.access.activated.emit(page.access.currentIndex())
        self.assertEqual(self.rights()[:2], ("0", "1"))  # Not control as well, though it was off when the page opened

    def test_the_search_knows_the_older_names(self):
        _, page = self.open()
        for words, card in (
            ("Full Access", "desktop"), ("ควบคุม Windows", "desktop"), ("ปุ่มลัดหยุด", "desktop"), ("ทำอะไรได้", "desktop"),
            ("คีย์ลัดถาม", "screen"), ("Freefall", "drive"), ("JSON", "drive"), ("ความชัดของภาพ", "drive"), ("จำลองขั้นตอน", "drive"),
            ("โมเดลสำหรับคุมจอ", "control_model"), ("ตัวช่วยเมื่อคุมจอติด", "control_model"), ("มองจอและกดปุ่ม", "control_model"),
            ("ปุ่มผู้ช่วยสดใช้", "roles"), ("คุยกับ Fairy", "roles"), ("เสียงอ่าน", "senses"), ("ออนไลน์และแอปอื่น", "provider"),
        ):  # fmt: skip
            page.search_input.setText(words)
            self.assertIn(card, page.found, words)
            page.show_section(card)
            self.assertFalse(page.cards[card].isHidden(), words)

    def test_the_new_rows_use_plain_words(self):
        for language in ("th", "en"):
            self.store.set_preference("language", language)
            _, page = self.open()
            for key in ("roles", "control_model", "senses", "desktop", "screen", "displays", "drive"):
                texts = [w.text() for w in page.cards[key].findChildren(QWidget) if callable(getattr(w, "text", None))]
                texts += [w.toolTip() for w in page.cards[key].findChildren(QWidget)]
                texts += [box.itemText(i) for box in page.cards[key].findChildren(QComboBox) for i in range(box.count())]
                for text in texts:
                    self.assertNotRegex(text, r"(?i)freefall|json|endpoint|\bdrive\b|pixel|พิกเซล", key)

    def test_the_keyboard_goes_down_every_section(self):
        _, page = self.open("mine")
        feed = page.scroll.widget()
        others = (key for key in page.index_buttons if key != "models")
        for name in (*(tab for tab, *_ in page.TABS), *others):
            page.show_section(name)
            QApplication.processEvents()
            tops, item = [], page.tabs.nextInFocusChain()
            while item is not page.tabs:
                stops = item.focusPolicy() & Qt.FocusPolicy.TabFocus
                if stops and item.isVisible() and feed.isAncestorOf(item):
                    tops.append(item.mapTo(feed, item.rect().center()).y())
                item = item.nextInFocusChain()
            self.assertGreater(len(tops), 0, name)
            for above, below in zip(tops, tops[1:]):
                self.assertGreater(below, above - 20, name)  # Side by side counts as one row

    # The models page (stage 5): what used to be three windows

    def own_model(self, name="mine"):
        library = shared().library  # Of the temporary folder
        exe = library.engine_dir(load_catalog().engine) / "llama-server.exe"
        exe.parent.mkdir(parents=True, exist_ok=True)
        exe.write_bytes(b"MZ")
        path = Path(self.folder.name) / f"{name}.gguf"
        path.write_bytes(b"GGUF")
        library.add_existing(path)

    def test_a_model_of_this_pc_is_used_with_one_press(self):
        self.own_model()
        window, page = self.open("mine")
        self.assertIn("1", page.tabs.tabText(1))
        with patch("fairy.window.preload") as load:
            local.buttons(local.rows(page.models.mine)[0])[window.t("models_use")].click()
        self.assertEqual((window.profile.provider, window.profile.model), (Provider.FAIRY, "mine"))
        self.assertEqual(
            load.call_args.args[1], "mine"
        )  # As the user set it up: at once, or when asked
        self.assertIn("mine", window.model.text())
        self.assertIs(window.settings_page, page)
        self.assertIn("mine", page.status.text())
        # The other tab agrees: Fairy, with nothing to connect to.
        page.scroll_to("provider")
        self.assertEqual(page.provider.currentData(), Provider.FAIRY)
        for field in (page.endpoint, page.model, page.secret, page.discover):
            self.assertFalse(field.isVisible())
        page.provider.setCurrentIndex(page.provider.findData(Provider.LM_STUDIO))
        for field in (page.endpoint, page.model, page.secret, page.discover):
            self.assertTrue(field.isVisible())

    def test_words_about_one_tab_stay_there_but_what_is_wrong_follows(self):
        window, page = self.open("provider")
        page.model_result("complete", ["tiny", "other"])
        self.assertIn("2", page.status.text())
        page.tabs.setCurrentIndex(4)
        self.assertEqual(page.status.text(), window.t("settings_live"))
        page.tell("wrong", "danger")
        page.tabs.setCurrentIndex(0)
        self.assertEqual(page.status.text(), "wrong")

    def test_fairy_without_a_model_is_not_taken_into_use(self):
        window, page = self.open("provider")
        page.provider.setCurrentIndex(page.provider.findData(Provider.FAIRY))
        page.provider.activated.emit(page.provider.currentIndex())
        self.assertEqual(page.help.text(), window.t("fairy_setup"))  # Where to get one
        self.assertEqual(page.status.text(), window.t("settings_pick_model"))
        page.back.click()
        self.assertEqual(window.chat_provider(), Provider.LM_STUDIO)
        self.assertEqual(window.profile.model, "tiny")

    def test_a_download_goes_on_and_stands_in_the_strip_after_the_page_is_left(self):
        window, page = self.open("find")
        install = local.Installer(wait=True)
        page.models.starter = install
        self.assertFalse(window.download_status.isVisible())
        local.buttons(local.rows(page.models.results)[0])[window.t("search_install")].click()
        with patch.object(window, "confirm", return_value=True):
            page.models.get.click()
        window.downloads.advance(42, 100)
        self.assertIn("42%", window.download_status.text())
        page.back.click()
        self.assertTrue(window.download_status.isVisible())
        window.download_status.click()  # Back to where it can be stopped
        page = window.settings_page
        self.assertEqual(page.place, "find")
        self.assertTrue(page.models.loading.isVisible())
        page.back.click()
        with patch.object(window.island, "say_notice") as said:
            install.release.set()
            desktop.until(lambda: window.downloads.worker is None)
        said.assert_called_once_with(window.t("local_installed", name="local-one"))
        self.assertFalse(window.download_status.isVisible())
        self.assertEqual(window.profile.model, "tiny")

    def test_closing_fairy_stops_the_download(self):
        window, page = self.open("find")
        stopped = []

        def install(library, catalog, eyes, progress, cancelled):
            while not cancelled():
                QTest.qSleep(5)
            stopped.append(True)
            return Installed("late", Path("late.gguf"), None, True)

        page.models.starter = install
        window.downloads.model(page.models.starting(False))
        window.close()
        self.assertEqual(stopped, [True])
        self.assertEqual(self.store.preference("provider"), Provider.LM_STUDIO)

    def test_how_much_of_the_pc_is_used_saves_itself(self):
        window, page = self.open("speed")
        page.speed.mode.setCurrentIndex(page.speed.mode.findData("saving"))
        self.assertTrue(page.later.isActive())
        page.back.click()  # Leaving does not lose it
        self.assertEqual(load_settings(shared().library).mode, "saving")
        window.open_settings(section="speed")
        page = window.settings_page
        page.speed.preload.setChecked(True)
        with patch("fairy.speed_page.save_settings", side_effect=OSError):
            page.back.click()
        self.assertEqual(window.status.text(), window.t("local_error_space"))

    def test_the_model_is_loaded_again_only_when_it_changed(self):
        window, _ = self.open("provider")
        fairy = Profile.checked(Provider.FAIRY, DEFAULT_ENDPOINTS[Provider.FAIRY], "mine")
        self.store.save_settings(fairy, "th", "dark")
        with patch.object(window, "load_local_model") as load:
            window.apply_settings()
            load.assert_called_once()
            window.apply_settings()  # Nothing about the model changed
            load.assert_called_once()


if __name__ == "__main__":
    unittest.main()
