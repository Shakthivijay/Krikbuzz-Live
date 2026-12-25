"""Two independent app processes, one temporary WAL database and a private channel.

Set TEST_REDIS_URL to run against Redis. No data is flushed or written to keys.
"""

import asyncio
from contextlib import closing
import os
from pathlib import Path
import secrets
import sqlite3
import sys
import tempfile
import time
import unittest

from aiohttp import ClientSession, ClientTimeout
from aiohttp.test_utils import TestServer


async def serve():
    from server import app, hub

    async with TestServer(app, host="127.0.0.1") as server:
        if not hub.ready.is_set():
            raise RuntimeError("Worker could not subscribe to TEST_REDIS_URL")
        print(str(server.make_url("/")).rstrip("/"), flush=True)
        await asyncio.to_thread(sys.stdin.buffer.read)


async def stop(worker):
    if worker.returncode is None:
        worker.stdin.close()
        try:
            await asyncio.wait_for(worker.wait(), 5)
        except TimeoutError:
            worker.kill()
            await worker.wait()


@unittest.skipUnless(os.getenv("TEST_REDIS_URL"), "Set TEST_REDIS_URL to run two processes")
class Cluster(unittest.IsolatedAsyncioTestCase):
    async def worker(self, primary=""):
        env = dict(os.environ, DB=self.path, LLM_KEY="", VAPID_PRIVATE_KEY="",
                   REDIS_URL=os.environ["TEST_REDIS_URL"], REDIS_CHANNEL=self.channel,
                   PRIMARY_URL=primary)
        process = await asyncio.create_subprocess_exec(
            sys.executable, __file__, "--worker", env=env,
            stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        )
        self.addAsyncCleanup(stop, process)
        url = (await asyncio.wait_for(process.stdout.readline(), 15)).decode().strip()
        self.assertTrue(url.startswith("http://127.0.0.1:"), "Worker startup failed")
        return url

    async def test_shared_match(self):
        directory = self.enterContext(tempfile.TemporaryDirectory())
        self.path = str(Path(directory) / "cluster.db")
        self.channel = "test:" + secrets.token_hex(12)
        primary = await self.worker()
        replica = await self.worker(primary)
        client = await self.enterAsyncContext(ClientSession(timeout=ClientTimeout(total=5)))
        root = "/api/matches/demo/"
        result = await client.post(primary + "/api/auth/signup", json={
            "email": "cluster@example.org", "password": "testing123", "name": "Fan",
        })
        self.assertEqual(result.status, 200)
        token = (await result.json())["token"]

        async def post(host, action, data=None, expected=200):
            async with client.post(host + root + action, json=data or {},
                                   headers={"Authorization": "Bearer " + token}) as response:
                body = await response.json()
                self.assertEqual(response.status, expected, body)
                return body

        async def connect(host, seq):
            socket = await client.ws_connect(host + "/ws?matchId=demo&since=" + str(seq))
            self.addAsyncCleanup(socket.close)
            return socket

        async def receive(socket, kind):
            async with asyncio.timeout(4):
                while True:
                    event = await socket.receive_json()
                    if event["type"] == kind:
                        return event

        await post(replica, "simulate", expected=403)
        match = (await (await client.get(replica + "/api/matches")).json())["matches"][0]
        pick = dict(**match["next"], bucket="6-10")
        await post(replica, "predictions", pick)
        await post(primary, "predictions", pick, expected=409)
        since = match["latest"]["seq"]
        left, right = await asyncio.gather(connect(primary, since), connect(replica, since))
        ball, copy = await asyncio.gather(receive(left, "ball"), receive(right, "ball"))
        self.assertEqual(ball, copy)
        self.assertEqual(ball["seq"], since + 1)
        self.assertLess(time.time() * 1000 - ball["ts"], 1000)
        extra = await asyncio.gather(*(connect(host, ball["seq"])
                                      for _ in range(24) for host in (primary, replica)))
        async def timed(peer):
            update = await receive(peer, "ball")
            return update, time.time() * 1000 - update["ts"]
        received = await asyncio.gather(*(timed(peer) for peer in [left, right, *extra]))
        worst = max(delay for _, delay in received)
        self.assertLess(worst, 1000)
        self.assertTrue(all(event["seq"] == ball["seq"] + 1 for event, _ in received))
        print("Two workers, 25 clients each, worst ms", round(worst, 2))
        await asyncio.gather(*(peer.close() for peer in extra))
        ball = received[0][0]

        for i, host in enumerate([replica, primary, replica, primary, replica]):
            chat = await post(host, "chat", {"text": f"Great shot {i}"})
            for socket in (left, right):
                self.assertEqual(await receive(socket, "chat"), chat)
        await post(primary, "chat", {"text": "Another one"}, expected=429)
        await asyncio.gather(left.close(), right.close())

        # An admin request via either host must use the same single sequencer.
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("UPDATE users SET role='admin' WHERE email='cluster@example.org'")
        for host in (replica, primary, replica):
            await post(host, "simulate")
        since = ball["seq"]
        response = await client.get(replica + root + f"balls?since={since}")
        missed = (await response.json())["balls"]
        self.assertGreaterEqual(len(missed), 3)
        socket = await connect(replica, since)
        newest = await post(primary, "simulate")
        for seq in range(since + 1, newest["seq"] + 1):
            event = await receive(socket, "ball")
            self.assertEqual(event["seq"], seq)
            if seq <= missed[-1]["seq"]:
                self.assertEqual(event, missed[seq - since - 1])
        self.assertEqual(event, newest)


if __name__ == "__main__":
    if sys.argv[1:] == ["--worker"]:
        asyncio.run(serve())
    else:
        unittest.main()
