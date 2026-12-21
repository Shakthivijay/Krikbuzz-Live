# Krikbuzz Live

Mobile match centre for a fictional Chennai vs Mumbai T20. Python 3.12, aiohttp, SQLite WAL and browser JavaScript. No frontend build step.

## Start locally on Windows

Extract the ZIP. Open PowerShell in the directory containing server.py.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe server.py
```

Open http://localhost:8080 in two tabs. Select Sign in → Create account to predict and chat. Use separate accounts for competition. The second tab can watch without signing in. Run the test suite with the same interpreter and test_live.py in place of server.py. On Linux use python3.12 and .venv/bin/python.

## Hosting

```sh
docker build -t krikbuzz .
docker run --rm -p 8080:8080 -v krikdata:/data krikbuzz
```

Use one always-on container with a writable persistent volume at /data, TLS and WebSocket upgrade forwarding for /ws. PORT defaults to 8080. Health check GET /api/health. DB defaults to live.db outside Docker. Avoid multiple replicas because each would run its own simulator. The process emits a delivery every 2.5 seconds while running and resumes from disk on restart. There is no public deployment bundled with this project.

## AI configuration

Set LLM_KEY as a server environment secret, LLM_URL to an OpenAI-compatible chat completions endpoint and LLM_MODEL to the provider's model ID. Defaults are https://api.openai.com/v1/chat/completions and gpt-4o-mini. Restart after changing settings. Budget for about 34,560 commentary calls per full day plus questions and chat. The provider receives ball facts, questions and chat text. Never put keys in web/. Without a key, the demo uses local templates, limited question patterns and a basic word filter. Enable the model before evaluating AI moderation. Provider errors fail closed for chat with 503.

## Walkthrough

- **Replay.** GET /api/matches returns the latest snapshot and next prediction slot. The browser bootstraps from GET /api/matches/demo/balls?since=0 or a recent sequence and tracks the last 16 balls locally. Connect to /ws?matchId=demo&since=12 to receive everything after 12. Registration and reading the high-water sequence happen without yielding. A single writer sends stored rows through that boundary, then drains the live queue. A slow consumer exceeding 256 queued events is disconnected and can replay. Only ball events advance the cursor. Chat and leaderboard reload separately.
- **Scoring.** Overs and innings are one-based for predictions. The display uses completed overs and legal balls. Wides count one extra and lock an over immediately. The simulator models dots, 1–4, 6, wides and wickets. It rotates strike, ends at 120 legal balls, ten wickets or a successful chase, and increments game after innings two. Sequence numbers never reset. A unique user/game/innings/over key prevents duplicate picks. The server accepts only the next unopened over. Optional game protects stale submissions. Settlement in the ball transaction awards 10, 3 or 0, including an innings-ending partial over. The leaderboard resets each game.
- **AI grounding.** A ball gets immediate factual text. An asynchronous model chooses among five server-rendered lines for that ball. A commentary event updates the same sequence. Raw model prose never reaches the scoreboard. Ask uses constrained intent classification and current persisted innings statistics. Try “Who is the top scorer?”, “What is the score?”, “Run rate”, “Wickets”, “Target” and “Who will win?”. Unsupported questions get a refusal. End-of-innings highlights are deterministic.
- **Auth.** Signup always creates a fan. Tokens expire after seven days. To grant admin, verify the account owner and run the following on the server against the correct DB, replacing the example email. Sign in again. Admin POST /api/matches/demo/simulate adds one delivery. Never expose database administration over HTTP.

```sh
python -c "import server as s; s.sql('UPDATE users SET role=? WHERE email=?','admin','owner@example.org'); s.db.commit()"
```

- **Offline and voice.** Load once on localhost or HTTPS. The service worker caches the application shell and local storage retains the scorecard. Offline actions require reconnection. Mic uses browser speech recognition when available and requires permission.
- **At 100,000 fans.** Per-socket writes, memory, network bandwidth and reconnect storms are likely bottlenecks. Split the single sequencer from horizontally scaled hubs. Commit to Postgres with an outbox, distribute sequence notifications over Redis, recover gaps from durable rows, bound queues, batch replay and pre-encode payloads. Move chat limits into atomic Redis operations. Add API quotas, session revocation, backups, retention, metrics and external latency tests before production. The current HTTP history endpoint materializes the full requested range.

## Verification

python test_live.py uses an in-memory database and real loopback WebSockets. It checks score arithmetic, authentication, admin permissions, chat limits, moderation, prediction locking and scoring, static routes, answer guardrails, mocked model output, 50 clients across three timer ticks, and reconnect with four missed balls followed by a live one. The latency assertion uses the server timestamp and the client receive time in the same process. It excludes internet and proxy latency. Live model access, Docker hosting, microphone and browser rendering require separate checks.
