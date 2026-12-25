"""Real HTTP + WebSocket tests across process restarts using a disposable DB."""

import asyncio
from contextlib import closing
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
from types import SimpleNamespace
import unittest

from aiohttp import ClientSession, ClientTimeout
from aiohttp.test_utils import TestServer


async def fixture():
    # Import the app only in the subprocess, after DB and provider settings are isolated.
    import server

    # Predictable play without modifying the real timer, auth checks or scoring.
    def delivery(_):
        return "Wd" if server.last.get("seq") == 6 else "0"

    server.random = SimpleNamespace(choice=delivery)
    async with TestServer(server.app, host="127.0.0.1", port=0) as service:
        print(service.port, flush=True)
        await asyncio.to_thread(sys.stdin.readline)


def legacy_scorecard(path):
    """An old-format first innings followed by three balls of a run chase."""
    with closing(sqlite3.connect(path)) as db, db:
        db.execute("CREATE TABLE balls(seq INTEGER PRIMARY KEY, data)")
        for innings, results in [(1, ["6", "6"] + ["W"] * 10), (2, ["Wd", "4", "1"])]:
            start = 0 if innings == 1 else 12
            runs = legal = wickets = 0
            for seq, result in enumerate(results, start + 1):
                legal += result != "Wd"
                wickets += result == "W"
                runs += {"W": 0, "Wd": 1, "6": 6, "4": 4, "1": 1}[result]
                ball = dict(type="ball", seq=seq, game=4, innings=innings, target=13 if start else None,
                            result=result, commentary="Original line", runs=runs, legal=legal,
                            wickets=wickets, done=wickets == 10)
                db.execute("INSERT INTO balls VALUES(?, ?)", (seq, json.dumps(ball)))


ROOT = "/api/matches/demo/"


