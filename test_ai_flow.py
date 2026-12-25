"""Real loopback HTTP and WebSockets with a deliberately delayed local LLM."""

import asyncio
from contextlib import contextmanager
import importlib.util
import json
import os
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer


@contextmanager
def isolated_server(url):
    # The server owns a module-level database, app, and background jobs. Load
    # a private module without ever changing the "server" entry in sys.modules.
    path = Path(__file__).with_name("server.py")
    spec = importlib.util.spec_from_file_location("ai_test_server", path)
    server = importlib.util.module_from_spec(spec)
    with patch.dict(os.environ, DB=":memory:", REDIS_URL="", PRIMARY_URL="",
                    VAPID_PRIVATE_KEY="", LLM_KEY="local-test", LLM_URL=url):
        spec.loader.exec_module(server)
        server.random = SimpleNamespace(choice=lambda _: "0")
        try:
            yield server
        finally:
            server.db.close()


class LiveAssistant(unittest.IsolatedAsyncioTestCase):
    async def test_late_commentary_and_provider_decisions(self):
        held = asyncio.Event()
        release = asyncio.Event()
        expected = {}
        moderated = []

        async def completions(request):
            self.assertEqual(request.headers["Authorization"], "Bearer local-test")
            messages = (await request.json())["messages"]
            data = json.loads(messages[1]["content"])
            if isinstance(data, str):
                moderated.append(data)
                if data == "Provider unavailable":
                    return web.Response(status=503)
                choice = "block" if data == "Reject via provider" else "allow"
            elif "ball" in data:
                over = data["ball"]["overs"]
                expected[over] = data["leads"][1] + " " + data["details"][1]
                if over == "0.1":
                    held.set()
                    await release.wait()
                choice = "[1, 1]"
            elif "facts" in data:
                expected["summary"] = [data["headline"], data["facts"][2], data["facts"][0]]
                choice = "[2, 0]"
            elif "topics" in data:
                choice = "run rate"
            else:
                choice = "direct"
            return web.json_response({"choices": [{"message": {"content": choice}}]})

        provider = web.Application()
        provider.router.add_post("/completions", completions)
        async with TestServer(provider) as llm:
            with isolated_server(str(llm.make_url("/completions"))) as server:
                async with TestClient(TestServer(server.app)) as client:
                    root = "/api/matches/demo/"
                    ws = await client.ws_connect("/ws?matchId=demo&since=0")

                    async def receive(kind, seq=None):
                        async with asyncio.timeout(2):
                            while True:
                                event = await ws.receive_json()
                                if event["type"] == kind and (seq is None or event["seq"] == seq):
                                    return event

                    try:
                        # The provider has not replied to ball 1. Ball 2 and its
                        # commentary must both reach fans before we release it.
                        await asyncio.wait_for(held.wait(), timeout=2)
                        first = await receive("ball", 1)
                        server.tick("4")
                        second = await receive("ball", 2)
                        update = await receive("commentary", 2)
                        self.assertTrue(first["commentary"])
                        self.assertNotEqual(second["commentary"], update["text"])
                        self.assertEqual(update["text"], expected["0.2"])
                        self.assertEqual(server.snapshot(1)["commentary"], first["commentary"])
                    finally:
                        release.set()

                    late = await receive("commentary", 1)
                    self.assertEqual(late["text"], expected["0.1"])
                    history = await (await client.get(root + "balls?since=0")).json()
                    self.assertEqual([b["commentary"] for b in history["balls"][:2]],
                                     [expected["0.1"], expected["0.2"]])
                    replay = await client.ws_connect("/ws?matchId=demo&since=1")
                    self.assertEqual((await replay.receive_json(timeout=2))["commentary"], update["text"])
                    await replay.close()

                    question = "How quickly are they scoring runs right now?"
                    answer = await (await client.post(root + "ask", json={"question": question})).json()
                    self.assertIn("Current run rate", answer["answer"])
                    signup = await client.post("/api/auth/signup", json={
                        "email": "flow@example.test", "name": "Fan", "password": "test-only",
                    })
                    headers = {"Authorization": "Bearer " + (await signup.json())["token"]}
                    cases = {"Reject via provider": 422, "Provider unavailable": 503, "Good bowling": 200}
                    for message, status in cases.items():
                        response = await client.post(root + "chat", json={"text": message}, headers=headers)
                        self.assertEqual(response.status, status)
                    self.assertEqual(moderated, list(cases))
                    self.assertEqual((await receive("chat"))["text"], "Good bowling")
                    messages = await (await client.get(root + "chat")).json()
                    self.assertEqual([m["text"] for m in messages["messages"]], ["Good bowling"])

                    for _ in range(10):
                        final = server.tick("W")
                    event = await receive("summary", final["seq"])
                    self.assertEqual(event["summary"], expected["summary"])
                    self.assertEqual(server.snapshot(final["seq"])["summary"], expected["summary"])
                    await ws.close()


if __name__ == "__main__":
    unittest.main()
