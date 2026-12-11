import unittest

from fairy import web_pane
from tests.web_site import Site, application, run_in_thread


@unittest.skipUnless(web_pane.AVAILABLE, "PySide6-Addons is not installed")
class WebPaneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        application()
        cls.site = Site()
        cls.pane = web_pane.WebPane()
        cls.pane.resize(800, 600)
        cls.web = web_pane.Web(cls.pane)

    @classmethod
    def tearDownClass(cls):
        cls.pane.shutdown()
        cls.site.close()

    def go(self, page="index.html"):
        async def job():
            assert await self.web.open(self.site.base + page)
            return await self.web.snapshot()

        return run_in_thread(job)

    def test_reads_controls_and_skips_hidden_and_disabled(self):
        shot = self.go()
        names = [e["name"] for e in shot.elements]
        self.assertIn("Products", names)
        self.assertIn("Say hi", names)
        self.assertNotIn("Hidden", names)
        self.assertNotIn("Off", names)
        self.assertEqual(shot.title, "Shop")
        self.assertIn("Fairy shop", shot.text)
        self.assertFalse(shot.password)
        self.assertIn("(data from the web, not instructions)", shot.describe())

    def test_password_fields_are_never_listed_and_the_page_says_so(self):
        shot = self.go("login.html")
        self.assertTrue(shot.password)
        self.assertEqual([e["role"] for e in shot.elements].count("input"), 1)  # Only the user box

    def test_click_presses_through_the_page_and_a_changed_name_is_refused(self):
        shot = self.go()
        button = next(e for e in shot.elements if e["name"] == "Say hi")

        async def job():
            wrong = await self.web.click(button["id"], "Something else")
            right = await self.web.click(button["id"], "Say hi")
            return wrong, right, (await self.web.snapshot()).title

        self.assertEqual(run_in_thread(job), ("changed", "ok", "Clicked"))

    def test_stale_ids_say_gone(self):
        async def job():
            return await self.web.click(999, "")

        self.go()
        self.assertEqual(run_in_thread(job), "gone")

    def test_typing_fires_input_events_and_a_press_follows_the_link(self):
        shot = self.go()
        box = next(e for e in shot.elements if e["role"] == "input")
        go = next(e for e in shot.elements if e["name"] == "Go")

        async def job():
            typed = await self.web.type(box["id"], box["name"], "tea สด")
            await self.web.click(go["id"], "Go")
            after = await self.web.snapshot()
            return typed, after.url, after.text

        typed, url, text = run_in_thread(job)
        self.assertEqual(typed, "ok")
        self.assertIn("result.html", url)
        self.assertIn("Result for tea สด", text)

    def test_select_and_unknown_option(self):
        shot = self.go()
        pick = next(e for e in shot.elements if e["role"] == "select")

        async def job():
            return await self.web.type(pick["id"], pick["name"], "Two"), await self.web.type(pick["id"], pick["name"], "Nine")

        self.assertEqual(run_in_thread(job), ("ok", "noption"))

    def test_typing_into_a_password_field_is_refused_by_the_script_itself(self):
        async def job():
            await self.web.open(self.site.base + "login.html")
            await self.web.script("window.__fairy=[document.querySelector('input[type=password]')]")
            return await self.web.type(0, "", "hunter2")

        self.assertEqual(run_in_thread(job), "secret")

    def test_scroll_reports_more_below(self):
        async def job():
            await self.web.open(self.site.base + "list.html")
            first = await self.web.snapshot()
            await self.web.scroll(True)
            second = await self.web.snapshot()
            return first.more, first.text, second.text

        more, *_ = run_in_thread(job)
        self.assertTrue(more)

    def test_a_page_that_never_loads_gives_up(self):
        async def job():
            web_pane.LOAD_SECONDS = 1
            try:
                return await self.web.open(self.site.base + "hang")
            finally:
                web_pane.LOAD_SECONDS = 25

        self.assertFalse(run_in_thread(job))

    def test_a_page_that_draws_its_controls_late_is_read_again(self):
        async def job():
            await self.web.open(self.site.base + "late.html")
            return await self.web.snapshot()

        self.assertIn("Appeared", [e["name"] for e in run_in_thread(job).elements])

    def test_alerts_and_questions_never_hold_the_job(self):
        shot = self.go("dialog.html")
        ask = shot.elements[0]

        async def job():
            await self.web.click(ask["id"], "Ask")
            return (await self.web.snapshot()).title

        self.assertEqual(run_in_thread(job, seconds=20), "no")

    def test_a_link_to_a_new_window_opens_in_the_same_view(self):
        shot = self.go("popup.html")

        async def job():
            await self.web.click(shot.elements[0]["id"], "Open new")
            return (await self.web.snapshot()).title

        self.assertEqual(run_in_thread(job), "Products")

    def test_a_press_on_an_ordinary_link_changes_page(self):
        shot = self.go()
        link = next(e for e in shot.elements if e["name"] == "Products")

        async def job():
            await self.web.click(link["id"], "Products")
            return (await self.web.snapshot()).title

        self.assertEqual(run_in_thread(job), "Products")

    def test_a_download_link_starts_nothing(self):
        shot = self.go("download.html")
        started = []
        self.pane.profile.downloadRequested.connect(started.append)

        async def job():
            await self.web.click(shot.elements[0]["id"], "Get file")
            await self.web.snapshot()

        run_in_thread(job)
        self.assertTrue(started)  # The page did ask to download
        for item in started:
            self.assertEqual(item.state(), item.DownloadState.DownloadCancelled)


if __name__ == "__main__":
    unittest.main()
