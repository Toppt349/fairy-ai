import unittest
from datetime import datetime, timedelta

from fairy import schedule
from fairy.schedule import Job, JobRow

NOW = datetime(2026, 12, 6, 10, 0)  # a Sunday


class Request(unittest.TestCase):
    def test_reminders_in_thai_and_english(self):
        cases = [
            ("เตือนฉันทุกเช้า 8 โมง ให้กินยา", Job("remind", "กินยา", 8, 0)),
            ("เตือน ทุกวัน 20:30 ให้ปิดไฟ", Job("remind", "ปิดไฟ", 20, 30)),
            ("remind me every day at 7:15 to stretch", Job("remind", "stretch", 7, 15)),
            ("เตือนฉันทุกวันจันทร์ 9 โมง ประชุม", Job("remind", "ประชุม", 9, 0, weekday=0)),
            (
                "remind me every friday 17:00 to send the report",
                Job("remind", "send the report", 17, 0, weekday=4),
            ),
            ("เตือนทุกเย็น 2 ทุ่ม ให้เข้านอน", Job("remind", "เข้านอน", 20, 0)),
            ("เตือนทุกวัน บ่าย 3 โมง ดื่มน้ำ", Job("remind", "ดื่มน้ำ", 15, 0)),
            ("เตือนทุกวัน ตี 5 ออกกำลังกาย", Job("remind", "ออกกำลังกาย", 5, 0)),
        ]
        for text, want in cases:
            self.assertEqual(schedule.request(text, NOW), want, text)

    def test_one_time_reminders(self):
        job = schedule.request("เตือนฉันใน 10 นาที ให้ปิดเตา", NOW)
        self.assertEqual((job.once_at, job.text), (datetime(2026, 12, 6, 10, 10), "ปิดเตา"))
        job = schedule.request("remind me in 2 hours to call mom", NOW)
        self.assertEqual(job.once_at, datetime(2026, 12, 6, 12, 0))
        job = schedule.request("เตือนพรุ่งนี้ 9 โมง ประชุม", NOW)
        self.assertEqual(job.once_at, datetime(2026, 12, 7, 9, 0))

    def test_thai_times_as_people_say_them(self):
        for said, when in (
            ("พรุ่งนี้ 9 โมงครึ่ง", (7, 9, 30)),
            ("พรุ่งนี้ 2 ทุ่มครึ่ง", (7, 20, 30)),
            ("พรุ่งนี้บ่าย 2", (7, 14, 0)),
            ("พรุ่งนี้บ่ายสองโมงครึ่ง", (7, 14, 30)),
            ("พรุ่งนี้บ่ายโมง", (7, 13, 0)),
            ("พรุ่งนี้เที่ยงคืน", (7, 0, 0)),
            ("พรุ่งนี้เที่ยงครึ่ง", (7, 12, 30)),
            ("พรุ่งนี้ 6 โมงเช้า", (7, 6, 0)),
            ("พรุ่งนี้ตีห้าครึ่ง", (7, 5, 30)),
            ("พรุ่งนี้สิบเอ็ดโมง", (7, 11, 0)),
            ("พรุ่งนี้ 8 โมง 15 นาที", (7, 8, 15)),
            ("5 โมงเย็น", (6, 17, 0)),
            ("วันนี้ 17:00", (6, 17, 0)),
            ("8 โมงเช้า", (7, 8, 0)),  # Past 8 already: tomorrow
            ("อีกครึ่งชั่วโมง", (6, 10, 30)),
            ("อีกสิบนาที", (6, 10, 10)),
            ("อีก 1 ชั่วโมงครึ่ง", (6, 11, 30)),
        ):
            job = schedule.request(f"เตือนฉัน{said} ให้กินยา", NOW)
            self.assertIsNotNone(job, said)
            self.assertEqual((job.once_at.day, job.once_at.hour, job.once_at.minute), when, said)
            self.assertEqual(job.text, "กินยา", said)
        daily = schedule.request("เตือนฉันทุกเที่ยงคืน ให้นอน", NOW)
        self.assertEqual((daily.hour, daily.once_at), (0, None))

    def test_a_date_whose_hour_is_over_is_next_years_and_a_past_year_stays_past(self):
        now = datetime(2026, 12, 27, 14, 0)  # a Sunday
        for said, when in (
            ("27 ธันวาคม 9 โมงเช้า", datetime(2027, 12, 27, 9, 0)),
            ("27 ธันวาคม 20:00", datetime(2026, 12, 27, 20, 0)),
            ("5 มกราคม 9 โมงเช้า", datetime(2027, 1, 5, 9, 0)),
            ("วันอาทิตย์ 9 โมงเช้า", datetime(2027, 1, 3, 9, 0)),
            ("5 มกราคม 2569 9 โมงเช้า", datetime(2026, 1, 5, 9, 0)),
        ):
            self.assertEqual(schedule.request(f"เตือนฉัน {said} ให้จ่ายค่าไฟ", now).once_at, when, said)
        leap = datetime(2028, 2, 29, 14, 0)  # Next year has no such day
        self.assertIsNone(schedule.request("เตือนฉัน 29 กุมภาพันธ์ 9 โมงเช้า ให้จ่ายค่าไฟ", leap))
        job = Job("remind", "x", 9, 0, once_at=datetime(2027, 12, 27, 9, 0))
        self.assertEqual(schedule.describe(job, now), "27/12/2027 09:00")
        self.assertEqual(schedule.describe(job, datetime(2027, 1, 1)), "27/12 09:00")

    def test_a_scheduled_question_needs_its_own_word(self):
        job = schedule.request("ตั้งเวลา ทุกเช้า 8 โมง สรุปข่าวให้", NOW)
        self.assertEqual((job.kind, job.text, job.hour), ("ask", "สรุปข่าวให้", 8))

    def test_ordinary_sentences_are_not_jobs(self):
        for text in (
            "ทุกวันฉันกินข้าวเช้า",
            "เตือนความจำฉันหน่อยว่าฉันชอบอะไร",
            "remind me",
            "เตือนฉันนะ",
            "สวัสดี",
            "ตั้งเวลา",
        ):
            self.assertIsNone(schedule.request(text, NOW), text)


