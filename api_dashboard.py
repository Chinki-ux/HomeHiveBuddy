"""
HomeHive Admin Dashboard API
Flask REST API with SSE real-time updates
"""

from flask import Flask, jsonify, request, Response, send_file
from flask_cors import CORS
import time
import json
import threading
from datetime import datetime
import sqlite3
import uuid
import os
import logging
import requests
from dotenv import load_dotenv

load_dotenv()

# ── Logging ──────────────────────────────────────────────────────────────
logging.basicConfig(
    format='%(asctime)s [%(levelname)s] %(message)s',
    level=logging.INFO
)
logger = logging.getLogger(__name__)

# ── App Setup ─────────────────────────────────────────────────────────────
app = Flask(__name__)
CORS(app, origins="*")

@app.route("/")
def home():
    return send_file("homehive_extension.html")

# ── Database paths ────────────────────────────────────────────────────────
TICKETS_DB = os.getenv("TICKETS_DB", "tickets.db")
EVENTS_DB = os.getenv("EVENTS_DB", "events.db")

# ── SSE Clients ───────────────────────────────────────────────────────────
sse_clients = []
sse_lock = threading.Lock()


# ══════════════════════════════════════════════════════
# DATABASE HELPERS
# ══════════════════════════════════════════════════════

def get_tickets_conn():
    conn = sqlite3.connect(TICKETS_DB)
    conn.row_factory = sqlite3.Row
    return conn

def get_events_conn():
    conn = sqlite3.connect(EVENTS_DB)
    conn.row_factory = sqlite3.Row
    return conn

def parse_int(val, default=1):
    try:
        return int(val)
    except (TypeError, ValueError):
        return default

def rows_to_list(cursor):
    return [dict(row) for row in cursor.fetchall()]


# ══════════════════════════════════════════════════════
# SSE BROADCAST
# ══════════════════════════════════════════════════════

def broadcast(data: dict):
    """Send event to all connected SSE clients."""
    payload = f"data: {json.dumps(data)}\n\n"
    dead = []
    with sse_lock:
        for q in sse_clients:
            try:
                q.put_nowait(payload)
            except Exception:
                dead.append(q)
        for q in dead:
            sse_clients.remove(q)


# ══════════════════════════════════════════════════════
# HEALTH CHECK
# ══════════════════════════════════════════════════════

@app.route("/api/health")
def health():
    try:
        with get_tickets_conn() as c:
            ticket_count = c.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
        with get_events_conn() as c:
            event_count = c.execute("SELECT COUNT(*) FROM events").fetchone()[0]
            poll_count = c.execute("SELECT COUNT(*) FROM polls").fetchone()[0]
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

    return jsonify({
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "counts": {
            "tickets": ticket_count,
            "events": event_count,
            "polls": poll_count,
        },
        "sse_clients": len(sse_clients)
    })


# ══════════════════════════════════════════════════════
# TICKETS
# ══════════════════════════════════════════════════════

@app.route("/api/tickets", methods=["GET"])
def get_tickets():
    try:
        status = request.args.get("status")
        priority = request.args.get("priority")
        search = request.args.get("search", "").strip()
        sort = request.args.get("sort", "created_at")
        order = request.args.get("order", "desc").upper()
        page = parse_int(request.args.get("page", 1))
        per_page = parse_int(request.args.get("per_page", 20))

        allowed_sort = {"created_at", "priority", "status", "ticket_id", "username", "location"}
        if sort not in allowed_sort:
            sort = "created_at"
        if order not in ("ASC", "DESC"):
            order = "DESC"

        where, params = ["1=1"], []
        if status:
            where.append("status = ?")
            params.append(status)
        if priority:
            where.append("priority = ?")
            params.append(priority)
        if search:
            where.append("(description LIKE ? OR location LIKE ? OR username LIKE ? OR ticket_id LIKE ?)")
            s = f"%{search}%"
            params.extend([s, s, s, s])

        where_sql = " AND ".join(where)

        with get_tickets_conn() as conn:
            total = conn.execute(
                f"SELECT COUNT(*) FROM tickets WHERE {where_sql}", params
            ).fetchone()[0]

            rows = rows_to_list(conn.execute(
                f"SELECT * FROM tickets WHERE {where_sql} ORDER BY {sort} {order} LIMIT ? OFFSET ?",
                params + [per_page, (page - 1) * per_page]
            ))

        return jsonify({
            "tickets": rows,
            "page": page,
            "per_page": per_page,
            "total": total,
        })
    except Exception as e:
        logger.exception("GET /api/tickets error")
        return jsonify({"error": str(e)}), 500


