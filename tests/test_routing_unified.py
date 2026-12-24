import asyncio
import unittest

from fairy.core import Failure, FairyError, Message
from fairy.routing import (
    KINDS,
    Context,
    Route,
    available_tools,
    classify_intent,
    intent_prompt,
    parse_intent,
    route,
)


def where(text, **state):
    return route(text, Context(apps=(), **state))


class FakeProvider:
    def __init__(self, chunks=(), error=None):
        self.chunks = list(chunks)
        self.error = error
        self.calls = []
        self.yielded = 0
        self.closed = False

    async def stream(self, messages, *, system=""):
        self.calls.append((messages, system))
        try:
            if self.error is not None:
                raise self.error
            for chunk in self.chunks:
                self.yielded += 1
                yield chunk
        finally:
            self.closed = True


class UnifiedRoutingTests(unittest.TestCase):
    def test_new_kinds_present_and_explained_in_thai(self):
        expected = {
            "briefing": "สรุปประจำวัน",
            "image": "วาดรูปด้วย AI",
            "browse": "เบราว์เซอร์ของ Fairy",
            "mcp": "เครื่องมือ MCP ภายนอก",
        }
        for kind, thai_label in expected.items():
            with self.subTest(kind=kind):
                self.assertIn(kind, KINDS)
                explained = Route(kind, "เหตุผล").explain()
                self.assertIn("ส่งไปที่:", explained)
                self.assertIn(thai_label, explained)

    def test_context_backward_compatible_defaults(self):
        ctx = Context()
        self.assertFalse(ctx.image_on)
        self.assertFalse(ctx.browser_on)
        self.assertEqual(ctx.mcp_servers, ())

    def test_briefing_routing(self):
        for text in ("สรุปวันนี้", "สรุปประจำวันหน่อย", "daily briefing"):
            with self.subTest(text=text):
                res = where(text)
                self.assertEqual((res.kind, res.detail), ("briefing", ""))
                self.assertIn("สรุปประจำวัน", res.explain())

    def test_image_routing_and_disabled_gating(self):
        prompt = "วาดรูปแมวใส่หมวก"
        off = where(prompt, image_on=False)
        self.assertNotEqual(off.kind, "image")

        on = where(prompt, image_on=True)
        self.assertEqual(on.kind, "image")
        self.assertEqual(on.detail, "แมวใส่หมวก")
        self.assertIn("วาดรูปด้วย AI", on.explain())

    def test_browse_routing_and_disabled_gating(self):
        prompt = "ใช้เบราว์เซอร์ของ Fairy เปิด https://www.python.org"
        off = where(prompt, browser_on=False)
        self.assertNotEqual(off.kind, "browse")

        on = where(prompt, browser_on=True)
        self.assertEqual(on.kind, "browse")
        self.assertEqual(on.detail, prompt)
        self.assertIn("เบราว์เซอร์ของ Fairy", on.explain())

    def test_mcp_routing_and_gating(self):
        # Disabled / empty registry never routes to mcp
        self.assertNotEqual(where("ใช้ mcp github ดู issue").kind, "mcp")

        # Enabled server matched via "ใช้ <server>", "mcp <server>", "use <server>", case-insensitively
        servers = ("github", "my-notes")
        for prompt, expected_server in (
            ("ใช้ github ดู issue ล่าสุด", "github"),
            ("ช่วยใช้ mcp github ค้นหา repo", "github"),
            ("mcp GITHUB list issues", "github"),
            ("use my-notes search todo", "my-notes"),
        ):
            with self.subTest(prompt=prompt):
                res = where(prompt, mcp_servers=servers)
                self.assertEqual((res.kind, res.detail), ("mcp", expected_server))
                self.assertIn("เครื่องมือ MCP ภายนอก", res.explain())

        # Unrelated or unenabled server name does not route to mcp
        self.assertNotEqual(where("ใช้ notion ดูหน้า", mcp_servers=servers).kind, "mcp")
        # Mere mention without mcp or action verb does not route to mcp
        self.assertNotEqual(where("github คืออะไร", mcp_servers=servers).kind, "mcp")
        # Word-boundary guard: "git" must not match "github"
        self.assertNotEqual(where("ใช้ github ดู issue", mcp_servers=("git",)).kind, "mcp")

    def test_forced_and_attachments_skip_new_free_word_tools(self):
        for flag in ({"forced": True}, {"attachments": True}):
            self.assertNotEqual(where("สรุปวันนี้", **flag).kind, "briefing")
            self.assertNotEqual(where("วาดรูปแมวใส่หมวก", image_on=True, **flag).kind, "image")
            self.assertNotEqual(
                where("ใช้เบราว์เซอร์ของ Fairy เปิด https://example.com", browser_on=True, **flag).kind,
                "browse",
            )
            self.assertNotEqual(
                where("ใช้ mcp github ดู issue", mcp_servers=("github",), **flag).kind,
                "mcp",
            )


