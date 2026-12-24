"""Freefall action timing and early frame rejection."""

import unittest
from unittest.mock import AsyncMock, patch

from PIL import Image

from fairy import desktop_control, live_stream
from fairy.freefall.session import Session
from tools.control_timing import summarize


class TimingLogTests(unittest.IsolatedAsyncioTestCase):
    async def test_log_has_timing_without_input_text(self):
        session = Session.__new__(Session)
        session._call = AsyncMock()
        with self.assertLogs(desktop_control.LOG, "INFO") as logs:
            await session.call("Type", text="private test")
        self.assertNotIn("private test", str(logs.output))
        self.assertEqual(len(summarize(logs.output)[0]["freefall"]), 1)

    def test_unchanged_frame_skips_jpeg_encoding_until_forced(self):
        frame = Image.new("RGB", (320, 180))
        stream = live_stream.ScreenChangeStreamer(grabber=lambda: frame)
        with patch.object(live_stream, "encode_jpeg", return_value=b"jpeg") as encode:
            self.assertIsNotNone(stream.poll(now=0))
            self.assertIsNone(stream.poll(now=1))
            self.assertIsNotNone(stream.poll(now=2, force=True))
            self.assertEqual(encode.call_count, 2)
