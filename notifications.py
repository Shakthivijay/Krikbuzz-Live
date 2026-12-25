"""Opt-in wicket alerts for the demo match. Only the ball producer dispatches."""

import asyncio
import base64
import json
import logging
import os
import re
import time
from urllib.parse import urlsplit

from aiohttp import ClientError, ClientSession, ClientTimeout, DummyCookieJar
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from py_vapid import Vapid, VapidException
from pywebpush import WebPusher, WebPushException


log = logging.getLogger(__name__)
PROVIDERS = re.compile(
    r"fcm\.googleapis\.com|updates\.push\.services\.mozilla\.com|"
    r"(?:[a-z0-9-]+\.)+(?:push\.apple\.com|notify\.windows\.com)"
)
BATCH_SIZE = 12


def _origin(endpoint):
    # Validate the entire authority, excluding credentials, arbitrary ports and
    # lookalike domains. Never follow a redirect out of this set.
    if (not isinstance(endpoint, str) or not 1 <= len(endpoint) <= 2048
            or not re.fullmatch(r"[!-~]+", endpoint) or "\\" in endpoint):
        raise ValueError("Invalid push endpoint")
    parts = urlsplit(endpoint)
    if (parts.scheme != "https" or not PROVIDERS.fullmatch(parts.netloc)
            or not parts.path or parts.fragment):
        raise ValueError("Unsupported push provider")
    return "https://" + parts.netloc


def _key(value, size):
    if not isinstance(value, str) or not re.fullmatch(r"[\w-]{22,87}={0,2}", value, re.ASCII):
        raise ValueError("Invalid subscription key")
    decoded = base64.urlsafe_b64decode(value + "==")
    if len(decoded) != size:
        raise ValueError("Invalid subscription key length")
    return decoded


def _identity(db):
    supplied = os.getenv("VAPID_PRIVATE_KEY", "").strip()
    if supplied:
        if supplied.startswith("-----BEGIN "):
            return Vapid.from_pem(supplied.replace("\\n", "\n").encode())
        return Vapid.from_string(supplied)

    # All workers sharing this SQLite file must advertise the same public key.
    row = db.execute("SELECT pem FROM push_identity WHERE id=1").fetchone()
    if not row:
        signer = Vapid()
        signer.generate_keys()
        with db:
            db.execute("INSERT OR IGNORE INTO push_identity VALUES(1, ?)", (signer.private_pem(),))
        row = db.execute("SELECT pem FROM push_identity WHERE id=1").fetchone()
    return Vapid.from_pem(row[0])


