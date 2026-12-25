"""Optional integration: set TEST_REDIS_URL to a private, disposable Redis."""

import asyncio
import json
import os
import secrets
import sqlite3
import unittest
from unittest.mock import patch

from aiohttp import ClientSession, web
from aiohttp.test_utils import TestServer, make_mocked_request

from hub import Hub


class Workers(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        token = secrets.token_hex(12)
        path = f"file:hub-{token}?mode=memory&cache=shared"
        self.db = sqlite3.connect(path, uri=True)
        self.reader = sqlite3.connect(path, uri=True)
        self.addCleanup(self.db.close)
        self.addCleanup(self.reader.close)
        self.db.executescript("""
            CREATE TABLE balls(seq INTEGER PRIMARY KEY, data);
            CREATE TABLE messages(body);
        """)
        self.one = []
        self.two = []
        with patch.dict(os.environ, REDIS_CHANNEL="test:" + token,
                        REDIS_URL=os.getenv("TEST_REDIS_URL", ""), PRIMARY_URL=""):
            self.primary = Hub(self.db, self.one.append)
            with patch.dict(os.environ, PRIMARY_URL="http://primary:8080"):
                self.replica = Hub(self.reader, self.two.append)
        self.addAsyncCleanup(self.primary.stop)
        self.addAsyncCleanup(self.replica.stop)

    def insert(self, seq):
        event = {"type": "ball", "seq": seq}
        with self.db:
            self.db.execute("INSERT INTO balls VALUES (?,?)", (seq, json.dumps(event)))
        return event

    def test_duplicate_and_out_of_order_notifications(self):
        self.assertTrue(self.primary.primary)
        self.assertFalse(self.replica.primary)
        a, b, c = [self.insert(i) for i in (1, 2, 3)]
        for event in [c, b, a, c]:
            self.primary.publish(event)
        self.replica._catch_up()
        self.assertEqual(self.two, self.one)
        self.assertEqual(self.one, [a, b, c])
        self.assertEqual(self.replica.seq, 3)
        for connection in (self.reader, self.db):
            with connection:
                connection.execute('INSERT INTO messages VALUES (?)', ('{"type":"chat"}',))
        self.replica.publish({"type": "chat"})
        self.primary._catch_up()
        self.assertEqual(self.one, self.two)
        self.assertEqual([m["id"] for m in self.two[3:]], [1, 2])

    async def test_loss_of_final_notification(self):
        task = asyncio.create_task(self.replica._watchdog())
        try:
            ball = self.insert(1)
            async with asyncio.timeout(1):
                while not self.two:
                    await asyncio.sleep(.01)
            self.assertEqual(self.two, [ball])
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    async def test_admin_post_goes_to_primary_once(self):
        requests = []

        async def simulate(request):
            requests.append(request.headers["Authorization"])
            return web.json_response(self.insert(1))

        app = web.Application()
        route = "/api/matches/demo/simulate"
        app.router.add_post(route, simulate)
        async with TestServer(app) as server, ClientSession() as session:
            self.replica.primary_url = str(server.make_url("/")).rstrip("/")
            request = make_mocked_request("POST", route, headers={"Authorization": "Bearer test"})
            response = await self.replica.simulate(request, session)
            self.assertEqual(requests, ["Bearer test"])
            self.assertEqual(json.loads(response.body), {"type": "ball", "seq": 1})

    @unittest.skipUnless(os.getenv("TEST_REDIS_URL"), "Set TEST_REDIS_URL for Redis integration")
    async def test_two_redis_workers(self):
        await asyncio.gather(self.primary.start(), self.replica.start())
        self.assertTrue(self.primary.ready.is_set())
        self.assertTrue(self.replica.ready.is_set())
        # Pause the polling fallback to prove Redis itself wakes both workers.
        for worker in (self.primary, self.replica):
            worker.tasks[-1].cancel()
        ball = self.insert(1)
        self.primary.publish(ball)
        update = {"type": "commentary", "seq": 1, "text": "No run."}
        self.primary.publish(update)
        async with asyncio.timeout(1):
            while len(self.two) < 2:
                await asyncio.sleep(.005)
        with self.reader:
            self.reader.execute('INSERT INTO messages VALUES (?)', ('{"type":"chat"}',))
        chat = {"type": "chat", "id": 1}
        self.replica.publish(chat)
        reaction = {"type": "reaction", "emoji": "6"}
        self.replica.publish(reaction)
        async with asyncio.timeout(1):
            while len(self.one) < 4:
                await asyncio.sleep(.005)
        self.assertEqual(self.one, [ball, update, chat, reaction])
        self.assertEqual(self.two, self.one)


if __name__ == "__main__":
    unittest.main()
