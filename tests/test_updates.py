import asyncio
import hashlib
import unittest

import httpx

from fairy import updates

GOOD = updates.DOWNLOADS + "v0.3.0/FairyAI-Setup-0.3.0.exe"


def release(tag="v0.3.0", url=GOOD, digest="sha256:" + "a" * 64):
    return {"tag_name": tag, "assets": [{"browser_download_url": url, "digest": digest}]}


class UpdateTests(unittest.TestCase):
    def test_only_a_newer_release_with_a_listed_checksum_from_our_repository_counts(self):
        self.assertEqual(updates.newer(release(), "0.2.0").version, "0.3.0")
        self.assertIsNotNone(updates.newer(release("v0.10.0"), "0.9.9"))
        for bad in (
            release("v0.2.0"),
            release("v0.1.9"),
            release("nightly"),
            release(url="https://evil.example/FairyAI-Setup.exe"),
            release(url=GOOD[:-4] + ".zip"),
            release(digest="None"),
            {"tag_name": "v9.0.0"},
        ):
            self.assertIsNone(updates.newer(bad, "0.2.0"), bad)

    def test_no_release_yet_is_not_an_error_and_a_wrong_file_is_refused(self):
        none = httpx.MockTransport(lambda request: httpx.Response(404))
        self.assertIsNone(asyncio.run(updates.check(none)))
        body = b"installer"
        send = httpx.MockTransport(lambda request: httpx.Response(200, content=body))
        right = updates.Update("0.3.0", GOOD, hashlib.sha256(body).hexdigest())
        saved = asyncio.run(updates.download(right, send))
        self.assertEqual(saved.read_bytes(), body)
        saved.unlink()
        with self.assertRaises(ValueError):
            asyncio.run(updates.download(updates.Update("0.3.0", GOOD, "0" * 64), send))


if __name__ == "__main__":
    unittest.main()
