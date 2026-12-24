import asyncio
import base64
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx

from fairy import imagegen as ig

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 40
JPG = b"\xff\xd8\xff" + b"0" * 40


def run(coroutine):
    return asyncio.run(coroutine)


def b64(data):
    return base64.b64encode(data).decode()


def backend(cls, handler, **options):
    return cls("http://127.0.0.1:7860", transport=httpx.MockTransport(handler), **options)


class RequestTests(unittest.TestCase):
    def test_sizes_snap_to_64_and_stay_in_range_and_empty_or_long_prompts_are_refused(self):
        r = ig.ImageRequest("a cat", width=100, height=5000).checked()
        self.assertEqual((r.width, r.height), (256, 2048))
        self.assertEqual(ig.ImageRequest("x", width=1000, height=700).checked().width, 1024)
        for bad, code in (("   ", "empty"), ("x" * 2001, "long")):
            with self.assertRaises(ig.ImageError) as caught:
                ig.ImageRequest(bad).checked()
            self.assertEqual(caught.exception.code, code)

    def test_only_real_pictures_pass(self):
        self.assertEqual(ig.check_picture(PNG).kind, "png")
        self.assertEqual(ig.check_picture(JPG).kind, "jpg")
        for bad in (b"", b"<html>error</html>", b"RIFF1234AVI ", b"x" * (ig.MAX_BYTES + 1), "text"):
            with self.assertRaises(ig.ImageError):
                ig.check_picture(bad)

    def test_endpoints_must_be_plain_http_addresses(self):
        for bad in ("", "ftp://x", "http://u:p@host", "javascript:1", "http://api.openai.com/v1"):
            with self.assertRaises(ig.ImageError):
                ig.base(bad)
        self.assertEqual(ig.base("http://127.0.0.1:8188/"), "http://127.0.0.1:8188")
        self.assertEqual(ig.base("https://api.openai.com/v1/"), "https://api.openai.com/v1")
        self.assertTrue(ig.is_local("http://127.0.0.1:8188"))
        self.assertFalse(ig.is_local("https://api.openai.com/v1"))

    def test_client_ignores_environment_proxies(self):
        b = ig.OpenAIImages("https://api.openai.com/v1", model="gpt-image-1", key="sk-test")
        client = b.client()
        self.assertFalse(client._trust_env)
        run(client.aclose())


class OpenAITests(unittest.TestCase):
    def test_sends_the_key_model_and_size_and_reads_the_picture(self):
        seen = {}

        def handler(request):
            seen["url"], seen["auth"], seen["body"] = str(request.url), request.headers["authorization"], json.loads(request.content)
            return httpx.Response(200, json={"data": [{"b64_json": b64(PNG)}]})

        b = ig.OpenAIImages("https://api.openai.com/v1", model="gpt-image-1", key="sk-test", transport=httpx.MockTransport(handler))
        picture = run(b.generate(ig.ImageRequest("a red fox", width=1024, height=768)))
        self.assertEqual(picture.data, PNG)
        self.assertEqual(seen["url"], "https://api.openai.com/v1/images/generations")
        self.assertEqual(seen["auth"], "Bearer sk-test")
        self.assertEqual((seen["body"]["model"], seen["body"]["size"]), ("gpt-image-1", "1024x768"))
        self.assertNotIn("response_format", seen["body"])

    def test_old_dalle_models_ask_for_base64(self):
        body = {}
        b = backend(ig.OpenAIImages, lambda r: (body.update(json.loads(r.content)), httpx.Response(200, json={"data": [{"b64_json": b64(PNG)}]}))[1], model="dall-e-3")
        run(b.generate(ig.ImageRequest("x")))
        self.assertEqual(body["response_format"], "b64_json")

    def test_errors_become_plain_codes_without_the_server_text(self):
        for status, code in ((401, "key"), (429, "busy"), (500, "failed")):
            b = backend(ig.OpenAIImages, lambda r, s=status: httpx.Response(s, text="secret server text"))
            with self.assertRaises(ig.ImageError) as caught:
                run(b.generate(ig.ImageRequest("x")))
            self.assertEqual(caught.exception.code, code)
            self.assertNotIn("secret", str(caught.exception.detail))

    def test_an_answer_that_is_not_a_picture_or_not_json_fails_cleanly(self):
        for reply in (httpx.Response(200, json={"data": [{"b64_json": b64(b"not a picture")}]}), httpx.Response(200, text="<html>"),
                      httpx.Response(200, json={"data": []}), httpx.Response(200, json={"data": [{"url": "http://x"}]})):
            b = backend(ig.OpenAIImages, lambda r, x=reply: x)
            with self.assertRaises(ig.ImageError):
                run(b.generate(ig.ImageRequest("x")))

    def test_a_dead_server_is_a_failure_not_a_crash(self):
        def handler(request):
            raise httpx.ConnectError("refused")

        with self.assertRaises(ig.ImageError) as caught:
            run(backend(ig.OpenAIImages, handler).generate(ig.ImageRequest("x")))
        self.assertEqual(caught.exception.code, "failed")


class A1111Tests(unittest.TestCase):
    def test_posts_txt2img_and_reports_the_seed(self):
        body = {}

        def handler(request):
            body.update(json.loads(request.content))
            self.assertTrue(str(request.url).endswith("/sdapi/v1/txt2img"))
            return httpx.Response(200, json={"images": [b64(JPG)], "info": json.dumps({"seed": 1234})})

        b = backend(ig.A1111, handler, model="sdxl.safetensors")
        picture = run(b.generate(ig.ImageRequest("a cat", negative="blurry", seed=None)))
        self.assertEqual((picture.kind, picture.seed), ("jpg", 1234))
        self.assertEqual((body["negative_prompt"], body["seed"], body["override_settings"]["sd_model_checkpoint"]), ("blurry", -1, "sdxl.safetensors"))