class Push:
    def __init__(self, db):
        self.db = db
        db.executescript("""
            CREATE TABLE IF NOT EXISTS push_identity(id INTEGER PRIMARY KEY, pem BLOB NOT NULL);
            CREATE TABLE IF NOT EXISTS wicket_devices(
                endpoint TEXT PRIMARY KEY, uid INTEGER NOT NULL,
                p256dh TEXT NOT NULL, auth TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS wicket_owner ON wicket_devices(uid);
        """)
        self._signer = _identity(db)
        self._subject = os.getenv("VAPID_SUBJECT") or "mailto:admin@example.com"
        if not isinstance(self._signer.public_key.curve, ec.SECP256R1):
            raise ValueError("VAPID_PRIVATE_KEY must be a P-256 key")
        raw = self._signer.public_key.public_bytes(Encoding.X962, PublicFormat.UncompressedPoint)
        self.public_key = base64.urlsafe_b64encode(raw).decode().rstrip("=")
        self._lock = asyncio.Lock()
        self._pending = 0

    def subscribe(self, uid, subscription):
        if not isinstance(subscription, dict) or not isinstance(subscription.get("keys"), dict):
            raise ValueError("Missing subscription keys")
        endpoint = subscription.get("endpoint")
        _origin(endpoint)
        p256dh = subscription["keys"].get("p256dh")
        auth = subscription["keys"].get("auth")
        _key(auth, 16)
        ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), _key(p256dh, 65))
        # A device can refresh its keys but cannot be reassigned by another user.
        with self.db:
            changed = self.db.execute("""
                INSERT INTO wicket_devices(endpoint, uid, p256dh, auth)
                SELECT ?, ?, ?, ?
                WHERE (SELECT count(*) FROM wicket_devices WHERE uid=? AND endpoint<>?) < 8
                ON CONFLICT(endpoint) DO UPDATE SET p256dh=excluded.p256dh, auth=excluded.auth
                WHERE uid=excluded.uid
            """, (endpoint, uid, p256dh, auth, uid, endpoint)).rowcount
            if not changed:
                raise ValueError("Device already linked or eight-device limit reached")

    def unsubscribe(self, uid, endpoint):
        _origin(endpoint)
        with self.db:
            self.db.execute("DELETE FROM wicket_devices WHERE uid=? AND endpoint=?", (uid, endpoint))

    def _prepare(self, endpoint, p256dh, auth, payload):
        origin = _origin(endpoint)
        headers = self._signer.sign({
            "aud": origin, "sub": self._subject, "exp": int(time.time()) + 3600,
        })
        headers.update({"TTL": "45", "Urgency": "high", "Content-Encoding": "aes128gcm"})
        if origin.endswith(".notify.windows.com"):
            headers.update({"X-WNS-Type": "wns/raw", "Content-Type": "application/octet-stream"})
        info = {"endpoint": endpoint, "keys": {"p256dh": p256dh, "auth": auth}}
        return headers, WebPusher(info).encode(payload)["body"]

    async def _send(self, client, row, payload):
        _, endpoint, p256dh, auth = row
        try:
            headers, body = await asyncio.to_thread(self._prepare, endpoint, p256dh, auth, payload)
            async with client.post(endpoint, data=body, headers=headers, allow_redirects=False) as response:
                if response.status in (404, 410):
                    # A concurrent re-subscription may have refreshed the keys.
                    with self.db:
                        self.db.execute("""
                            DELETE FROM wicket_devices WHERE endpoint=? AND p256dh=? AND auth=?
                        """, (endpoint, p256dh, auth))
                elif not 200 <= response.status < 300:
                    log.warning("Wicket push rejected with HTTP %s", response.status)
        except (ClientError, TimeoutError, ValueError, WebPushException, VapidException) as exc:
            # Endpoints are secret capability URLs, so avoid exception text.
            log.warning("Wicket push failed (%s)", type(exc).__name__)

    async def wicket(self, ball):
        """Run as a background task after commit. Bound both backlog and fan-out."""
        if ball["result"] != "W":
            return
        high = self.db.execute("SELECT max(rowid) FROM wicket_devices").fetchone()[0]
        if not high or self._pending >= 3:
            return
        payload = json.dumps({
            "title": f"Wicket! {ball['team']} {ball['runs']}/{ball['wickets']}",
            "body": f"{ball['batter']} out to {ball['bowler']} at {ball['overs']} overs.",
            "seq": ball["seq"],
        }).encode()
        self._pending += 1
        try:
            async with asyncio.timeout(20), self._lock, ClientSession(
                timeout=ClientTimeout(total=4), cookie_jar=DummyCookieJar()
            ) as client:
                cursor = 0
                while cursor < high:
                    rows = self.db.execute("""
                        SELECT rowid, endpoint, p256dh, auth FROM wicket_devices
                        WHERE rowid>? AND rowid<=? ORDER BY rowid LIMIT ?
                    """, (cursor, high, BATCH_SIZE)).fetchall()
                    if not rows:
                        break
                    cursor = rows[-1][0]
                    await asyncio.gather(*(self._send(client, row, payload) for row in rows))
        except TimeoutError:
            log.warning("Wicket push timed out")
        finally:
            self._pending -= 1
