"""The optional online voice: what is sent, and that the voice on this PC takes over when it fails."""

import io
import unittest
import wave
from types import SimpleNamespace
from unittest.mock import patch

from PySide6.QtWidgets import QPushButton

from fairy import online_voice, voice_audio
from fairy.voice_ui import VoiceOptions
from tests import test_phone_app as app


def wav(samples: int = 240) -> bytes:
    out = io.BytesIO()
    with wave.open(out, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(24000)
        file.writeframes(b"\x00\x10" * samples)
    return out.getvalue()


class Sending(unittest.TestCase):
    def test_the_words_go_escaped_to_the_region_and_sound_comes_back(self):
        sent = {}

        def post(url, **options):
            sent.update(options, url=url)
            return SimpleNamespace(content=wav(), raise_for_status=lambda: None)

        samples, rate = online_voice.audio("a < b & 'c'", 1.2, "southeastasia", "key", post)
        self.assertEqual((len(samples), rate), (240, 24000))
        self.assertEqual(sent["url"], "https://southeastasia.tts.speech.microsoft.com/cognitiveservices/v1")
        self.assertIn(b"a &lt; b &amp;", sent["content"])
        self.assertIn(b"rate='+20%'", sent["content"])

    def test_a_region_that_would_change_the_host_is_refused(self):
        for region in ("evil.com/x?", "a b", "", "user@host"):
            with self.subTest(region), self.assertRaises(ValueError):
                online_voice.audio("hi", 1.0, region, "key", post=self.fail)

    def test_pieces_keep_every_word_and_leave_code_and_links_out(self):
        text = "สวัสดี **มาสเตอร์** https://example.com ```secret```\n" + "ก" * 900 + " จบ"
        chunks = online_voice.pieces(text)
        self.assertTrue(all(len(chunk) <= online_voice.PIECE for chunk in chunks))
        joined = "".join(chunks).replace(" ", "")
        self.assertIn("มาสเตอร์", joined)
        self.assertEqual(joined.count("ก"), 900)
        for gone in ("example", "secret", "**"):
            self.assertNotIn(gone, joined)

    def test_a_failure_is_said_by_the_voice_on_this_pc_from_that_piece_on(self):
        calls, local = [], []

        def online(chunk, *rest):
            calls.append(chunk)
            if len(calls) == 2:
                raise OSError("no network")
            return [0.0], 24000

        def on_pc(text, style, speed, clear):
            local.append(text)
            yield [0.0], 22050, 0

        failed = []
        with (
            patch.object(online_voice, "audio", online),
            patch.object(voice_audio, "local_audio", on_pc),
            patch.object(voice_audio, "Credentials", lambda: SimpleNamespace(read=lambda slot: "key")),
            patch.object(online_voice, "PIECE", 5),
        ):
            said = list(voice_audio.spoken_audio("หนึ่ง สอง สาม", "natural", 1.0, "eastus", failed))
        self.assertEqual((len(said), failed, local), (2, [True], ["สอง สาม"]))


class InTheSettings(app.Base):
    def options(self):
        window = self.ready()
        dialog = VoiceOptions(window.voice)
        self.addCleanup(dialog.close)
        return window, dialog

    def parts(self, dialog):
        from PySide6.QtWidgets import QLineEdit

        from fairy.widgets import Toggle

        t = self.t
        online = next(b for b in dialog.findChildren(Toggle) if b.accessibleName() == t("voice_online"))
        fields = {f.accessibleName(): f for f in dialog.findChildren(QLineEdit)}
        return online, fields[t("voice_online_region")], fields[t("voice_online_key")]

    def test_it_is_off_until_a_key_is_given_and_the_user_agrees(self):
        window, dialog = self.options()
        self.t = window.t
        slot = online_voice.key_slot("southeastasia")
        self.addCleanup(window.credentials.delete, slot)
        self.assertNotIn("online", window.voice.speech("สวัสดี"))
        online, region, secret = self.parts(dialog)
        online.setChecked(True)
        region.setText("SouthEastAsia")
        apply = next(
            b for b in dialog.findChildren(QPushButton) if b.text() == window.t("voice_apply")
        )
        apply.click()  # No key yet
        self.assertNotEqual(self.store.preference("voice_online"), "1")
        secret.setText("k" * 32)
        with patch.object(window, "confirm", return_value=False):
            apply.click()
        self.assertNotEqual(self.store.preference("voice_online"), "1")
        with patch.object(window, "confirm", return_value=True):
            apply.click()
        self.assertEqual(window.voice.speech("สวัสดี")["online"], "southeastasia")
        self.assertEqual(window.credentials.read(slot), "k" * 32)


if __name__ == "__main__":
    unittest.main()
