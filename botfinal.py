"""
HomeHive Buddy — Telegram Bot
AI-powered community living assistant
"""

import os
import json
import asyncio
import logging
import re
import time
import sqlite3
import tempfile
from datetime import datetime
from typing import Dict, List, Optional
from functools import lru_cache

# Telegram
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, Poll
from telegram.ext import (
    Application, CommandHandler, MessageHandler,
    CallbackQueryHandler, ContextTypes, filters,
    PollAnswerHandler, PollHandler
)

# AI
try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False
    print("⚠️  Gemini AI not installed — AI features disabled")

# Voice
try:
    import requests
    import speech_recognition as sr
    from pydub import AudioSegment
    VOICE_AVAILABLE = True
except ImportError:
    VOICE_AVAILABLE = False
    print("⚠️  Voice libraries not installed — voice features disabled")

from dotenv import load_dotenv
load_dotenv()

# ── Logging ──────────────────────────────────────────────────────────────
logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    level=logging.INFO
)
logger = logging.getLogger("HomeHive")


# ══════════════════════════════════════════════════════
# DATABASE — TICKETS
# ══════════════════════════════════════════════════════

class TicketDatabase:
    def __init__(self, db_path: str = "tickets.db"):
        self.db_path = db_path
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_tables()

    def _init_tables(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                user_id    INTEGER PRIMARY KEY,
                username   TEXT,
                first_name TEXT,
                last_name  TEXT,
                last_seen  TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS tickets (
                ticket_id        TEXT PRIMARY KEY,
                user_id          INTEGER,
                username         TEXT,
                description      TEXT,
                location         TEXT,
                priority         TEXT,
                status           TEXT DEFAULT 'Open',
                created_at       TIMESTAMP,
                is_voice_request INTEGER DEFAULT 0,
                FOREIGN KEY (user_id) REFERENCES users(user_id)
            );
        """)
        self.conn.commit()

    def execute(self, sql: str, params=(), commit: bool = False):
        cur = self.conn.cursor()
        cur.execute(sql, params)
        if commit:
            self.conn.commit()
        return cur

    def close(self):
        self.conn.close()


# ══════════════════════════════════════════════════════
# DATABASE — EVENTS & POLLS
# ══════════════════════════════════════════════════════

class EventDatabase:
    def __init__(self, db_path: str = "events.db"):
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self.cur = self.conn.cursor()
        self._init_tables()

    def _init_tables(self):
        self.conn.executescript("""
            CREATE TABLE IF NOT EXISTS events (
                event_id      TEXT PRIMARY KEY,
                name          TEXT NOT NULL,
                description   TEXT,
                date_time     TEXT,
                location      TEXT,
                creator_id    INTEGER,
                creator_name  TEXT,
                status        TEXT DEFAULT 'planned',
                attendees     INTEGER DEFAULT 0,
                max_attendees INTEGER DEFAULT 50,
                created_at    TEXT
            );
            CREATE TABLE IF NOT EXISTS event_feedback (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id  TEXT,
                user_id   INTEGER,
                user_name TEXT,
                response  TEXT CHECK(response IN ('positive','negative')),
                timestamp DATETIME DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS polls (
                poll_id          TEXT PRIMARY KEY,
                question         TEXT NOT NULL,
                options          TEXT NOT NULL,
                created_by       INTEGER,
                creator_name     TEXT,
                created_at       TEXT,
                status           TEXT DEFAULT 'active',
                votes            TEXT,
                total_votes      INTEGER DEFAULT 0,
                telegram_poll_id TEXT
            );
        """)
        self.conn.commit()

    def create_poll(self, data: dict) -> dict:
        options = data.get("options", ["Yes 👍", "No 👎", "Maybe 🤔"])
        votes   = json.dumps({opt: [] for opt in options})
        now     = datetime.now().isoformat()
        poll_id = data.get("poll_id", f"POLL{int(time.time())}")
        self.cur.execute("""
            INSERT INTO polls (poll_id, question, options, created_by, creator_name,
                               created_at, status, votes, total_votes)
            VALUES (?, ?, ?, ?, ?, ?, 'active', ?, 0)
        """, (
            poll_id, data["question"], json.dumps(options),
            data.get("created_by", 0), data.get("creator_name", "Unknown"),
            data.get("created_at", now), votes,
        ))
        self.conn.commit()
        return {**data, "poll_id": poll_id, "status": "active"}

    def get_poll(self, poll_id: str) -> Optional[dict]:
        self.cur.execute("SELECT * FROM polls WHERE poll_id = ?", (poll_id,))
        row = self.cur.fetchone()
        if not row:
            return None
        d = dict(row)
        d["options"] = json.loads(d["options"])
        d["votes"]   = json.loads(d["votes"]) if d["votes"] else {}
        return d

    def update_poll(self, poll_id: str, updates: dict):
        for k, v in updates.items():
            if k in ("votes", "options") and not isinstance(v, str):
                updates[k] = json.dumps(v)
        set_clause = ", ".join(f"{k}=?" for k in updates)
        self.cur.execute(
            f"UPDATE polls SET {set_clause} WHERE poll_id=?",
            list(updates.values()) + [poll_id]
        )
        self.conn.commit()

    def get_active_polls(self) -> List[dict]:
        self.cur.execute("SELECT * FROM polls WHERE status='active' ORDER BY created_at DESC")
        result = []
        for row in self.cur.fetchall():
            d = dict(row)
            d["options"] = json.loads(d["options"])
            d["votes"]   = json.loads(d["votes"]) if d["votes"] else {}
            result.append(d)
        return result

    def get_events(self, status: str = None) -> List[dict]:
        if status:
            self.cur.execute(
                "SELECT * FROM events WHERE status=? ORDER BY created_at DESC", (status,)
            )
        else:
            self.cur.execute("SELECT * FROM events ORDER BY created_at DESC")
        return [dict(r) for r in self.cur.fetchall()]

    def create_event(self, data: dict) -> dict:
        event_id = data.get("event_id", f"EVT{int(time.time())}")
        self.cur.execute("""
            INSERT INTO events (event_id, name, description, date_time, location,
                                creator_id, creator_name, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, 'planned', ?)
        """, (
            event_id,
            data.get("name", "Event"),
            data.get("description", ""),
            data.get("date_time", ""),
            data.get("location", "TBD"),
            data.get("creator_id", 0),
            data.get("creator_name", "Admin"),
            datetime.now().isoformat()
        ))
        self.conn.commit()
        return {**data, "event_id": event_id}

    def get_recommended_events(self, min_score: float = 0.7) -> list:
        self.cur.execute("""
            SELECT e.event_id, e.name,
                COUNT(CASE WHEN ef.response='positive' THEN 1 END) AS positive,
                COUNT(*) AS total,
                (COUNT(CASE WHEN ef.response='positive' THEN 1 END)*1.0/COUNT(*)) AS score
            FROM events e
            LEFT JOIN event_feedback ef ON e.event_id=ef.event_id
            GROUP BY e.event_id
            HAVING score >= ? OR score IS NULL
            ORDER BY score DESC
        """, (min_score,))
        return [dict(r) for r in self.cur.fetchall()]

    def record_feedback(self, event_id, user_id, user_name, response):
        self.cur.execute(
            "INSERT INTO event_feedback (event_id,user_id,user_name,response) VALUES (?,?,?,?)",
            (event_id, user_id, user_name, response)
        )
        self.conn.commit()

    def close(self):
        self.conn.close()


# ══════════════════════════════════════════════════════
# MAIN BOT CLASS
# ══════════════════════════════════════════════════════

class HomeHiveBuddy:

    URGENT_WORDS   = ["leak","flood","fire","emergency","gas","smoke","electrocution","burst","no water","no power"]
    MAINTENANCE_KW = ["broken","not working","fix","repair","issue","problem","leak","light","wifi","ac","fan","tap","sink","toilet","door","lock","pipe","water","electric","power","switch","socket"]
    EVENT_KW       = ["event","activity","party","meeting","gathering","celebration","outing","trip","brunch","movie","game night"]
    POLL_KW        = ["create poll","make poll","start vote","should we","poll about","vote on","what do you think about"]

    def __init__(self, telegram_token: str, omnidim_api_key: str = None):
        self.token            = telegram_token
        self.omnidim_api_key  = omnidim_api_key
        self.omnidim_base_url = os.getenv("OMNIDIM_BASE_URL", "https://api.omnidim.io/v1")
        self.mgmt_chat_id     = os.getenv("MANAGEMENT_CHAT_ID")
        self.ticket_counter   = 1000
        self.poll_counter     = 1000
        self.ticket_db        = TicketDatabase()
        self.event_db         = EventDatabase()
        self.gemini_model     = None
        self._init_gemini()
        self.application = (
            Application.builder()
            .token(telegram_token)
            .read_timeout(30)
            .write_timeout(30)
            .build()
        )
        self._register_handlers()

    # ── AI Init ───────────────────────────────────────

    def _init_gemini(self):
        key = os.getenv("GEMINI_API_KEY")
        if not GEMINI_AVAILABLE or not key:
            return
        try:
            genai.configure(api_key=key)
            for model_name in ["gemini-1.5-flash", "gemini-1.5-pro", "gemini-pro"]:
                try:
                    self.gemini_model = genai.GenerativeModel(model_name)
                    print(f"✅ Gemini AI initialized ({model_name})")
                    break
                except Exception:
                    continue
        except Exception as e:
            print(f"⚠️  Gemini init failed: {e}")

    # ── Handler Registration ──────────────────────────

    def _register_handlers(self):
        app = self.application
        app.add_handler(CommandHandler("start",       self.cmd_start))
        app.add_handler(CommandHandler("help",        self.cmd_help))
        app.add_handler(CommandHandler("status",      self.cmd_status))
        app.add_handler(CommandHandler("events",      self.cmd_events))
        app.add_handler(CommandHandler("maintenance", self.cmd_maintenance))
        app.add_handler(CommandHandler("activepolls", self.cmd_active_polls))
        app.add_handler(CommandHandler("mypolls",     self.cmd_my_polls))
        app.add_handler(CommandHandler("createpoll",  self.cmd_create_poll))
        app.add_handler(CommandHandler("createevent", self.cmd_create_event))
        app.add_handler(CommandHandler("pollresults", self.cmd_poll_results))
        app.add_handler(CommandHandler("results",     self.cmd_poll_results))
        app.add_handler(CommandHandler("recommended", self.cmd_recommended))
        app.add_handler(CommandHandler("feedback",    self.cmd_feedback))
        app.add_handler(CommandHandler("getchatid",   self.cmd_get_chat_id))
        app.add_handler(CommandHandler("backup",      self.cmd_backup))
        app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.on_message))
        if VOICE_AVAILABLE:
            app.add_handler(MessageHandler(filters.VOICE,          self.on_voice))
            app.add_handler(MessageHandler(filters.Document.AUDIO, self.on_voice))
        app.add_handler(PollAnswerHandler(self.on_poll_answer))
        app.add_handler(PollHandler(self.on_poll_update))
        app.add_handler(CallbackQueryHandler(self.on_callback))

    # ══════════════════════════════════════════════════
    # COMMANDS
    # ══════════════════════════════════════════════════

    async def cmd_start(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        user = update.effective_user
        await self._log_user(user)
        name = user.first_name or "there"
        text = (
            f"👋 Hey {name}! Welcome to *HomeHive*\n\n"
            "I'm your community living assistant. Here's what I can do:\n\n"
            "🔧 *Report an issue*\n"
            "  → Just type what's wrong, e.g.\n"
            "  _\"My kitchen tap is leaking\"_\n"
            "  _\"AC not working in room 204\"_\n\n"
            "🎙️ *Voice messages* are supported too!\n\n"
            "📅 *Events & Polls*\n"
            "  → /events — upcoming events\n"
            "  → /createevent — plan a new event\n"
            "  → /activepolls — community polls\n"
            "  → /createpoll — start a new poll\n\n"
            "📋 *Your tickets*\n"
            "  → /status — check your requests\n\n"
            "Type anything to get started! 🚀"
        )
        await update.message.reply_text(text, parse_mode="Markdown")

    async def cmd_help(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        text = (
            "📖 *HomeHive Commands*\n\n"
            "*Maintenance:*\n"
            "  Just describe your issue naturally\n"
            "  /status — your open tickets\n"
            "  /maintenance — maintenance info\n\n"
            "*Polls:*\n"
            "  /createpoll `<question>` — new poll\n"
            "  /activepolls — all active polls\n"
            "  /mypolls — your polls\n"
            "  /pollresults `<poll_id>` — results\n\n"
            "*Events:*\n"
            "  /events — upcoming events\n"
            "  /createevent — plan a new event\n"
            "  /recommended — top-rated events\n"
            "  /feedback `<event_id>` `positive|negative`\n\n"
            "*Other:*\n"
            "  /getchatid — get this chat ID\n"
            "  /backup — backup databases\n"
        )
        await update.message.reply_text(text, parse_mode="Markdown")

    async def cmd_status(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        uid     = update.effective_user.id
        tickets = await self._get_user_tickets(uid)
        if not tickets:
            await update.message.reply_text(
                "📋 You have no tickets yet.\n\nJust describe any issue and I'll create one for you!"
            )
            return
        lines = ["📋 *Your Tickets:*\n"]
        for t in tickets[:6]:
            emoji = {"Open": "🔴", "In Progress": "🟡", "Resolved": "🟢", "Cancelled": "⚫"}.get(t["status"], "⚪")
            lines.append(
                f"{emoji} *{t['ticket_id']}* — {t['status']}\n"
                f"   📝 {str(t['description'])[:55]}…\n"
                f"   📍 {t['location']} · {self._time_ago(t['created_at'])}"
            )
        await update.message.reply_text("\n\n".join(lines), parse_mode="Markdown")

    async def cmd_events(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        events = self.event_db.get_events()
        if not events:
            await update.message.reply_text(
                "📅 No events scheduled right now.\n\nPlan one with /createevent!"
            )
            return
        lines = ["📅 *Upcoming Events:*\n"]
        for e in events[:5]:
            lines.append(
                f"🎉 *{e['name']}*\n"
                f"   📍 {e.get('location', 'TBD')}\n"
                f"   🕐 {e.get('date_time', 'TBD')}\n"
                f"   {e.get('description', '')[:60]}"
            )
        await update.message.reply_text("\n\n".join(lines), parse_mode="Markdown")

    async def cmd_maintenance(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        text = (
            "🔧 *Maintenance Info*\n\n"
            "*How to report:*\n"
            "Just send me a message describing the issue!\n"
            "e.g. _\"The hallway light is flickering\"_\n\n"
            "*Schedule:*\n"
            "• Inspections — Every Monday\n"
            "• Deep cleaning — First Sunday of month\n"
            "• Equipment check — Bi-weekly\n\n"
            "*Track your request:*\n"
            "→ /status\n\n"
            "🚨 *Emergency?* Call building management directly."
        )
        await update.message.reply_text(text, parse_mode="Markdown")

    async def cmd_active_polls(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        polls = self.event_db.get_active_polls()
        if not polls:
            await update.message.reply_text("🗳️ No active polls right now.\nUse /createpoll to start one!")
            return
        lines = ["🗳️ *Active Polls:*\n"]
        for p in polls[:5]:
            lines.append(
                f"📊 *{p['poll_id']}*\n"
                f"   ❓ {p['question']}\n"
                f"   👥 {p.get('total_votes', 0)} votes · by {p.get('creator_name', '?')}"
            )
        lines.append("\nUse /pollresults `<id>` to see results.")
        await update.message.reply_text("\n\n".join(lines), parse_mode="Markdown")

    async def cmd_my_polls(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        uid = update.effective_user.id
        cur = self.event_db.conn.cursor()
        cur.execute("SELECT * FROM polls WHERE created_by=? ORDER BY created_at DESC", (uid,))
        rows = cur.fetchall()
        if not rows:
            await update.message.reply_text("📊 You haven't created any polls yet.\nTry /createpoll!")
            return
        lines = ["📊 *Your Polls:*\n"]
        for row in rows[:5]:
            d = dict(row)
            lines.append(
                f"🗳️ *{d['poll_id']}* — {d['status']}\n"
                f"   ❓ {d['question']}\n"
                f"   👥 {d.get('total_votes', 0)} votes"
            )
        await update.message.reply_text("\n\n".join(lines), parse_mode="Markdown")

    async def cmd_create_poll(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        if not ctx.args:
            await update.message.reply_text(
                "❓ Please add a question after the command.\n\n"
                "*Example:*\n`/createpoll Should we have a rooftop movie night?`",
                parse_mode="Markdown"
            )
            return
        question = " ".join(ctx.args)
        await self._make_poll(update, question)

    async def cmd_create_event(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        if not ctx.args:
            await update.message.reply_text(
                "📅 *Create New Event*\n\n"
                "Format:\n"
                "`/createevent Name | DD/MM/YYYY | HH:MM | Location | Max people`\n\n"
                "*Example:*\n"
                "`/createevent Holi Party | 25/03/2026 | 19:00 | Terrace Garden | 40`",
                parse_mode="Markdown"
            )
            return
        try:
            parts    = " ".join(ctx.args).split("|")
            name     = parts[0].strip()
            date_str = parts[1].strip() if len(parts) > 1 else ""
            time_str = parts[2].strip() if len(parts) > 2 else "18:00"
            location = parts[3].strip() if len(parts) > 3 else "Community Hall"
            max_att  = int(parts[4].strip()) if len(parts) > 4 else 50
            try:
                dt     = datetime.strptime(f"{date_str} {time_str}", "%d/%m/%Y %H:%M")
                dt_str = dt.isoformat()
            except Exception:
                dt_str = f"{date_str} {time_str}"
            user       = update.effective_user
            event_data = {
                "name":          name,
                "date_time":     dt_str,
                "location":      location,
                "description":   f"Event organized by {user.first_name}",
                "creator_id":    user.id,
                "creator_name":  user.first_name or "Admin",
                "max_attendees": max_att
            }
            event = self.event_db.create_event(event_data)
            await update.message.reply_text(
                f"✅ *Event Created!*\n\n"
                f"🎉 *{name}*\n"
                f"📍 {location}\n"
                f"🕐 {date_str} at {time_str}\n"
                f"👥 Max: {max_att} people\n\n"
                f"🆔 ID: `{event['event_id']}`\n\n"
                f"View all events: /events",
                parse_mode="Markdown"
            )
        except Exception as e:
            await update.message.reply_text(
                f"❌ Error: {e}\n\n"
                "Please use this format:\n"
                "`/createevent Holi Party | 25/03/2026 | 19:00 | Terrace | 40`",
                parse_mode="Markdown"
            )

    async def cmd_poll_results(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        if not ctx.args:
            await update.message.reply_text(
                "Please specify a poll ID.\nExample: `/pollresults POLL1001`",
                parse_mode="Markdown"
            )
            return
        poll_id = ctx.args[0].upper()
        poll    = self.event_db.get_poll(poll_id)
        if not poll:
            await update.message.reply_text(f"❌ Poll `{poll_id}` not found.", parse_mode="Markdown")
            return
        await update.message.reply_text(self._format_poll_results(poll), parse_mode="Markdown")

    async def cmd_recommended(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        events = self.event_db.get_recommended_events(0.7)
        if not events:
            await update.message.reply_text("🌟 No highly-rated events yet. Give feedback with /feedback!")
            return
        lines = ["🌟 *Top-Rated Events:*\n"]
        for e in events:
            score = (e.get("score") or 0) * 100
            lines.append(
                f"🎯 *{e['name']}* — {score:.0f}% positive "
                f"({e.get('positive', 0)}/{e.get('total', 0)} reviews)"
            )
        await update.message.reply_text("\n".join(lines), parse_mode="Markdown")

    async def cmd_feedback(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        if len(ctx.args) < 2:
            await update.message.reply_text(
                "Usage: `/feedback <event_id> positive|negative`",
                parse_mode="Markdown"
            )
            return
        event_id = ctx.args[0]
        response = ctx.args[1].lower()
        if response not in ("positive", "negative"):
            await update.message.reply_text(
                "Response must be `positive` or `negative`.",
                parse_mode="Markdown"
            )
            return
        user  = update.effective_user
        self.event_db.record_feedback(event_id, user.id, user.first_name or "User", response)
        emoji = "👍" if response == "positive" else "👎"
        await update.message.reply_text(
            f"{emoji} Thanks for your feedback on *{event_id}*!",
            parse_mode="Markdown"
        )

    async def cmd_get_chat_id(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        chat = update.effective_chat
        await update.message.reply_text(
            f"🆔 *Chat Information*\n\n"
            f"Chat ID: `{chat.id}`\n"
            f"Type: {chat.type}\n"
            f"Title: {getattr(chat, 'title', 'Private Chat')}\n\n"
            f"Add this ID as `MANAGEMENT_CHAT_ID` in your `.env` file.",
            parse_mode="Markdown"
        )

    async def cmd_backup(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        try:
            import zipfile
            fname = f"homehive_backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
            with zipfile.ZipFile(fname, "w") as z:
                for f in ["tickets.db", "events.db"]:
                    if os.path.exists(f):
                        z.write(f)
            with open(fname, "rb") as fh:
                await update.message.reply_document(fh, caption=f"✅ Backup: {fname}")
            os.remove(fname)
        except Exception as e:
            await update.message.reply_text(f"❌ Backup failed: {e}")

    # ══════════════════════════════════════════════════
    # MESSAGE HANDLER
    # ══════════════════════════════════════════════════

    async def on_message(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        text  = update.message.text or ""
        lower = text.lower()
        await self._log_user(update.effective_user)

        if any(kw in lower for kw in self.POLL_KW):
            await self._make_poll(update, self._extract_poll_question(text))
        elif any(kw in lower for kw in self.MAINTENANCE_KW):
            await self._handle_maintenance(update, text)
        elif any(kw in lower for kw in self.EVENT_KW):
            await self._handle_event_query(update, lower)
        elif any(kw in lower for kw in ["rate", "feedback", "review"]):
            await update.message.reply_text(
                "⭐ To give feedback on an event, use:\n`/feedback <event_id> positive|negative`",
                parse_mode="Markdown"
            )
        elif any(kw in lower for kw in ["vote", "poll"]):
            await update.message.reply_text(
                "🗳️ Check active polls with /activepolls\nCreate a new one with /createpoll"
            )
        elif any(kw in lower for kw in ["hi", "hello", "hey", "namaste", "hii"]):
            name = update.effective_user.first_name or "there"
            await update.message.reply_text(
                f"👋 Hey {name}! How can I help you today?\n\n"
                "Report an issue, check /events, or ask anything!"
            )
        elif any(kw in lower for kw in ["thanks", "thank you", "shukriya", "dhanyawad"]):
            await update.message.reply_text("😊 Happy to help! Let me know if you need anything else.")
        else:
            await self._gemini_general_response(update, text)

    # ══════════════════════════════════════════════════
    # MAINTENANCE
    # ══════════════════════════════════════════════════

    async def _handle_maintenance(self, update: Update, text: str, is_voice: bool = False):
        user      = update.effective_user
        ticket_id = f"T{self.ticket_counter}"
        self.ticket_counter += 1

        location = "Not specified"
        m = re.search(r"(?i)(room|unit|apt|apartment|floor|flat)\s*(\w+)", text)
        if m:
            location = f"{m.group(1).capitalize()} {m.group(2)}"

        classification = await self._classify(text)
        priority       = classification["priority"]
        category       = classification["category"]

        eta = "⚡ *Urgent* — team notified, ETA 1-2 hours" if priority == "P1" \
              else "⏱️ Standard — ETA 4-6 hours or next business day"

        cat_emoji = {
            "plumbing": "🔧", "electrical": "⚡",
            "hvac": "❄️", "security": "🔒", "general": "🏠"
        }.get(category, "🏠")

        msg = (
            f"✅ *Ticket {ticket_id} Created*\n\n"
            f"📝 {text[:100]}\n"
            f"📍 Location: {location}\n"
            f"{cat_emoji} Category: {category.capitalize()}\n"
            f"🚨 Priority: `{priority}`\n"
            f"📌 Status: Open\n\n"
            f"{eta}"
        )

        keyboard = InlineKeyboardMarkup([[
            InlineKeyboardButton("📊 Check Status", callback_data=f"status_{ticket_id}"),
            InlineKeyboardButton("❌ Cancel",       callback_data=f"cancel_{ticket_id}"),
        ]])

        await update.message.reply_text(msg, parse_mode="Markdown", reply_markup=keyboard)
        await self._save_ticket({
            "ticket_id":        ticket_id,
            "user_id":          user.id,
            "username":         user.username or user.first_name or "unknown",
            "description":      text,
            "location":         location,
            "priority":         priority,
            "status":           "Open",
            "created_at":       datetime.now().isoformat(),
            "is_voice_request": int(is_voice)
        })

        if priority == "P1" and self.mgmt_chat_id:
            try:
                await self.application.bot.send_message(
                    chat_id=self.mgmt_chat_id,
                    text=(
                        f"🚨 *P1 ALERT — {ticket_id}*\n\n"
                        f"User: @{user.username or user.first_name}\n"
                        f"Issue: {text[:120]}\n"
                        f"Location: {location}"
                    ),
                    parse_mode="Markdown"
                )
            except Exception as e:
                logger.warning(f"Could not notify admin: {e}")

    # ══════════════════════════════════════════════════
    # EVENT QUERY
    # ══════════════════════════════════════════════════

    async def _handle_event_query(self, update: Update, text: str):
        events = self.event_db.get_events()
        if not events:
            await update.message.reply_text(
                "📅 No events scheduled yet.\n\nPlan one with /createevent 🎉"
            )
            return
        lines = ["📅 *Upcoming Events:*\n"]
        for e in events[:4]:
            lines.append(
                f"🎉 *{e['name']}*\n"
                f"   📍 {e.get('location', 'TBD')} · {e.get('date_time', 'TBD')}\n"
                f"   {e.get('description', '')[:60]}"
            )
        lines.append("\nWant to vote on an event idea? Use /createpoll 🗳️")
        await update.message.reply_text("\n\n".join(lines), parse_mode="Markdown")

    # ══════════════════════════════════════════════════
    # GEMINI RESPONSE
    # ══════════════════════════════════════════════════

    async def _gemini_general_response(self, update: Update, text: str):
        if self.gemini_model:
            try:
                prompt = (
                    "You are HomeHive Buddy, a friendly Telegram assistant for a co-living community. "
                    "Answer the user's query helpfully and briefly (max 3 sentences). "
                    "If unsure, suggest they describe a maintenance issue or check /help.\n\n"
                    f"User: {text}"
                )
                resp = await asyncio.wait_for(
                    self.gemini_model.generate_content_async(prompt), timeout=10
                )
                if resp and resp.text:
                    await update.message.reply_text(resp.text.strip())
                    return
            except Exception as e:
                logger.warning(f"Gemini general response failed: {e}")

        await update.message.reply_text(
            "🤔 I'm not sure about that, but I'm here to help!\n\n"
            "🔧 *Report an issue* — just describe it\n"
            "📅 Check /events for community events\n"
            "🗳️ Use /activepolls to vote\n"
            "📋 Use /status to track your tickets\n"
            "❓ /help for all commands",
            parse_mode="Markdown"
        )

    # ══════════════════════════════════════════════════
    # POLL HELPERS
    # ══════════════════════════════════════════════════

    def _extract_poll_question(self, text: str) -> str:
        text = re.sub(r"(?i)(create|make|start)\s+(a\s+)?(poll|vote)\s*(about\s+)?", "", text).strip()
        text = re.sub(r"(?i)what do you think about\s+", "", text).strip()
        if not text.endswith(("?", "!", ".")):
            text += "?"
        return text.capitalize()

    async def _make_poll(self, update: Update, question: str):
        user    = update.effective_user
        options = ["Yes 👍", "No 👎", "Maybe 🤔"]
        poll_data = {
            "poll_id":      f"POLL{self.poll_counter}",
            "question":     question,
            "options":      options,
            "created_by":   user.id,
            "creator_name": user.first_name or "Unknown",
        }
        self.poll_counter += 1
        self.event_db.create_poll(poll_data)
        sent = await update.message.reply_poll(
            question                = f"🗳️ {question}",
            options                 = options,
            is_anonymous            = False,
            allows_multiple_answers = False
        )
        self.event_db.update_poll(poll_data["poll_id"], {"telegram_poll_id": sent.poll.id})
        await update.message.reply_text(
            f"✅ *Poll Created!*\n\n"
            f"🆔 ID: `{poll_data['poll_id']}`\n"
            f"❓ {question}\n\n"
            f"Results: /pollresults {poll_data['poll_id']}",
            parse_mode="Markdown"
        )

    def _format_poll_results(self, poll: dict) -> str:
        total = poll.get("total_votes", 0)
        lines = [
            f"📊 *Poll Results — {poll['poll_id']}*\n",
            f"❓ {poll['question']}",
            f"👥 Total votes: {total}\n",
        ]
        for opt in poll.get("options", []):
            voters = poll["votes"].get(opt, [])
            count  = len(voters) if isinstance(voters, list) else 0
            pct    = round((count / total) * 100) if total else 0
            bar    = "█" * (pct // 10) + "░" * (10 - pct // 10)
            lines.append(f"• *{opt}*: {count} votes ({pct}%)\n  {bar}")
        return "\n".join(lines)

    # ══════════════════════════════════════════════════
    # VOICE HANDLING
    # ══════════════════════════════════════════════════

    async def on_voice(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        if not VOICE_AVAILABLE:
            await update.message.reply_text("🎤 Voice processing not available. Please type your message.")
            return
        await update.message.reply_text("🎤 Processing your voice message…")
        try:
            voice_obj   = update.message.voice or update.message.audio
            voice_file  = await voice_obj.get_file()
            audio_bytes = await voice_file.download_as_bytearray()
            text        = await self._voice_to_text(bytes(audio_bytes))
            if text:
                await update.message.reply_text(f"🎙️ I heard: _{text}_", parse_mode="Markdown")
                if any(kw in text.lower() for kw in self.MAINTENANCE_KW):
                    await self._handle_maintenance(update, text, is_voice=True)
                elif any(kw in text.lower() for kw in self.EVENT_KW):
                    await self._handle_event_query(update, text.lower())
                elif any(kw in text.lower() for kw in self.POLL_KW):
                    await self._make_poll(update, self._extract_poll_question(text))
                else:
                    await self._gemini_general_response(update, text)
            else:
                await update.message.reply_text(
                    "😕 Couldn't understand the voice. Please try again or type your message."
                )
        except Exception as e:
            logger.error(f"Voice error: {e}")
            await update.message.reply_text("❌ Voice processing failed. Please type your message.")

    async def _voice_to_text(self, audio: bytes) -> Optional[str]:
        if self.omnidim_api_key:
            try:
                r = requests.post(
                    f"{self.omnidim_base_url}/transcribe",
                    headers={
                        "Authorization": f"Bearer {self.omnidim_api_key}",
                        "Content-Type":  "audio/ogg"
                    },
                    data=audio, timeout=30
                )
                if r.status_code == 200:
                    return r.json().get("transcript", "")
            except Exception:
                pass
        try:
            with tempfile.NamedTemporaryFile(suffix=".ogg", delete=False) as f:
                f.write(audio)
                ogg_path = f.name
            wav_path = ogg_path.replace(".ogg", ".wav")
            AudioSegment.from_ogg(ogg_path).export(wav_path, format="wav")
            rec = sr.Recognizer()
            with sr.AudioFile(wav_path) as src:
                data = rec.record(src)
            text = rec.recognize_google(data)
            os.unlink(ogg_path)
            os.unlink(wav_path)
            return text
        except Exception as e:
            logger.error(f"Fallback voice error: {e}")
            return None

    # ══════════════════════════════════════════════════
    # POLL ANSWER / CALLBACK
    # ══════════════════════════════════════════════════

    async def on_poll_answer(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        try:
            pa   = update.poll_answer
            user = pa.user
            cur  = self.event_db.conn.cursor()
            cur.execute("SELECT * FROM polls WHERE telegram_poll_id=?", (pa.poll_id,))
            row = cur.fetchone()
            if not row:
                return
            poll    = dict(row)
            options = json.loads(poll["options"])
            votes   = json.loads(poll["votes"]) if poll["votes"] else {}
            for v in votes.values():
                if isinstance(v, list):
                    v[:] = [x for x in v if x.get("user_id") != user.id]
            for oid in pa.option_ids:
                if oid < len(options):
                    opt = options[oid]
                    votes.setdefault(opt, []).append({
                        "user_id":  user.id,
                        "username": user.username or user.first_name,
                        "voted_at": datetime.now().isoformat()
                    })
            total = sum(len(v) for v in votes.values() if isinstance(v, list))
            self.event_db.update_poll(poll["poll_id"], {"votes": votes, "total_votes": total})
        except Exception as e:
            logger.error(f"Poll answer error: {e}")

    async def on_poll_update(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        pass

    async def on_callback(self, update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        query = update.callback_query
        await query.answer()
        data  = query.data or ""

        if data.startswith("status_"):
            tid = data[7:]
            cur = self.ticket_db.execute("SELECT * FROM tickets WHERE ticket_id=?", (tid,))
            row = cur.fetchone()
            if row:
                t     = dict(row)
                emoji = {"Open": "🔴", "In Progress": "🟡", "Resolved": "🟢"}.get(t["status"], "⚪")
                await query.edit_message_text(
                    f"📊 *Ticket {tid}*\n\n"
                    f"📝 {t['description'][:80]}\n"
                    f"📍 {t['location']}\n"
                    f"🚨 Priority: `{t['priority']}`\n"
                    f"{emoji} Status: {t['status']}\n"
                    f"🕐 {self._time_ago(t['created_at'])}",
                    parse_mode="Markdown"
                )
            else:
                await query.edit_message_text(f"❌ Ticket `{tid}` not found.", parse_mode="Markdown")

        elif data.startswith("cancel_"):
            tid = data[7:]
            self.ticket_db.execute(
                "UPDATE tickets SET status='Cancelled' WHERE ticket_id=?", (tid,), commit=True
            )
            await query.edit_message_text(
                f"❌ Ticket *{tid}* cancelled.\nNeed help again? Just send a message!",
                parse_mode="Markdown"
            )

        elif data.startswith("poll_results_"):
            poll_id = data[13:]
            poll    = self.event_db.get_poll(poll_id)
            if poll:
                await query.edit_message_text(self._format_poll_results(poll), parse_mode="Markdown")

        elif data == "show_polls":
            polls = self.event_db.get_active_polls()
            if polls:
                lines = ["🗳️ *Active Polls:*\n"]
                for p in polls[:4]:
                    lines.append(f"• *{p['poll_id']}*: {p['question']} ({p.get('total_votes', 0)} votes)")
                await query.edit_message_text("\n".join(lines), parse_mode="Markdown")
            else:
                await query.edit_message_text("No active polls right now.")

    # ══════════════════════════════════════════════════
    # AI CLASSIFICATION
    # ══════════════════════════════════════════════════

    async def _classify(self, text: str) -> dict:
        if self.gemini_model:
            try:
                prompt = (
                    "Classify this maintenance request. Reply ONLY with valid JSON, no extra text:\n"
                    f'"{text}"\n\n'
                    '{"priority":"P1 or P2","category":"plumbing|electrical|hvac|security|general"}'
                )
                resp = await asyncio.wait_for(
                    self.gemini_model.generate_content_async(prompt), timeout=8
                )
                if resp and resp.text:
                    raw = resp.text.strip().removeprefix("```json").removesuffix("```").strip()
                    return {**{"priority": "P2", "category": "general"}, **json.loads(raw)}
            except Exception as e:
                logger.warning(f"AI classify failed: {e}")
        return self._rule_classify(text)

    def _rule_classify(self, text: str) -> dict:
        t        = text.lower()
        priority = "P1" if any(w in t for w in self.URGENT_WORDS) else "P2"
        if any(w in t for w in ["water", "pipe", "sink", "toilet", "tap", "drain", "leak", "flood"]):
            category = "plumbing"
        elif any(w in t for w in ["light", "power", "electric", "socket", "switch", "wiring", "breaker"]):
            category = "electrical"
        elif any(w in t for w in ["ac", "heat", "cool", "fan", "hvac", "temperature", "thermostat"]):
            category = "hvac"
        elif any(w in t for w in ["lock", "door", "key", "window", "intercom", "buzzer", "security"]):
            category = "security"
        else:
            category = "general"
        return {"priority": priority, "category": category}

    # ══════════════════════════════════════════════════
    # DB HELPERS
    # ══════════════════════════════════════════════════

    async def _log_user(self, user):
        try:
            self.ticket_db.execute(
                "INSERT OR REPLACE INTO users (user_id,username,first_name,last_name,last_seen) VALUES (?,?,?,?,?)",
                (user.id, user.username, user.first_name, user.last_name, datetime.now().isoformat()),
                commit=True
            )
        except Exception as e:
            logger.error(f"Log user error: {e}")

    async def _save_ticket(self, t: dict):
        try:
            self.ticket_db.execute(
                "INSERT INTO tickets "
                "(ticket_id,user_id,username,description,location,priority,status,created_at,is_voice_request) "
                "VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    t["ticket_id"], t["user_id"], t["username"],
                    t["description"], t["location"], t["priority"],
                    t["status"], t["created_at"], t["is_voice_request"]
                ),
                commit=True
            )
        except Exception as e:
            logger.error(f"Save ticket error: {e}")

    async def _get_user_tickets(self, user_id: int) -> List[dict]:
        try:
            cur  = self.ticket_db.execute(
                "SELECT * FROM tickets WHERE user_id=? ORDER BY created_at DESC", (user_id,)
            )
            cols = [c[0] for c in cur.description]
            return [dict(zip(cols, r)) for r in cur.fetchall()]
        except Exception:
            return []

    def _time_ago(self, ts) -> str:
        try:
            d    = datetime.fromisoformat(str(ts)) if isinstance(ts, str) else ts
            diff = (datetime.now() - d).total_seconds()
            if diff < 60:    return "just now"
            if diff < 3600:  return f"{int(diff/60)}m ago"
            if diff < 86400: return f"{int(diff/3600)}h ago"
            return f"{int(diff/86400)}d ago"
        except Exception:
            return str(ts)[:16]

    # ══════════════════════════════════════════════════
    # RUN
    # ══════════════════════════════════════════════════

    def run(self):
        print("\n🤖 HomeHive Buddy starting up…")
        print("=" * 40)
        print(f"  Telegram Token : ✅ Set")
        print(f"  SQLite DBs     : ✅ tickets.db + events.db")
        print(f"  Gemini AI      : {'✅ Ready' if self.gemini_model else '⚠️  Disabled'}")
        print(f"  Voice          : {'✅ Ready' if VOICE_AVAILABLE else '⚠️  Disabled'}")
        print(f"  Admin Chat     : {self.mgmt_chat_id or '⚠️  Not set'}")
        print("=" * 40)
        print("🚀 Bot is running… Press Ctrl+C to stop\n")
        try:
            self.application.run_polling(
                drop_pending_updates=True,
                allowed_updates=["message", "callback_query", "poll", "poll_answer"]
            )
        except KeyboardInterrupt:
            print("\n🛑 Bot stopped.")
        except Exception as e:
            print(f"\n❌ Fatal error: {e}")
            raise


# ══════════════════════════════════════════════════════
# ENTRY POINT
# ══════════════════════════════════════════════════════

bot = None  # Exposed for api_dashboard.py import

if __name__ == "__main__":
    load_dotenv()
    token = os.getenv("TELEGRAM_TOKEN")
    if not token:
        print("❌ TELEGRAM_TOKEN not set in .env file!")
        exit(1)
    bot = HomeHiveBuddy(
        telegram_token  = token,
        omnidim_api_key = os.getenv("OMNIDIM_API_KEY"),
    )
    bot.run()