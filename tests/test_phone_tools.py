"""An allowed phone also uses memory and web search, and the page can be added to the home screen."""

import json
from unittest.mock import patch

from fairy.research import Research, Source
from tests import test_phone_app as app

SOURCE = Source("ข่าว", "https://example.com/a", "ข่าวเทคโนโลยีล่าสุด", "", "")
NEWS = "ข่าวเทคโนโลยีล่าสุดวันนี้มีอะไรบ้าง"


class MemoryAndSearch(app.Base):
    def prepared(self, allow=True):
        window = self.ready()
        self.searched = []

        async def run(research, prompt, *args, **kwargs):
            self.searched.append(prompt)
            return (SOURCE,)

        patcher = patch.object(Research, "run", run)
        patcher.start()
        self.addCleanup(patcher.stop)
        self.store.set_preference("web_consent", "1")
        self.store.set_preference("web_mode", "auto")
        web = self.paired(window)
        (device,) = window.phone.pairing.devices()
        if allow:
            window.phone.pairing.allow(device.id, True)
        return window, web

    def text(self, web, words):
        _, events = self.say(web, words)
        return "".join(e.get("delta", "") for e in events)

    def test_an_allowed_phone_gets_answers_that_know_the_memories(self):
        _, web = self.prepared()
        self.text(web, "ฉันชอบดื่มอะไร")
        self.assertIn("กาแฟดำ", self.asked[-1][1])

    def test_it_can_remember_and_recall(self):
        window, web = self.prepared()
        self.assertIn("แมว", self.text(web, "จำไว้ว่า ฉันเลี้ยงแมวชื่อส้ม"))
        self.assertTrue(any("ส้ม" in m.text for m in self.store.memory_items()))
        self.assertIn("ส้ม", self.text(web, "จำอะไรเกี่ยวกับฉันได้บ้าง"))
        self.assertEqual(self.asked, [])

    def test_an_allowed_phone_searches_the_web_and_the_sources_are_kept(self):
        _, web = self.prepared()
        self.text(web, NEWS)
        self.assertEqual(self.searched, [NEWS])
        (chat,) = self.store.conversations()
        self.assertEqual(self.store.messages(chat.id)[-1].sources[0][1], SOURCE.url)

    def test_without_the_pc_consent_there_is_no_search(self):
        _, web = self.prepared()
        self.store.set_preference("web_consent", "0")
        self.text(web, NEWS)
        self.assertEqual(self.searched, [])

    def test_a_phone_that_is_not_allowed_has_neither(self):
        window, web = self.prepared(allow=False)
        self.text(web, NEWS)
        self.assertEqual(self.searched, [])
        self.assertNotIn("กาแฟ", self.asked[-1][1])
        self.assertEqual(self.text(web, "จำไว้ว่า ฉันชื่อเอก"), window.t("phone_not_allowed"))
        self.assertEqual(len(self.store.memory_items()), 1)

    def test_the_phone_is_told_what_it_may_use(self):
        _, web = self.prepared()
        self.assertTrue(self.call(lambda: web.get("/api/state")).json()["tools"])


class WebApp(app.Base):
    def test_the_page_can_be_added_to_the_home_screen(self):
        window = self.ready()
        web = self.switch_on(window)
        manifest = self.call(lambda: web.get("/manifest.webmanifest"))
        self.assertEqual(manifest.status_code, 200)
        data = json.loads(manifest.text)
        self.assertEqual((data["display"], data["start_url"]), ("standalone", "/"))
        for icon in data["icons"]:
            picture = self.call(lambda icon=icon: web.get(icon["src"]))
            self.assertEqual(picture.headers["content-type"], "image/png")
            self.assertEqual(picture.content[:4], b"\x89PNG")
        page = self.call(lambda: web.get("/"))
        self.assertIn('rel="manifest"', page.text)
        self.assertIn("apple-touch-icon", page.text)
        self.assertIn("manifest-src 'self'", page.headers["content-security-policy"])
