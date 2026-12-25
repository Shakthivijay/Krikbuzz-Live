"""HTTP API, delivery sequencer and ordered WebSocket replay for Krikbuzz Live."""

import asyncio
from collections import defaultdict, deque
import copy
import hashlib
from ipaddress import ip_address
import json
import logging
import os
import random
import re
import secrets
import sqlite3
import time

from aiohttp import ClientError, ClientSession, ClientTimeout, web

import assistant_ai as ai
from cricket import advance, bucket, buckets, fresh, hydrate, teams
from hub import Hub
from notifications import Push

db = sqlite3.connect(os.getenv("DB", "live.db"), timeout=1)
db.row_factory = sqlite3.Row
db.executescript("""
PRAGMA journal_mode=WAL;
CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,email UNIQUE,name,salt,password,role);
CREATE TABLE IF NOT EXISTS sessions(digest PRIMARY KEY,uid,expires);
CREATE INDEX IF NOT EXISTS session_expiry ON sessions(expires);
CREATE TABLE IF NOT EXISTS balls(seq INTEGER PRIMARY KEY,data);
CREATE TABLE IF NOT EXISTS picks(uid,game,innings,over,bucket,points,
    PRIMARY KEY(uid,game,innings,over));
CREATE INDEX IF NOT EXISTS pick_round ON picks(game,innings,over);
CREATE TABLE IF NOT EXISTS messages(uid,body,ts);
CREATE INDEX IF NOT EXISTS chat_rate ON messages(uid,ts);
CREATE TABLE IF NOT EXISTS innings_end(game,innings,seq,PRIMARY KEY(game,innings));
CREATE TABLE IF NOT EXISTS over_results(game,innings,over,runs,PRIMARY KEY(game,innings,over));
CREATE TABLE IF NOT EXISTS stream(id INTEGER PRIMARY KEY,epoch TEXT NOT NULL);
INSERT OR IGNORE INTO stream VALUES(1,lower(hex(randomblob(16))));
""")
epoch = db.execute("SELECT epoch FROM stream WHERE id=1").fetchone()[0]


def sql(query, *args):
    return db.execute(query, args)


def snapshot(seq=None):
    if seq is None:
        row = sql("SELECT data FROM balls ORDER BY seq DESC LIMIT 1").fetchone()
    else:
        row = sql("SELECT data FROM balls WHERE seq=?", seq).fetchone()
    if not row:
        return {}
    b = json.loads(row[0])
    if "overTotals" in b:
        return b
    history = []
    for raw, in sql("SELECT data FROM balls WHERE seq<=? ORDER BY seq DESC", b["seq"]):
        ball = json.loads(raw)
        if (ball["game"], ball["innings"]) != (b["game"], b["innings"]):
            break
        history.append(ball)
    return hydrate(reversed(history))


last = snapshot()
# Recover the first scorecard when upgrading in the middle of a chase.
if last and last["innings"] == 2:
    with db:
        sql("""INSERT OR IGNORE INTO innings_end
               SELECT ?,1,seq FROM balls WHERE json_extract(data,'$.innings')=1
               ORDER BY seq DESC LIMIT 1""", last["game"])

fans = set()
background = set()
key = os.getenv("LLM_KEY")
tamil_tts_key = os.getenv("SARVAM_API_KEY")
tamil_tts_model = os.getenv("SARVAM_TTS_MODEL", "bulbul:v4-flash")
tamil_tts_speaker = os.getenv("SARVAM_TTS_SPEAKER", "vijay_ta_narration")
poll_jobs = set()
push = Push(db)
client = None
reply = web.json_response

# Leave scheduling headroom under the demo's three-second delivery limit.
BALL_INTERVAL = 2.9
# Keep the complete outcome set while easing the average scoring rate.
OUTCOMES = tuple(outcome for outcome, weight in (
    ("0", 32), ("1", 34), ("2", 9), ("3", 1), ("4", 10), ("6", 5), ("W", 5), ("Wd", 4)
) for _ in range(weight))


def send_local(event):
    raw = json.dumps(event, separators=(",", ":"))
    item = (event["seq"] if event["type"] == "ball" else None, raw)
    for queue in tuple(fans):
        if queue.full():
            fans.remove(queue)
            queue.get_nowait()
            queue.put_nowait(None)
        else:
            queue.put_nowait(item)


hub = Hub(db, send_local)


def current():
    return last if hub.primary else snapshot()


