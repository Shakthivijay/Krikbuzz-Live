"""Exercise real VAPID signing and Web Push payloads with an offline recipient."""

import asyncio
import base64
import json
import os
import secrets
import sqlite3
import unittest
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import patch

import http_ece
from aiohttp import ClientSession
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from py_vapid import Vapid

from notifications import BATCH_SIZE, Push


WICKET = dict(result="W", team="Chennai", batter="Dev", bowler="Avi",
              seq=47, runs=63, wickets=2, overs="6.3")


def encode(raw):
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


class PushTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.db = sqlite3.connect(":memory:")
        self.db.row_factory = sqlite3.Row
        self.addCleanup(self.db.close)
        self.enterContext(patch.dict(os.environ, VAPID_PRIVATE_KEY="", VAPID_SUBJECT=""))
        self.push = Push(self.db)
        self.receiver = ec.generate_private_key(ec.SECP256R1())
        public = self.receiver.public_key().public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
        self.auth = secrets.token_bytes(16)
        self.sub = {
            "endpoint": "https://fcm.googleapis.com/fcm/send/test",
            "expirationTime": None,
            "keys": {"p256dh": encode(public), "auth": encode(self.auth)},
        }

    def test_server_identity_is_stable_and_overridable(self):
        first = self.push.public_key
        self.assertEqual(Push(self.db).public_key, first)
        supplied = Vapid()
        supplied.generate_keys()
        with patch.dict(os.environ, VAPID_PRIVATE_KEY=supplied.private_pem().decode()):
            override = Push(self.db).public_key
            self.assertNotEqual(override, first)
        raw = supplied.private_key.private_numbers().private_value.to_bytes(32, "big")
        with patch.dict(os.environ, VAPID_PRIVATE_KEY=encode(raw)):
            self.assertEqual(Push(self.db).public_key, override)
        self.assertEqual(Push(self.db).public_key, first)

    def test_endpoint_and_key_validation(self):
        for endpoint in ("https://updates.push.services.mozilla.com/wpush/v2/test",
                         "https://web.push.apple.com/test",
                         "https://wns2-am3p.notify.windows.com/w/?token=test"):
            self.push.subscribe(1, {**self.sub, "endpoint": endpoint})
        for endpoint in ("http://fcm.googleapis.com/test", "https://127.0.0.1/test",
                         "https://a.push.apple.com.invalid/test",
                         "https://fcm.googleapis.com:8443/test",
                         "https://user@fcm.googleapis.com/test", "", None):
            with self.assertRaises(ValueError):
                self.push.subscribe(1, {**self.sub, "endpoint": endpoint})
        for keys in ({}, None, {"auth": 0}, {**self.sub["keys"], "auth": "bad"},
                     {**self.sub["keys"], "p256dh": encode(bytes(65))}):
            with self.assertRaises(ValueError):
                self.push.subscribe(1, {**self.sub, "keys": keys})

    def test_ownership_refresh_limit_and_unsubscribe(self):
        for i in range(8):
            self.push.subscribe(1, {**self.sub, "endpoint": self.sub["endpoint"] + str(i)})
        with self.assertRaises(ValueError):
            self.push.subscribe(1, self.sub)
        self.push.unsubscribe(1, self.sub["endpoint"] + "0")
        self.push.subscribe(1, self.sub)
        self.push.subscribe(1, self.sub)
        self.push.unsubscribe(2, self.sub["endpoint"])
        with self.assertRaises(ValueError):
            self.push.subscribe(2, self.sub)
        self.push.unsubscribe(1, self.sub["endpoint"])
        self.push.subscribe(2, self.sub)

    async def test_encrypted_payload_redirects_and_expiration(self):
        self.push.subscribe(1, self.sub)
        received = []
        statuses = iter((307, 503, 201, 410))

        @asynccontextmanager
        async def provider(endpoint, *, data, headers, allow_redirects):
            self.assertFalse(allow_redirects)
            self.assertEqual(endpoint, self.sub["endpoint"])
            self.assertTrue(Vapid.verify(headers["Authorization"]))
            self.assertIn("k=" + self.push.public_key, headers["Authorization"])
            self.assertEqual(headers["Content-Encoding"], "aes128gcm")
            message = http_ece.decrypt(data, private_key=self.receiver, auth_secret=self.auth)
            received.append(json.loads(message))
            yield SimpleNamespace(status=next(statuses))

        with patch.object(ClientSession, "post", side_effect=provider):
            await self.push.wicket({"result": "4"})
            self.assertFalse(received)
            with self.assertLogs("notifications", level="WARNING"):
                for _ in range(5):
                    await self.push.wicket(WICKET)
        self.assertEqual(len(received), 4)
        self.assertEqual(received[0]["seq"], 47)
        self.assertIn("Chennai 63/2", received[0]["title"])
        self.assertIn("Dev out to Avi", received[0]["body"])

    async def test_concurrent_wickets_have_bounded_fanout(self):
        active = peak = calls = 0
        devices = BATCH_SIZE * 2 + 1
        for uid in range(devices):
            self.push.subscribe(uid, {**self.sub, "endpoint": self.sub["endpoint"] + str(uid)})

        async def send(client, row, payload):
            nonlocal active, peak, calls
            active += 1
            calls += 1
            peak = max(peak, active)
            await asyncio.sleep(0)
            active -= 1

        with patch.object(self.push, "_send", new=send):
            await asyncio.gather(self.push.wicket(WICKET), self.push.wicket({**WICKET, "seq": 48}))
        self.assertEqual(peak, BATCH_SIZE)
        self.assertEqual(calls, devices * 2)


if __name__ == "__main__":
    unittest.main()
