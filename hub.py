"""One ordered feed per worker, optionally connected via Redis on one host.

Balls and chat are durable. Redis wakes up workers to read committed rows.
Other events (reactions, AI refinements, leaderboard) carry their payload
directly. Only the primary runs the simulator, including admin deliveries.
"""

import asyncio
import json
import logging
import os
import secrets
import sqlite3

from aiohttp import ClientError, web


log = logging.getLogger(__name__)


class Hub:
    def __init__(self, db, dispatch):
        self.db = db
        self.dispatch = dispatch
        self.seq = db.execute("SELECT coalesce(max(seq),0) FROM balls").fetchone()[0]
        self.chat_id = db.execute("SELECT coalesce(max(rowid),0) FROM messages").fetchone()[0]
        self.url = os.getenv("REDIS_URL")
        self.channel = os.getenv("REDIS_CHANNEL", "krikbuzz:demo")
        self.primary_url = os.getenv("PRIMARY_URL", "").rstrip("/")
        self.primary = not self.primary_url
        self.origin = secrets.token_hex(12)
        self.tasks = []
        self.redis = None

    async def start(self):
        if not self.url:
            if not self.primary:
                raise RuntimeError("Set REDIS_URL on both workers when using PRIMARY_URL")
            return

        from redis.asyncio import Redis

        self.redis = Redis.from_url(
            self.url, decode_responses=True, protocol=2, socket_connect_timeout=1,
            socket_timeout=30, health_check_interval=10,
        )
        self.outbox = asyncio.Queue(maxsize=256)
        self.ready = asyncio.Event()
        self.tasks = [asyncio.create_task(run()) for run in
                      (self._publish_loop, self._listen, self._watchdog)]
        try:
            await asyncio.wait_for(self.ready.wait(), timeout=2)
        except TimeoutError:
            log.warning("Redis not ready yet. Recovering balls and chat from SQLite.")

    async def stop(self):
        for task in self.tasks:
            task.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)
        self.tasks.clear()
        if self.redis:
            await self.redis.aclose()
            self.redis = None

    def _catch_up(self):
        # Keep reads synchronous with registration and local dispatch. A
        # WebSocket can safely snapshot self.seq as its replay boundary.
        for seq, data in self.db.execute(
                "SELECT seq,data FROM balls WHERE seq>? ORDER BY seq", (self.seq,)):
            self.dispatch(json.loads(data))
            self.seq = seq
        for rowid, data in self.db.execute(
                "SELECT rowid,body FROM messages WHERE rowid>? ORDER BY rowid", (self.chat_id,)):
            self.dispatch({**json.loads(data), "id": rowid})
            self.chat_id = rowid

    def publish(self, event):
        """Call immediately after committing. Never wait on Redis in a request."""
        if event["type"] in ("ball", "chat"):
            self._catch_up()
            payload = None
        else:
            self.dispatch(event)
            payload = event
        if self.redis:
            if self.outbox.full():
                self.outbox.get_nowait()
            self.outbox.put_nowait(json.dumps([self.origin, payload], separators=(",", ":")))

    async def _publish_loop(self):
        from redis.exceptions import RedisError

        while True:
            message = await self.outbox.get()
            try:
                async with asyncio.timeout(1):
                    await self.redis.publish(self.channel, message)
            except (RedisError, TimeoutError, OSError):
                log.warning("Redis publish failed. Durable events will be replayed.")

    async def _listen(self):
        from redis.exceptions import RedisError

        while True:
            try:
                async with self.redis.pubsub() as subscription:
                    await subscription.subscribe(self.channel)
                    async for message in subscription.listen():
                        if message["type"] == "subscribe":
                            self._catch_up()
                            self.ready.set()
                        elif message["type"] == "message":
                            value = json.loads(message["data"])
                            if not isinstance(value, list) or len(value) != 2:
                                continue
                            origin, event = value
                            if origin == self.origin:
                                continue
                            if event is None:
                                self._catch_up()
                            elif isinstance(event, dict) and event.get("type") not in (None, "ball", "chat"):
                                self.dispatch(event)
            except (RedisError, OSError, ValueError, sqlite3.OperationalError):
                self.ready.clear()
                log.warning("Resubscribing to match events.")
                await asyncio.sleep(1)

    async def _watchdog(self):
        # Pub/Sub is lossy, including on a publisher disconnect. Reconcile
        # even if there are no more events to expose a gap in the feed.
        while True:
            await asyncio.sleep(0.35)
            try:
                self._catch_up()
            except sqlite3.OperationalError:
                log.exception("Could not read committed events")

    async def simulate(self, request, client):
        """Called by a secondary after its own admin check. Never retry a POST."""
        try:
            async with client.post(
                self.primary_url + "/api/matches/demo/simulate",
                headers={"Authorization": request.headers["Authorization"]},
                json={}, allow_redirects=False,
            ) as result:
                return web.json_response(await result.json(), status=result.status)
        except (ClientError, TimeoutError, ValueError):
            return web.json_response({"error": "Simulator unavailable"}, status=503)