def board():
    return [dict(r) for r in sql("""
        SELECT users.id,name,sum(points) points,count(points) played,sum(points=10) exact
        FROM picks JOIN users ON uid=id WHERE game=? AND points IS NOT NULL
        GROUP BY uid ORDER BY points DESC,exact DESC,id""", current().get("game", 1))]


def upcoming(b=None):
    b = current() if b is None else b
    if not b:
        return dict(game=1, innings=1, over=1)
    if b["done"]:
        return dict(game=b["game"] + (b["innings"] == 2), innings=3-b["innings"], over=1)
    return dict(game=b["game"], innings=b["innings"], over=b["over"]+1)


def next_state():
    if not last:
        return fresh()
    if last["done"]:
        if last["innings"] == 1:
            return fresh(last["game"], 2, last["runs"]+1)
        return fresh(last["game"]+1)
    return copy.deepcopy(last)


def schedule(coro):
    task = asyncio.create_task(coro)
    background.add(task)

    def finished(t):
        background.discard(t)
        if not t.cancelled() and t.exception():
            logging.error("Background job failed", exc_info=t.exception())

    task.add_done_callback(finished)


async def model(rule, data):
    return await ai.model(client, rule, data, key)


async def ask(question):
    return await ai.ask(question, current(), model)


async def narrate(b):
    b["commentary"] = await ai.commentary(b, model)
    if b["done"]:
        b["summary"] = await ai.summary(b, model)
    with db:
        sql("UPDATE balls SET data=? WHERE seq=?", json.dumps(b), b["seq"])
    hub.publish(dict(type="commentary", seq=b["seq"], text=b["commentary"]))
    if b["done"]:
        hub.publish(dict(type="summary", seq=b["seq"], summary=b["summary"]))


def tick(result=None):
    global last
    b = advance(next_state(), result or random.choice(OUTCOMES))
    b.update(seq=last.get("seq", 0)+1, type="ball", ts=int(time.time()*1000))
    b["commentary"] = ai.line(b)
    if b["done"]:
        b["summary"] = ai.highlights(b)
    settle = b["done"] or not b["started"]
    with db:
        sql("INSERT INTO balls VALUES(?,?)", b["seq"], json.dumps(b, separators=(",", ":")))
        if b["done"]:
            sql("INSERT INTO innings_end VALUES(?,?,?)", b["game"], b["innings"], b["seq"])
        if settle:
            sql("INSERT INTO over_results VALUES(?,?,?,?)",
                b["game"], b["innings"], b["over"], b["overRuns"])
            for n, label in enumerate(buckets):
                gap = abs(n - buckets.index(bucket(b["overRuns"])))
                sql("""UPDATE picks SET points=? WHERE game=? AND innings=? AND over=? AND bucket=?""",
                    [10, 3, 0][gap], b["game"], b["innings"], b["over"], label)
            # An early chase or all-out can cancel a predicted future over.
            if b["done"]:
                sql("DELETE FROM picks WHERE game=? AND innings=? AND points IS NULL",
                    b["game"], b["innings"])
    last = b
    hub.publish(b)
    if settle:
        hub.publish(dict(type="leaderboard", game=b["game"], leaderboard=board()))
    if key:
        schedule(narrate(b))
    if b["result"] == "W":
        schedule(push.wicket(b))
    return b


def replay(seq):
    return [json.loads(r[0]) for r in sql("SELECT data FROM balls WHERE seq>? ORDER BY seq", seq)]


def cursor(req):
    try:
        return min(2**63-1, max(0, int(req.query.get("since", "0"))))
    except ValueError:
        raise web.HTTPBadRequest(text="Use an integer sequence")


def rows_after(seq, high):
    # Release each SQLite read transaction before waiting for slow readers.
    while seq < high:
        batch = sql("SELECT seq,data FROM balls WHERE seq>? AND seq<=? ORDER BY seq LIMIT 64",
                    seq, high).fetchall()
        if not batch:
            return
        for seq, raw in batch:
            yield raw


async def history(req):
    seq = cursor(req)
    high = current().get("seq", 0)
    response = web.StreamResponse(headers={"Content-Type": "application/json", "Cache-Control": "no-store"})
    await response.prepare(req)
    await response.write(b'{"balls":[')
    for i, raw in enumerate(rows_after(seq, high)):
        await response.write((b"," if i else b"") + raw.encode())
        if i % 64 == 63:
            await asyncio.sleep(0)
    await response.write_eof(b"]}")
    return response