class Running(unittest.TestCase):
    def row(self, job, created=NOW - timedelta(days=1), last=None, enabled=True):
        return JobRow(1, job, created, last, enabled)

    def test_next_run_across_midnight_weekday_and_once(self):
        daily = Job("remind", "x", 8, 0)
        self.assertEqual(
            schedule.next_run(daily, datetime(2026, 12, 6, 23, 59)), datetime(2026, 12, 7, 8, 0)
        )
        self.assertEqual(
            schedule.next_run(daily, datetime(2026, 12, 31, 9, 0)), datetime(2027, 1, 1, 8, 0)
        )
        monday = Job("remind", "x", 9, 0, weekday=0)
        self.assertEqual(schedule.next_run(monday, NOW), datetime(2026, 12, 7, 9, 0))
        once = Job("remind", "x", once_at=datetime(2026, 12, 6, 11, 0))
        self.assertEqual(schedule.next_run(once, NOW), datetime(2026, 12, 6, 11, 0))
        self.assertIsNone(schedule.next_run(once, datetime(2026, 12, 6, 11, 0)))

    def test_a_job_due_after_a_long_sleep_is_due_once(self):
        row = self.row(
            Job("remind", "x", 8, 0), created=NOW - timedelta(days=3), last=NOW - timedelta(days=3)
        )
        self.assertEqual(schedule.due([row], NOW), [row])
        ran = self.row(
            row.job, created=row.created, last=NOW
        )  # Marked as run now: nothing more until tomorrow 08:00
        self.assertEqual(schedule.due([ran], NOW + timedelta(hours=20)), [])
        self.assertEqual(schedule.due([ran], NOW + timedelta(days=1)), [ran])

    def test_not_yet_due_disabled_and_finished_once_jobs_do_not_run(self):
        later = self.row(Job("remind", "x", 23, 0), created=NOW)
        self.assertEqual(schedule.due([later], NOW), [])
        off = self.row(Job("remind", "x", 8, 0), enabled=False)
        self.assertEqual(schedule.due([off], NOW), [])
        once = Job("remind", "x", once_at=NOW - timedelta(minutes=5))
        fresh = self.row(once, created=NOW - timedelta(hours=1))
        self.assertEqual(schedule.due([fresh], NOW), [fresh])
        done = self.row(once, created=fresh.created, last=NOW)
        self.assertEqual(schedule.due([done], NOW + timedelta(days=2)), [])

    def test_describe(self):
        self.assertEqual(schedule.describe(Job("remind", "x", 8, 5), NOW), "ทุกวัน 08:05")
        self.assertEqual(schedule.describe(Job("remind", "x", 9, 0, weekday=0), NOW), "ทุกวันจันทร์ 09:00")


class Stored(unittest.TestCase):
    def test_jobs_survive_a_restart_and_a_finished_once_job_is_switched_off(self):
        import tempfile
        from pathlib import Path

        from fairy.storage import Storage

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "f.sqlite3"
            store = Storage(path)
            daily = store.add_job(Job("remind", "กินยา", 8, 0), NOW)
            once = store.add_job(
                Job("remind", "ปิดเตา", 10, 10, once_at=NOW + timedelta(minutes=10)), NOW
            )
            store.mark_job_run(once, NOW, finished=True)
            store.mark_job_run(daily, NOW)
            store.close()
            store = Storage(path)
            rows = {row.id: row for row in store.jobs()}
            self.assertEqual(rows[daily].job, Job("remind", "กินยา", 8, 0))
            self.assertEqual(rows[daily].last_run, NOW)
            self.assertFalse(rows[once].enabled)
            self.assertEqual(rows[once].job.once_at, NOW + timedelta(minutes=10))
            store.delete_job(daily)
            self.assertEqual([row.id for row in store.jobs()], [once])
            store.close()


class Manage(unittest.TestCase):
    def test_list_and_clear_need_the_whole_sentence(self):
        for text in ("ดูเตือนทั้งหมด", "แสดงรายการงานตั้งเวลา", "list my reminders"):
            self.assertEqual(schedule.manage(text), "list", text)
        for text in ("ลบเตือนทั้งหมด", "ยกเลิกงานตั้งเวลาทั้งหมด", "clear all reminders"):
            self.assertEqual(schedule.manage(text), "clear", text)
        for text in ("ลบเตือนที่ 2", "ดูเตือนความจำของฉัน", "สวัสดี", "delete all my files"):
            self.assertIsNone(schedule.manage(text), text)

    def test_unattended_routes(self):
        self.assertTrue(schedule.allowed_when_unattended("chat"))
        self.assertTrue(schedule.allowed_when_unattended("research"))
        for kind in (
            "desktop",
            "coding",
            "camera",
            "deck",
            "memory",
            "teach",
            "translate",
            "screen_look",
            "new-route",
        ):
            self.assertFalse(schedule.allowed_when_unattended(kind), kind)


if __name__ == "__main__":
    unittest.main()