class Contract(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory(prefix="krik-contract-"))
        self.db = Path(folder) / "contract.db"
        self.proc = self.http = None
        self.addAsyncCleanup(self.stop)

    async def start(self):
        env = {k: v for k, v in os.environ.items()
               if not k.startswith(("LLM_", "REDIS_", "VAPID_")) and k != "PRIMARY_URL"}
        env["DB"] = str(self.db)
        self.proc = await asyncio.create_subprocess_exec(
            sys.executable, "-B", __file__, "--fixture", cwd=Path(__file__).resolve().parent,
            env=env, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
        )
        port = int(await asyncio.wait_for(self.proc.stdout.readline(), timeout=20))
        self.http = ClientSession(f"http://127.0.0.1:{port}", timeout=ClientTimeout(total=5))

    async def stop(self):
        if self.http:
            await self.http.close()
            self.http = None
        if self.proc:
            proc, self.proc = self.proc, None
            try:
                await asyncio.wait_for(proc.communicate(b"\n"), timeout=10)
            except TimeoutError:
                proc.kill()
                await proc.wait()
                self.fail("Fixture did not shut down")
            self.assertEqual(proc.returncode, 0)

    async def request(self, path, body=None, token=None, status=200):
        headers = {"Authorization": "Bearer " + token} if token else {}
        url = path if path.startswith("/") else ROOT + path
        async with self.http.request("GET" if body is None else "POST", url, json=body, headers=headers) as r:
            self.assertEqual(r.status, status, (url, await r.text()))
            if r.content_type == "application/json":
                return await r.json()

    async def signup(self, name):
        data = dict(name=name, email=name+"@example.org", password="test-only", role="admin")
        result = await self.request("/api/auth/signup", data)
        self.assertEqual(result["user"]["role"], "fan")
        return result["token"]

    def promote(self, name):
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("UPDATE users SET role='admin' WHERE name=?", (name,))

    async def test_auth_validation_and_revocation(self):
        await self.start()
        self.assertEqual(await self.request("/api/health"), {"status": "ok"})
        for path in ("predictions", "chat", "push", "simulate"):
            await self.request(path, {}, status=401)
        await self.request("push", status=401)
        await self.request("balls?since=abc", status=400)
        await self.request("/ws?matchId=other", status=404)
        await self.request("/api/auth/signup", {"email": []}, status=400)
        await self.request("/api/auth/signup", dict(name="idiot", email="bad@example.org",
                            password="testingtest"), status=422)
        await self.request("ask", {"question": "a" * 251}, status=400)
        async with self.http.post(ROOT+"ask", data=b'{"question":',
                                  headers={"Content-Type": "application/json"}) as invalid:
            self.assertEqual(invalid.status, 400)
        token = await self.signup("Fan")
        credentials = dict(email="fan@example.org", password="test-only")
        await self.request("/api/auth/signup", {**credentials, "name": "Other"}, status=409)
        await self.request("/api/auth/login", {**credentials, "password": "wrong"}, status=401)
        second = await self.request("/api/auth/login", credentials)
        self.assertNotEqual(second["token"], token)
        await self.request("simulate", {"role": "admin"}, token, 403)
        for path, payload in [("push", {"subscription": []}), ("push", {"unsubscribe": 42}),
                              ("chat", {"text": {}}), ("chat", {"text": " "}),
                              ("predictions", {"bucket": "12-15"})]:
            await self.request(path, payload, token, 400)
        await self.request("/api/auth/logout", {}, token)
        await self.request("predictions", token=token, status=401)
        await self.request("chat", {"text": "hello"}, token, 401)
        active = await self.request("predictions", token=second["token"])
        self.assertEqual(active["user"], second["user"])

    async def test_legacy_snapshots_and_restart(self):
        legacy_scorecard(self.db)
        await self.start()
        match = (await self.request("/api/matches"))["matches"][0]
        card = match["completed"][0]
        self.assertEqual((card["runs"], card["wickets"], card["overTotals"]), (12, 10, [12, 0]))
        self.assertEqual(card["commentary"], "Original line")
        b = match["latest"]
        window = (await self.request("/api/matches?include=feed"))["matches"][0]
        self.assertEqual(window["epoch"], match["epoch"])
        self.assertEqual([row["seq"] for row in window["feed"]], list(range(1, window["latest"]["seq"] + 1)))
        self.assertEqual((b["target"], b["need"], b["extras"]), (13, 7, 1))
        self.assertEqual(b["bat"]["Aman"], [5, 2, 1, 0])
        token = await self.signup("Supporter")
        identity = await self.request("push", token=token)
        post = await self.request("chat", {"text": "Great batting!"}, token)
        pick = await self.request("predictions", {**match["next"], "bucket": "6-10"}, token)
        self.promote("Supporter")
        written = await self.request("simulate", {}, token)
        self.assertGreater(written["seq"], b["seq"])
        await self.stop()
        await self.start()
        self.assertEqual((await self.request("/api/matches"))["matches"][0]["epoch"], match["epoch"])
        self.assertEqual(await self.request("push", token=token), identity)
        self.assertEqual((await self.request("chat"))["messages"], [post])
        saved = (await self.request("predictions", token=token))["predictions"][0]
        self.assertEqual({k: saved[k] for k in pick}, pick)
        latest = (await self.request("/api/matches"))["matches"][0]["latest"]
        self.assertGreaterEqual(latest["seq"], written["seq"])
        self.assertEqual(latest["runs"], b["runs"])
        self.assertEqual(latest["bowl"]["Bala"][1], 6)
        replay = await self.request(f"balls?since={written['seq'] - 1}")
        self.assertEqual(replay["balls"][0], written)

    async def test_pick_race_live_chat_and_settlement(self):
        await self.start()
        exact, nearby, far, admin = await asyncio.gather(
            *(self.signup(name) for name in ("Exact", "Nearby", "Far", "Admin"))
        )
        self.promote("Admin")
        match = (await self.request("/api/matches"))["matches"][0]
        pick = {**match["next"], "bucket": "0-5"}

        async def compete():
            async with self.http.post(ROOT+"predictions", json=pick,
                                      headers={"Authorization": "Bearer "+exact}) as r:
                return r.status

        statuses = await asyncio.gather(*(compete() for _ in range(8)))
        self.assertEqual(sorted(statuses), [200] + [409] * 7)
        await self.request("predictions", {**pick, "bucket": "6-10"}, nearby)
        await self.request("predictions", {**pick, "bucket": "11+"}, far)
        poll = await self.request("poll")
        self.assertEqual(poll["counts"], {"0-5": 1, "6-10": 1, "11+": 1})
        self.assertNotIn("uid", poll)
        async with self.http.ws_connect("/ws?matchId=demo&since=" + str(match["latest"]["seq"])) as ws:
            posted = await self.request("chat", {"text": "Come on Chennai!"}, nearby)
            async with asyncio.timeout(5):
                while (event := await ws.receive_json())["type"] != "chat":
                    pass
            self.assertEqual(event, posted)
            for _ in range(7):
                b = await self.request("simulate", {}, admin)
                if b["over"] == 2:
                    break
            wide = (await self.request("balls?since=6"))["balls"][0]
            self.assertEqual((wide["result"], wide["over"], wide["overs"]), ("Wd", 2, "1.0"))
            await self.request("predictions", pick, admin, 409)
            for _ in range(6):
                b = await self.request("simulate", {}, admin)
                if b["legal"] >= 12:
                    break
            board = (await self.request("leaderboard"))["leaderboard"]
            saved = (await self.request("predictions", token=exact))["predictions"][0]
            self.assertEqual((saved["runs"], saved["points"]), (1, 10))
            self.assertEqual([(p["name"], p["points"]) for p in board],
                             [("Exact", 10), ("Nearby", 3), ("Far", 0)])
            async with asyncio.timeout(5):
                while True:
                    event = await ws.receive_json()
                    if event["type"] == "leaderboard" and event["leaderboard"]:
                        self.assertEqual(event["leaderboard"], board)
                        break


if __name__ == "__main__":
    if sys.argv[1:] == ["--fixture"]:
        asyncio.run(fixture())
    else:
        unittest.main()