async def socket(req):
    if req.query.get("matchId") != "demo":
        raise web.HTTPNotFound()
    since = cursor(req)
    ws = web.WebSocketResponse(heartbeat=20, max_msg_size=8192, compress=False)
    await ws.prepare(req)
    # No await between subscribing and recording the local replay boundary.
    queue = asyncio.Queue(256)
    fans.add(queue)
    high = hub.seq

    async def writer():
        try:
            for i, raw in enumerate(rows_after(since, high)):
                await ws.send_str(raw)
                if i % 32 == 31:
                    await asyncio.sleep(0)
            while (item := await queue.get()) is not None:
                seq, raw = item
                if seq is None or seq > since:
                    await ws.send_str(raw)
        finally:
            await ws.close()

    task = asyncio.create_task(writer())
    try:
        async for _ in ws:
            pass
    finally:
        fans.discard(queue)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    return ws


def error(message, status=400):
    return reply(dict(error=message), status=status)


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def identity(req):
    auth = req.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return sql("""SELECT id,name,email,role FROM users JOIN sessions ON id=uid
                      WHERE digest=? AND expires>?""", digest(auth[7:]), time.time()).fetchone()


attempts = defaultdict(deque)
hash_slots = asyncio.Semaphore(4)


def throttle(req, action, limit):
    now = time.monotonic()
    if len(attempts) > 10000:
        for k in list(attempts):
            if not attempts[k] or attempts[k][-1] <= now-60:
                del attempts[k]
    address = req.remote
    if os.getenv("TRUST_GATEWAY") == "1" and "X-Krikbuzz-Client" in req.headers:
        try:
            address = str(ip_address(req.headers["X-Krikbuzz-Client"]))
        except ValueError:
            pass
    times = attempts[(address, action)]
    while times and times[0] <= now-60:
        times.popleft()
    if len(times) >= limit:
        return True
    times.append(now)
    return False


async def auth(action, d):
    email = d.get("email", "").strip().lower()
    password = d.get("password", "")
    name = d.get("name", "").strip()
    if len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) or not password:
        return error("Enter a valid email and password")
    if action == "signup" and (not 1 <= len(name) <= 40 or len(password) < 8):
        return error("Use a name and at least 8 password characters")
    if action == "signup" and (not name.isprintable() or await ai.moderate(name) != "allow"):
        return error("Choose a respectful display name", 422)
    u = sql("SELECT * FROM users WHERE email=?", email).fetchone()
    salt = u["salt"] if u else secrets.token_bytes(16)
    async with hash_slots:
        hashed = await asyncio.to_thread(hashlib.scrypt, password.encode(), salt=salt, n=16384, r=8, p=1)
    with db:
        if action == "signup":
            try:
                sql("INSERT INTO users VALUES(null,?,?,?,?,'fan')", email, name, salt, hashed)
            except sqlite3.IntegrityError:
                return error("Email already registered", 409)
            u = sql("SELECT * FROM users WHERE email=?", email).fetchone()
        elif not u or not secrets.compare_digest(u["password"], hashed):
            return error("Invalid credentials", 401)
        token = secrets.token_urlsafe(32)
        sql("DELETE FROM sessions WHERE expires<=?", time.time())
        sql("INSERT INTO sessions VALUES(?,?,?)", digest(token), u["id"], time.time()+604800)
    return reply(dict(token=token, user={k: u[k] for k in ("id", "email", "name", "role")}))


def poll(slot):
    counts = dict.fromkeys(buckets, 0)
    counts.update(sql("""SELECT bucket,count(*) FROM picks
                         WHERE game=? AND innings=? AND over=? GROUP BY bucket""",
                      slot["game"], slot["innings"], slot["over"]))
    return dict(type="poll", **slot, counts=counts)


async def publish_poll(slot):
    # One aggregate per burst, even when many users pick at once.
    try:
        await asyncio.sleep(.15)
        if slot == upcoming():
            hub.publish(poll(slot))
    finally:
        poll_jobs.discard(tuple(slot.values()))


def timeline(latest):
    """Keep the initial page load proportional to one T20, even after months of play."""
    fields = ("seq", "innings", "runs", "wickets", "overs", "result", "commentary",
              "bowler", "batter", "over", "legal")
    events = []
    for raw, in sql("SELECT data FROM balls WHERE seq<=? ORDER BY seq DESC", latest["seq"]):
        b = json.loads(raw)
        if b["game"] != latest["game"]:
            break
        events.append({k: b.get(k) for k in fields})
    return events[::-1]


