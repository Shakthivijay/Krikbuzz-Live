# 🏏 Krikbuzz Live

### A Real-Time Cricket Match Centre with AI-Powered Commentary

Krikbuzz Live is a mobile-first, real-time cricket match platform built around an always-running fictional Chennai vs Mumbai T20 match.

It combines live ball-by-ball updates, AI-powered commentary, multilingual voice narration, match analysis, fan predictions, live chat and offline support.

Every delivery is committed before broadcast, ensuring reliable updates, sequence-based replay and recovery when users disconnect.

**Demo Match ID:** `demo`

---

## ✨ Features

- 🔴 **Live Scoreboard** – Real-time scores with WebSocket updates.
- 🤖 **AI Commentary** – Context-aware commentary grounded in verified match data.
- 🌐 **Multilingual Support** – English, Tamil and Hindi commentary.
- 🎙️ **Voice Commentary** – Listen to live commentary using text-to-speech.
- 😂 **Comedy Mode** – Optional entertaining cricket commentary.
- 📊 **Match Analysis** – Ball-by-ball analysis and over comparisons.
- 🏆 **Fan Predictions** – Predict next-over runs and earn points.
- 💬 **Live Chat** – Real-time chat with moderation and rate limiting.
- 🧠 **AI Match Assistant** – Ask questions about match statistics.
- 📱 **Offline Support** – View saved scorecards and missed-ball recaps.
- 🔔 **Wicket Notifications** – Browser push notifications.
- 🔄 **Reliable Reconnection** – Replay missed deliveries using sequence numbers.

---

## 🛠️ Tech Stack

| Category | Technologies |
|---|---|
| Backend | Python |
| Frontend | HTML, CSS, JavaScript |
| Database | SQLite |
| Real-time Communication | WebSockets |
| AI / LLM | Ollama, Qwen 2.5 1.5B |
| Hosted LLM | OpenAI-compatible API |
| Text-to-Speech | Sarvam AI Bulbul v4 Flash |
| Cross-worker Communication | Redis Pub/Sub |
| Deployment | Docker, Docker Compose, Caddy |
| Testing | Python unittest, Playwright |

---

## 🚀 Getting Started

### Prerequisites

- Python 3.12 or later
- Git
- Ollama (for local AI commentary)

### 1. Clone the Repository

```bash
git clone YOUR_REPOSITORY_URL
cd Krikbuzz-Live
```

### 2. Create a Virtual Environment

**Windows (PowerShell)**

```powershell
python -m venv .venv
```

### 3. Install Dependencies

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### 4. Set Up the Local AI Model

Install Ollama and pull the model:

```bash
ollama pull qwen2.5:1.5b
```

### 5. Start the Application

```powershell
.\.venv\Scripts\python.exe run_local.py
```

### 6. Open the Application

Visit:

http://127.0.0.1:8090

The application starts the local AI model, initializes the database and begins generating match commentary.

Press `Ctrl + C` to stop the server.

---

## 🤖 AI-Powered Commentary

Krikbuzz Live uses an LLM to generate contextual cricket commentary.

The AI system receives verified match information and selects supported facts to construct commentary.

### How It Works

1. The cricket simulator generates a delivery.
2. The server commits the delivery to SQLite.
3. Verified match information is extracted from the persisted score snapshot.
4. The LLM selects relevant facts and commentary intent.
5. The server validates the generated response.
6. Commentary is persisted and broadcast to connected users.

The model cannot independently introduce player names, scores or statistics into its response.

### Supported AI Features

- Context-aware match commentary.
- Match-related question answering.
- Automatic commentary refinement.
- Match highlights.
- Multilingual commentary support.

---

## 🎙️ Voice Commentary

The application supports speech narration in three languages.

| Language | Voice Provider |
|---|---|
| English | Device voices |
| Tamil | Sarvam AI Bulbul v4 Flash |
| Hindi | Native / phonetic device voices |

