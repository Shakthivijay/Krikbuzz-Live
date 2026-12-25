# Krikbuzz Live — Architecture

This document summarizes the system architecture, data model, realtime replay protocol, grounded AI pipeline, security controls, and scaling trade-offs for **Krikbuzz Live**.

## 1. System Diagram

```mermaid
flowchart TD
    subgraph Client["Web Client (Mobile-First PWA)"]
        UI["Vanilla HTML / CSS / JS\n(Scoreboard, Commentary, Predictions,\nAsk the Match, Fan Chat, Analysis)"]
        SW["Service Worker + localStorage\n(Offline shell & saved snapshot)"]
        Voice["Web Speech API & Audio\n(Voice Ask + EN / TA / HI Radio)"]
    end

    subgraph Gateway["Edge / Deployment"]
        Proxy["Caddy HTTPS Gateway\n(docker-compose --profile public)\nor Render TLS Proxy"]
    end

    subgraph App["Python aiohttp Workers"]
        Primary["Primary Worker (server.py)\nHTTP API + WS Hub + Ball Simulator (2.9s)\n+ Background AI & Push Tasks"]
        Replica["Optional Replica Worker (server.py)\nHTTP API + WS Hub\n(forwards admin /simulate to Primary)"]
        Hub["hub.py\nEvent Dispatcher + 350 ms SQLite Reconciler"]
        AI["assistant_ai.py\nGrounded Clause Planner,\nBounded Q&A & Moderator"]
        Push["notifications.py\nVAPID Web Push Dispatcher"]
    end

    subgraph Data["Persistence & Messaging"]
        DB[("SQLite WAL (live.db)\n+ Producer Lock (.producer.db)")]
        Redis[("Redis Pub/Sub\n(Optional, 2-worker wakeup)")]
    end

    subgraph External["External Services (Optional)"]
        LLM["OpenAI-Compatible LLM\n(Ollama / OpenAI / Groq / OpenRouter)"]
        TTS["Sarvam Bulbul v4 Flash\n(Optional Tamil Neural TTS)"]
        WebPush["Browser Push Services\n(FCM / Mozilla / Apple / WNS)"]
    end

    UI <-->|"HTTPS REST + WSS /ws?matchId=demo&since=seq"| Proxy
    UI --- SW
    UI --- Voice
    Proxy <--> Primary
    Proxy <--> Replica

    Primary --> Hub
    Replica --> Hub
    Primary <-->|"Read/Write"| DB
    Replica <-->|"Read/Write (shared local volume)"| DB
    Hub <-->|"Wakeup notifications"| Redis

    Primary --> AI
    AI -.->|"Index selection & verdict only"| LLM
    Primary -.->|"Server-side key"| TTS
    Primary --> Push
    Push -.->|"Encrypted VAPID payload"| WebPush
```

## 2. Data Model

All state is persisted in SQLite (`PRAGMA journal_mode=WAL`) before any broadcast occurs. A separate exclusive lock file (`<db>.producer.db`) guarantees only one simulator instance writes deliveries to a database.

| Table | Primary Key / Indexes | Purpose |
| --- | --- | --- |
| `users` | `id` (PK), `email` (UNIQUE) | Fan and admin accounts (`id`, `email`, `name`, `salt`, `password` scrypt hash, `role`). Signup always inserts `role='fan'`. |
| `sessions` | `digest` (PK), `session_expiry(expires)` | SHA-256 hashes of opaque 7-day Bearer tokens mapped to `uid` and expiry timestamp. |
| `balls` | `seq` (PK, monotonic integer) | Immutable sequence-ordered delivery log storing the full JSON ball snapshot (`game`, `innings`, `runs`, `wickets`, `legal`, `overs`, `rate`, `bat`, `bowl`, `overTotals`, `commentary`, optional `summary`, `ts`). |
| `innings_end` | `(game, innings)` (PK) | Tracks the final `seq` of each completed innings so first-innings scorecards and highlights load in O(1). |
| `over_results` | `(game, innings, over)` (PK) | Persisted run total per closed over (including partial final overs) used to settle predictions. |
| `picks` | `(uid, game, innings, over)` (PK), `pick_round(game, innings, over)` | One prediction per fan per over (`bucket`: `0-5`, `6-10`, or `11+`, nullable `points`). The composite primary key prevents double submissions under concurrency. |
| `messages` | `rowid` (implicit), `chat_rate(uid, ts)` | Persistent fan chat log (JSON body + Unix timestamp). Also backs the 5-messages-per-10-seconds sliding-window rate limit. |
| `stream` | `id` (PK, singleton row `1`) | Random 16-byte `epoch` hex identifier used by browsers to detect a replaced/reset database. |
| `push_identity` | `id` (PK, singleton row `1`) | Persisted P-256 VAPID private key shared by workers when `VAPID_PRIVATE_KEY` is not supplied. |
| `wicket_devices` | `endpoint` (PK), `wicket_owner(uid)` | Web Push subscriptions (`p256dh`, `auth`), capped at 8 devices per user and restricted to allowlisted push service origins. |

### Key Event Types on `/ws`
Only `type: "ball"` advances a client's replay cursor (`seq`):
- `ball`: committed delivery snapshot with monotonic integer `seq` and millisecond `ts`
- `commentary`: async AI refinement referencing an existing delivery `seq`
- `summary`: async 3-highlight innings recap referencing the closing delivery `seq`
- `chat`: moderated fan chat message with `id`, `uid`, `name`, `text`, `ts`
- `poll`: debounced aggregate prediction counts for the open over
- `leaderboard`: updated current-game standings emitted when an over closes