def matches(include_feed=False):
    b = current()
    if not b:
        return error("Starting the simulator", 503)
    cards = [snapshot(r[0]) for r in sql("""SELECT seq FROM innings_end
              WHERE game>=? AND seq<=? ORDER BY seq DESC LIMIT 4""", b["game"]-1, b["seq"])]
    match = dict(id="demo", status="live", teams=teams, epoch=epoch,
                 latest=b, next=upcoming(b), ai=bool(key), completed=cards)
    if include_feed:
        match["feed"] = timeline(b)
    return reply(dict(matches=[match]))


def predict(uid, d):
    if d.get("bucket") not in buckets:
        return error("Invalid bucket")
    with db:
        sql("BEGIN IMMEDIATE")
        slot = upcoming()
        if slot["over"] > 20 or any(type(d.get(k)) != int or d[k] != slot[k]
                                    for k in ("innings", "over")) or d.get("game", slot["game"]) != slot["game"]:
            return error("That over is closed. Choose the next unopened over.", 409)
        try:
            sql("INSERT INTO picks VALUES(?,?,?,?,?,null)", uid, *slot.values(), d["bucket"])
        except sqlite3.IntegrityError:
            return error("Already predicted", 409)
    round_id = tuple(slot.values())
    if round_id not in poll_jobs:
        poll_jobs.add(round_id)
        schedule(publish_poll(slot))
    return reply(dict(**slot, bucket=d["bucket"]))


async def chat(u, body):
    if not 1 <= len(body) <= 280:
        return error("Use 1–280 characters")

    def limited():
        return sql("SELECT count(*) FROM messages WHERE uid=? AND ts>?",
                   u["id"], time.time()-10).fetchone()[0] >= 5

    if limited():
        return error("Five messages per 10 seconds. Try again shortly.", 429)
    verdict = await ai.moderate(body, model if key else None)
    if verdict == "block":
        return error("Keep chat respectful", 422)
    if verdict != "allow":
        return error("Moderation unavailable. Try again shortly.", 503)
    with db:
        sql("BEGIN IMMEDIATE")
        if limited():
            return error("Five messages per 10 seconds. Try again shortly.", 429)
        event = dict(type="chat", uid=u["id"], name=u["name"], text=body, ts=int(time.time()*1000))
        event["id"] = sql("INSERT INTO messages VALUES(?,?,?)",
                          u["id"], json.dumps(event), time.time()).lastrowid
    hub.publish(event)
    return reply(event)


async def api(req):
    action = req.path.rsplit("/", 1)[1]
    if req.method in ("GET", "HEAD"):
        if action == "health":
            return reply({"status": "ok"})
        if action == "matches":
            return matches(req.query.get("include") == "feed")
        if action == "poll":
            return reply(poll(upcoming()))
        if action == "leaderboard":
            return reply(dict(leaderboard=board(), game=current().get("game")))
        if action == "chat":
            data = sql("SELECT rowid,body FROM messages ORDER BY rowid DESC LIMIT 50")
            return reply(dict(messages=[dict(json.loads(body), id=i) for i, body in data][::-1]))
        u = identity(req)
        if not u:
            return error("Sign in first", 401)
        if action == "push":
            return reply(dict(publicKey=push.public_key))
        picks = sql("""SELECT game,innings,over,bucket,points,runs FROM picks
                       LEFT JOIN over_results USING(game,innings,over) WHERE uid=?
                       ORDER BY game DESC,innings DESC,over DESC LIMIT 80""", u["id"])
        return reply(dict(user=dict(u), predictions=[dict(row) for row in picks]))
    try:
        d = await req.json() if req.can_read_body else {}
    except (ValueError, TypeError, UnicodeError):
        return error("Expected JSON")
    if not isinstance(d, dict) or any(k in d and not isinstance(d[k], str) for k in
            ["name", "email", "password", "text", "question"]):
        return error("Invalid fields")
    if action in ("signup", "login"):
        if throttle(req, "auth", 60):
            return error("Too many attempts. Try again in a minute.", 429)
        return await auth(action, d)
    if action == "ask":
        question = d.get("question", "").strip()
        if not 1 <= len(question) <= 250:
            return error("Enter a short question")
        if throttle(req, "ask", 90):
            return error("Try again in a minute.", 429)
        ball = current()
        return reply(dict(answer=await ai.ask(question, ball, model),
                          seq=ball.get("seq"), team=ball.get("team"), overs=ball.get("overs")))
    u = identity(req)
    if not u:
        return error("Sign in first", 401)
    if action == "logout":
        with db:
            sql("DELETE FROM sessions WHERE digest=?", digest(req.headers["Authorization"][7:]))
        return reply(dict(status="ok"))
    if action == "simulate":
        if u["role"] != "admin":
            return error("Admin only", 403)
        if not hub.primary:
            return await hub.simulate(req, client)
        return reply(tick())
    if action == "predictions":
        return predict(u["id"], d)
    if action == "push":
        try:
            if "unsubscribe" in d:
                push.unsubscribe(u["id"], d["unsubscribe"])
            else:
                push.subscribe(u["id"], d.get("subscription"))
        except ValueError as exc:
            return error(str(exc))
        return reply(dict(status="ok"))
    return await chat(u, d.get("text", "").strip())