Tamil voice narration uses Sarvam AI when an API key is configured.

Add the following environment variables:

```env
SARVAM_API_KEY=your_api_key
SARVAM_TTS_MODEL=bulbul:v4-flash
SARVAM_TTS_SPEAKER=vijay_ta_narration
```

The API key remains on the server.

---

## 🏗️ System Architecture

```text
             Cricket Simulator
                     |
                     v
              SQLite Database
                     |
                     v
              Event Processing
                     |
          +----------+----------+
          |                     |
          v                     v
      WebSocket             AI Commentary
          |                     |
          v                     v
    Connected Users       LLM Validation
                                |
                                v
                         Commentary Update
                                |
                                v
                         WebSocket Broadcast
                                |
                                v
                         Live Match Centre
```

### Real-Time Communication

- WebSockets deliver live match updates.
- Sequence numbers maintain delivery order.
- SQLite WAL ensures committed data is available before broadcasting.
- Redis Pub/Sub coordinates multiple application workers.
- Reconnection logic recovers missed deliveries.

---

## 📡 API Endpoints

| Endpoint | Method | Description |
|---|---|---|
| `/api/health` | GET | Server health check |
| `/api/auth/signup` | POST | Register a new user |
| `/api/auth/login` | POST | User authentication |
| `/api/auth/logout` | POST | Logout |
| `/api/matches` | GET | Fetch match information |
| `/ws` | WebSocket | Live match updates |
| `/balls` | GET | Retrieve ball-by-ball history |
| `/predictions` | GET / POST | Manage predictions |
| `/poll` | GET | Crowd prediction statistics |
| `/leaderboard` | GET | Match leaderboard |
| `/chat` | GET / POST | Live chat |
| `/ask` | POST | Ask match-related questions |
| `/push` | GET / POST | Manage push notifications |
| `/simulate` | POST | Admin match simulation |

---

## 🧪 Testing

Run the unit tests:

```bash
python -m unittest discover -v
```

Install Playwright:

```bash
python -m pip install playwright==1.66.1
python -m playwright install chromium
```

Run UI tests:

```bash
python ui_check.py
```

Run live connection tests:

```bash
python live_check.py http://127.0.0.1:8090
```

---

## 🐳 Docker Deployment

Start the application using Docker Compose:

```bash
docker compose up --build -d --wait
```

For public deployment with HTTPS:

```bash
docker compose --profile public up --build -d --wait
```

Caddy handles HTTPS and WebSocket upgrades.

---

## 📈 Scalability Considerations

The current implementation targets a demonstration on a single host.

For larger deployments, the architecture can be extended with:

- PostgreSQL for persistent match data.
- Horizontally scaled WebSocket gateways.
- Partitioned event streams.
- Redis-based coordination and shared quotas.
- Cached match snapshots.
- Batched event replay.
- Backpressure and reconnect management.
- Distributed AI inference queues.

---

## 🔐 Security

- Password hashing using scrypt.
- Unique password salts.
- Hashed session tokens.
- Role-based access control.
- Chat moderation.
- Request rate limiting.
- Server-side API key management.

---

## 🔮 Future Enhancements

- [ ] Real cricket match data integration.
- [ ] Advanced AI-generated match insights.
- [ ] Improved voice-based match interaction.
- [ ] Player performance analytics.
- [ ] Personalized commentary.
- [ ] Enhanced match prediction models.
- [ ] Production-scale distributed architecture.

---

## 👨‍💻 Project

**Krikbuzz Live** – Real-time cricket meets AI.

Built to explore real-time distributed systems, AI-powered applications, WebSocket communication, multilingual voice interaction and scalable backend architecture.

## Live Deployment

