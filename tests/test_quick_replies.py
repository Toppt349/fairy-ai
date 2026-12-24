import asyncio
import json
import unittest

import httpx

from fairy.core import Message, Profile, Provider
from fairy.providers import ChatProvider


class QuickReplyTests(unittest.TestCase):
    def ask(self, *, effort="", kind="chat", provider=Provider.LM_STUDIO, refuses=False):
        sent = []

        def handle(request):
            body = json.loads(request.content)
            sent.append(body)
            if refuses and "reasoning_effort" in body:
                return httpx.Response(400, json={"error": "unknown field"})
            if request.url.path.endswith("/api/chat"):
                line = {"message": {"content": "ok"}, "done": True, "done_reason": "stop"}
                return httpx.Response(200, text=json.dumps(line) + "\n")
            event = {"choices": [{"delta": {"content": "ok"}, "finish_reason": "stop"}]}
            return httpx.Response(
                200,
                headers={"content-type": "text/event-stream"},
                text=f"data: {json.dumps(event)}\n\ndata: [DONE]\n\n",
            )

        endpoint = (
            "http://127.0.0.1:1234/v1"
            if provider is Provider.LM_STUDIO
            else "http://127.0.0.1:11434"
        )
        api = ChatProvider(
            Profile.checked(provider, endpoint, "m"), transport=httpx.MockTransport(handle)
        )
        api.effort, api.kind = effort, kind

        async def run():
            return [part async for part in api.stream([Message("user", "hi")])]

        self.assertEqual("".join(asyncio.run(run())), "ok")
        return api, sent

    def test_automatic_means_no_thinking_on_lm_studio_for_chat_and_routing(self):
        for kind in ("chat", "other", "search"):
            self.assertEqual(self.ask(kind=kind)[1][0]["reasoning_effort"], "none")

    def test_the_chosen_level_is_sent_for_chat_but_routing_stays_quick(self):
        for level in ("none", "low", "medium", "high", "xhigh"):
            self.assertEqual(self.ask(effort=level)[1][0]["reasoning_effort"], level)
        self.assertEqual(self.ask(effort="high", kind="other")[1][0]["reasoning_effort"], "none")

    def test_tools_and_other_providers_keep_their_own_way(self):
        for kind in ("code", "files"):
            self.assertNotIn("reasoning_effort", self.ask(kind=kind)[1][0])
        self.assertEqual(self.ask(kind="control")[1][0]["reasoning_effort"], "none")
        self.assertNotIn("reasoning_effort", self.ask(effort=None)[1][0])
        ollama = self.ask(effort="high", provider=Provider.OLLAMA)[1][0]
        self.assertNotIn("reasoning_effort", ollama)

    def test_a_server_that_does_not_know_the_option_is_asked_again_without_it(self):
        api, sent = self.ask(effort="xhigh", refuses=True)
        self.assertEqual(len(sent), 2)
        self.assertNotIn("reasoning_effort", sent[1])
        self.assertIn("stream_options", sent[1])  # Only the refused option is dropped
        self.assertIsNone(api.effort)


if __name__ == "__main__":
    unittest.main()