class ComfyTests(unittest.TestCase):
    def comfy(self, ready_after=1, **options):
        calls = {"history": 0, "interrupt": 0, "graph": None}

        def handler(request):
            path = request.url.path
            if path == "/prompt":
                calls["graph"] = json.loads(request.content)["prompt"]
                return httpx.Response(200, json={"prompt_id": "p1"})
            if path == "/history/p1":
                calls["history"] += 1
                done = calls["history"] > ready_after
                return httpx.Response(200, json={"p1": {"outputs": {"9": {"images": [{"filename": "f.png", "subfolder": "", "type": "output"}]}}}} if done else {})
            if path == "/view":
                self.assertEqual(request.url.params["filename"], "f.png")
                return httpx.Response(200, content=PNG)
            if path == "/interrupt":
                calls["interrupt"] += 1
                return httpx.Response(200)
            return httpx.Response(404)

        return backend(ig.ComfyUI, handler, **options), calls

    def test_queues_the_graph_waits_for_the_history_and_fetches_the_file(self):
        b, calls = self.comfy(ready_after=2, model="sd.safetensors")
        with patch.object(ig, "POLL", 0.01):
            picture = run(b.generate(ig.ImageRequest("a cat", seed=7)))
        self.assertEqual((picture.data, picture.seed), (PNG, 7))
        self.assertEqual(calls["graph"]["4"]["inputs"]["ckpt_name"], "sd.safetensors")
        self.assertEqual(calls["graph"]["6"]["inputs"]["text"], "a cat")
        self.assertEqual(calls["graph"]["3"]["inputs"]["seed"], 7)
        self.assertGreaterEqual(calls["history"], 3)

    def test_a_missing_checkpoint_name_is_asked_for_before_anything_is_sent(self):
        b, calls = self.comfy()
        with self.assertRaises(ig.ImageError) as caught:
            run(b.generate(ig.ImageRequest("x")))
        self.assertEqual(caught.exception.code, "model")
        self.assertIsNone(calls["graph"])

    def test_stopping_interrupts_the_job_on_the_server(self):
        b, calls = self.comfy(ready_after=10**6, model="m")

        async def job():
            task = asyncio.create_task(b.generate(ig.ImageRequest("x")))
            await asyncio.sleep(0.3)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task

        with patch.object(ig, "POLL", 0.02):
            run(job())
        self.assertEqual(calls["interrupt"], 1)

    def test_stopping_still_cancels_even_if_interrupt_fails(self):
        def handler(request):
            if request.url.path == "/prompt":
                return httpx.Response(200, json={"prompt_id": "p1"})
            if request.url.path == "/interrupt":
                raise httpx.ConnectError("down")
            return httpx.Response(200, json={})

        b = backend(ig.ComfyUI, handler, model="m")

        async def job():
            task = asyncio.create_task(b.generate(ig.ImageRequest("x")))
            await asyncio.sleep(0.1)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task

        with patch.object(ig, "POLL", 0.02):
            run(job())

    def test_a_job_that_takes_too_long_gives_up(self):
        b, _ = self.comfy(ready_after=10**6, model="m")
        with patch.object(ig, "SECONDS", 0.2), patch.object(ig, "POLL", 0.02), self.assertRaises(ig.ImageError) as caught:
            run(b.generate(ig.ImageRequest("x")))
        self.assertEqual(caught.exception.code, "slow")


class GalleryAndWordsTests(unittest.TestCase):
    def test_a_picture_is_saved_with_the_right_extension(self):
        with tempfile.TemporaryDirectory() as folder:
            path = ig.save(ig.check_picture(JPG), Path(folder), now=lambda: 0)
            self.assertEqual((path.suffix, path.read_bytes()), (".jpg", JPG))

    def test_asking_for_a_picture_is_recognised_in_thai_and_english_but_chat_is_not(self):
        cases = {
            "วาดรูปแมวใส่หมวก": "แมวใส่หมวก",
            "ช่วยวาดภาพวิวภูเขายามเช้า": "วิวภูเขายามเช้า",
            "สร้างรูปของมังกรสีฟ้า": "มังกรสีฟ้า",
            "generate an image of a fox in snow": "a fox in snow",
            "Draw me a picture of the sea": "the sea",
        }
        for text, goal in cases.items():
            self.assertEqual(ig.image_goal(text), goal, text)
        for text in ("รูปนี้คืออะไร", "วาดยังไงดี", "สร้างแอปให้หน่อย", "draw the line", ""):
            self.assertIsNone(ig.image_goal(text), text)


class Model:
    def __init__(self, *chunks, fail=False):
        self.chunks, self.fail = chunks, fail

    async def stream(self, messages, *, system=None):
        if self.fail:
            raise RuntimeError("down")
        for chunk in self.chunks:
            yield chunk


class RefineTests(unittest.TestCase):
    def test_the_models_prompt_is_used_when_it_is_sensible(self):
        text = run(ig.refine(Model('"A cat wearing', ' a small hat, studio light"'), "แมวใส่หมวก"))
        self.assertEqual(text, "A cat wearing a small hat, studio light")

    def test_a_failing_empty_or_silly_model_falls_back_to_the_users_words(self):
        for model in (Model(fail=True), Model(""), Model("ok"), Model("x" * 3000)):
            self.assertEqual(run(ig.refine(model, "แมวใส่หมวก")), "แมวใส่หมวก")


if __name__ == "__main__":
    unittest.main()