- **Live URL:** https://krikbuzz-live-91hx.onrender.com/ (single-service Docker deployment on Render with HTTPS and WebSockets)
- **Architecture doc:** See [ARCHITECTURE.md](ARCHITECTURE.md) for the Mermaid system diagram, SQLite WAL data model, gapless replay protocol, grounded AI pipeline, security controls, and 100k-fan scaling trade-offs.
- **Environment config:** Copy `.env.example` to `.env` for Docker Compose or configure the variables directly in your host environment (`LLM_URL`, `LLM_MODEL`, `LLM_KEY`, optional `SARVAM_API_KEY`, `VAPID_SUBJECT`, `VAPID_PRIVATE_KEY`). Without `LLM_KEY`, the server runs cleanly in deterministic **Scorecard** mode.

## Test Logins & Admin Role

No default admin credentials are committed or seeded.

- **Fan account:** Sign up directly in the app (or via `POST /api/auth/signup`) with any email, display name, and 8+ character password. Signup always assigns the `fan` role.
- **Admin account (for `POST /api/matches/demo/simulate`):** Promote an existing user locally against the active database file, then sign in again:

```sh
python -c "import sqlite3; db=sqlite3.connect('krikbuzz.db'); print(db.execute('UPDATE users SET role=? WHERE email=?', ('admin','owner@example.org')).rowcount); db.commit()"
```

## Feature Status

| Area | Status | Notes |
| --- | --- | --- |
| M1 · Auth & roles (`fan` / `admin`) | Complete | `scrypt` password hashing, SHA-256 hashed 7-day Bearer tokens, server-side role checks |
| M2 · Live feed & scorecard | Complete | Always-running T20 simulator (`demo`, every 2.9 s), monotonic `seq`, legal-ball overs, CRR/RRR |
| M3 · Realtime WS & gapless replay | Complete | Tested with 50 clients (`11.31 ms` unit / `25.6 ms` live worst-case) and ordered reconnect replay |
| M4 · Predictions & leaderboard | Complete | Locked on first delivery of over, unique per fan/over (`409`), `10 / 3 / 0` pts, live poll & board |
| M5 · Fan chat, rate limit & moderation | Complete | Realtime WS broadcast, 5 msgs / 10 s (`429`), local + LLM abuse filter (`422`) |
| M6 · Grounded AI commentary & Q&A | Complete | Non-blocking index-based commentary & bounded Q&A grammar (zero invented stats; refuses unknowns) |
| M7 · Product quality & accessibility | Complete | Responsive Ultra-Clean Minimal Pro dark/light UI (`320–1440 px`), offline/empty/error states, reduced motion, strict CSP |
| G1 · 2-instance Redis Pub/Sub | Built | Implemented in `hub.py` and `docker-compose.yml`; Redis integration tests skip locally when Redis is unavailable |
| G2 · AI innings summary (3 highlights) | Complete | Persisted on innings end, refined asynchronously with verified fact indices |
| Bonus · Push, offline PWA, Voice Ask | Complete | VAPID wicket alerts, installable offline PWA (`sw.js` + `localStorage`), voice Ask + EN/TA/HI commentary |

*(Note: on Render's free tier without a persistent disk, SQLite state resets on restart or idle spin-down; attach a disk at `/data` or run `docker-compose.yml` for persistent storage.)*

## AI Usage Log

- **Runtime AI:** OpenAI-compatible chat completions (`LLM_URL`, `LLM_KEY`, `LLM_MODEL`; local Ollama `qwen2.5:1.5b` via `run_local.py`) for grounded commentary refinement, 3-highlight innings summaries, freer-phrasing Q&A intent routing, and chat moderation. Falls back to deterministic **Scorecard** mode when `LLM_KEY` is blank. Optional Sarvam Bulbul v4 Flash provides server-side Tamil TTS.
- **Development assistance:** AI coding assistance was used to redesign the frontend theme (`web/style.css`) into the Ultra-Clean Minimal Pro dark/light UI, audit requirements and add form-field `id`/`name` accessibility attributes (`web/index.html`), align `ui_check.py` with the Classic commentary default, run Playwright visual/overflow verification, and draft `ARCHITECTURE.md` and these submission README sections.