@app.route("/api/tickets", methods=["POST"])
def create_ticket():
    try:
        data = request.get_json(force=True)
        ticket_id = "T" + str(int(time.time()))[-6:]

        with get_tickets_conn() as conn:
            conn.execute(
                """INSERT INTO tickets
                   (ticket_id, user_id, username, description, location, priority, status, created_at, is_voice_request)
                   VALUES (?, ?, ?, ?, ?, ?, 'Open', ?, 0)""",
                (
                    ticket_id,
                    data.get("user_id", 0),
                    data.get("username", "admin"),
                    data["description"],
                    data["location"],
                    data.get("priority", "P2"),
                    datetime.now().isoformat(),
                )
            )
            conn.commit()

        broadcast({"type": "new_ticket", "ticket": {
            "id": ticket_id, **data, "status": "Open",
            "created_at": datetime.now().isoformat()
        }})
        return jsonify({"status": "success", "ticket_id": ticket_id})

    except Exception as e:
        logger.exception("POST /api/tickets error")
        return jsonify({"error": str(e)}), 500


@app.route("/api/tickets/<ticket_id>", methods=["PUT"])
def update_ticket(ticket_id):
    try:
        data = request.get_json(force=True)
        status = data.get("status")
        if not status:
            return jsonify({"error": "status required"}), 400

        with get_tickets_conn() as conn:
            conn.execute(
                "UPDATE tickets SET status = ? WHERE ticket_id = ?",
                (status, ticket_id)
            )
            conn.commit()

        broadcast({"type": "status_update", "status": {
            "entity": "ticket", "id": ticket_id, "status": status
        }})
        return jsonify({"status": "success"})

    except Exception as e:
        logger.exception("PUT /api/tickets error")
        return jsonify({"error": str(e)}), 500


