# Krikbuzz Live

A mobile-first match centre for an always-running fictional Chennai vs Mumbai T20. The public match ID is `demo`. Each delivery is committed before broadcast. A new match starts after the chase, and sequence numbers continue across games and restarts.

## Run the demo

Use Python 3.12 or later. In PowerShell, from the project directory, run

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run_local.py
```

Open [the local match centre](http://127.0.0.1:8090). The launcher uses an installed Ollama model named `qwen2.5:1.5b`, starts Ollama on loopback if needed, warms the model and stores match data in `krikbuzz.db`. It does not download a model. If Ollama is installed but the model is missing, use `ollama pull qwen2.5:1.5b` or select another installed local model with `--model`. Use `--port` to change the web port. The model keeps composing commentary while the server runs. Stop the server with Ctrl+C.

For a hosted LLM, set `LLM_KEY`, `LLM_URL` and `LLM_MODEL` in the server environment and run `python server.py`. This entry point defaults to port 8080, host `0.0.0.0` and database `live.db`. Use `HOST=127.0.0.1` for local-only access. On Linux, use `.venv/bin/python`. Only Docker Compose reads `.env` automatically.

Without a provider key, `server.py` displays **Scorecard** mode. It uses instant factual commentary, a limited question grammar, three computed highlights and a local abuse filter. Use the local AI launcher or configure a provider for LLM evaluation.

## Two-minute walkthrough

1. Open the match in two browser profiles. Watch both scores update. Pause the commentary, then resume to see new balls. Use the delivery filter to find boundaries or wickets.
2. Sign up with an email, a name and at least eight password characters. Choose one next-over range. After the pick locks, compare the crowd percentages. Open **My picks** to see the actual total, points and exact picks after settlement.
3. Post a chat message from one account and see it on the other screen. Try a personal insult to demonstrate rejection. The sixth accepted attempt inside ten seconds gets HTTP 429.
4. Ask “Who is the top scorer?”, “How many runs in over 1?”, “What is the powerplay score?” or “स्कोर क्या है?”. Check the cited team, over and sequence. Ask “Who will win?” to demonstrate refusal.
5. Open **Analysis**. Select an over to inspect each ball. During the chase, compare cumulative runs at the same number of legal balls. At the innings break, inspect the three highlights in **Scorecard** or **Analysis**.
6. After the first connected load, take one browser offline for a few balls. Reload offline to view the saved scorecard. Reconnect and open **View recap**. The app checks every missed sequence and lists the latest 60 missed deliveries, with full totals for the gap.
7. Under the score, switch between **English**, **தமிழ்** and **हिन्दी**, then tap **Listen**. The language and **Comedy** switch apply to the live caption, delivery history, missed-ball recap and speech. They stay selected across reloads, including offline. Sound starts only when requested.
8. The mic accepts voice questions. The bell enables wicket notifications after sign-in and permission. The phone navigation keeps Ask and Chat one tap away.

### Commentary and voices

Classic commentary is selected by default. It uses short, complete Tamil and Hindi lines with player names and verified delivery and score details. Comedy remains an optional style with locally stored banter selected by result, delivery streak and chase. English classic mode shows the server’s AI refinements. Language and style changes affect live captions, history, recap and speech.

Tamil Listen uses Sarvam Bulbul v4 Flash when `SARVAM_API_KEY` is configured. Its API key stays on the server. The default Tamil persona is `vijay_ta_narration`; set `SARVAM_TTS_SPEAKER` to another Bulbul v4 Flash persona if you prefer its sound. Without a key, the app uses an installed Tamil device voice and will not read romanized Tamil through an English voice. English uses device voices, and Hindi keeps its existing native or phonetic device fallback. Spoken calls keep only the newest waiting delivery during playback. Changing language cancels the previous reading.

## HTTP and WebSocket contract

All paths in the match section below follow `/api/matches/demo`. Protected calls use `Authorization: Bearer <token>` with JSON request bodies.

| Method and path | Access | Purpose |
| --- | --- | --- |
| GET /api/health | Public | Returns `{"status":"ok"}` |
| GET or POST /api/tts | Public | Reports Tamil TTS availability or returns generated MP3 speech |
| POST /api/auth/signup | Public | `email`, `password`, `name` → token and fan |
| POST /api/auth/login | Public | `email`, `password` → token and user |
| POST /api/auth/logout | Signed in | Revoke this session |
| GET /api/matches | Public | Latest snapshot, next slot, completed innings and stream identity. Add `?include=feed` for current-game commentary |
| GET /ws?matchId=demo&since=42 | Public upgrade | Replay from 43, followed by the live WebSocket stream |
| GET /balls?since=42 | Public | Every delivery with seq greater than 42, streamed in ascending order |
| POST /predictions | Signed in | One-based `innings`, `over` and `bucket` of `0-5`, `6-10` or `11+`. Optional `game` rejects stale requests |
| GET /predictions | Signed in | Identity and last 80 personal picks with actual runs and points |
| GET /poll | Public | Aggregate counts for the open over |
| GET /leaderboard | Public | Current game sorted by points, exact picks, then ID |
| GET /chat | Public | Latest 50 messages |
| POST /chat | Signed in | `text`, 1–280 characters. Abuse returns 422. Rate limit returns 429 |
| POST /ask | Public | `question`, 1–250 characters → answer and source snapshot |
| GET or POST /push | Signed in | VAPID public key or register/remove a browser subscription |
| POST /simulate | Admin | Add one delivery on the primary |

Only `type: "ball"` advances a WebSocket cursor. Other event types are `commentary`, `summary`, `chat`, `leaderboard` and `poll`. A commentary or summary update references the original ball by sequence.

## Engineering walkthrough

### How does replay avoid missing a ball?

A worker registers the socket queue and takes its high-water sequence without yielding. One writer sends committed rows after the supplied cursor through that boundary, in batches of 64. It then drains the queued live events. A full 256-event queue disconnects a lagging client so the rest can continue. The browser reconnects from its last contiguous sequence, detects gaps, ignores obsolete socket callbacks and reloads chat, standings and picks. A persistent stream ID detects a replaced database.

The primary commits to SQLite WAL before fan-out. Each worker serializes an event once for all local fans. Redis Pub/Sub wakes the other worker, which reads the committed rows in order. A 350 ms reconciliation loop recovers missed notifications for balls and chat. Ephemeral poll or model refinements can be refreshed from the API. A separate SQLite lock prevents a second simulator from starting on the same database.

### How are scoring and predictions kept consistent?

The simulator emits a ball about every 2.9 seconds. Its weighted outcomes average about 8.1 runs per six legal balls. It handles dots, singles, twos, threes, fours, sixes, wides and legal wicket deliveries. A wide adds one run and starts the over without incrementing the legal count. Strike rotates on odd runs and at over boundaries. The innings ends after 120 legal balls, ten wickets or a successful chase.

Fours, sixes and wickets each have a distinct scoreboard banner for the duration of the delivery. Reduced-motion preferences suppress the entrance effects. Use **Pace** to choose live, 5 or 8 seconds per ball. Slower playback holds back the scoreboard, commentary, analysis and audio in this tab. Predictions, standings, chat, Ask and wicket notifications follow the live match. The browser still saves every live update and shows how many balls are queued. **Go live**, a page reload, reconnect or more than 256 queued deliveries restores live viewing.

Pick validation and insertion use a write transaction. The unique user/game/innings/over key prevents duplicate submissions, including simultaneous requests on two workers. The first delivery closes an over. The closing ball, actual over runs and awards of 10, 3 or 0 points commit together. A partial final over counts. A future over cancelled by the chase or an all-out is removed. Rankings reset for each game.

### How do you keep the AI from inventing stats?

The server builds verified clauses from one persisted score snapshot. The model chooses clause indices, a supported intent or the amount of context. It cannot insert its own names, numbers or prose. The server rejects malformed plans and unsupported questions. Commentary starts with an immediate line, then the background task persists and broadcasts a refinement for that sequence. Highlights use a fixed headline and two distinct facts.

Local moderation checks common abusive forms before the model. A configured moderator must return an explicit verdict. A timeout or invalid verdict returns 503. The server rechecks the five-message sliding window inside the write transaction after moderation. A small model can still make classification mistakes. Test with the intended languages and provider before a public rollout.

### What breaks first at 100,000 fans?

Fan-out bandwidth, per-socket work, slow readers and reconnect bursts are the first delivery risks. A 1.5 KB ball at 100,000 connections requires roughly 150 MB of outbound payload per ball before transport overhead. An active chat or full standings broadcast can cost more. SQLite serializes writes and the local LLM has limited inference throughput. This build targets a demonstration on one host.

For that scale, separate the sequencer from horizontally scaled gateways. Store deliveries and a transactional outbox in Postgres. Partition events by match, send compact score deltas, cache snapshots, batch replay and limit leaderboard updates to top ranks plus the current user. Use shared atomic quotas, bounded model queues, backpressure and jittered reconnects. Measure p95/p99 end-to-end latency, sequence lag, queue depth, dropped connections and database contention from several regions.

## Accounts and administration

Signup always assigns the fan role. Passwords use scrypt and unique salts. Opaque seven-day tokens are stored as hashes on the server and held in browser session storage. Roles are read from the database on each protected request. After verifying ownership, an operator can promote an existing account using the correct database file, for example

```sh
python -c "import sqlite3; db=sqlite3.connect('krikbuzz.db'); print(db.execute('UPDATE users SET role=? WHERE email=?', ('admin','owner@example.org')).rowcount); db.commit()"
```

Expect one updated row. Sign in again to display the admin simulation control. No default administrator or public promotion endpoint is included.

## Deployment

Copy `.env.example` to `.env` and supply server-side provider settings. Use an OpenAI-compatible chat completions endpoint. One commentary request every 2.9 seconds means about 29,800 calls per day, plus chat, questions and summaries. The provider receives cricket facts, questions and chat text. Set spending limits and a suitable privacy notice before going public.

For Docker Compose, set `SARVAM_API_KEY` in `.env`; for a direct Python launch, set it in the server environment. The app sends short Tamil commentary lines to Sarvam only while a listener has enabled **Listen**. `SARVAM_TTS_MODEL` defaults to `bulbul:v4-flash`, and `SARVAM_TTS_SPEAKER` defaults to `vijay_ta_narration`.

```sh
docker compose up --build -d --wait
```

This starts the primary on loopback port 8080, a second worker on 8081 and internal Redis. Both workers require one host-local database volume for SQLite WAL. Only the primary simulates deliveries. The replica forwards authorized simulation calls. The primary remains a single point of failure. Do not put the SQLite volume on a network filesystem.

For an Internet-facing deployment, point a hostname at the Docker host, set `MATCH_DOMAIN` and a valid `VAPID_SUBJECT` in `.env`, and make TCP ports 80 and 443 available. Then run

```sh
docker compose --profile public up --build -d --wait
```

Caddy handles HTTPS, forwards WebSocket upgrades and balances requests between workers. Keep worker ports bound to loopback. Compose enables `TRUST_GATEWAY` because Caddy overwrites the client-address header. Leave this option off on directly exposed servers. Back up the database using SQLite's backup API. Preserve the VAPID key across restores. The generated identity is stored in the database unless `VAPID_PRIVATE_KEY` is supplied.

The service worker caches the app shell, fonts and graphics. Local storage holds public score data. API responses, credentials and chat are excluded from the service-worker cache. Push requires a supported secure browser and permission. Voice recognition can depend on the browser's own speech service. Test these on the intended phone and origin.

## Verification

Use the virtual environment that installed the dependencies.

```sh
python -m unittest discover -v
python -m pip install playwright==1.66.1
python -m playwright install chromium
python ui_check.py
python live_check.py http://127.0.0.1:8090
```

Set `TEST_REDIS_URL` to a dedicated Redis endpoint for the two optional integration cases. The browser check uses installed Chrome on Windows and Chromium on Linux. Set `BROWSER_CHANNEL=chromium` to use Playwright Chromium on Windows. Tests isolate their databases, trigger real HTTP and socket traffic, and include delayed and invalid provider responses.

The read-only live check opens 50 connections, validates four consecutive balls on each, reconnects one client and checks missed deliveries against HTTP history. Run it against an authorized deployment with clocks synchronized. Local timings exclude public network and proxy latency. The GitHub workflow also provisions Redis, runs the browser test, validates the gateway and smoke-tests both containers.
#   K r i k b u z z - L i v e  
 