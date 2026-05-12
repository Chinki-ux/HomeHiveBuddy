# 🏠 HomeHive — Community Living Assistant

> AI-powered Telegram bot + Admin Dashboard for co-living space management.  
> Built with Python, Flask, SQLite, Firebase, and Gemini AI.

---

## 📌 What is HomeHive?

HomeHive is a smart community management system that lets residents report maintenance issues, participate in polls, and stay updated on events — all through Telegram. Admins get a real-time web dashboard to manage everything.

---

## ✨ Features

| Feature | Description |
|---|---|
| 🎫 Maintenance Tickets | Residents report issues via Telegram chat or voice |
| 🗳️ Community Polls | Create and vote on polls directly in Telegram |
| 📅 Event Management | Plan, track, and manage community events |
| 🤖 AI Responses | Gemini AI understands natural language requests |
| 🎙️ Voice Support | Send voice notes for hands-free reporting |
| 📊 Admin Dashboard | Real-time web dashboard with live updates (SSE) |
| 🔥 Firebase Firestore | Priority categories and AI analytics stored in cloud |
| ⚡ Real-time Updates | Server-Sent Events for instant dashboard refresh |

---

## 🗂️ Project Structure

```
SheBuilds/
├── botfinal.py              # Main Telegram bot
├── api_dashboard.py         # Flask REST API + SSE server
├── ai_priority_system.py    # AI-based ticket priority engine
├── setup_database.py        # Firebase Firestore setup (run once)
├── homehive_dashboard.html  # Admin dashboard UI
├── priority_dashboard.html  # Priority analytics dashboard
├── api_stream_server.js     # Node.js SSE server (optional)
├── tickets.db               # SQLite — tickets & users
├── events.db                # SQLite — events, polls, feedback
├── ServiceAccountKey.json   # Firebase credentials (keep secret!)
├── .env                     # Environment variables (keep secret!)
└── .gitignore               # Ignores secrets from git
```

---

## ⚙️ Setup & Installation

### 1. Clone / Download the project

```bash
cd E:\Desktop\SheBuilds
```

### 2. Install dependencies

```bash
pip install python-telegram-bot python-dotenv firebase-admin google-generativeai flask flask-cors requests speechrecognition pydub
```

### 3. Configure `.env` file

Create a `.env` file in the project root:

```env
TELEGRAM_TOKEN="your_botfather_token"
GEMINI_API_KEY="your_gemini_api_key"
FIREBASE_CRED_PATH="ServiceAccountKey.json"
MANAGEMENT_CHAT_ID="your_telegram_user_id"
BOT_USERNAME=@your_bot_username
OMNIDIM_API_KEY=""
OMNIDIM_BASE_URL=https://api.omnidim.io/v1
DEBUG_MODE=False
MAX_VOICE_DURATION=60
SUPPORTED_AUDIO_FORMATS=ogg,mp3,wav,m4a
TICKET_COLLECTION=tickets
USERS_COLLECTION=users
VOTES_COLLECTION=votes
EVENTS_COLLECTION=events
```

### 4. Add Firebase credentials

- Download `ServiceAccountKey.json` from Firebase Console
- Place it in the project root folder

### 5. Initialize Firebase database

```bash
python setup_database.py
```

---

## 🚀 Running the Project

Open **3 separate terminals** and run:

**Terminal 1 — Telegram Bot:**
```bash
python botfinal.py
```

**Terminal 2 — Flask API:**
```bash
python api_dashboard.py
```

**Terminal 3 — SSE Server (optional):**
```bash
node api_stream_server.js
```

Then open `homehive_dashboard.html` in your browser.

---

## 🤖 Telegram Bot Commands

| Command | Description |
|---|---|
| `/start` | Welcome message |
| `/help` | List all commands |
| `/status` | View your open tickets |
| `/events` | See upcoming events |
| `/maintenance` | Maintenance schedule |
| `/activepolls` | View active polls |
| `/createpoll` | Create a new poll |
| `/results` | View poll results |
| `/feedback <id> <positive/negative>` | Give event feedback |
| `/backup` | Create database backup |

**Natural language also works:**
- *"My kitchen sink is leaking"* → Creates P1 ticket
- *"Is there a movie night this weekend?"* → Shows events
- *"I have a gas leak"* → Emergency alert to admin

---

## 📋 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/health` | Server health check |
| GET | `/api/tickets` | List tickets (paginated) |
| POST | `/api/tickets` | Create new ticket |
| PUT | `/api/tickets/<id>` | Update ticket status |
| GET | `/api/polls` | List polls |
| POST | `/api/polls` | Create poll |
| GET | `/api/events` | List events |
| POST | `/api/events` | Create event |
| GET | `/api/stream` | SSE real-time stream |
| POST | `/webhook/telegram` | Telegram webhook |

**Query parameters:** `page`, `per_page`, `search`, `sort`, `order`, `status`, `priority`

---

## 🔐 Security Notes

- Never commit `.env` or `ServiceAccountKey.json` to GitHub
- Both are listed in `.gitignore` — keep it that way
- Rotate your Telegram token and Gemini key periodically
- Switch Firestore from Test Mode to Production rules before going live

---

## 🛠️ Tech Stack

- **Python 3.13** — Backend & bot
- **python-telegram-bot 22.x** — Telegram integration
- **Flask 3.x** — REST API
- **SQLite** — Local database (tickets, events, polls)
- **Firebase Firestore** — Cloud database (priority rules, analytics)
- **Google Gemini AI** — Natural language understanding
- **SSE (Server-Sent Events)** — Real-time dashboard updates
- **Node.js** — Optional SSE broadcast server
- **HTML/CSS/JS** — Dashboard frontend

---

## 🧪 Testing

```bash
# Start the server first
python api_dashboard.py

# Run tests in another terminal
python test_dashboard.py

# Quick bot test
python test_bot.py
```

---

## 📞 Troubleshooting

**Bot not responding?**
```bash
# Check token in browser
https://api.telegram.org/botYOUR_TOKEN/getMe
```

**Firebase error?**
```bash
# Re-run database setup
python setup_database.py
```

**Dashboard not loading data?**
- Make sure `python api_dashboard.py` is running
- Check browser console for CORS errors
- Verify API URL in dashboard Settings tab

---


---

*HomeHive — Making co-living smarter, one ticket at a time.*