class AvailableToolsAndPromptTests(unittest.TestCase):
    def test_available_tools_default_context(self):
        tools = available_tools(Context())
        self.assertEqual(
            tools,
            ("CHAT", "SEARCH", "CONTROL", "SCREEN_LOOK", "TRANSLATE", "DECK", "BRIEFING"),
        )

    def test_available_tools_minimal_offline_context(self):
        ctx = Context(web_mode="offline", screen_control_on=False, has_model=False)
        self.assertEqual(available_tools(ctx), ("CHAT", "BRIEFING"))

    def test_available_tools_all_enabled(self):
        ctx = Context(image_on=True, browser_on=True, mcp_servers=("github", "fs"))
        tools = available_tools(ctx)
        self.assertIn("IMAGE", tools)
        self.assertIn("BROWSER", tools)
        self.assertIn("MCP", tools)
        self.assertEqual(tools[0], "CHAT")

    def test_available_tools_ignores_blank_mcp_entries(self):
        ctx = Context(mcp_servers=("", "   "))
        self.assertNotIn("MCP", available_tools(ctx))

    def test_intent_prompt_lists_only_enabled_tools_and_includes_recent(self):
        ctx = Context(web_mode="offline", screen_control_on=False, has_model=False)
        system, user = intent_prompt("สวัสดี", ctx)
        self.assertIn("CHAT", system)
        self.assertIn("BRIEFING", system)
        for disabled in ("SEARCH", "CONTROL", "SCREEN_LOOK", "TRANSLATE", "DECK", "IMAGE", "BROWSER", "MCP"):
            self.assertNotIn(disabled, system)
        self.assertIn("สวัสดี", user)
        self.assertNotIn("Recent context:", user)

        ctx_mcp = Context(image_on=True, mcp_servers=("github",))
        system2, user2 = intent_prompt("ดู issue", ctx_mcp, recent="User: เปิด repo")
        self.assertIn("IMAGE", system2)
        self.assertIn("MCP", system2)
        self.assertIn("github", system2)
        self.assertNotIn("BROWSER", system2)
        self.assertIn("Recent context:", user2)
        self.assertIn("เปิด repo", user2)


class ParseIntentTests(unittest.TestCase):
    def test_basic_and_case_insensitive_matching(self):
        allowed = ("CHAT", "SEARCH", "CONTROL", "SCREEN_LOOK", "BRIEFING")
        self.assertEqual(parse_intent("SEARCH", allowed), "SEARCH")
        self.assertEqual(parse_intent("  control. ", allowed), "CONTROL")
        self.assertEqual(parse_intent("Label: **SCREEN_LOOK**", allowed), "SCREEN_LOOK")

    def test_strips_thought_and_think_blocks(self):
        allowed = ("CHAT", "SEARCH", "CONTROL", "BRIEFING")
        reply = "<thought>Could be SEARCH or CONTROL, wait no it is BRIEFING.</thought>\nBRIEFING"
        self.assertEqual(parse_intent(reply, allowed), "BRIEFING")

        reply2 = "<THINK>\nChecking SEARCH first...\n</THINK>  CHAT"
        self.assertEqual(parse_intent(reply2, allowed), "CHAT")

    def test_unclosed_thought_block_defaults_to_chat(self):
        allowed = ("CHAT", "SEARCH", "CONTROL")
        self.assertEqual(parse_intent("<thought>Maybe SEARCH or CONTROL...", allowed), "CHAT")

    def test_disallowed_or_malformed_defaults_to_chat(self):
        allowed = ("CHAT", "BRIEFING")
        self.assertEqual(parse_intent("IMAGE", allowed), "CHAT")
        self.assertEqual(parse_intent("SEARCH", allowed), "CHAT")
        self.assertEqual(parse_intent("", allowed), "CHAT")
        self.assertEqual(parse_intent("??? 12345", allowed), "CHAT")
        self.assertEqual(parse_intent("SEARCH", ()), "CHAT")


class ClassifyIntentTests(unittest.TestCase):
    def test_classify_intent_valid_and_thought_stripping(self):
        ctx = Context(image_on=True)
        provider = FakeProvider(chunks=["<thought>wants art</thought>\n", "IMAGE"])
        result = asyncio.run(classify_intent(provider, "วาดแมวหน่อย", ctx, recent="User: ชอบแมว"))
        self.assertEqual(result, "IMAGE")
        self.assertEqual(len(provider.calls), 1)
        messages, system = provider.calls[0]
        self.assertEqual(len(messages), 1)
        self.assertIsInstance(messages[0], Message)
        self.assertIn("IMAGE", system)
        self.assertIn("ชอบแมว", messages[0].content)
        self.assertTrue(provider.closed)

    def test_classify_intent_rejects_disabled_tool_from_model(self):
        ctx = Context(image_on=False)
        provider = FakeProvider(chunks=["IMAGE"])
        result = asyncio.run(classify_intent(provider, "วาดแมว", ctx))
        self.assertEqual(result, "CHAT")

    def test_classify_intent_stops_streaming_at_80_chars(self):
        ctx = Context()
        # 10 chunks of 20 chars each -> should stop after 4 chunks (80 chars)
        chunks = ["SEARCH " + "x" * 13] + ["y" * 20 for _ in range(9)]
        provider = FakeProvider(chunks=chunks)
        result = asyncio.run(classify_intent(provider, "ราคาทองวันนี้", ctx))
        self.assertEqual(result, "SEARCH")
        self.assertEqual(provider.yielded, 4)
        self.assertTrue(provider.closed)

    def test_classify_intent_defaults_to_chat_on_fairy_error_or_empty(self):
        ctx = Context()
        err_provider = FakeProvider(error=FairyError(Failure.TIMEOUT))
        self.assertEqual(asyncio.run(classify_intent(err_provider, "ราคาทอง", ctx)), "CHAT")

        empty_provider = FakeProvider(chunks=["", "   "])
        self.assertEqual(asyncio.run(classify_intent(empty_provider, "ราคาทอง", ctx)), "CHAT")

        self.assertEqual(asyncio.run(classify_intent(None, "ราคาทอง", ctx)), "CHAT")
        self.assertEqual(asyncio.run(classify_intent(FakeProvider(chunks=["SEARCH"]), "   ", ctx)), "CHAT")

    def test_classify_intent_preserves_cancellation(self):
        ctx = Context()
        cancel_provider = FakeProvider(error=asyncio.CancelledError())
        with self.assertRaises(asyncio.CancelledError):
            asyncio.run(classify_intent(cancel_provider, "ราคาทอง", ctx))


if __name__ == "__main__":
    unittest.main()