async def lifecycle(app):
    global client
    async def run():
        while True:
            await asyncio.sleep(BALL_INTERVAL)
            try:
                tick()
            except sqlite3.OperationalError:
                logging.exception("Could not persist delivery, retrying on next tick")

    # A second simulator on the same DB would race the primary for the next seq.
    # Hold a process-scoped lock in a separate file so readers & fan writes continue.
    lock = None
    path = sql("PRAGMA database_list").fetchone()[2]
    if hub.primary and path:
        lock = sqlite3.connect(path + ".producer.db", timeout=0)
        try:
            lock.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError as exc:
            lock.close()
            raise RuntimeError("Another simulator owns this database. Use a replica or a separate DB.") from exc
    client = ClientSession(timeout=ClientTimeout(total=5))
    try:
        await hub.start()
        if hub.primary:
            if not last:
                tick()
            schedule(run())
        yield
    finally:
        jobs = tuple(background)
        for task in jobs:
            task.cancel()
        await asyncio.gather(*jobs, return_exceptions=True)
        await hub.stop()
        await client.close()
        if lock:
            lock.close()


async def home(req):
    return web.FileResponse("web/index.html")


async def voice_info(_req):
    return reply({"tamil": bool(tamil_tts_key)})


async def tamil_tts(req):
    if not tamil_tts_key:
        return error("Tamil speech is not configured.", 503)
    try:
        data = await req.json()
    except (ValueError, TypeError, UnicodeError):
        return error("Expected JSON")
    text = data.get("text") if isinstance(data, dict) else None
    if (not isinstance(text, str) or not 1 <= len(text) <= 300
            or not re.search(r"[\u0B80-\u0BFF]", text)):
        return error("Provide a short Tamil commentary line.")
    if throttle(req, "tamil-tts", 60):
        return error("Tamil speech is busy. Try again shortly.", 429)
    try:
        async with client.post(
            "https://api.sarvam.ai/text-to-speech/stream",
            headers={"api-subscription-key": tamil_tts_key},
            json={
                "text": text,
                "language_code": "ta-IN",
                "model": tamil_tts_model,
                "speaker": tamil_tts_speaker,
                "output_audio_codec": "mp3",
                "speech_sample_rate": 24000,
            },
            timeout=ClientTimeout(total=20),
        ) as upstream:
            if upstream.status != 200:
                logging.warning("Tamil speech provider returned HTTP %s", upstream.status)
                return error("Tamil speech is unavailable right now.", 503)
            audio = await upstream.read()
            if not audio:
                return error("Tamil speech is unavailable right now.", 503)
            return web.Response(body=audio, content_type="audio/mpeg",
                                headers={"Cache-Control": "no-store"})
    except (ClientError, TimeoutError):
        return error("Tamil speech is unavailable right now.", 503)


async def headers(req, response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = (
        "default-src 'self'; object-src 'none'; base-uri 'none'; frame-ancestors 'none'; "
        "connect-src 'self' ws: wss:; media-src 'self' blob:; form-action 'self'"
    )
    if req.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"


app = web.Application(client_max_size=8192)
app.cleanup_ctx.append(lifecycle)
app.on_response_prepare.append(headers)
app.router.add_get("/ws", socket)
app.router.add_get("/api/tts", voice_info)
app.router.add_post("/api/tts", tamil_tts)
app.router.add_get("/api/matches/demo/balls", history)
for path in ("health", "matches", "matches/demo/leaderboard", "matches/demo/chat", "matches/demo/poll",
             "matches/demo/predictions", "matches/demo/push"):
    app.router.add_get("/api/"+path, api)
for path in ("auth/signup", "auth/login", "auth/logout", "matches/demo/predictions",
             "matches/demo/chat", "matches/demo/ask", "matches/demo/simulate", "matches/demo/push"):
    app.router.add_post("/api/"+path, api)
app.router.add_get("/", home)
app.router.add_static("/", "web")

if __name__ == "__main__":
    web.run_app(app, host=os.getenv("HOST", "0.0.0.0"), port=int(os.getenv("PORT", "8080")))