@app.route("/api/tickets/<ticket_id>", methods=["DELETE"])
def delete_ticket(ticket_id):
    try:
        with get_tickets_conn() as conn:
            conn.execute("DELETE FROM tickets WHERE ticket_id = ?", (ticket_id,))
            conn.commit()
        return jsonify({"status": "success"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ══════════════════════════════════════════════════════
# POLLS
# ══════════════════════════════════════════════════════

@app.route("/api/polls", methods=["GET"])
def get_polls():
    try:
        status = request.args.get("status")
        search = request.args.get("search", "").strip()
        page = parse_int(request.args.get("page", 1))
        per_page = parse_int(request.args.get("per_page", 20))

        where, params = ["1=1"], []
        if status:
            where.append("status = ?")
            params.append(status)
        if search:
            where.append("question LIKE ?")
            params.append(f"%{search}%")

        where_sql = " AND ".join(where)

        with get_events_conn() as conn:
            total = conn.execute(
                f"SELECT COUNT(*) FROM polls WHERE {where_sql}", params
            ).fetchone()[0]

            rows = rows_to_list(conn.execute(
                f"SELECT * FROM polls WHERE {where_sql} ORDER BY created_at DESC LIMIT ? OFFSET ?",
                params + [per_page, (page - 1) * per_page]
            ))

        for row in rows:
            for field in ("options", "votes"):
                if isinstance(row.get(field), str):
                    try:
                        row[field] = json.loads(row[field])
                    except Exception:
                        pass

        return jsonify({
            "polls": rows,
            "page": page,
            "per_page": per_page,
            "total": total
        })

    except Exception as e:
        logger.exception("GET /api/polls error")
        return jsonify({"error": str(e)}), 500


@app.route("/api/polls", methods=["POST"])
def create_poll():
    try:
        data = request.get_json(force=True)
        poll_id = "POLL" + str(int(time.time()))[-6:]
        options = data.get("options", ["Yes", "No", "Maybe"])
        votes = json.dumps({opt: [] for opt in options})

        with get_events_conn() as conn:
            conn.execute(
                """INSERT INTO polls
                   (poll_id, question, options, created_by, creator_name, created_at, status, votes, total_votes)
                   VALUES (?, ?, ?, ?, ?, ?, 'active', ?, 0)""",
                (
                    poll_id,
                    data["question"],
                    json.dumps(options),
                    data.get("created_by", "admin"),
                    data.get("creator_name", "Admin"),
                    datetime.now().isoformat(),
                    votes,
                )
            )
            conn.commit()

        broadcast({"type": "new_poll", "poll": {
            "id": poll_id,
            "question": data["question"],
            "options": options,
            "status": "active",
            "created_at": datetime.now().isoformat()
        }})
        return jsonify({"status": "success", "poll_id": poll_id})

    except Exception as e:
        logger.exception("POST /api/polls error")
        return jsonify({"error": str(e)}), 500


@app.route("/api/polls/<poll_id>", methods=["PUT"])
def update_poll(poll_id):
    try:
        data = request.get_json(force=True)
        with get_events_conn() as conn:
            conn.execute(
                "UPDATE polls SET status = ? WHERE poll_id = ?",
                (data.get("status", "closed"), poll_id)
            )
            conn.commit()
        return jsonify({"status": "success"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ══════════════════════════════════════════════════════
# EVENTS
# ══════════════════════════════════════════════════════

@app.route("/api/events", methods=["GET"])
def get_events():
    try:
        status = request.args.get("status")
        search = request.args.get("search", "").strip()
        page = parse_int(request.args.get("page", 1))
        per_page = parse_int(request.args.get("per_page", 20))

        where, params = ["1=1"], []
        if status:
            where.append("status = ?")
            params.append(status)
        if search:
            where.append("(name LIKE ? OR location LIKE ? OR description LIKE ?)")
            s = f"%{search}%"
            params.extend([s, s, s])

        where_sql = " AND ".join(where)

        with get_events_conn() as conn:
            total = conn.execute(
                f"SELECT COUNT(*) FROM events WHERE {where_sql}", params
            ).fetchone()[0]

            rows = rows_to_list(conn.execute(
                f"SELECT * FROM events WHERE {where_sql} ORDER BY date_time DESC LIMIT ? OFFSET ?",
                params + [per_page, (page - 1) * per_page]
            ))

        return jsonify({
            "events": rows,
            "page": page,
            "per_page": per_page,
            "total": total
        })

    except Exception as e:
        logger.exception("GET /api/events error")
        return jsonify({"error": str(e)}), 500


@app.route("/api/events", methods=["POST"])
def create_event():
    try:
        data = request.get_json(force=True)
        event_id = "EVT" + str(int(time.time()))[-6:]

        with get_events_conn() as conn:
            conn.execute(
                """INSERT INTO events
                   (event_id, name, date_time, location, description, status, attendees, max_attendees, created_at)
                   VALUES (?, ?, ?, ?, ?, 'planned', 0, ?, ?)""",
                (
                    event_id,
                    data["name"],
                    data["date_time"],
                    data["location"],
                    data.get("description", ""),
                    data.get("max_attendees", 50),
                    datetime.now().isoformat(),
                )
            )
            conn.commit()

        broadcast({"type": "new_event", "event": {
            "id": event_id, **data, "status": "planned",
            "created_at": datetime.now().isoformat()
        }})
        return jsonify({"status": "success", "event_id": event_id})

    except Exception as e:
        logger.exception("POST /api/events error")
        return jsonify({"error": str(e)}), 500


@app.route("/api/events/<event_id>", methods=["PUT"])
def update_event(event_id):
    try:
        data = request.get_json(force=True)
        with get_events_conn() as conn:
            conn.execute(
                "UPDATE events SET status = ? WHERE event_id = ?",
                (data.get("status", "completed"), event_id)
            )
            conn.commit()
        return jsonify({"status": "success"})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ══════════════════════════════════════════════════════
# USERS
# ══════════════════════════════════════════════════════

@app.route("/api/users", methods=["GET"])
def get_users():
    try:
        search = request.args.get("search", "").strip()
        page = parse_int(request.args.get("page", 1))
        per_page = parse_int(request.args.get("per_page", 20))

        where, params = ["1=1"], []
        if search:
            where.append("(username LIKE ? OR first_name LIKE ? OR last_name LIKE ?)")
            s = f"%{search}%"
            params.extend([s, s, s])

        where_sql = " AND ".join(where)

        with get_tickets_conn() as conn:
            try:
                total = conn.execute(
                    f"SELECT COUNT(*) FROM users WHERE {where_sql}", params
                ).fetchone()[0]

                rows = rows_to_list(conn.execute(
                    f"SELECT * FROM users WHERE {where_sql} ORDER BY last_seen DESC LIMIT ? OFFSET ?",
                    params + [per_page, (page - 1) * per_page]
                ))
            except Exception:
                total, rows = 0, []

        return jsonify({
            "users": rows,
            "page": page,
            "per_page": per_page,
            "total": total
        })

    except Exception as e:
        logger.exception("GET /api/users error")
        return jsonify({"error": str(e)}), 500


# ══════════════════════════════════════════════════════
# SSE — REAL-TIME STREAM
# ══════════════════════════════════════════════════════

@app.route("/api/stream")
def sse_stream():
    import queue

    q = queue.Queue()
    with sse_lock:
        sse_clients.append(q)

    def generate():
        yield f"data: {json.dumps({'type': 'connected', 'timestamp': datetime.now().isoformat()})}\n\n"
        try:
            while True:
                try:
                    msg = q.get(timeout=25)
                    yield msg
                except Exception:
                    yield f"data: {json.dumps({'type': 'heartbeat', 'timestamp': datetime.now().isoformat()})}\n\n"
        except GeneratorExit:
            pass
        finally:
            with sse_lock:
                if q in sse_clients:
                    sse_clients.remove(q)

    return Response(
        generate(),
        mimetype="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    )


# ══════════════════════════════════════════════════════
# TELEGRAM WEBHOOK
# ══════════════════════════════════════════════════════

@app.route("/webhook/telegram", methods=["POST"])
def telegram_webhook():
    try:
        data = request.get_json(force=True)

        if "message" in data:
            msg = data["message"]
            user_id = msg.get("from", {}).get("id", 0)
            text = msg.get("text", "")

            # Telegram /start reply
            if text.strip().lower() in ["/start", "/start@HomeHiveBuddyBot"]:
                token = os.getenv("TELEGRAM_TOKEN")

                if not token:
                    logger.error("TELEGRAM_TOKEN is missing")
                    return jsonify({"error": "TELEGRAM_TOKEN missing"}), 500

                response = requests.post(
                    f"https://api.telegram.org/bot{token}/sendMessage",
                    json={
                        "chat_id": user_id,
                        "text": "Welcome to HomeHive Buddy! 🏠\nHow can I help you today?"
                    },
                    timeout=10
                )

                logger.info("Telegram /start response: %s", response.text)
                return jsonify({"status": "ok"})

            # Create ticket for maintenance messages
            if text and any(kw in text.lower() for kw in [
                "broken", "leak", "fix", "issue", "not working", "repair"
            ]):
                ticket_id = "T" + str(int(time.time()))[-6:]

                with get_tickets_conn() as conn:
                    conn.execute(
                        "INSERT INTO tickets (ticket_id, user_id, username, description, location, priority, status, created_at) VALUES (?,?,?,?,?,?,?,?)",
                        (
                            ticket_id,
                            user_id,
                            f"user_{user_id}",
                            text,
                            "Unknown",
                            "P2",
                            "Open",
                            datetime.now().isoformat()
                        )
                    )
                    conn.commit()

                broadcast({
                    "type": "new_ticket",
                    "ticket": {
                        "id": ticket_id,
                        "description": text,
                        "status": "Open"
                    }
                })

        return jsonify({"status": "ok"})

    except Exception as e:
        logger.exception("Webhook error")
        return jsonify({"error": str(e)}), 500


# ══════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════

if __name__ == "__main__":
    logger.info("🚀 HomeHive API starting on http://localhost:5000")
    app.run(debug=False, host="0.0.0.0", port=5000, threaded=True)