## 3. Gapless Replay & Realtime Fan-Out

1. When a fan opens `/ws?matchId=demo&since=<seq>`, the worker subscribes a bounded `asyncio.Queue(256)` and snapshots `high = hub.seq` **synchronously with zero `await`** between them.
2. One writer coroutine streams committed `balls` rows with `seq > since AND seq <= high` in batches of 64 (releasing SQLite read transactions between batches).
3. It then drains queued live events, skipping any `ball` with `seq <= since` to eliminate duplicates across the boundary.
4. Each broadcast message is JSON-serialized **once** per worker (`send_local`) and pushed to all local queues. If a slow client fills its 256-event queue, it is disconnected so healthy clients are never stalled.
5. In 2-worker deployments, Redis Pub/Sub wakes the peer worker after commit; durable `balls` and `messages` are read from SQLite in order. A **350 ms reconciliation loop** (`_watchdog`) guarantees recovery even if a Pub/Sub notification is dropped.
6. On the browser side, the client tracks `epoch` + last contiguous `seq`, ignores stale socket callbacks from superseded connections, saves snapshots to `localStorage` for offline reloads, and displays a missed-ball recap after reconnecting.

## 4. Grounded AI Pipeline (Zero-Hallucination Design)

The LLM (`assistant_ai.py`) is **never allowed to generate stats, names, or free-form cricket prose**:

- **Live commentary (non-blocking):** Every delivery immediately emits a deterministic factual line inside the `ball` event. When `LLM_KEY` is configured, a background task sends pre-computed verified lead/detail clauses and asks the model to return **only** `[leadIndex, detailIndex]`. Invalid JSON, out-of-range indices, booleans, or timeouts silently fall back to the deterministic line.
- **Innings summary (3 highlights):** Uses a fixed verified headline plus a list of computed facts; the model returns two distinct zero-based indices.
- **Ask the match:** Normalizes English and common Hindi prompts into a strict topic grammar. Only when no exact rule matches (and all words belong to a bounded vocabulary whitelist) can the model map the prompt to one candidate topic. Unsupported or predictive questions (*"Who will win?"*) return a fixed refusal.
- **Chat moderation:** Applies Unicode NFKC normalization, leetspeak/punctuation collapse, and English/Hindi abuse rules before calling the LLM moderator. An explicit `allow` or `block` verdict is required (`422` on block, `503` on provider timeout/error). The 5-per-10s rate limit is re-checked inside `BEGIN IMMEDIATE` after moderation so concurrent requests cannot bypass it.

## 5. Security & Consistency

- **Authentication:** `scrypt` password hashing (`N=16384, r=8, p=1`) with unique 16-byte salts and constant-time comparison (`secrets.compare_digest`). Sessions store only SHA-256 token digests.
- **Authorization:** Server-side role checks read directly from SQLite on every request; no public role-promotion endpoint exists.
- **Concurrency & Locking:** Prediction validation/insertion (`BEGIN IMMEDIATE` + unique PK) rejects stale overs (`409`) and duplicate picks (`409`) even across two workers. Closing ball commit, over total, prediction awards (`10 / 3 / 0`), and cancelled-over cleanup commit atomically.
- **Browser Hardening:** Strict Content Security Policy (`default-src 'self'`), `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, per-IP auth/ask/TTS throttling, and strict HTTPS origin allowlist for Web Push endpoints with `allow_redirects=False`.

## 6. Trade-offs & Scaling to 100,000 Fans

| Decision | Benefit | Trade-off |
| --- | --- | --- |
| **SQLite WAL (single host)** | Zero external DB setup, ACID commits, simple backup and demo deployment | Single writer serializes commits; requires host-local volume (not NFS) for multi-worker mode |
| **Full snapshot per `ball` event** | Simple client state, easy replay, stateless horizontal reads | ~1.5 KB payload per ball (at 100k fans ≈ 150 MB outbound per ball before framing) |
| **Index-based LLM planning** | Guarantees zero invented stats even with small local models (`qwen2.5:1.5b`) | Less free-form stylistic variety than unconstrained generation |
| **In-memory WS queues (cap 256)** | Protects worker memory and keeps fast fans under 25 ms latency | Very slow clients disconnect and reconnect via replay |
| **Vanilla HTML/CSS/JS frontend** | Fast load, zero bundler, offline PWA shell, strict CSP with local fonts | Manual DOM update code instead of framework reactivity |

### What breaks first at 100,000 concurrent fans — and how to scale it
1. **Fan-out bandwidth & socket overhead:** 1.5 KB × 100,000 fans = ~150 MB per delivery (~52 MB/s at 2.9s intervals). Fix: switch to compact delta updates (`{seq, result, runsDelta, ...}`), cached snapshots, and horizontally scaled stateless WebSocket edge gateways.
2. **SQLite write contention:** Predictions, chat, and ball writes serialize through one writer lock. Fix: move to Postgres with a transactional outbox table, partitioned by `match_id`, and Redis/Kafka fan-out.
3. **Leaderboard & chat amplification:** Broadcasting full standings to 100k clients on every over explodes egress. Fix: publish top-N leaderboard diffs and fetch the viewer's own rank separately; shard/throttle high-volume chat rooms.
4. **LLM throughput & rate-limit state:** Local inference queues saturate under chat bursts, and per-worker IP throttles drift across nodes. Fix: bounded async model queues with circuit breakers and shared atomic rate-limit counters in Redis.
5. **Reconnect storms:** Add jittered exponential backoff (already implemented on the client), CDN-cached history chunks, and p95/p99 latency + queue-depth observability across regions.
