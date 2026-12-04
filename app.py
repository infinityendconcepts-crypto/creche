"""Live Kidz — crèche management system.

A single-centre, multi-role application built from the Live Kidz specification v1.0.
Roles: platform administrator, centre administrator, teacher, parent and a
restricted child play mode.
"""

from __future__ import annotations

import calendar
import json
import os
import re
import secrets
import sqlite3
import uuid
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from functools import wraps
from pathlib import Path
from urllib.request import Request, urlopen

from flask import (
    Flask, Response, abort, flash, g, jsonify, redirect, render_template, request,
    send_from_directory, session, url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from urllib.parse import urlencode, urlparse

import reporting

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = Path(os.environ.get("LIVEKIDZ_DB", BASE_DIR / "livekidz.db"))
STARTER_PASSWORD = "LiveKidz123!"

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("LIVEKIDZ_SECRET", "live-kidz-secret-change-me"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=100 * 1024 * 1024,  # 100 MB video uploads
)
ASSET_VERSION = os.environ.get("LIVEKIDZ_ASSET_VERSION", "20261204-2")

VIDEO_UPLOAD_DIR = BASE_DIR / "uploads" / "videos"
VIDEO_EXTENSIONS = {".mp4", ".webm", ".ogg", ".mov", ".m4v"}
VIDEO_MIME = {
    ".mp4": "video/mp4", ".webm": "video/webm", ".ogg": "video/ogg",
    ".mov": "video/quicktime", ".m4v": "video/x-m4v",
}
AI_API_KEY = os.environ.get("OPENAI_API_KEY") or os.environ.get("LIVEKIDZ_AI_API_KEY", "")
AI_MODEL = os.environ.get("LIVEKIDZ_AI_MODEL", "gpt-4o-mini")
AI_ENDPOINT = "https://api.openai.com/v1/chat/completions"

ROLE_LABELS = {
    "platform_admin": "Platform administrator",
    "centre_admin": "Centre administrator",
    "teacher": "Teacher",
    "parent": "Parent / guardian",
    "child": "Child play mode",
}

DOMAINS = ["Language", "Numeracy", "Motor", "Social-emotional", "Creative"]
LEVELS = {
    "not_yet": "Not yet observed",
    "emerging": "Emerging",
    "developing": "Developing",
    "demonstrated": "Demonstrated",
}
LEVEL_ORDER = ["not_yet", "emerging", "developing", "demonstrated"]
CATEGORIES = [
    "Literacy", "Mathematics", "Science & discovery",
    "Creativity", "Social & emotional", "Logical thinking",
]
BILLING_CYCLES = {
    "monthly": "Monthly",
    "weekly": "Weekly",
    "daily": "Daily",
    "term": "Per term",
    "annual": "Annual",
}

INVOICE_STATUSES = {
    "due": "Due",
    "overdue": "Overdue",
    "paid": "Paid",
    "cancelled": "Cancelled",
}

FINANCE_QUOTES = [
    ("A budget is telling your money where to go instead of wondering where it went.", "Dave Ramsey"),
    ("The art is not in making money, but in keeping it.", "Proverb"),
    ("Small savings today build big opportunities for little learners tomorrow.", "Live Kidz"),
    ("Good financial records are the quiet backbone of a caring centre.", "Live Kidz"),
    ("Plan carefully, spend wisely, and invest in what matters most — children.", "Live Kidz"),
    ("Every rand accounted for is a promise kept to families.", "Live Kidz"),
    ("Clarity in fees builds trust with families.", "Live Kidz"),
]

ATTENDANCE_LABELS = {
    "expected": "Expected",
    "present": "Present",
    "late": "Late",
    "absent": "Absent",
    "collected": "Collected",
}

HEALTH_TYPES = {
    "illness": "Illness",
    "allergy": "Allergy reaction",
    "injury": "Injury",
    "medication": "Medication given",
    "check": "Health check",
}

HEALTH_STATUSES = {
    "open": "Open",
    "monitoring": "Monitoring",
    "resolved": "Resolved",
}

GENERATION_TYPES = {
    "lesson": "Lesson plan",
    "content": "Story & activity pack",
    "game": "Playable game",
}
MODULE_STATUSES = {
    "draft": "Draft",
    "review": "Review",
    "published": "Published",
    "archived": "Archived",
}


# --------------------------------------------------------------------------
# Database helpers
# --------------------------------------------------------------------------
def get_db() -> sqlite3.Connection:
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def ensure_fee_plan_status_column():
    """Lightweight migration for databases created before plan archiving."""
    if not DB_PATH.exists():
        return
    with sqlite3.connect(DB_PATH) as conn:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "fee_plan" not in tables:
            return
        columns = {r[1] for r in conn.execute("PRAGMA table_info(fee_plan)")}
        if "status" not in columns:
            conn.execute("ALTER TABLE fee_plan ADD COLUMN status TEXT NOT NULL DEFAULT 'active'")


ensure_fee_plan_status_column()


def ensure_password_reset_columns():
    """Lightweight migration for password reset token storage."""
    if not DB_PATH.exists():
        return
    with sqlite3.connect(DB_PATH) as conn:
        tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if "user" not in tables:
            return
        columns = {r[1] for r in conn.execute("PRAGMA table_info(user)")}
        if "reset_token" not in columns:
            conn.execute("ALTER TABLE user ADD COLUMN reset_token TEXT")
        if "reset_expires" not in columns:
            conn.execute("ALTER TABLE user ADD COLUMN reset_expires TEXT")


ensure_password_reset_columns()


def parse_money_to_cents(value):
    """Parse a friendly currency input such as 'R 3,200.50' into cents."""
    raw = re.sub(r"[^\d.,]", "", str(value or ""))
    if not raw:
        return None
    if "," in raw and "." in raw:
        raw = raw.replace(",", "")
    elif "," in raw and not re.fullmatch(r"\d+,\d{1,2}", raw):
        raw = raw.replace(",", "")
    elif "," in raw:
        raw = raw.replace(",", ".")
    try:
        amount = Decimal(raw)
    except InvalidOperation:
        return None
    if amount <= 0:
        return None
    return int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def q(sql: str, args: tuple = ()) -> list[sqlite3.Row]:
    return get_db().execute(sql, args).fetchall()


def q1(sql: str, args: tuple = ()):
    return get_db().execute(sql, args).fetchone()


def run(sql: str, args: tuple = ()) -> int:
    db = get_db()
    cur = db.execute(sql, args)
    db.commit()
    return cur.lastrowid


def scalar(sql: str, args: tuple = (), default=0):
    row = q1(sql, args)
    if row is None:
        return default
    value = row[0]
    return default if value is None else value


def audit(action: str, entity: str = "", entity_id=None, detail: str = ""):
    user = current_user()
    run(
        "INSERT INTO audit_event (tenant_id, actor_id, action, entity, entity_id, detail) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            user["tenant_id"] if user else None,
            user["id"] if user else None,
            action, entity, entity_id, detail,
        ),
    )


def notify(user_ids, title: str, body: str = "", link: str = "", kind: str = "info"):
    for uid in set(user_ids):
        run(
            "INSERT INTO notification (user_id, title, body, link, kind) VALUES (?, ?, ?, ?, ?)",
            (uid, title, body, link, kind),
        )


# --------------------------------------------------------------------------
# Auth
# --------------------------------------------------------------------------
def current_user():
    if "user" in g:
        return g.user
    uid = session.get("uid")
    g.user = q1("SELECT * FROM user WHERE id = ? AND status = 'active'", (uid,)) if uid else None
    return g.user


def role_home(user=None):
    user = user or current_user()
    if not user:
        return url_for("login")
    return {
        "platform_admin": url_for("platform_home"),
        "centre_admin": url_for("admin_home"),
        "teacher": url_for("today"),
        "parent": url_for("parent_home"),
    }.get(user["role"], url_for("login"))


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not current_user():
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def require_roles(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = current_user()
            if not user:
                return redirect(url_for("login", next=request.path))
            if user["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


@app.errorhandler(403)
def forbidden(_e):
    return render_template("error.html", code=403,
                           message="You do not have permission to open that page."), 403


@app.errorhandler(404)
def not_found(_e):
    return render_template("error.html", code=404,
                           message="We could not find that page."), 404


@app.route("/login", methods=["GET", "POST"])
def login():
    if current_user():
        return redirect(role_home())
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = q1("SELECT * FROM user WHERE lower(email) = ?", (email,))
        if not user or not check_password_hash(user["password_hash"], password):
            flash("That email and password combination did not match.", "error")
        elif user["status"] != "active":
            flash("This account is no longer active. Please contact your centre administrator.", "error")
        else:
            session.clear()
            session["uid"] = user["id"]
            run("UPDATE user SET last_login_at = CURRENT_TIMESTAMP, reset_token=NULL, reset_expires=NULL WHERE id = ?", (user["id"],))
            audit("signed in", "user", user["id"])
            return redirect(request.args.get("next") or role_home(user))
    return render_template("login.html")


@app.get("/forgot-password")
def forgot_password():
    return render_template("forgot_password.html")


@app.post("/forgot-password")
def forgot_password_request():
    email = request.form.get("email", "").strip().lower()
    user = q1("SELECT * FROM user WHERE lower(email) = ?", (email,))
    generic = "If that email is registered, a password reset link has been requested."
    if user:
        token = secrets.token_urlsafe(24)
        expires = datetime.now() + timedelta(minutes=60)
        run(
            "UPDATE user SET reset_token=?, reset_expires=? WHERE id=?",
            (token, expires.isoformat(timespec="seconds"), user["id"]),
        )
        audit("requested password reset", "user", user["id"], email)
        flash(generic, "info")
        return redirect(url_for("reset_password", token=token))
    flash(generic, "info")
    return render_template("forgot_password.html")


@app.get("/reset-password/<token>")
def reset_password(token):
    user = q1("SELECT * FROM user WHERE reset_token=?", (token,))
    valid = bool(user) and bool(user["reset_expires"]) and datetime.fromisoformat(str(user["reset_expires"])) > datetime.now()
    return render_template("reset_password.html", token=token, valid=bool(valid))


@app.post("/reset-password/<token>")
def reset_password_confirm(token):
    user = q1("SELECT * FROM user WHERE reset_token=?", (token,))
    valid = bool(user) and bool(user["reset_expires"]) and datetime.fromisoformat(str(user["reset_expires"])) > datetime.now()
    password = request.form.get("password", "")
    if not valid:
        flash("This password reset link is invalid or has expired.", "error")
        return redirect(url_for("reset_password", token=token))
    if len(password) < 8:
        flash("Password must be at least 8 characters long.", "error")
        return redirect(url_for("reset_password", token=token))
    if password != request.form.get("confirm", ""):
        flash("New passwords do not match.", "error")
        return redirect(url_for("reset_password", token=token))
    run(
        "UPDATE user SET password_hash=?, reset_token=NULL, reset_expires=NULL WHERE id=?",
        (generate_password_hash(password), user["id"]),
    )
    audit("password reset completed", "user", user["id"], token)
    flash("Password updated successfully. You can sign in now.", "success")
    return redirect(url_for("login"))


@app.post("/quick-login")
@app.post("/demo-login")
def quick_login():
    email = request.form.get("email", "").strip().lower()
    user = q1("SELECT * FROM user WHERE lower(email) = ?", (email,))
    if not user:
        abort(404)
    session.clear()
    session["uid"] = user["id"]
    run("UPDATE user SET last_login_at = CURRENT_TIMESTAMP WHERE id = ?", (user["id"],))
    audit("signed in via quick link", "user", user["id"])
    return redirect(role_home(user))


@app.route("/logout")
def logout():
    if current_user():
        audit("signed out", "user", current_user()["id"])
    session.clear()
    flash("You have been signed out safely.", "success")
    return redirect(url_for("login"))


@app.post("/switch-centre")
@require_roles("platform_admin")
def switch_centre():
    flash("Tenant switching is available from the platform console.", "info")
    return redirect(url_for("platform_home"))


# --------------------------------------------------------------------------
# Template helpers
# --------------------------------------------------------------------------
@app.context_processor
def inject_globals():
    user = current_user()
    unread = 0
    if user:
        unread = scalar("SELECT count(*) FROM notification WHERE user_id = ? AND read_at IS NULL", (user["id"],))
    centre = None
    if user and user["centre_id"]:
        centre = q1("SELECT * FROM centre WHERE id = ?", (user["centre_id"],))
    elif user:
        centre = q1("SELECT * FROM centre ORDER BY id LIMIT 1")

    def nav_items():
        if not user:
            return []
        role = user["role"]
        if role == "platform_admin":
            return [
                ("Platform overview", "platform_home", "🛰️", "platform_home"),
                ("Tenants & plans", "platform_tenants", "🏢", "platform_tenants"),
                ("Service health", "platform_health", "💚", "platform_health"),
            ]
        if role == "centre_admin":
            return [
                ("Overview", "admin_home", "🏠", "admin_home"),
                ("Children", "admin_children", "🧒", "admin_children"),
                ("Classes", "admin_classes", "🎨", "admin_classes"),
                ("Staff", "admin_staff", "👩‍🏫", "admin_staff"),
                ("Attendance", "attendance_board", "✅", "attendance_board"),
                ("Health", "health_board", "🩺", "health_board"),
                ("Learning", "learning_home", "📚", "learning_home"),
                ("Games", "games_catalogue", "🎮", "games_catalogue"),
                ("Messages", "messages_home", "💬", "messages_home"),
                ("Calendar", "calendar_home", "📅", "calendar_home"),
                ("Finance", "admin_finance", "💳", "admin_finance"),
                ("Reports", "admin_reports", "📈", "admin_reports"),
                ("Settings", "admin_settings", "⚙️", "admin_settings"),
            ]
        if role == "teacher":
            return [
                ("Today", "today", "☀️", "today"),
                ("My classes", "teacher_classes", "🎨", "teacher_classes"),
                ("Attendance", "attendance_board", "✅", "attendance_board"),
                ("Health", "health_board", "🩺", "health_board"),
                ("Learning", "learning_home", "📚", "learning_home"),
                ("Observations", "observations_home", "🌱", "observations_home"),
                ("Games", "games_catalogue", "🎮", "games_catalogue"),
                ("Messages", "messages_home", "💬", "messages_home"),
                ("Calendar", "calendar_home", "📅", "calendar_home"),
            ]
        return [
            ("Home", "parent_home", "🏠", "parent_home"),
            ("My children", "parent_children", "🧒", "parent_children"),
            ("Health", "parent_health", "🩺", "parent_health"),
            ("Learning", "parent_learning", "📚", "parent_learning"),
            ("Messages", "messages_home", "💬", "messages_home"),
            ("Calendar", "calendar_home", "📅", "calendar_home"),
            ("Fees", "parent_fees", "💳", "parent_fees"),
            ("More", "parent_more", "✨", "parent_more"),
        ]

    return dict(
        user=user, unread=unread, centre=centre, nav_items=nav_items(),
        role_labels=ROLE_LABELS, domains=DOMAINS, levels=LEVELS,
        level_order=LEVEL_ORDER, categories=CATEGORIES, today=date.today().isoformat(),
        attendance_labels=ATTENDANCE_LABELS,
        health_types=HEALTH_TYPES, health_statuses=HEALTH_STATUSES,
        generation_types=GENERATION_TYPES, module_statuses=MODULE_STATUSES,
        billing_cycles=BILLING_CYCLES, invoice_statuses=INVOICE_STATUSES,
        video_extensions=", ".join(sorted(VIDEO_EXTENSIONS)), ai_enabled=bool(AI_API_KEY),
        is_direct_video=is_direct_video, asset_version=ASSET_VERSION,
    )


@app.template_filter("money")
def money(cents):
    try:
        return f"R {int(cents) / 100:,.2f}"
    except (TypeError, ValueError):
        return "R 0.00"


@app.template_filter("shortdate")
def shortdate(value):
    if not value:
        return "—"
    try:
        return datetime.fromisoformat(str(value)[:10]).strftime("%d %b %Y")
    except ValueError:
        return str(value)


@app.template_filter("nice_day")
def nice_day(value):
    if not value:
        return "—"
    try:
        d = datetime.fromisoformat(str(value)[:10]).date()
    except ValueError:
        return str(value)
    if d == date.today():
        return "Today"
    if d == date.today() - timedelta(days=1):
        return "Yesterday"
    return d.strftime("%a %d %b")


@app.template_filter("initials")
def initials(first="", last=""):
    return f"{(first or ' ')[0]}{(last or ' ')[0]}".upper().strip()


@app.template_filter("age")
def age_filter(dob):
    try:
        born = datetime.fromisoformat(str(dob)[:10]).date()
    except (ValueError, TypeError):
        return ""
    today_ = date.today()
    years = today_.year - born.year - ((today_.month, today_.day) < (born.month, born.day))
    if years < 2:
        months = (today_.year - born.year) * 12 + today_.month - born.month
        return f"{max(months, 0)} mo"
    return f"{years} yrs"


@app.template_filter("clock")
def clock(value):
    if not value:
        return "—"
    return str(value)[11:16] if len(str(value)) >= 16 else str(value)


@app.template_filter("prettyjson")
def prettyjson(value):
    try:
        return json.dumps(json.loads(value or "{}"), indent=2, ensure_ascii=False)
    except (TypeError, ValueError):
        return str(value or "")


@app.template_filter("video_embed")
def video_embed(value):
    """Turn common video links into a privacy-friendly embed URL."""
    if not value:
        return ""
    url = str(value).strip()
    host = (urlparse(url).hostname or "").lower().replace("www.", "")
    if host in ("youtube.com", "m.youtube.com", "music.youtube.com"):
        match = re.search(r"[?&]v=([A-Za-z0-9_-]{6,})", url)
        if match:
            return f"https://www.youtube-nocookie.com/embed/{match.group(1)}"
    if host == "youtu.be":
        match = re.match(r"youtu\.be/([A-Za-z0-9_-]{6,})", host + "/" + urlparse(url).path.lstrip("/"))
        if match:
            return f"https://www.youtube-nocookie.com/embed/{match.group(1)}"
    if host == "vimeo.com":
        match = re.match(r"/(\d+)", urlparse(url).path)
        if match:
            return f"https://player.vimeo.com/video/{match.group(1)}"
    return url


def is_direct_video(url):
    return urlparse(str(url or "")).path.lower().endswith(tuple(VIDEO_EXTENSIONS))


def safe_video_url(url):
    parsed = urlparse(str(url or "").strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    return str(url).strip()


# --------------------------------------------------------------------------
# Generative learning assistant
# --------------------------------------------------------------------------
def _topic_text(prompt, module):
    text = re.sub(r"\s+", " ", (prompt or "").strip())
    return (text or module["theme"] or module["title"] or "Little discoveries")[:80]


def _game_template_for(category):
    if category == "Mathematics":
        return "count"
    if category == "Logical thinking":
        return "pattern"
    return "choice"


def _local_generation(kind, prompt, module, category, age_min, age_max):
    """Deterministic, offline generator used when no AI API key is configured."""
    topic = _topic_text(prompt, module)
    label = topic.rstrip(".").lower()
    age = module["age_group"] or f"{age_min}–{age_max} years"
    theme = module["theme"] or module["title"]

    if kind == "game":
        template = _game_template_for(category)
        emoji = {
            "Literacy": "🔤", "Mathematics": "🔢", "Science & discovery": "🔬",
            "Creativity": "🎨", "Social & emotional": "💛", "Logical thinking": "🧩",
        }.get(category, "🎮")
        colour = {
            "Literacy": "purple", "Mathematics": "sunshine", "Science & discovery": "teal",
            "Creativity": "coral", "Social & emotional": "purple", "Logical thinking": "teal",
        }.get(category, "purple")
        if template == "count":
            items = [
                {"prompt": f"Count the {label} 🍎", "emoji": "🍎", "count": 2,
                 "choices": [1, 2, 3], "answer": 2, "hint": "Touch each apple once as you count."},
                {"prompt": f"Count the {label} 🐘", "emoji": "🐘", "count": 3,
                 "choices": [2, 3, 4], "answer": 3, "hint": "One, two, three."},
                {"prompt": f"Count the {label} ⭐", "emoji": "⭐", "count": 4,
                 "choices": [3, 4, 5], "answer": 4, "hint": "Count slowly, then choose."},
            ]
        elif template == "pattern":
            items = [
                {"prompt": f"What comes next in the {label} pattern?", "sequence": ["🔵", "🟥", "🔵"],
                 "options": ["🔵", "🟥", "🔺"], "answer": "🟥", "hint": "Blue, red, blue, …"},
                {"prompt": f"What comes next in the {label} pattern?", "sequence": ["🟡", "🟢", "🟡"],
                 "options": ["🟢", "🟡", "🔵"], "answer": "🟢", "hint": "Yellow, green, yellow, …"},
                {"prompt": f"What comes next in the {label} pattern?", "sequence": ["⭐", "🌙", "⭐"],
                 "options": ["🌙", "⭐", "☀️"], "answer": "🌙", "hint": "Star, moon, star, …"},
            ]
        else:
            items = [
                {"prompt": f"Find the {label} picture", "hint": f"Look for something that shows {label}.",
                 "options": [{"label": "A different idea", "emoji": "🌈"},
                             {"label": topic, "emoji": emoji, "correct": True},
                             {"label": "Not this one", "emoji": "🧸"}]},
                {"prompt": f"Which one belongs in our {label} story?", "hint": "Choose the matching picture.",
                 "options": [{"label": "Something else", "emoji": "🎈"},
                             {"label": topic, "emoji": "💡", "correct": True},
                             {"label": "A wrong match", "emoji": "🧦"}]},
                {"prompt": f"What should we explore for {label}?", "hint": "The answer is in the module theme.",
                 "options": [{"label": "A mystery object", "emoji": "❓"},
                             {"label": topic, "emoji": "🔍", "correct": True},
                             {"label": "Nothing at all", "emoji": "🚫"}]},
            ]
        return {
            "title": f"{topic.title()} Quest",
            "summary": f"A short {category.lower()} game about {label} for ages {age}.",
            "objective": f"Recognise and talk about {label} through playful choices.",
            "category": category, "age_min": age_min, "age_max": age_max,
            "template": template, "emoji": emoji, "colour": colour,
            "mechanics": "Tap the best answer. Hints are always available and there is no timer.",
            "content_fields": "prompt, options, hint, answer",
            "payload": {"items": items},
        }

    if kind == "content":
        return {
            "title": f"{topic.title()} Story Pack",
            "summary": f"A read-aloud story, movement idea and home link for {label}.",
            "objective": f"Build vocabulary and confidence while exploring {label}.",
            "description": (
                f"Gather in a circle and tell a short story about {label}. Children add sounds, "
                f"actions and feelings. Pause to ask what they notice and why."
            ),
            "resources": "Picture cards, a basket of safe objects, crayons, large paper",
            "home_activity": f"Ask your child to find one thing at home that reminds them of {label} and tell its story.",
            "teacher_notes": f"Link to {theme}. Offer words in the child's home language and accept non-verbal answers.",
            "day_label": "Story day",
            "payload": {"story": f"Once upon a time, a curious child found a tiny door marked {label}…",
                        "prompts": [f"What do you think is behind the {label} door?",
                                    f"How would the {label} feel today?",
                                    f"Can you make a sound for {label}?"]},
        }

    return {
        "title": f"{topic.title()} Discovery",
        "summary": f"A five-part lesson plan about {label}.",
        "objective": f"Explore {label} using talk, movement and hands-on play.",
        "description": f"Read a short prompt about {label}, then let children investigate with the provided materials.",
        "resources": "Picture cards, safe objects, large paper, crayons",
        "home_activity": f"Look for {label} together at home and draw what you find.",
        "teacher_notes": f"Connect the activity to {theme}. Offer hints, extra time and alternatives for every child.",
        "day_label": "Day 1",
        "payload": {"steps": ["Welcome circle", "Explore with objects", "Talk about what changed",
                              "Draw or build the idea", "Share and tidy away"]},
    }


def _remote_generation(kind, prompt, module, category, age_min, age_max):
    if not AI_API_KEY:
        return None
    user_prompt = (
        "You are helping an early-years teacher. Return ONLY a JSON object with these keys: "
        "title, summary, objective, description, resources, home_activity, teacher_notes, "
        "day_label, category, age_min, age_max, template, emoji, colour, mechanics, "
        "content_fields, payload.\n"
        f"Kind: {kind}\nTopic or teacher prompt: {prompt}\n"
        f"Module: {module['title']} · theme {module['theme'] or ''} · objective {module['objective'] or ''}\n"
        f"Age group: {module['age_group'] or f'{age_min}–{age_max} years'}\n"
        f"Preferred category: {category}\n"
        "Rules: age-appropriate, no ads, no chat, no rankings, no timers, no purchases. "
        "For a game, payload must be {\"items\": [...]} with 3 short choice/count/pattern items "
        "matching templates choice, count or pattern. Keep text warm and simple."
    )
    body = json.dumps({
        "model": AI_MODEL,
        "messages": [
            {"role": "system", "content": "You create safe early-years learning materials and valid JSON."},
            {"role": "user", "content": user_prompt},
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.7,
        "max_tokens": 1200,
    }).encode("utf-8")
    req = Request(AI_ENDPOINT, data=body, method="POST", headers={
        "Authorization": f"Bearer {AI_API_KEY}",
        "Content-Type": "application/json",
    })
    with urlopen(req, timeout=15) as response:
        raw = json.loads(response.read().decode("utf-8"))
    content = raw["choices"][0]["message"]["content"].strip()
    content = re.sub(r"^```(?:json)?\s*|\s*```$", "", content)
    obj = json.loads(content)
    json.dumps(obj)  # ensure serialisable
    return obj if isinstance(obj, dict) else None


def generate_learning(kind, prompt, module, category, age_min, age_max):
    """Generate a learning draft, preferring a real model when configured."""
    local = _local_generation(kind, prompt, module, category, age_min, age_max)
    if not AI_API_KEY:
        return local, "offline-template"
    try:
        remote = _remote_generation(kind, prompt, module, category, age_min, age_max)
        if remote:
            merged = dict(local)
            for key in ("title", "summary", "objective", "description", "resources",
                        "home_activity", "teacher_notes", "day_label", "payload"):
                value = remote.get(key)
                if value:
                    merged[key] = value
            if kind == "game":
                for key in ("category", "age_min", "age_max", "template", "emoji", "colour",
                            "mechanics", "content_fields"):
                    if remote.get(key) not in (None, ""):
                        merged[key] = remote[key]
                items = (merged.get("payload") or {}).get("items") if isinstance(merged.get("payload"), dict) else None
                if not isinstance(items, list) or len(items) < 2:
                    merged["payload"] = local["payload"]
            json.dumps(merged)
            return merged, AI_MODEL
    except Exception:
        # Network/API failure should never block a teacher from planning a lesson.
        pass
    return local, "offline-template"


def my_children(user=None):
    user = user or current_user()
    return q(
        "SELECT c.*, cl.name AS class_name, cl.age_group AS class_age, gc.relationship "
        "FROM child c JOIN guardian_child gc ON gc.child_id = c.id "
        "LEFT JOIN classroom cl ON cl.id = c.classroom_id "
        "WHERE gc.user_id = ? AND c.status = 'active' ORDER BY c.first_name",
        (user["id"],),
    )


def can_access_child(child_id):
    user = current_user()
    if not user:
        return False
    if user["role"] in ("centre_admin", "teacher", "platform_admin"):
        child = q1("SELECT * FROM child WHERE id = ?", (child_id,))
        if not child:
            return False
        if user["role"] == "teacher":
            return child["classroom_id"] in {
                r["id"] for r in q("SELECT id FROM classroom WHERE teacher_id = ?", (user["id"],))
            } or q1(
                "SELECT 1 FROM classroom WHERE id = ? AND teacher_id = ?",
                (child["classroom_id"], user["id"]),
            ) is not None
        return True
    return q1(
        "SELECT 1 FROM guardian_child WHERE user_id = ? AND child_id = ?",
        (user["id"], child_id),
    ) is not None


# --------------------------------------------------------------------------
# Home / dashboards
# --------------------------------------------------------------------------
@app.get("/")
def index():
    if not current_user():
        return redirect(url_for("login"))
    return redirect(role_home())


@app.get("/admin")
@require_roles("centre_admin")
def admin_home():
    user = current_user()
    cid = user["centre_id"]
    today_ = date.today().isoformat()
    stats = {
        "children": scalar("SELECT count(*) FROM child WHERE centre_id = ? AND status='active'", (cid,)),
        "staff": scalar("SELECT count(*) FROM user WHERE centre_id = ? AND role='teacher' AND status='active'", (cid,)),
        "present": scalar("SELECT count(*) FROM attendance a JOIN child c ON c.id=a.child_id WHERE c.centre_id=? AND a.day=? AND a.status IN ('present','late')", (cid, today_)),
        "absent": scalar("SELECT count(*) FROM attendance a JOIN child c ON c.id=a.child_id WHERE c.centre_id=? AND a.day=? AND a.status='absent'", (cid, today_)),
        "overdue": scalar("SELECT coalesce(sum(amount_cents),0) FROM invoice i JOIN child c ON c.id=i.child_id WHERE c.centre_id=? AND i.status='overdue'", (cid,)),
        "due": scalar("SELECT coalesce(sum(amount_cents),0) FROM invoice i JOIN child c ON c.id=i.child_id WHERE c.centre_id=? AND i.status='due'", (cid,)),
        "observations": scalar("SELECT count(*) FROM observation o JOIN child c ON c.id=o.child_id WHERE c.centre_id=? AND o.status='draft'", (cid,)),
        "unread_msgs": scalar("SELECT count(*) FROM message m JOIN message_thread t ON t.id=m.thread_id WHERE t.centre_id=? AND m.created_at >= date('now','-2 day')", (cid,)),
    }
    classes = q(
        "SELECT cl.*, u.first_name || ' ' || u.last_name AS teacher_name, "
        "(SELECT count(*) FROM child c WHERE c.classroom_id=cl.id AND c.status='active') AS enrolled, "
        "(SELECT count(*) FROM attendance a JOIN child c ON c.id=a.child_id WHERE c.classroom_id=cl.id AND a.day=? AND a.status IN ('present','late')) AS present "
        "FROM classroom cl LEFT JOIN user u ON u.id=cl.teacher_id WHERE cl.centre_id=? ORDER BY cl.id",
        (today_, cid),
    )
    alerts = []
    overdue = q(
        "SELECT i.*, c.first_name, c.last_name FROM invoice i JOIN child c ON c.id=i.child_id "
        "WHERE c.centre_id=? AND i.status='overdue' ORDER BY i.due_date LIMIT 5", (cid,)
    )
    for inv in overdue:
        alerts.append(("coral", f"{inv['first_name']} {inv['last_name']}'s invoice is overdue",
                       f"{money(inv['amount_cents'])} due {shortdate(inv['due_date'])}", url_for("admin_finance")))
    pending = q(
        "SELECT o.*, c.first_name, c.last_name FROM observation o JOIN child c ON c.id=o.child_id "
        "WHERE c.centre_id=? AND o.status='draft' ORDER BY o.created_at DESC LIMIT 4", (cid,)
    )
    for ob in pending:
        alerts.append(("sunshine", f"Observation awaiting release for {ob['first_name']}",
                       f"{ob['domain']} · {LEVELS.get(ob['level'], ob['level'])}", url_for("observations_home")))
    unwell = q(
        "SELECT hs.*, c.first_name, c.last_name FROM health_session hs JOIN child c ON c.id=hs.child_id "
        "WHERE c.centre_id=? AND hs.status IN ('open','monitoring') ORDER BY hs.created_at DESC LIMIT 4", (cid,)
    )
    for h in unwell:
        alerts.append(("coral" if h["severity"] == "severe" else "sunshine",
                       f"{h['first_name']} {h['last_name']}: {h['title']}",
                       f"{HEALTH_TYPES.get(h['session_type'], 'Health')} · {HEALTH_STATUSES.get(h['status'], h['status'])}",
                       url_for("health_board")))
    events = q("SELECT * FROM event WHERE centre_id=? AND start_at >= date('now') ORDER BY start_at LIMIT 4", (cid,))
    activity = q("SELECT a.*, u.first_name, u.last_name FROM audit_event a LEFT JOIN user u ON u.id=a.actor_id ORDER BY a.id DESC LIMIT 8")
    return render_template("admin/home.html", stats=stats, classes=classes, alerts=alerts,
                           events=events, activity=activity)


@app.get("/today")
@require_roles("teacher")
def today():
    user = current_user()
    cid = user["centre_id"]
    today_ = date.today().isoformat()
    classes = q("SELECT * FROM classroom WHERE teacher_id=? ORDER BY id", (user["id"],))
    if not classes:
        classes = q("SELECT * FROM classroom WHERE centre_id=? ORDER BY id LIMIT 2", (cid,))
    class_ids = [c["id"] for c in classes]
    marks = "(" + ",".join("?" * len(class_ids)) + ")" if class_ids else "(0)"
    children = q(
        f"SELECT c.*, cl.name AS class_name, a.status AS att_status, a.check_in, a.check_out, a.id AS att_id "
        f"FROM child c LEFT JOIN classroom cl ON cl.id=c.classroom_id "
        f"LEFT JOIN attendance a ON a.child_id=c.id AND a.day=? "
        f"WHERE c.classroom_id IN {marks} AND c.status='active' ORDER BY cl.id, c.first_name",
        (today_, *class_ids),
    )
    present = sum(1 for c in children if c["att_status"] in ("present", "late"))
    module = q1(
        f"SELECT * FROM module WHERE classroom_id IN {marks} AND status='published' "
        "ORDER BY start_date DESC LIMIT 1", tuple(class_ids)
    ) if class_ids else None
    lessons = q("SELECT * FROM lesson WHERE module_id=? ORDER BY position", (module["id"],)) if module else []
    observations = q(
        "SELECT o.*, c.first_name, c.last_name FROM observation o JOIN child c ON c.id=o.child_id "
        f"WHERE o.teacher_id=? AND o.status='draft' ORDER BY o.created_at DESC LIMIT 5", (user["id"],)
    )
    threads = q(
        "SELECT t.*, (SELECT body FROM message m WHERE m.thread_id=t.id ORDER BY m.id DESC LIMIT 1) AS last_body, "
        "(SELECT first_name || ' ' || last_name FROM user u JOIN message m ON m.sender_id=u.id WHERE m.thread_id=t.id ORDER BY m.id DESC LIMIT 1) AS last_sender "
        "FROM message_thread t JOIN thread_participant p ON p.thread_id=t.id WHERE p.user_id=? ORDER BY t.last_message_at DESC LIMIT 4",
        (user["id"],),
    )
    return render_template("teacher/today.html", classes=classes, children=children, present=present,
                           module=module, lessons=lessons, observations=observations, threads=threads)


@app.get("/home")
@require_roles("parent")
def parent_home():
    user = current_user()
    children = my_children(user)
    if not children:
        return render_template("parent/home.html", children=[], timelines={}, notices=[], events=[])
    today_ = date.today().isoformat()
    timelines = {}
    for child in children:
        entries = []
        att = q1("SELECT * FROM attendance WHERE child_id=? AND day=?", (child["id"], today_))
        if att:
            label = ATTENDANCE_LABELS.get(att["status"], att["status"])
            detail = clock(att["check_in"]) if att["check_in"] else ""
            if att["status"] == "absent" and att["notes"]:
                detail = att["notes"]
            entries.append(("attendance", f"Register: {label}", detail, "✅" if att["status"] != "absent" else "🏠"))
        for care in q("SELECT * FROM daily_care WHERE child_id=? AND day=? ORDER BY logged_at", (child["id"], today_)):
            entries.append(("care", care["entry_type"], care["detail"], "🍎"))
        for h in q("SELECT * FROM health_session WHERE child_id=? AND day=? ORDER BY id", (child["id"], today_)):
            entries.append(("health", h["title"], f"{HEALTH_TYPES.get(h['session_type'], 'Health')} · {h['severity']}", "🩺"))
        for ob in q("SELECT * FROM observation WHERE child_id=? AND status='released' ORDER BY released_at DESC LIMIT 2", (child["id"],)):
            entries.append(("learning", ob["milestone"], f"{ob['domain']} · {LEVELS.get(ob['level'])}", "🌱"))
        timelines[child["id"]] = entries[:6]
    notices = q("SELECT * FROM announcement WHERE centre_id=? ORDER BY created_at DESC LIMIT 3", (user["centre_id"],))
    events = q("SELECT * FROM event WHERE centre_id=? AND start_at >= date('now') ORDER BY start_at LIMIT 3", (user["centre_id"],))
    invoices = q(
        "SELECT i.*, c.first_name FROM invoice i JOIN child c ON c.id=i.child_id "
        "JOIN guardian_child gc ON gc.child_id=c.id WHERE gc.user_id=? AND i.status IN ('due','overdue') "
        "ORDER BY i.due_date", (user["id"],)
    )
    games = q(
        "SELECT g.* FROM game g JOIN game_assignment ga ON ga.game_id=g.id "
        "WHERE ga.child_id IN (SELECT child_id FROM guardian_child WHERE user_id=?) ORDER BY ga.created_at DESC LIMIT 3",
        (user["id"],),
    )
    return render_template("parent/home.html", children=children, timelines=timelines, notices=notices,
                           events=events, invoices=invoices, games=games)


# --------------------------------------------------------------------------
# Attendance (shared by admin + teacher)
# --------------------------------------------------------------------------
@app.get("/attendance")
@require_roles("centre_admin", "teacher")
def attendance_board():
    user = current_user()
    day = attendance_day_arg()
    classes = q("SELECT * FROM classroom WHERE centre_id=? ORDER BY id", (user["centre_id"],))
    selected = request.args.get("class", type=int) or (classes[0]["id"] if classes else 0)
    children = q(
        "SELECT c.*, cl.name AS class_name, a.status AS att_status, a.check_in, a.check_out, a.notes "
        "FROM child c LEFT JOIN classroom cl ON cl.id=c.classroom_id "
        "LEFT JOIN attendance a ON a.child_id=c.id AND a.day=? "
        "WHERE c.classroom_id=? AND c.status='active' ORDER BY c.first_name", (day, selected)
    )
    counts = {
        "present": sum(1 for c in children if c["att_status"] == "present"),
        "late": sum(1 for c in children if c["att_status"] == "late"),
        "absent": sum(1 for c in children if c["att_status"] == "absent"),
        "expected": sum(1 for c in children if not c["att_status"] or c["att_status"] in ("expected", "collected")),
    }
    absences = q(
        "SELECT an.*, c.first_name, c.last_name FROM absence_notice an JOIN child c ON c.id=an.child_id "
        "WHERE c.centre_id=? AND an.day=? AND an.status='submitted'", (user["centre_id"], day)
    )
    prev_day = (date.fromisoformat(day) - timedelta(days=1)).isoformat()
    next_day = (date.fromisoformat(day) + timedelta(days=1)).isoformat()
    return render_template("attendance.html", classes=classes, selected=selected, children=children,
                           counts=counts, absences=absences, day=day, prev_day=prev_day, next_day=next_day)


def attendance_day_arg() -> str:
    """Return a safe ISO day from the request, defaulting to today."""
    raw = (request.values.get("day") or "").strip()
    if raw:
        try:
            return date.fromisoformat(raw).isoformat()
        except ValueError:
            pass
    return date.today().isoformat()


def attendance_note(value: str) -> str:
    return (value or "").strip()[:280]


@app.post("/attendance/register")
@require_roles("centre_admin", "teacher")
def attendance_register():
    """Save a whole class register in one submission."""
    user = current_user()
    day = attendance_day_arg()
    classroom_id = request.form.get("classroom_id", type=int)
    classroom = q1("SELECT * FROM classroom WHERE id=? AND centre_id=?", (classroom_id, user["centre_id"]))
    if not classroom:
        abort(404)
    children = q("SELECT id, first_name FROM child WHERE classroom_id=? AND status='active'", (classroom_id,))
    saved = 0
    for child in children:
        child_id = child["id"]
        status = request.form.get(f"status_{child_id}", "expected")
        if status not in ("expected", "present", "late", "absent"):
            continue
        if status == "expected":
            run("DELETE FROM attendance WHERE child_id=? AND day=?", (child_id, day))
            continue
        note = attendance_note(request.form.get(f"note_{child_id}", ""))
        arrival = (request.form.get(f"time_{child_id}") or "").strip().replace(".", ":")
        if arrival and len(arrival) > 5:
            arrival = arrival[:5]
        if status in ("present", "late"):
            check_in = arrival or datetime.now().strftime("%H:%M")
            run(
                "INSERT INTO attendance (child_id, day, check_in, status, recorded_by, notes) VALUES (?,?,?,?,?,?) "
                "ON CONFLICT(child_id, day) DO UPDATE SET check_in=excluded.check_in, status=excluded.status, "
                "notes=coalesce(nullif(excluded.notes, ''), attendance.notes), recorded_by=excluded.recorded_by, "
                "updated_at=CURRENT_TIMESTAMP",
                (child_id, day, check_in, status, user["id"], note),
            )
        else:
            run(
                "INSERT INTO attendance (child_id, day, status, recorded_by, notes) VALUES (?,?,?,?,?) "
                "ON CONFLICT(child_id, day) DO UPDATE SET status='absent', check_in=NULL, check_out=NULL, "
                "notes=coalesce(nullif(excluded.notes, ''), attendance.notes), recorded_by=excluded.recorded_by, "
                "updated_at=CURRENT_TIMESTAMP",
                (child_id, day, "absent", user["id"], note),
            )
        saved += 1
    audit("saved class register", "classroom", classroom_id, f"{day} · {classroom['name']} · {saved} children")
    flash(f"Register saved for {classroom['name']} on {shortdate(day)}.", "success")
    return redirect(url_for("attendance_board", day=day, **{"class": classroom_id}))


@app.post("/attendance/<int:child_id>/check-in")
@require_roles("centre_admin", "teacher")
def attendance_check_in(child_id):
    if not can_access_child(child_id):
        abort(403)
    day = attendance_day_arg()
    status = request.form.get("status", "present")
    if status not in ("present", "late"):
        status = "present"
    arrival = (request.form.get("time") or "").strip().replace(".", ":")
    if arrival and len(arrival) > 5:
        arrival = arrival[:5]
    now = arrival or datetime.now().strftime("%H:%M")
    note = attendance_note(request.form.get("note", ""))
    run(
        "INSERT INTO attendance (child_id, day, check_in, status, recorded_by, notes) VALUES (?,?,?,?,?,?) "
        "ON CONFLICT(child_id, day) DO UPDATE SET check_in=excluded.check_in, status=excluded.status, "
        "check_out=NULL, notes=coalesce(nullif(excluded.notes, ''), attendance.notes), "
        "recorded_by=excluded.recorded_by, updated_at=CURRENT_TIMESTAMP",
        (child_id, day, now, status, current_user()["id"], note),
    )
    audit("recorded check-in", "child", child_id, f"{status} · {day} {now}{' · ' + note if note else ''}")
    flash("Check-in recorded as late." if status == "late" else "Check-in recorded.", "success")
    return redirect(request.referrer or url_for("attendance_board", day=day))


@app.post("/attendance/<int:child_id>/check-out")
@require_roles("centre_admin", "teacher")
def attendance_check_out(child_id):
    if not can_access_child(child_id):
        abort(403)
    day = attendance_day_arg()
    now = datetime.now().strftime("%H:%M")
    run(
        "INSERT INTO attendance (child_id, day, check_out, status, recorded_by) VALUES (?,?,?,?,?) "
        "ON CONFLICT(child_id, day) DO UPDATE SET check_out=excluded.check_out, "
        "status=CASE WHEN attendance.status IN ('present','late') THEN attendance.status ELSE 'present' END, "
        "recorded_by=excluded.recorded_by, updated_at=CURRENT_TIMESTAMP",
        (child_id, day, now, "present", current_user()["id"]),
    )
    audit("recorded check-out", "child", child_id, f"{day} {now}")
    flash("Check-out recorded and guardian notified.", "success")
    return redirect(request.referrer or url_for("attendance_board", day=day))


@app.post("/attendance/<int:child_id>/absent")
@require_roles("centre_admin", "teacher")
def attendance_absent(child_id):
    if not can_access_child(child_id):
        abort(403)
    day = attendance_day_arg()
    note = attendance_note(request.form.get("note", ""))
    run(
        "INSERT INTO attendance (child_id, day, status, recorded_by, notes) VALUES (?,?,?,?,?) "
        "ON CONFLICT(child_id, day) DO UPDATE SET status='absent', check_in=NULL, check_out=NULL, "
        "notes=coalesce(nullif(excluded.notes, ''), attendance.notes), recorded_by=excluded.recorded_by, "
        "updated_at=CURRENT_TIMESTAMP",
        (child_id, day, "absent", current_user()["id"], note),
    )
    audit("marked absent", "child", child_id, f"{day}{' · ' + note if note else ''}")
    flash("Absence recorded.", "success")
    return redirect(request.referrer or url_for("attendance_board", day=day))


@app.post("/attendance/<int:child_id>/care")
@require_roles("centre_admin", "teacher")
def add_care(child_id):
    if not can_access_child(child_id):
        abort(403)
    day = attendance_day_arg()
    entry_type = request.form.get("entry_type", "Note")
    detail = request.form.get("detail", "").strip()
    if detail:
        run("INSERT INTO daily_care (child_id, day, entry_type, detail, recorded_by) VALUES (?,?,?,?,?)",
            (child_id, day, entry_type, detail, current_user()["id"]))
        audit("logged daily care", "child", child_id, f"{entry_type}: {detail}")
        flash("Daily care entry added to the child's timeline.", "success")
    return redirect(request.referrer or url_for("attendance_board", day=day))



# --------------------------------------------------------------------------
# Health sessions (illness, allergy, injury, medication)
# --------------------------------------------------------------------------
def guardians_for(child_id):
    return [r["id"] for r in q("SELECT user_id AS id FROM guardian_child WHERE child_id=?", (child_id,))]


@app.get("/health")
@require_roles("centre_admin", "teacher")
def health_board():
    user = current_user()
    today_ = date.today().isoformat()
    classes = q("SELECT * FROM classroom WHERE centre_id=? ORDER BY id", (user["centre_id"],))
    selected = request.args.get("class", type=int)
    class_sql = " AND c.classroom_id=?" if selected else ""
    args = (user["centre_id"], selected) if selected else (user["centre_id"],)

    open_sessions = q(
        "SELECT hs.*, c.first_name, c.last_name, c.allergies, cl.name AS class_name, "
        "u.first_name || ' ' || u.last_name AS recorded_name "
        "FROM health_session hs JOIN child c ON c.id=hs.child_id "
        "LEFT JOIN classroom cl ON cl.id=c.classroom_id LEFT JOIN user u ON u.id=hs.recorded_by "
        "WHERE c.centre_id=? AND hs.status IN ('open','monitoring')" + class_sql +
        " ORDER BY CASE hs.severity WHEN 'severe' THEN 0 WHEN 'moderate' THEN 1 ELSE 2 END, hs.created_at DESC",
        args,
    )
    recent = q(
        "SELECT hs.*, c.first_name, c.last_name, cl.name AS class_name, "
        "u.first_name || ' ' || u.last_name AS recorded_name "
        "FROM health_session hs JOIN child c ON c.id=hs.child_id "
        "LEFT JOIN classroom cl ON cl.id=c.classroom_id LEFT JOIN user u ON u.id=hs.recorded_by "
        "WHERE c.centre_id=?" + class_sql + " ORDER BY hs.day DESC, hs.id DESC LIMIT 40",
        args,
    )
    allergy_alerts = q(
        "SELECT c.*, cl.name AS class_name FROM child c LEFT JOIN classroom cl ON cl.id=c.classroom_id "
        "WHERE c.centre_id=? AND c.status='active' AND c.allergies IS NOT NULL AND trim(c.allergies) <> ''" + class_sql +
        " ORDER BY c.first_name",
        args,
    )
    children = q(
        "SELECT c.id, c.first_name, c.last_name, c.allergies, cl.name AS class_name "
        "FROM child c LEFT JOIN classroom cl ON cl.id=c.classroom_id "
        "WHERE c.centre_id=? AND c.status='active'" + class_sql + " ORDER BY c.first_name",
        args,
    )
    counts = {
        "open": len(open_sessions),
        "allergy": len(allergy_alerts),
        "today": scalar(
            "SELECT count(*) FROM health_session hs JOIN child c ON c.id=hs.child_id "
            "WHERE c.centre_id=? AND hs.day=?", (user["centre_id"], today_)
        ),
    }
    return render_template("health.html", classes=classes, selected=selected, open_sessions=open_sessions,
                           recent=recent, allergy_alerts=allergy_alerts, children=children, counts=counts,
                           today_=today_)


@app.post("/health")
@require_roles("centre_admin", "teacher")
def log_health_session():
    f = request.form
    child_id = f.get("child_id", type=int)
    if not child_id or not can_access_child(child_id):
        abort(403)
    child = q1("SELECT * FROM child WHERE id=?", (child_id,))
    if not child:
        abort(404)
    session_type = f.get("session_type", "illness")
    if session_type not in HEALTH_TYPES:
        session_type = "illness"
    severity = f.get("severity", "mild")
    if severity not in ("mild", "moderate", "severe"):
        severity = "mild"
    title = (f.get("title") or "").strip()
    if not title:
        flash("Add a short description of what you noticed.", "error")
        return redirect(request.referrer or url_for("health_board"))
    day = f.get("day") or date.today().isoformat()
    try:
        day = date.fromisoformat(day.strip()).isoformat()
    except ValueError:
        day = date.today().isoformat()
    notify_guardians = bool(f.get("notify_guardians")) or severity == "severe"
    session_id = run(
        "INSERT INTO health_session (child_id, day, session_type, title, symptoms, severity, temperature, "
        "action_taken, medication, status, guardian_notified, recorded_by) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (child_id, day, session_type, title, (f.get("symptoms") or "").strip(), severity,
         (f.get("temperature") or "").strip(), (f.get("action_taken") or "").strip(),
         (f.get("medication") or "").strip(), "monitoring" if severity == "severe" else "open",
         1 if notify_guardians else 0, current_user()["id"]),
    )
    if notify_guardians:
        body = f"{HEALTH_TYPES[session_type]}: {title}."
        if f.get("action_taken"):
            body += f" Action taken: {f['action_taken'].strip()}."
        notify(guardians_for(child_id), f"Health update for {child['first_name']}", body,
               url_for("parent_health"), "health")
    audit("logged health session", "child", child_id, f"{HEALTH_TYPES[session_type]} · {severity} · {title}")
    flash("Health session logged and added to the child's record.", "success")
    return redirect(request.referrer or url_for("health_board"))


@app.post("/health/<int:session_id>/resolve")
@require_roles("centre_admin", "teacher")
def resolve_health_session(session_id):
    session = q1(
        "SELECT hs.*, c.first_name FROM health_session hs JOIN child c ON c.id=hs.child_id WHERE hs.id=?",
        (session_id,),
    )
    if not session or not can_access_child(session["child_id"]):
        abort(403)
    status = request.form.get("status", "resolved")
    if status not in ("monitoring", "resolved"):
        status = "resolved"
    resolution = (request.form.get("resolution") or "").strip()
    run(
        "UPDATE health_session SET status=?, resolution=?, "
        "resolved_at=CASE WHEN ?='resolved' THEN CURRENT_TIMESTAMP ELSE resolved_at END WHERE id=?",
        (status, resolution, status, session_id),
    )
    if status == "resolved":
        notify(guardians_for(session["child_id"]), f"{session['first_name']} is feeling better",
               resolution or "The health session has been closed.", url_for("parent_health"), "health")
    audit("updated health session", "health_session", session_id, f"{status}{' · ' + resolution if resolution else ''}")
    flash("Health session updated." if status == "monitoring" else "Health session closed.", "success")
    return redirect(request.referrer or url_for("health_board"))


@app.get("/my-health")
@require_roles("parent")
def parent_health():
    children = my_children()
    child_ids = [c["id"] for c in children]
    sessions = []
    if child_ids:
        marks = "(" + ",".join("?" * len(child_ids)) + ")"
        sessions = q(
            "SELECT hs.*, c.first_name, c.last_name FROM health_session hs JOIN child c ON c.id=hs.child_id "
            f"WHERE hs.child_id IN {marks} ORDER BY hs.day DESC, hs.id DESC LIMIT 40",
            tuple(child_ids),
        )
    alerts = [c for c in children if (c["allergies"] or "").strip()]
    return render_template("parent/health.html", children=children, sessions=sessions, alerts=alerts)


@app.get("/absence-notices")
@require_roles("parent")
def absence_notices():
    children = my_children()
    notices = q(
        "SELECT an.*, c.first_name FROM absence_notice an JOIN child c ON c.id=an.child_id "
        "JOIN guardian_child gc ON gc.child_id=c.id WHERE gc.user_id=? ORDER BY an.day DESC",
        (current_user()["id"],),
    )
    return render_template("parent/absence.html", children=children, notices=notices)


@app.post("/absence-notices")
@require_roles("parent")
def submit_absence():
    child_id = request.form.get("child_id", type=int)
    if not child_id or not can_access_child(child_id):
        abort(403)
    day = request.form.get("day") or date.today().isoformat()
    reason = request.form.get("reason", "").strip() or "Not provided"
    run("INSERT INTO absence_notice (child_id, day, reason, submitted_by) VALUES (?,?,?,?)",
        (child_id, day, reason, current_user()["id"]))
    run(
        "INSERT INTO attendance (child_id, day, status, notes) VALUES (?,?,?,?) "
        "ON CONFLICT(child_id, day) DO UPDATE SET status='absent', notes=excluded.notes",
        (child_id, day, "absent", f"Guardian notice: {reason}"),
    )
    teachers = [r["id"] for r in q("SELECT teacher_id AS id FROM classroom WHERE id=(SELECT classroom_id FROM child WHERE id=?) AND teacher_id IS NOT NULL", (child_id,))]
    notify(teachers, "Absence notice received", reason, url_for("attendance_board"))
    audit("submitted absence notice", "child", child_id, reason)
    flash("Absence notice sent to the teaching team.", "success")
    return redirect(url_for("parent_home"))


# --------------------------------------------------------------------------
# Children (admin CRUD, shared profiles)
# --------------------------------------------------------------------------
@app.get("/admin/children")
@require_roles("centre_admin")
def admin_children():
    user = current_user()
    search = request.args.get("q", "").strip()
    class_id = request.args.get("class", type=int)
    status = request.args.get("status", "active")
    sql = (
        "SELECT c.*, cl.name AS class_name, cl.age_group AS class_age, "
        "(SELECT count(*) FROM guardian_child gc WHERE gc.child_id=c.id) AS guardians "
        "FROM child c LEFT JOIN classroom cl ON cl.id=c.classroom_id WHERE c.centre_id=?"
    )
    args = [user["centre_id"]]
    if search:
        sql += " AND (c.first_name LIKE ? OR c.last_name LIKE ? OR c.allergies LIKE ?)"
        args += [f"%{search}%"] * 3
    if class_id:
        sql += " AND c.classroom_id=?"
        args.append(class_id)
    if status != "all":
        sql += " AND c.status=?"
        args.append(status)
    sql += " ORDER BY c.first_name"
    children = q(sql, tuple(args))
    classes = q("SELECT * FROM classroom WHERE centre_id=? ORDER BY id", (user["centre_id"],))
    return render_template("admin/children.html", children=children, classes=classes,
                           search=search, class_id=class_id, status=status)


@app.post("/admin/children")
@require_roles("centre_admin")
def admin_create_child():
    f = request.form
    user = current_user()
    required = ["first_name", "last_name", "dob", "classroom_id"]
    if any(not f.get(k) for k in required):
        flash("First name, surname, date of birth and class are required.", "error")
        return redirect(url_for("admin_children"))
    classroom = q1("SELECT * FROM classroom WHERE id=? AND centre_id=?", (f["classroom_id"], user["centre_id"]))
    if not classroom:
        abort(403)
    child_id = run(
        "INSERT INTO child (tenant_id, centre_id, classroom_id, first_name, last_name, dob, age_group, gender, allergies, "
        "medical_notes, emergency_contact, photo_consent, enrolled_on) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (user["tenant_id"], user["centre_id"], classroom["id"], f["first_name"].strip(), f["last_name"].strip(),
         f["dob"], classroom["age_group"], f.get("gender", ""), f.get("allergies", ""), f.get("medical_notes", ""),
         f.get("emergency_contact", ""), 1 if f.get("photo_consent") else 0, date.today().isoformat()),
    )
    plan = q1("SELECT * FROM fee_plan WHERE tenant_id=? AND status='active' ORDER BY id LIMIT 1", (user["tenant_id"],))
    run("INSERT INTO enrolment (child_id, classroom_id, fee_plan_id, start_date) VALUES (?,?,?,?)",
        (child_id, classroom["id"], plan["id"] if plan else None, date.today().isoformat()))
    for consent_type in ("Media & photos", "Excursions", "Emergency medical care"):
        run("INSERT OR IGNORE INTO consent (child_id, consent_type, granted) VALUES (?,?,0)", (child_id, consent_type))
    audit("created child record", "child", child_id, f"{f['first_name']} {f['last_name']}")
    flash(f"{f['first_name']} has been enrolled. Add a guardian link from the profile.", "success")
    return redirect(url_for("child_profile", child_id=child_id))


@app.get("/children/<int:child_id>")
@login_required
def child_profile(child_id):
    if not can_access_child(child_id):
        abort(403)
    child = q1(
        "SELECT c.*, cl.name AS class_name, cl.age_group AS class_age, cl.teacher_id, "
        "u.first_name || ' ' || u.last_name AS teacher_name FROM child c "
        "LEFT JOIN classroom cl ON cl.id=c.classroom_id LEFT JOIN user u ON u.id=cl.teacher_id WHERE c.id=?",
        (child_id,),
    )
    if not child:
        abort(404)
    guardians = q(
        "SELECT gc.*, u.first_name, u.last_name, u.email, u.phone FROM guardian_child gc "
        "JOIN user u ON u.id=gc.user_id WHERE gc.child_id=?", (child_id,)
    )
    attendance = q("SELECT * FROM attendance WHERE child_id=? ORDER BY day DESC LIMIT 10", (child_id,))
    observations = q(
        "SELECT o.*, u.first_name || ' ' || u.last_name AS teacher FROM observation o "
        "JOIN user u ON u.id=o.teacher_id WHERE o.child_id=? AND (?='released' OR o.status='released') "
        "ORDER BY o.observed_on DESC LIMIT 12",
        (child_id, "all" if current_user()["role"] == "parent" else "all"),
    )
    if current_user()["role"] == "parent":
        observations = [o for o in observations if o["status"] == "released"]
    care = q("SELECT * FROM daily_care WHERE child_id=? ORDER BY logged_at DESC LIMIT 12", (child_id,))
    invoices = q("SELECT * FROM invoice WHERE child_id=? ORDER BY due_date DESC", (child_id,))
    incidents = q("SELECT * FROM incident WHERE child_id=? ORDER BY day DESC", (child_id,))
    health_sessions = q(
        "SELECT hs.*, u.first_name || ' ' || u.last_name AS recorded_name FROM health_session hs "
        "LEFT JOIN user u ON u.id=hs.recorded_by WHERE hs.child_id=? ORDER BY hs.day DESC, hs.id DESC",
        (child_id,),
    )
    consents = q("SELECT * FROM consent WHERE child_id=? ORDER BY consent_type", (child_id,))
    pickups = q("SELECT * FROM pickup_person WHERE child_id=? ORDER BY name", (child_id,))
    games = q(
        "SELECT ga.*, g.title, g.emoji, g.code FROM game_assignment ga JOIN game g ON g.id=ga.game_id "
        "WHERE ga.child_id=? ORDER BY ga.created_at DESC", (child_id,)
    )
    classes = q("SELECT * FROM classroom WHERE centre_id=?", (child["centre_id"],))
    return render_template("child_profile.html", child=child, guardians=guardians, attendance=attendance,
                           observations=observations, care=care, invoices=invoices, incidents=incidents,
                           health_sessions=health_sessions, consents=consents, pickups=pickups, games=games,
                           classes=classes)


@app.post("/admin/children/<int:child_id>/update")
@require_roles("centre_admin")
def admin_update_child(child_id):
    if not can_access_child(child_id):
        abort(403)
    f = request.form
    run(
        "UPDATE child SET first_name=?, last_name=?, dob=?, classroom_id=?, allergies=?, medical_notes=?, "
        "emergency_contact=?, photo_consent=?, status=? WHERE id=?",
        (f["first_name"].strip(), f["last_name"].strip(), f["dob"], f.get("classroom_id"),
         f.get("allergies", ""), f.get("medical_notes", ""), f.get("emergency_contact", ""),
         1 if f.get("photo_consent") else 0, f.get("status", "active"), child_id),
    )
    audit("updated child record", "child", child_id)
    flash("Child profile updated.", "success")
    return redirect(url_for("child_profile", child_id=child_id))


@app.post("/admin/children/<int:child_id>/archive")
@require_roles("centre_admin")
def admin_archive_child(child_id):
    if not can_access_child(child_id):
        abort(403)
    run("UPDATE child SET status='archived' WHERE id=?", (child_id,))
    audit("archived child record", "child", child_id)
    flash("Child record archived. Historical records are retained for audit.", "success")
    return redirect(url_for("admin_children"))


@app.post("/admin/children/<int:child_id>/guardian")
@require_roles("centre_admin")
def admin_link_guardian(child_id):
    if not can_access_child(child_id):
        abort(403)
    email = request.form.get("email", "").strip().lower()
    guardian = q1("SELECT * FROM user WHERE lower(email)=?", (email,))
    if not guardian or guardian["role"] != "parent":
        flash("No parent account found with that email. Invite them from Staff & people first.", "error")
        return redirect(url_for("child_profile", child_id=child_id))
    run("INSERT OR IGNORE INTO guardian_child (user_id, child_id, relationship, is_primary) VALUES (?,?,?,0)",
        (guardian["id"], child_id, request.form.get("relationship", "Guardian")))
    audit("linked guardian", "child", child_id, email)
    flash("Guardian linked to this child.", "success")
    return redirect(url_for("child_profile", child_id=child_id))


@app.get("/children")
@require_roles("parent")
def parent_children():
    return render_template("parent/children.html", children=my_children())


@app.get("/children/<int:child_id>/timeline")
@require_roles("parent")
def child_timeline(child_id):
    if not can_access_child(child_id):
        abort(403)
    child = q1("SELECT c.*, cl.name AS class_name FROM child c LEFT JOIN classroom cl ON cl.id=c.classroom_id WHERE c.id=?", (child_id,))
    days = []
    for i in range(7):
        d = (date.today() - timedelta(days=i)).isoformat()
        att = q1("SELECT * FROM attendance WHERE child_id=? AND day=?", (child_id, d))
        care = q("SELECT * FROM daily_care WHERE child_id=? AND day=? ORDER BY logged_at", (child_id, d))
        obs = q("SELECT * FROM observation WHERE child_id=? AND status='released' AND observed_on=? ORDER BY id", (child_id, d))
        health = q("SELECT * FROM health_session WHERE child_id=? AND day=? ORDER BY id", (child_id, d))
        if att or care or obs or health:
            days.append(dict(day=d, attendance=att, care=care, observations=obs, health=health))
    return render_template("parent/timeline.html", child=child, days=days)


# --------------------------------------------------------------------------
# Classes
# --------------------------------------------------------------------------
@app.get("/admin/classes")
@require_roles("centre_admin")
def admin_classes():
    cid = current_user()["centre_id"]
    classes = q(
        "SELECT cl.*, u.first_name || ' ' || u.last_name AS teacher_name, "
        "(SELECT count(*) FROM child c WHERE c.classroom_id=cl.id AND c.status='active') AS enrolled, "
        "(SELECT count(*) FROM child c WHERE c.classroom_id=cl.id AND c.status='active' AND c.allergies<>'') AS allergies "
        "FROM classroom cl LEFT JOIN user u ON u.id=cl.teacher_id WHERE cl.centre_id=? ORDER BY cl.id", (cid,)
    )
    teachers = q("SELECT * FROM user WHERE centre_id=? AND role IN ('teacher','centre_admin') AND status='active' ORDER BY first_name", (cid,))
    return render_template("admin/classes.html", classes=classes, teachers=teachers)


@app.post("/admin/classes")
@require_roles("centre_admin")
def admin_create_class():
    f = request.form
    if not f.get("name") or not f.get("age_group"):
        flash("Class name and age group are required.", "error")
        return redirect(url_for("admin_classes"))
    run("INSERT INTO classroom (centre_id, name, age_group, capacity, teacher_id, room, colour) VALUES (?,?,?,?,?,?,?)",
        (current_user()["centre_id"], f["name"], f["age_group"], f.get("capacity", 18),
         f.get("teacher_id") or None, f.get("room", ""), f.get("colour", "purple")))
    audit("created class", "classroom")
    flash("Class created.", "success")
    return redirect(url_for("admin_classes"))


@app.get("/classes")
@require_roles("teacher")
def teacher_classes():
    classes = q(
        "SELECT cl.*, (SELECT count(*) FROM child c WHERE c.classroom_id=cl.id AND c.status='active') AS enrolled "
        "FROM classroom cl WHERE cl.centre_id=? ORDER BY cl.id", (current_user()["centre_id"],)
    )
    return render_template("teacher/classes.html", classes=classes)


@app.get("/classes/<int:class_id>")
@require_roles("centre_admin", "teacher")
def class_detail(class_id):
    cls = q1("SELECT * FROM classroom WHERE id=? AND centre_id=?", (class_id, current_user()["centre_id"]))
    if not cls:
        abort(404)
    children = q(
        "SELECT c.*, a.status AS att_status FROM child c LEFT JOIN attendance a ON a.child_id=c.id AND a.day=? "
        "WHERE c.classroom_id=? AND c.status='active' ORDER BY c.first_name",
        (date.today().isoformat(), class_id),
    )
    modules = q("SELECT * FROM module WHERE classroom_id=? ORDER BY start_date DESC", (class_id,))
    assignments = q(
        "SELECT ga.*, g.title, g.emoji FROM game_assignment ga JOIN game g ON g.id=ga.game_id WHERE ga.classroom_id=? ORDER BY ga.created_at DESC",
        (class_id,),
    )
    return render_template("class_detail.html", cls=cls, children=children, modules=modules, assignments=assignments)


# --------------------------------------------------------------------------
# Staff
# --------------------------------------------------------------------------
@app.get("/admin/staff")
@require_roles("centre_admin")
def admin_staff():
    cid = current_user()["centre_id"]
    staff = q("SELECT * FROM user WHERE centre_id=? AND role IN ('teacher','centre_admin') ORDER BY role, first_name", (cid,))
    parents = q("SELECT u.*, (SELECT count(*) FROM guardian_child gc WHERE gc.user_id=u.id) AS children FROM user u WHERE u.centre_id=? AND u.role='parent' ORDER BY u.first_name", (cid,))
    classes = q("SELECT * FROM classroom WHERE centre_id=? ORDER BY id", (cid,))
    return render_template("admin/staff.html", staff=staff, parents=parents, classes=classes)


@app.post("/admin/staff")
@require_roles("centre_admin")
def admin_create_staff():
    f = request.form
    email = f.get("email", "").strip().lower()
    if not f.get("first_name") or not email or not f.get("role"):
        flash("Name, email and role are required.", "error")
        return redirect(url_for("admin_staff"))
    if q1("SELECT 1 FROM user WHERE lower(email)=?", (email,)):
        flash("That email address is already in use.", "error")
        return redirect(url_for("admin_staff"))
    temp = f.get("password") or STARTER_PASSWORD
    uid = run(
        "INSERT INTO user (tenant_id, centre_id, role, first_name, last_name, email, phone, password_hash, job_title) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (current_user()["tenant_id"], current_user()["centre_id"], f["role"], f["first_name"], f["last_name"],
         email, f.get("phone", ""), generate_password_hash(temp), f.get("job_title", "")),
    )
    audit("invited user", "user", uid, f"{email} ({f['role']})")
    notify([uid], "Welcome to Live Kidz", f"Your account was created by {current_user()['first_name']}. Sign in with your email and the temporary password provided by your administrator.", url_for("login"))
    flash(f"Invitation created for {email}. Temporary password: {temp}", "success")
    return redirect(url_for("admin_staff"))


@app.post("/admin/staff/<int:user_id>/status")
@require_roles("centre_admin")
def admin_staff_status(user_id):
    target = q1("SELECT * FROM user WHERE id=? AND centre_id=?", (user_id, current_user()["centre_id"]))
    if not target or target["role"] == "centre_admin":
        abort(403)
    new_status = "inactive" if target["status"] == "active" else "active"
    run("UPDATE user SET status=? WHERE id=?", (new_status, user_id))
    audit("changed user status", "user", user_id, new_status)
    flash(f"{target['first_name']}'s access has been {'revoked' if new_status == 'inactive' else 'restored'}.", "success")
    return redirect(url_for("admin_staff"))


# --------------------------------------------------------------------------
# Learning modules, lessons, requirements
# --------------------------------------------------------------------------
@app.get("/learning")
@require_roles("centre_admin", "teacher")
def learning_home():
    user = current_user()
    modules = q(
        "SELECT m.*, cl.name AS class_name, u.first_name || ' ' || u.last_name AS author, "
        "(SELECT count(*) FROM lesson l WHERE l.module_id=m.id) AS lessons, "
        "(SELECT count(*) FROM lesson_media lm WHERE lm.module_id=m.id) AS videos, "
        "(SELECT count(*) FROM material_requirement r WHERE r.module_id=m.id) AS requirements "
        "FROM module m LEFT JOIN classroom cl ON cl.id=m.classroom_id LEFT JOIN user u ON u.id=m.created_by "
        "WHERE m.centre_id=? ORDER BY m.start_date DESC, m.id DESC", (user["centre_id"],)
    )
    classes = q("SELECT * FROM classroom WHERE centre_id=? ORDER BY id", (user["centre_id"],))
    return render_template("learning/home.html", modules=modules, classes=classes)


@app.post("/learning")
@require_roles("centre_admin", "teacher")
def create_module():
    f = request.form
    if not f.get("title"):
        flash("A module title is required.", "error")
        return redirect(url_for("learning_home"))
    mid = run(
        "INSERT INTO module (centre_id, classroom_id, title, theme, term, age_group, objective, description, "
        "start_date, end_date, created_by, colour) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
        (current_user()["centre_id"], f.get("classroom_id") or None, f["title"], f.get("theme", ""),
         f.get("term", ""), f.get("age_group", ""), f.get("objective", ""), f.get("description", ""),
         f.get("start_date") or date.today().isoformat(), f.get("end_date"), current_user()["id"],
         f.get("colour", "purple")),
    )
    audit("created learning module", "module", mid, f["title"])
    flash("Draft module created. Add lessons and materials, then publish.", "success")
    return redirect(url_for("module_detail", module_id=mid))


def staff_module(module_id):
    """Return a module belonging to the current user's centre, or 404."""
    module = q1(
        "SELECT m.*, cl.name AS class_name FROM module m LEFT JOIN classroom cl ON cl.id=m.classroom_id "
        "WHERE m.id=? AND m.centre_id=?", (module_id, current_user()["centre_id"])
    )
    if not module:
        abort(404)
    return module


def module_media(module_id, published_only=False):
    extra = " AND m.status='published'" if published_only else ""
    return q(
        "SELECT lm.*, l.title AS lesson_title FROM lesson_media lm JOIN module m ON m.id=lm.module_id "
        "LEFT JOIN lesson l ON l.id=lm.lesson_id WHERE lm.module_id=?" + extra +
        " ORDER BY lm.lesson_id, lm.created_at DESC, lm.id DESC", (module_id,)
    )


@app.get("/learning/<int:module_id>")
@require_roles("centre_admin", "teacher")
def module_detail(module_id):
    module = staff_module(module_id)
    lessons = q("SELECT * FROM lesson WHERE module_id=? ORDER BY position, id", (module_id,))
    requirements = q(
        "SELECT r.*, c.first_name, c.last_name, "
        "(SELECT count(*) FROM material_requirement r2 WHERE r2.module_id=r.module_id AND r2.item=r.item) AS families "
        "FROM material_requirement r LEFT JOIN child c ON c.id=r.child_id WHERE r.module_id=? ORDER BY r.due_date, r.item",
        (module_id,),
    )
    children = q("SELECT * FROM child WHERE classroom_id=? AND status='active' ORDER BY first_name", (module["classroom_id"],))
    media = module_media(module_id)
    return render_template("learning/module.html", module=module, lessons=lessons,
                           requirements=requirements, children=children, media=media)


@app.post("/learning/<int:module_id>/lessons")
@require_roles("centre_admin", "teacher")
def add_lesson(module_id):
    module = q1("SELECT * FROM module WHERE id=? AND centre_id=?", (module_id, current_user()["centre_id"]))
    if not module:
        abort(404)
    f = request.form
    pos = scalar("SELECT coalesce(max(position),0)+1 FROM lesson WHERE module_id=?", (module_id,), 1)
    run(
        "INSERT INTO lesson (module_id, title, description, day_label, resources, home_activity, teacher_notes, position) "
        "VALUES (?,?,?,?,?,?,?,?)",
        (module_id, f.get("title", "Untitled lesson"), f.get("description", ""), f.get("day_label", ""),
         f.get("resources", ""), f.get("home_activity", ""), f.get("teacher_notes", ""), pos),
    )
    audit("added lesson", "module", module_id, f.get("title", ""))
    flash("Lesson added.", "success")
    return redirect(url_for("module_detail", module_id=module_id))


@app.post("/learning/<int:module_id>/requirements")
@require_roles("centre_admin", "teacher")
def add_requirement(module_id):
    module = q1("SELECT * FROM module WHERE id=? AND centre_id=?", (module_id, current_user()["centre_id"]))
    if not module:
        abort(404)
    f = request.form
    if not f.get("item"):
        flash("Describe the item families need to bring.", "error")
        return redirect(url_for("module_detail", module_id=module_id))
    child_id = f.get("child_id") or None
    run(
        "INSERT INTO material_requirement (module_id, child_id, classroom_id, item, quantity, due_date) "
        "VALUES (?,?,?,?,?,?)",
        (module_id, child_id, module["classroom_id"], f["item"], f.get("quantity", ""), f.get("due_date")),
    )
    if module["status"] == "published":
        guardians = q(
            "SELECT gc.user_id FROM guardian_child gc JOIN child c ON c.id=gc.child_id "
            "WHERE c.classroom_id=?", (module["classroom_id"],)
        ) if not child_id else q("SELECT user_id FROM guardian_child WHERE child_id=?", (child_id,))
        notify([g["user_id"] for g in guardians], "New item needed",
               f"{f['item']} for {module['title']}", url_for("parent_learning"), "materials")
    audit("added material requirement", "module", module_id, f["item"])
    flash("Material requirement added and guardians notified.", "success")
    return redirect(url_for("module_detail", module_id=module_id))


@app.post("/learning/<int:module_id>/publish")
@require_roles("centre_admin", "teacher")
def publish_module(module_id):
    module = q1("SELECT * FROM module WHERE id=? AND centre_id=?", (module_id, current_user()["centre_id"]))
    if not module:
        abort(404)
    run("UPDATE module SET status='published', published_at=CURRENT_TIMESTAMP, version=version+1 WHERE id=?", (module_id,))
    guardians = q(
        "SELECT DISTINCT gc.user_id FROM guardian_child gc JOIN child c ON c.id=gc.child_id "
        "WHERE c.classroom_id=? AND c.status='active'", (module["classroom_id"],)
    )
    notify([g["user_id"] for g in guardians], f"New module: {module['title']}",
           "A new learning module has been published for your child's class.",
           url_for("parent_learning"), "learning")
    audit("published module", "module", module_id, module["title"])
    flash(f"Module published and {len(guardians)} guardian notification(s) queued.", "success")
    return redirect(url_for("module_detail", module_id=module_id))


@app.post("/learning/<int:module_id>/archive")
@require_roles("centre_admin", "teacher")
def archive_module(module_id):
    module = q1("SELECT * FROM module WHERE id=? AND centre_id=?", (module_id, current_user()["centre_id"]))
    if not module:
        abort(404)
    run("UPDATE module SET status='archived' WHERE id=?", (module_id,))
    audit("archived module", "module", module_id, module["title"])
    flash("Module archived.", "success")
    return redirect(url_for("learning_home"))


# --------------------------------------------------------------------------
# Learning videos and generative studio
# --------------------------------------------------------------------------
@app.get("/media/<int:media_id>")
@require_roles("centre_admin", "teacher", "parent")
def serve_media(media_id):
    media = q1(
        "SELECT lm.*, m.centre_id, m.status AS module_status FROM lesson_media lm "
        "JOIN module m ON m.id=lm.module_id WHERE lm.id=?", (media_id,)
    )
    if not media or media["centre_id"] != current_user()["centre_id"]:
        abort(404)
    if current_user()["role"] == "parent" and media["module_status"] != "published":
        abort(403)
    if media["kind"] == "link":
        return redirect(media["url"])
    return send_from_directory(BASE_DIR, media["file_path"], mimetype=media["mime_type"] or "application/octet-stream")


@app.post("/learning/<int:module_id>/media/link")
@require_roles("centre_admin", "teacher")
def add_video_link(module_id):
    module = staff_module(module_id)
    f = request.form
    url = safe_video_url(f.get("url"))
    if not url:
        flash("Enter a valid http or https video link.", "error")
        return redirect(url_for("module_detail", module_id=module_id))
    lesson_id = f.get("lesson_id", type=int) or None
    if lesson_id and not q1("SELECT id FROM lesson WHERE id=? AND module_id=?", (lesson_id, module_id)):
        abort(404)
    title = (f.get("title") or "").strip() or "Video link"
    run(
        "INSERT INTO lesson_media (module_id, lesson_id, kind, title, url, created_by) VALUES (?,?,?,?,?,?)",
        (module_id, lesson_id, "link", title, url, current_user()["id"]),
    )
    audit("added video link", "module", module_id, f"{title} · {url}")
    flash("Video link added to the module.", "success")
    return redirect(url_for("module_detail", module_id=module_id))


@app.post("/learning/<int:module_id>/media/upload")
@require_roles("centre_admin", "teacher")
def upload_video(module_id):
    staff_module(module_id)
    upload = request.files.get("video")
    if not upload or not upload.filename:
        flash("Choose a video file to upload.", "error")
        return redirect(url_for("module_detail", module_id=module_id))
    ext = Path(upload.filename).suffix.lower()
    if ext not in VIDEO_EXTENSIONS:
        flash("Use an MP4, WebM, OGG, MOV or M4V video file.", "error")
        return redirect(url_for("module_detail", module_id=module_id))
    lesson_id = request.form.get("lesson_id", type=int) or None
    if lesson_id and not q1("SELECT id FROM lesson WHERE id=? AND module_id=?", (lesson_id, module_id)):
        abort(404)
    VIDEO_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{ext}"
    destination = VIDEO_UPLOAD_DIR / stored_name
    upload.save(destination)
    title = (request.form.get("title") or "").strip() or Path(upload.filename).name
    run(
        "INSERT INTO lesson_media (module_id, lesson_id, kind, title, file_path, mime_type, created_by) "
        "VALUES (?,?,?,?,?,?,?)",
        (module_id, lesson_id, "upload", title, str(destination.relative_to(BASE_DIR)).replace("\\", "/"),
         upload.mimetype or VIDEO_MIME.get(ext, "application/octet-stream"), current_user()["id"]),
    )
    audit("uploaded learning video", "module", module_id, f"{title} · {stored_name}")
    flash("Video uploaded and added to the module.", "success")
    return redirect(url_for("module_detail", module_id=module_id))


@app.post("/learning/media/<int:media_id>/delete")
@require_roles("centre_admin", "teacher")
def delete_media(media_id):
    media = q1(
        "SELECT lm.*, m.centre_id FROM lesson_media lm JOIN module m ON m.id=lm.module_id WHERE lm.id=?",
        (media_id,),
    )
    if not media or media["centre_id"] != current_user()["centre_id"]:
        abort(404)
    module_id = media["module_id"]
    if media["kind"] == "upload" and media["file_path"]:
        target = (BASE_DIR / media["file_path"]).resolve()
        if target.is_relative_to(VIDEO_UPLOAD_DIR.resolve()) and target.exists():
            try:
                target.unlink()
            except OSError:
                # On Windows the file may still be held by a media response.
                # The database record is removed now; the orphan is harmless.
                pass
    run("DELETE FROM lesson_media WHERE id=?", (media_id,))
    audit("removed learning video", "module", module_id, media["title"])
    flash("Video removed from the module.", "success")
    return redirect(url_for("module_detail", module_id=module_id))


@app.get("/learning/<int:module_id>/studio")
@require_roles("centre_admin", "teacher")
def ai_studio(module_id):
    module = staff_module(module_id)
    generations = q("SELECT * FROM ai_generation WHERE module_id=? ORDER BY created_at DESC, id DESC", (module_id,))
    games = q("SELECT code, title FROM game WHERE centre_id=? ORDER BY title", (current_user()["centre_id"],))
    return render_template("learning/studio.html", module=module, generations=generations, games=games)


@app.post("/learning/<int:module_id>/generate")
@require_roles("centre_admin", "teacher")
def generate_content(module_id):
    module = staff_module(module_id)
    f = request.form
    kind = f.get("kind", "lesson")
    if kind not in GENERATION_TYPES:
        kind = "lesson"
    prompt = (f.get("prompt") or "").strip()
    if not prompt:
        flash("Describe what you want to generate.", "error")
        return redirect(url_for("ai_studio", module_id=module_id))
    category = f.get("category") if f.get("category") in CATEGORIES else (module["theme"] or CATEGORIES[0])
    if category not in CATEGORIES:
        category = CATEGORIES[0]
    try:
        age_min = int(f.get("age_min") or 3)
        age_max = int(f.get("age_max") or 6)
    except ValueError:
        age_min, age_max = 3, 6
    age_min, age_max = max(1, min(age_min, 7)), max(age_min, min(age_max, 7))
    output, model = generate_learning(kind, prompt, module, category, age_min, age_max)
    gid = run(
        "INSERT INTO ai_generation (centre_id, module_id, kind, prompt, title, summary, payload, model, created_by) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (current_user()["centre_id"], module_id, kind, prompt, output.get("title", "Untitled draft"),
         output.get("summary", ""), json.dumps(output), model, current_user()["id"]),
    )
    audit("generated learning draft", "module", module_id, f"{kind} · {output.get('title', '')}")
    flash(f"{GENERATION_TYPES[kind]} draft ready. Review it before using it.", "success")
    return redirect(url_for("ai_studio", module_id=module_id, highlight=gid))


@app.post("/learning/<int:module_id>/generations/<int:gen_id>/apply")
@require_roles("centre_admin", "teacher")
def apply_generation(module_id, gen_id):
    module = staff_module(module_id)
    generation = q1(
        "SELECT * FROM ai_generation WHERE id=? AND module_id=? AND status='draft'", (gen_id, module_id)
    )
    if not generation:
        abort(404)
    output = json.loads(generation["payload"] or "{}")
    if generation["kind"] == "game":
        code = f"AI-{current_user()['centre_id']}-{gen_id}"
        if q1("SELECT id FROM game WHERE code=?", (code,)):
            flash("This draft has already been added to the game library.", "error")
            return redirect(url_for("ai_studio", module_id=module_id))
        game_id = run(
            "INSERT INTO game (centre_id, code, title, category, age_min, age_max, objective, mechanics, "
            "content_fields, template, emoji, colour, payload) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (current_user()["centre_id"], code, output.get("title", generation["title"]),
             output.get("category", CATEGORIES[0]), int(output.get("age_min") or 3),
             int(output.get("age_max") or 6), output.get("objective", module["objective"] or "Play and learn."),
             output.get("mechanics", "Tap an answer. Hints are always available."),
             output.get("content_fields", "prompt, options, hint"), output.get("template", "choice"),
             output.get("emoji", "🎮"), output.get("colour", "purple"),
             json.dumps(output.get("payload") or {"items": []})),
        )
        run("UPDATE ai_generation SET status='applied', applied_ref=? WHERE id=?", (f"game:{game_id}", gen_id))
        audit("published generated game", "game", game_id, f"{code} · {generation['title']}")
        flash("Game added to the library. You can assign it from the game page.", "success")
    else:
        pos = scalar("SELECT coalesce(max(position),0)+1 FROM lesson WHERE module_id=?", (module_id,), 1)
        lesson_id = run(
            "INSERT INTO lesson (module_id, title, description, day_label, resources, home_activity, teacher_notes, position) "
            "VALUES (?,?,?,?,?,?,?,?)",
            (module_id, output.get("title", generation["title"]),
             output.get("description", output.get("summary", "")), output.get("day_label", ""),
             output.get("resources", ""), output.get("home_activity", ""), output.get("teacher_notes", ""), pos),
        )
        run("UPDATE ai_generation SET status='applied', applied_ref=? WHERE id=?", (f"lesson:{lesson_id}", gen_id))
        audit("added generated lesson", "module", module_id, generation["title"])
        flash("Lesson added to the module. Review the wording before publishing.", "success")
    return redirect(url_for("ai_studio", module_id=module_id))


@app.post("/learning/<int:module_id>/generations/<int:gen_id>/discard")
@require_roles("centre_admin", "teacher")
def discard_generation(module_id, gen_id):
    staff_module(module_id)
    generation = q1("SELECT * FROM ai_generation WHERE id=? AND module_id=?", (gen_id, module_id))
    if not generation:
        abort(404)
    run("UPDATE ai_generation SET status='discarded' WHERE id=?", (gen_id,))
    flash("Draft discarded.", "success")
    return redirect(url_for("ai_studio", module_id=module_id))


@app.get("/learning/checklist")
@require_roles("parent")
def parent_learning():
    children = my_children()
    child_ids = [c["id"] for c in children]
    if not child_ids:
        return render_template("parent/learning.html", children=[], modules=[], requirements=[], assignments=[], videos=[])
    marks = "(" + ",".join("?" * len(child_ids)) + ")"
    modules = q(
        f"SELECT m.*, cl.name AS class_name FROM module m JOIN classroom cl ON cl.id=m.classroom_id "
        f"WHERE m.status='published' AND m.classroom_id IN (SELECT classroom_id FROM child WHERE id IN {marks}) "
        f"ORDER BY m.start_date DESC", tuple(child_ids)
    )
    requirements = q(
        f"SELECT r.*, c.first_name, m.title AS module_title FROM material_requirement r "
        f"JOIN module m ON m.id=r.module_id JOIN child c ON c.id=r.child_id "
        f"WHERE r.child_id IN {marks} OR (r.child_id IS NULL AND r.classroom_id IN "
        f"(SELECT classroom_id FROM child WHERE id IN {marks})) ORDER BY r.due_date", tuple(child_ids) * 2
    )
    assignments = q(
        f"SELECT ga.*, g.title, g.emoji, g.code, g.category, c.first_name FROM game_assignment ga "
        f"JOIN game g ON g.id=ga.game_id JOIN child c ON c.id=ga.child_id "
        f"WHERE ga.child_id IN {marks} ORDER BY ga.created_at DESC", tuple(child_ids)
    )
    videos = q(
        f"SELECT lm.*, m.title AS module_title, l.title AS lesson_title FROM lesson_media lm "
        f"JOIN module m ON m.id=lm.module_id LEFT JOIN lesson l ON l.id=lm.lesson_id "
        f"WHERE m.status='published' AND m.classroom_id IN "
        f"(SELECT classroom_id FROM child WHERE id IN {marks}) ORDER BY lm.created_at DESC", tuple(child_ids)
    )
    return render_template("parent/learning.html", children=children, modules=modules,
                           requirements=requirements, assignments=assignments, videos=videos)


@app.post("/requirements/<int:req_id>/ack")
@require_roles("parent")
def acknowledge_requirement(req_id):
    req = q1("SELECT * FROM material_requirement WHERE id=?", (req_id,))
    if not req:
        abort(404)
    if req["child_id"] and not can_access_child(req["child_id"]):
        abort(403)
    status = request.form.get("status", "ready")
    if status not in ("ready", "alternative", "pending"):
        status = "ready"
    run("UPDATE material_requirement SET status=?, acknowledged_at=CURRENT_TIMESTAMP, acknowledged_by=? WHERE id=?",
        (status, current_user()["id"], req_id))
    teachers = [r["id"] for r in q(
        "SELECT teacher_id AS id FROM classroom WHERE id=? AND teacher_id IS NOT NULL",
        (req["classroom_id"],))]
    notify(teachers, "Checklist updated", f"{current_user()['first_name']} marked '{req['item']}' as {status}.",
           url_for("learning_home"))
    audit("acknowledged material", "requirement", req_id, status)
    flash("Thank you — the teaching team can see your update.", "success")
    return redirect(url_for("parent_learning"))


# --------------------------------------------------------------------------
# Observations / development portfolio
# --------------------------------------------------------------------------
@app.get("/observations")
@require_roles("centre_admin", "teacher")
def observations_home():
    user = current_user()
    if user["role"] == "teacher":
        classes = q("SELECT * FROM classroom WHERE teacher_id=? OR centre_id=?", (user["id"], user["centre_id"]))
        children = q(
            "SELECT c.*, cl.name AS class_name FROM child c JOIN classroom cl ON cl.id=c.classroom_id "
            "WHERE cl.teacher_id=? AND c.status='active' ORDER BY c.first_name", (user["id"],)
        )
        obs = q(
            "SELECT o.*, c.first_name, c.last_name FROM observation o JOIN child c ON c.id=o.child_id "
            "WHERE o.teacher_id=? ORDER BY o.observed_on DESC, o.id DESC LIMIT 40", (user["id"],)
        )
    else:
        classes = q("SELECT * FROM classroom WHERE centre_id=? ORDER BY id", (user["centre_id"],))
        children = q("SELECT c.*, cl.name AS class_name FROM child c JOIN classroom cl ON cl.id=c.classroom_id WHERE c.centre_id=? AND c.status='active' ORDER BY c.first_name", (user["centre_id"],))
        obs = q(
            "SELECT o.*, c.first_name, c.last_name FROM observation o JOIN child c ON c.id=o.child_id "
            "WHERE c.centre_id=? ORDER BY o.observed_on DESC, o.id DESC LIMIT 40", (user["centre_id"],)
        )
    return render_template("observations.html", classes=classes, children=children, observations=obs)


@app.post("/observations")
@require_roles("centre_admin", "teacher")
def create_observation():
    f = request.form
    child_id = f.get("child_id", type=int)
    if not child_id or not can_access_child(child_id):
        abort(403)
    if not f.get("milestone"):
        flash("Describe the milestone observed.", "error")
        return redirect(url_for("observations_home"))
    oid = run(
        "INSERT INTO observation (child_id, teacher_id, domain, milestone, level, note, context, next_step, evidence, observed_on, status) "
        "VALUES (?,?,?,?,?,?,?,?,?,?,'draft')",
        (child_id, current_user()["id"], f.get("domain", "Language"), f["milestone"], f.get("level", "emerging"),
         f.get("note", ""), f.get("context", ""), f.get("next_step", ""), f.get("evidence", ""),
         f.get("observed_on") or date.today().isoformat()),
    )
    audit("recorded observation", "observation", oid)
    flash("Observation saved as a private draft. Release it when you are ready for the family to see it.", "success")
    return redirect(url_for("observations_home"))


@app.post("/observations/<int:obs_id>/release")
@require_roles("centre_admin", "teacher")
def release_observation(obs_id):
    obs = q1("SELECT o.*, c.first_name, c.last_name FROM observation o JOIN child c ON c.id=o.child_id WHERE o.id=?", (obs_id,))
    if not obs or not can_access_child(obs["child_id"]):
        abort(403)
    run("UPDATE observation SET status='released', released_at=CURRENT_TIMESTAMP WHERE id=?", (obs_id,))
    guardians = [r["user_id"] for r in q("SELECT user_id FROM guardian_child WHERE child_id=?", (obs["child_id"],))]
    notify(guardians, f"New observation for {obs['first_name']}", obs["milestone"],
           url_for("child_timeline", child_id=obs["child_id"]), "learning")
    audit("released observation", "observation", obs_id)
    flash("Observation released to the family.", "success")
    return redirect(url_for("observations_home"))


@app.get("/progress/<int:child_id>")
@login_required
def child_progress(child_id):
    if not can_access_child(child_id):
        abort(403)
    child = q1("SELECT * FROM child WHERE id=?", (child_id,))
    obs = q("SELECT * FROM observation WHERE child_id=? AND status='released' ORDER BY observed_on", (child_id,))
    domains = []
    for domain in DOMAINS:
        items = [o for o in obs if o["domain"] == domain]
        latest = items[-1] if items else None
        score = (LEVEL_ORDER.index(latest["level"]) + 1) * 25 if latest else 0
        domains.append(dict(name=domain, latest=latest, count=len(items), score=score))
    sessions = q(
        "SELECT gs.*, g.title, g.emoji FROM game_session gs JOIN game g ON g.id=gs.game_id "
        "WHERE gs.child_id=? AND gs.completed_at IS NOT NULL ORDER BY gs.completed_at DESC LIMIT 10", (child_id,)
    )
    return render_template("progress.html", child=child, domains=domains, observations=obs, sessions=sessions)


# --------------------------------------------------------------------------
# Messaging
# --------------------------------------------------------------------------
@app.get("/messages")
@login_required
def messages_home():
    user = current_user()
    threads = q(
        "SELECT t.*, (SELECT body FROM message m WHERE m.thread_id=t.id ORDER BY m.id DESC LIMIT 1) AS last_body, "
        "(SELECT created_at FROM message m WHERE m.thread_id=t.id ORDER BY m.id DESC LIMIT 1) AS last_at, "
        "(SELECT first_name || ' ' || last_name FROM user u JOIN message m ON m.sender_id=u.id WHERE m.thread_id=t.id ORDER BY m.id DESC LIMIT 1) AS last_sender, "
        "(SELECT count(*) FROM message m WHERE m.thread_id=t.id) AS total "
        "FROM message_thread t JOIN thread_participant p ON p.thread_id=t.id "
        "WHERE p.user_id=? ORDER BY t.last_message_at DESC", (user["id"],)
    )
    people = q(
        "SELECT * FROM user WHERE centre_id=? AND id<>? AND status='active' ORDER BY role, first_name",
        (user["centre_id"], user["id"]),
    )
    if user["role"] == "parent":
        people = [p for p in people if p["role"] in ("teacher", "centre_admin")]
    staff = [p for p in people if p["role"] in ("teacher", "centre_admin")]
    parents = [p for p in people if p["role"] == "parent"]
    return render_template("messages.html", threads=threads, people=people, staff=staff, parents=parents)


@app.post("/messages")
@login_required
def start_thread():
    user = current_user()
    recipient_ids = request.form.getlist("recipient_ids", type=int)
    single = request.form.get("recipient_id", type=int)
    if single:
        recipient_ids.append(single)
    # Quick audience targets (admins/staff tools)
    audience = request.form.get("audience", "").strip()
    if audience in ("staff", "parents", "all") and user["role"] in ("centre_admin", "teacher"):
        rows = q(
            "SELECT id, role FROM user WHERE centre_id=? AND id<>? AND status='active'",
            (user["centre_id"], user["id"]),
        )
        for row in rows:
            if audience == "all":
                recipient_ids.append(row["id"])
            elif audience == "staff" and row["role"] in ("teacher", "centre_admin"):
                recipient_ids.append(row["id"])
            elif audience == "parents" and row["role"] == "parent":
                recipient_ids.append(row["id"])

    # de-dupe while preserving order
    seen = set()
    cleaned = []
    for rid in recipient_ids:
        if rid and rid != user["id"] and rid not in seen:
            seen.add(rid)
            cleaned.append(rid)
    recipient_ids = cleaned

    subject = request.form.get("subject", "").strip() or "New conversation"
    body = request.form.get("body", "").strip()
    if not recipient_ids or not body:
        flash("Choose at least one recipient and write a message.", "error")
        return redirect(url_for("messages_home"))

    recipients = q(
        f"SELECT * FROM user WHERE centre_id=? AND status='active' AND id IN ({','.join('?' * len(recipient_ids))})",
        (user["centre_id"], *recipient_ids),
    )
    if len(recipients) != len(recipient_ids):
        abort(403)

    if user["role"] == "parent":
        if any(r["role"] not in ("teacher", "centre_admin") for r in recipients):
            abort(403)

    tid = run("INSERT INTO message_thread (centre_id, subject, created_by) VALUES (?,?,?)",
              (user["centre_id"], subject, user["id"]))
    run("INSERT INTO thread_participant (thread_id, user_id) VALUES (?,?)", (tid, user["id"]))
    for r in recipients:
        run("INSERT OR IGNORE INTO thread_participant (thread_id, user_id) VALUES (?,?)", (tid, r["id"]))
    run("INSERT INTO message (thread_id, sender_id, body) VALUES (?,?,?)", (tid, user["id"], body))
    notify([r["id"] for r in recipients], f"New message from {user['first_name']}", subject, url_for("thread_view", thread_id=tid), "message")
    audit("started conversation", "thread", tid, f"{subject} ({len(recipients)} recipients)")
    flash(f"Message sent to {len(recipients)} recipient{'s' if len(recipients) != 1 else ''}.", "success")
    return redirect(url_for("thread_view", thread_id=tid))


@app.get("/messages/<int:thread_id>")
@login_required
def thread_view(thread_id):
    user = current_user()
    thread = q1("SELECT * FROM message_thread WHERE id=?", (thread_id,))
    if not thread:
        abort(404)
    participant = q1("SELECT * FROM thread_participant WHERE thread_id=? AND user_id=?", (thread_id, user["id"]))
    if not participant and user["role"] != "centre_admin":
        abort(403)
    if not participant and user["role"] == "centre_admin":
        run("INSERT OR IGNORE INTO thread_participant (thread_id, user_id) VALUES (?,?)", (thread_id, user["id"]))
    msgs = q(
        "SELECT m.*, u.first_name, u.last_name, u.role FROM message m JOIN user u ON u.id=m.sender_id "
        "WHERE m.thread_id=? ORDER BY m.id", (thread_id,)
    )
    people = q("SELECT * FROM user WHERE centre_id=? AND id<>? AND status='active' ORDER BY first_name",
               (user["centre_id"], user["id"]))
    run("UPDATE thread_participant SET last_read_at=CURRENT_TIMESTAMP WHERE thread_id=? AND user_id=?",
        (thread_id, user["id"]))
    return render_template("thread.html", thread=thread, messages=msgs, people=people)


@app.post("/messages/<int:thread_id>")
@login_required
def send_message(thread_id):
    user = current_user()
    thread = q1("SELECT * FROM message_thread WHERE id=?", (thread_id,))
    if not thread:
        abort(404)
    if not q1("SELECT 1 FROM thread_participant WHERE thread_id=? AND user_id=?", (thread_id, user["id"])):
        abort(403)
    body = request.form.get("body", "").strip()
    if body:
        run("INSERT INTO message (thread_id, sender_id, body) VALUES (?,?,?)", (thread_id, user["id"], body))
        run("UPDATE message_thread SET last_message_at=CURRENT_TIMESTAMP WHERE id=?", (thread_id,))
        others = [r["user_id"] for r in q("SELECT user_id FROM thread_participant WHERE thread_id=? AND user_id<>?", (thread_id, user["id"]))]
        notify(others, f"New message from {user['first_name']}", body[:90], url_for("thread_view", thread_id=thread_id), "message")
    return redirect(url_for("thread_view", thread_id=thread_id))


@app.post("/announcements")
@require_roles("centre_admin", "teacher")
def create_announcement():
    f = request.form
    if not f.get("title") or not f.get("body"):
        flash("Announcement needs a title and message.", "error")
        return redirect(url_for("admin_home"))
    aid = run(
        "INSERT INTO announcement (centre_id, classroom_id, title, body, created_by) VALUES (?,?,?,?,?)",
        (current_user()["centre_id"], f.get("classroom_id") or None, f["title"], f["body"], current_user()["id"]),
    )
    if f.get("classroom_id"):
        audience = [r["user_id"] for r in q(
            "SELECT DISTINCT gc.user_id FROM guardian_child gc JOIN child c ON c.id=gc.child_id WHERE c.classroom_id=?",
            (f["classroom_id"],))]
    else:
        audience = [r["id"] for r in q("SELECT id FROM user WHERE centre_id=? AND role='parent'", (current_user()["centre_id"],))]
    notify(audience, f"Announcement: {f['title']}", f["body"][:120], url_for("parent_home"), "announcement")
    audit("posted announcement", "announcement", aid, f["title"])
    flash(f"Announcement sent to {len(audience)} families.", "success")
    return redirect(request.referrer or url_for("admin_home"))


# --------------------------------------------------------------------------
# Notifications
# --------------------------------------------------------------------------
@app.get("/notifications")
@login_required
def notifications():
    items = q("SELECT * FROM notification WHERE user_id=? ORDER BY created_at DESC LIMIT 60", (current_user()["id"],))
    return render_template("notifications.html", items=items)


@app.post("/notifications/<int:nid>/read")
@login_required
def read_notification(nid):
    item = q1("SELECT * FROM notification WHERE id=? AND user_id=?", (nid, current_user()["id"]))
    if item:
        run("UPDATE notification SET read_at=CURRENT_TIMESTAMP WHERE id=?", (nid,))
        if item["link"]:
            return redirect(item["link"])
    return redirect(url_for("notifications"))


@app.post("/notifications/read-all")
@login_required
def read_all_notifications():
    run("UPDATE notification SET read_at=CURRENT_TIMESTAMP WHERE user_id=? AND read_at IS NULL", (current_user()["id"],))
    flash("Inbox marked as read.", "success")
    return redirect(url_for("notifications"))


# --------------------------------------------------------------------------
# Calendar & events
# --------------------------------------------------------------------------
@app.get("/calendar")
@login_required
def calendar_home():
    user = current_user()
    today = date.today()
    try:
        year = int(request.args.get("year", today.year))
        month = int(request.args.get("month", today.month))
        current_month = date(year, month, 1)
    except (TypeError, ValueError):
        current_month = date(today.year, today.month, 1)

    prev_month = (current_month.replace(day=1) - timedelta(days=1)).replace(day=1)
    next_month = (current_month.replace(day=28) + timedelta(days=4)).replace(day=1)

    cal = calendar.Calendar(firstweekday=0)
    events = q(
        "SELECT * FROM event WHERE centre_id=? ORDER BY start_at",
        (user["centre_id"],),
    )
    events_by_day = {}
    month_events = []
    for e in events:
        start = str(e["start_at"])[:10]
        events_by_day.setdefault(start, []).append(e)
        if start.startswith(current_month.strftime("%Y-%m")):
            month_events.append(e)

    weeks = []
    for week in cal.monthdatescalendar(current_month.year, current_month.month):
        week_cells = []
        for day in week:
            iso = day.isoformat()
            week_cells.append({
                "date": day,
                "iso": iso,
                "in_month": day.month == current_month.month,
                "is_today": day == today,
                "events": events_by_day.get(iso, []),
            })
        weeks.append(week_cells)

    rsvps = {r["event_id"]: r["response"] for r in q("SELECT * FROM event_rsvp WHERE user_id=?", (user["id"],))}
    can_create = user["role"] in ("centre_admin", "teacher")
    classes = q("SELECT * FROM classroom WHERE centre_id=? ORDER BY id", (user["centre_id"],))
    return render_template(
        "calendar.html",
        events=month_events,
        all_events=events,
        weeks=weeks,
        current_month=current_month,
        prev_month=prev_month,
        next_month=next_month,
        today=today,
        rsvps=rsvps,
        can_create=can_create,
        classes=classes,
    )


@app.post("/events")
@require_roles("centre_admin", "teacher")
def create_event():
    f = request.form
    if not f.get("title") or not f.get("start_at"):
        flash("Event needs a title and start date.", "error")
        return redirect(url_for("calendar_home"))
    eid = run(
        "INSERT INTO event (centre_id, title, description, start_at, end_at, location, audience, requires_rsvp, created_by) "
        "VALUES (?,?,?,?,?,?,?,?,?)",
        (current_user()["centre_id"], f["title"], f.get("description", ""), f["start_at"], f.get("end_at"),
         f.get("location", ""), f.get("audience", "all"), 1 if f.get("requires_rsvp") else 0, current_user()["id"]),
    )
    audience = [r["id"] for r in q("SELECT id FROM user WHERE centre_id=? AND role='parent'", (current_user()["centre_id"],))]
    notify(audience, f"New event: {f['title']}", f.get("description", "")[:100], url_for("calendar_home"), "event")
    audit("created event", "event", eid, f["title"])
    flash("Event added to the centre calendar.", "success")
    return redirect(url_for("calendar_home"))


@app.post("/events/<int:event_id>/rsvp")
@login_required
def rsvp_event(event_id):
    event = q1("SELECT * FROM event WHERE id=?", (event_id,))
    if not event:
        abort(404)
    response = request.form.get("response", "yes")
    if response not in ("yes", "no", "maybe"):
        response = "yes"
    run(
        "INSERT INTO event_rsvp (event_id, user_id, response, note) VALUES (?,?,?,?) "
        "ON CONFLICT(event_id, user_id) DO UPDATE SET response=excluded.response, note=excluded.note, updated_at=CURRENT_TIMESTAMP",
        (event_id, current_user()["id"], response, request.form.get("note", "")),
    )
    flash("Your RSVP has been saved.", "success")
    return redirect(url_for("calendar_home"))


# --------------------------------------------------------------------------
# Finance
# --------------------------------------------------------------------------
@app.get("/admin/finance")
@require_roles("centre_admin")
def admin_finance():
    cid = current_user()["centre_id"]
    invoices = q(
        "SELECT i.*, c.first_name, c.last_name, cl.name AS class_name FROM invoice i "
        "JOIN child c ON c.id=i.child_id LEFT JOIN classroom cl ON cl.id=c.classroom_id "
        "WHERE c.centre_id=? ORDER BY i.due_date DESC", (cid,)
    )
    totals = {
        "billed": scalar("SELECT coalesce(sum(amount_cents),0) FROM invoice i JOIN child c ON c.id=i.child_id WHERE c.centre_id=? AND i.status<>'cancelled'", (cid,)),
        "paid": scalar("SELECT coalesce(sum(p.amount_cents),0) FROM payment p JOIN invoice i ON i.id=p.invoice_id JOIN child c ON c.id=i.child_id WHERE c.centre_id=?", (cid,)),
        "overdue": scalar("SELECT coalesce(sum(amount_cents),0) FROM invoice i JOIN child c ON c.id=i.child_id WHERE c.centre_id=? AND i.status='overdue'", (cid,)),
        "due": scalar("SELECT coalesce(sum(amount_cents),0) FROM invoice i JOIN child c ON c.id=i.child_id WHERE c.centre_id=? AND i.status='due'", (cid,)),
    }
    plans = q("SELECT * FROM fee_plan WHERE tenant_id=?", (current_user()["tenant_id"],))
    payments = q(
        "SELECT p.*, c.first_name, c.last_name, u.first_name || ' ' || u.last_name AS recorded FROM payment p "
        "JOIN invoice i ON i.id=p.invoice_id JOIN child c ON c.id=i.child_id LEFT JOIN user u ON u.id=p.recorded_by "
        "WHERE c.centre_id=? ORDER BY p.paid_at DESC LIMIT 12", (cid,)
    )
    quote, quote_author = FINANCE_QUOTES[date.today().toordinal() % len(FINANCE_QUOTES)]
    return render_template(
        "admin/finance.html", invoices=invoices, totals=totals, plans=plans, payments=payments,
        finance_quote=quote, finance_quote_author=quote_author,
    )


@app.post("/admin/finance/generate")
@require_roles("centre_admin")
def generate_invoices():
    cid = current_user()["centre_id"]
    period = date.today().strftime("%B %Y")
    default_plan = q1(
        "SELECT * FROM fee_plan WHERE tenant_id=? AND status='active' ORDER BY id LIMIT 1",
        (current_user()["tenant_id"],),
    )
    if not default_plan:
        flash("Create an active fee plan first.", "error")
        return redirect(url_for("admin_fee_plans"))
    created = 0
    children = q(
        "SELECT c.*, "
        "(SELECT fp.name FROM enrolment e JOIN fee_plan fp ON fp.id=e.fee_plan_id "
        " WHERE e.child_id=c.id AND e.status='active' AND fp.status='active' ORDER BY e.id DESC LIMIT 1) AS plan_name, "
        "(SELECT fp.amount_cents FROM enrolment e JOIN fee_plan fp ON fp.id=e.fee_plan_id "
        " WHERE e.child_id=c.id AND e.status='active' AND fp.status='active' ORDER BY e.id DESC LIMIT 1) AS plan_amount "
        "FROM child c WHERE c.centre_id=? AND c.status='active'", (cid,)
    )
    for child in children:
        exists = q1("SELECT 1 FROM invoice WHERE child_id=? AND period=?", (child["id"], period))
        if exists:
            continue
        plan_name = child["plan_name"] or default_plan["name"]
        amount_cents = child["plan_amount"] or default_plan["amount_cents"]
        run("INSERT INTO invoice (child_id, period, description, amount_cents, due_date) VALUES (?,?,?,?,?)",
            (child["id"], period, f"{plan_name} — {period}", amount_cents,
             (date.today() + timedelta(days=7)).isoformat()))
        created += 1
    audit("generated invoices", "invoice", None, f"{created} invoices for {period}")
    flash(f"{created} invoice(s) generated for {period}.", "success")
    return redirect(url_for("admin_finance"))


@app.post("/admin/finance/<int:invoice_id>/pay")
@require_roles("centre_admin")
def record_payment(invoice_id):
    invoice = q1("SELECT i.* FROM invoice i JOIN child c ON c.id=i.child_id WHERE i.id=? AND c.centre_id=?",
                 (invoice_id, current_user()["centre_id"]))
    if not invoice:
        abort(403)
    amount = request.form.get("amount_cents", type=int) or invoice["amount_cents"]
    run("INSERT INTO payment (invoice_id, amount_cents, method, reference, recorded_by) VALUES (?,?,?,?,?)",
        (invoice_id, amount, request.form.get("method", "EFT"), request.form.get("reference", ""), current_user()["id"]))
    run("UPDATE invoice SET status='paid' WHERE id=?", (invoice_id,))
    audit("recorded payment", "invoice", invoice_id, money(amount))
    flash("Payment recorded and receipted.", "success")
    return redirect(url_for("admin_finance"))


@app.post("/admin/finance/<int:invoice_id>/status")
@require_roles("centre_admin")
def set_invoice_status(invoice_id):
    invoice = q1(
        "SELECT i.* FROM invoice i JOIN child c ON c.id=i.child_id "
        "WHERE i.id=? AND c.centre_id=?",
        (invoice_id, current_user()["centre_id"]),
    )
    if not invoice:
        abort(403)
    status = request.form.get("status", "")
    if status not in INVOICE_STATUSES:
        flash("Choose a valid invoice status.", "error")
        return redirect(url_for("admin_finance"))
    if status == invoice["status"]:
        flash("Invoice status is already " + INVOICE_STATUSES[status] + ".", "success")
        return redirect(url_for("admin_finance"))

    detail = f"{invoice['status']} → {status}"
    note = ""
    if status == "paid" and not scalar("SELECT count(*) FROM payment WHERE invoice_id=?", (invoice_id,)):
        run(
            "INSERT INTO payment (invoice_id, amount_cents, method, reference, recorded_by) "
            "VALUES (?,?,?,?,?)",
            (invoice_id, invoice["amount_cents"], "Manual status update",
             f"STATUS-{invoice_id}", current_user()["id"]),
        )
        detail += " · manual receipt recorded"
        note = " A manual receipt was recorded for the full amount."
    elif invoice["status"] == "paid":
        note = " Existing receipts remain on file for audit."

    run("UPDATE invoice SET status=? WHERE id=?", (status, invoice_id))
    audit("changed invoice status", "invoice", invoice_id, detail)
    flash(f"Invoice marked {INVOICE_STATUSES[status]}.{note}", "success")
    return redirect(url_for("admin_finance"))


@app.get("/fees")
@require_roles("parent")
def parent_fees():
    user = current_user()
    invoices = q(
        "SELECT i.*, c.first_name, c.last_name FROM invoice i JOIN child c ON c.id=i.child_id "
        "JOIN guardian_child gc ON gc.child_id=c.id WHERE gc.user_id=? ORDER BY i.due_date DESC", (user["id"],)
    )
    totals = {
        "outstanding": sum(i["amount_cents"] for i in invoices if i["status"] in ("due", "overdue")),
        "paid": sum(i["amount_cents"] for i in invoices if i["status"] == "paid"),
    }
    quote, quote_author = FINANCE_QUOTES[date.today().toordinal() % len(FINANCE_QUOTES)]
    return render_template(
        "parent/fees.html", invoices=invoices, totals=totals,
        finance_quote=quote, finance_quote_author=quote_author,
    )


@app.post("/fees/<int:invoice_id>/pay")
@require_roles("parent")
def parent_pay_invoice(invoice_id):
    invoice = q1("SELECT i.* FROM invoice i JOIN guardian_child gc ON gc.child_id=i.child_id WHERE i.id=? AND gc.user_id=?",
                 (invoice_id, current_user()["id"]))
    if not invoice:
        abort(403)
    run("INSERT INTO payment (invoice_id, amount_cents, method, reference, recorded_by) VALUES (?,?,?,?,?)",
        (invoice_id, invoice["amount_cents"], "Hosted payment", f"PAY-{invoice_id}-{uuid.uuid4().hex[:8]}", current_user()["id"]))
    run("UPDATE invoice SET status='paid' WHERE id=?", (invoice_id,))
    audit("recorded invoice payment", "invoice", invoice_id)
    flash("Payment recorded. No card details are stored by Live Kidz.", "success")
    return redirect(url_for("parent_fees"))


# --------------------------------------------------------------------------
# Parent extras: pickup, consent, incidents, more
# --------------------------------------------------------------------------
@app.get("/pickup")
@require_roles("parent")
def parent_pickup():
    children = my_children()
    people = q(
        "SELECT pp.*, c.first_name FROM pickup_person pp JOIN child c ON c.id=pp.child_id "
        "JOIN guardian_child gc ON gc.child_id=c.id WHERE gc.user_id=? ORDER BY c.first_name, pp.name",
        (current_user()["id"],)
    )
    return render_template("parent/pickup.html", children=children, people=people)


@app.post("/pickup")
@require_roles("parent")
def add_pickup_person():
    child_id = request.form.get("child_id", type=int)
    if not child_id or not can_access_child(child_id):
        abort(403)
    if not request.form.get("name"):
        flash("Enter the person's full name.", "error")
        return redirect(url_for("parent_pickup"))
    run("INSERT INTO pickup_person (child_id, name, relationship, phone, id_number, is_authorised, expires_on) "
        "VALUES (?,?,?,?,?,?,?)",
        (child_id, request.form["name"], request.form.get("relationship", "Guardian"),
         request.form.get("phone", ""), request.form.get("id_number", ""),
         1 if request.form.get("authorised") else 0, request.form.get("expires_on") or None))
    audit("added authorised pickup person", "child", child_id, request.form["name"])
    flash("Authorised pickup person added. Staff will still verify identity at collection.", "success")
    return redirect(url_for("parent_pickup"))


@app.post("/consent/<int:child_id>")
@require_roles("parent")
def update_consent(child_id):
    if not can_access_child(child_id):
        abort(403)
    consent_type = request.form.get("consent_type", "")
    granted = 1 if request.form.get("granted") else 0
    run(
        "INSERT INTO consent (child_id, consent_type, granted, granted_by, updated_at) VALUES (?,?,?,?,CURRENT_TIMESTAMP) "
        "ON CONFLICT(child_id, consent_type) DO UPDATE SET granted=excluded.granted, granted_by=excluded.granted_by, updated_at=CURRENT_TIMESTAMP",
        (child_id, consent_type, granted, current_user()["id"]),
    )
    audit("updated consent", "child", child_id, f"{consent_type}={granted}")
    flash("Consent preference updated.", "success")
    return redirect(url_for("parent_more"))


@app.get("/more")
@require_roles("parent")
def parent_more():
    children = my_children()
    consents = {}
    for c in children:
        consents[c["id"]] = q("SELECT * FROM consent WHERE child_id=?", (c["id"],))
    incidents = q(
        "SELECT i.*, c.first_name FROM incident i JOIN child c ON c.id=i.child_id "
        "JOIN guardian_child gc ON gc.child_id=c.id WHERE gc.user_id=? ORDER BY i.day DESC", (current_user()["id"],)
    )
    health_sessions = q(
        "SELECT hs.*, c.first_name FROM health_session hs JOIN child c ON c.id=hs.child_id "
        "JOIN guardian_child gc ON gc.child_id=c.id WHERE gc.user_id=? ORDER BY hs.day DESC, hs.id DESC LIMIT 20",
        (current_user()["id"],),
    )
    announcements = q("SELECT * FROM announcement WHERE centre_id=? ORDER BY created_at DESC LIMIT 10", (current_user()["centre_id"],))
    return render_template("parent/more.html", children=children, consents=consents,
                           incidents=incidents, health_sessions=health_sessions, announcements=announcements)


@app.post("/incidents/<int:incident_id>/ack")
@require_roles("parent")
def acknowledge_incident(incident_id):
    inc = q1("SELECT * FROM incident WHERE id=?", (incident_id,))
    if not inc or not can_access_child(inc["child_id"]):
        abort(403)
    run("UPDATE incident SET guardian_ack_at=CURRENT_TIMESTAMP WHERE id=?", (incident_id,))
    audit("acknowledged incident", "incident", incident_id)
    flash("Thank you — the centre has recorded your acknowledgement.", "success")
    return redirect(url_for("parent_more"))


# --------------------------------------------------------------------------
# Games
# --------------------------------------------------------------------------
@app.get("/games")
@require_roles("centre_admin", "teacher")
def games_catalogue():
    user = current_user()
    category = request.args.get("category", "")
    age = request.args.get("age", type=int)
    sql = "SELECT * FROM game WHERE status='published' AND (centre_id IS NULL OR centre_id=?)"
    args = [user["centre_id"]]
    if category:
        sql += " AND category=?"
        args.append(category)
    if age:
        sql += " AND age_min<=? AND age_max>=?"
        args += [age, age]
    games = q(sql + " ORDER BY code", tuple(args))
    classes = q("SELECT * FROM classroom WHERE centre_id=? ORDER BY id", (user["centre_id"],))
    children = q("SELECT * FROM child WHERE centre_id=? AND status='active' ORDER BY first_name", (user["centre_id"],))
    assignments = q(
        "SELECT ga.*, g.title, g.emoji, g.code, c.first_name, cl.name AS class_name, u.first_name || ' ' || u.last_name AS assigned_name "
        "FROM game_assignment ga JOIN game g ON g.id=ga.game_id LEFT JOIN child c ON c.id=ga.child_id "
        "LEFT JOIN classroom cl ON cl.id=ga.classroom_id LEFT JOIN user u ON u.id=ga.assigned_by "
        "WHERE c.centre_id=? OR cl.centre_id=? ORDER BY ga.created_at DESC LIMIT 20",
        (user["centre_id"], user["centre_id"])
    )
    return render_template("games/catalogue.html", games=games, classes=classes, children=children,
                           assignments=assignments, category=category, age=age)


@app.get("/games/<code>")
@require_roles("centre_admin", "teacher")
def game_detail(code):
    game = q1("SELECT * FROM game WHERE code=?", (code,))
    if not game or (game["centre_id"] and game["centre_id"] != current_user()["centre_id"]):
        abort(404)
    classes = q("SELECT * FROM classroom WHERE centre_id=? ORDER BY id", (current_user()["centre_id"],))
    children = q("SELECT * FROM child WHERE centre_id=? AND status='active' ORDER BY first_name", (current_user()["centre_id"],))
    modules = q("SELECT * FROM module WHERE centre_id=? AND status='published' ORDER BY title", (current_user()["centre_id"],))
    assignments = q(
        "SELECT ga.*, c.first_name, cl.name AS class_name FROM game_assignment ga "
        "LEFT JOIN child c ON c.id=ga.child_id LEFT JOIN classroom cl ON cl.id=ga.classroom_id "
        "WHERE ga.game_id=? ORDER BY ga.created_at DESC", (game["id"],)
    )
    sessions = q(
        "SELECT gs.*, c.first_name FROM game_session gs JOIN child c ON c.id=gs.child_id "
        "WHERE gs.game_id=? AND gs.completed_at IS NOT NULL ORDER BY gs.completed_at DESC LIMIT 8", (game["id"],)
    )
    return render_template("games/detail.html", game=game, classes=classes, children=children,
                           modules=modules, assignments=assignments, sessions=sessions)


@app.post("/games/<code>/assign")
@require_roles("centre_admin", "teacher")
def assign_game(code):
    game = q1("SELECT * FROM game WHERE code=?", (code,))
    if not game:
        abort(404)
    f = request.form
    child_id = f.get("child_id", type=int)
    classroom_id = f.get("classroom_id", type=int)
    if not child_id and not classroom_id:
        flash("Choose a class or a child to assign this game to.", "error")
        return redirect(url_for("game_detail", code=code))
    aid = run(
        "INSERT INTO game_assignment (game_id, classroom_id, child_id, module_id, difficulty, due_at, assigned_by) "
        "VALUES (?,?,?,?,?,?,?)",
        (game["id"], classroom_id or None, child_id or None, f.get("module_id") or None,
         f.get("difficulty", "standard"), f.get("due_at") or None, current_user()["id"]),
    )
    if child_id:
        guardians = [r["user_id"] for r in q("SELECT user_id FROM guardian_child WHERE child_id=?", (child_id,))]
        notify(guardians, f"New game assigned: {game['title']}", game["objective"],
               url_for("parent_learning"), "learning")
    else:
        guardians = [r["user_id"] for r in q(
            "SELECT DISTINCT gc.user_id FROM guardian_child gc JOIN child c ON c.id=gc.child_id WHERE c.classroom_id=?",
            (classroom_id,))]
        notify(guardians, f"New game for the class: {game['title']}", game["objective"],
               url_for("parent_learning"), "learning")
    audit("assigned game", "game", game["id"], f"{code} -> {child_id or classroom_id}")
    flash(f"Game assigned and {len(guardians)} family notification(s) queued.", "success")
    return redirect(url_for("game_detail", code=code))


@app.get("/play/launch/<int:child_id>")
@require_roles("parent", "teacher", "centre_admin")
def launch_play(child_id):
    if not can_access_child(child_id):
        abort(403)
    child = q1("SELECT * FROM child WHERE id=?", (child_id,))
    session["play_child_id"] = child_id
    audit("launched child play mode", "child", child_id)
    return redirect(url_for("play_home"))


@app.get("/play")
@require_roles("parent", "teacher", "centre_admin")
def play_home():
    child_id = session.get("play_child_id")
    if not child_id:
        flash("Choose a child to launch a supervised play session.", "info")
        return redirect(role_home())
    child = q1("SELECT * FROM child WHERE id=?", (child_id,))
    if not child or not can_access_child(child_id):
        session.pop("play_child_id", None)
        abort(403)
    assigned = q(
        "SELECT DISTINCT g.* FROM game g JOIN game_assignment ga ON ga.game_id=g.id "
        "WHERE ga.child_id=? OR ga.classroom_id=?", (child_id, child["classroom_id"])
    )
    all_games = q(
        "SELECT * FROM game WHERE status='published' AND (centre_id IS NULL OR centre_id=?) ORDER BY code",
        (child["centre_id"],)
    )
    return render_template("games/play_home.html", child=child, games=assigned, all_games=all_games)


@app.post("/play/exit")
def exit_play():
    session.pop("play_child_id", None)
    flash("Play session ended by an adult.", "success")
    return redirect(role_home())


@app.get("/play/<code>")
@require_roles("parent", "teacher", "centre_admin")
def play_game(code):
    child_id = session.get("play_child_id")
    if not child_id:
        return redirect(url_for("play_home"))
    child = q1("SELECT * FROM child WHERE id=?", (child_id,))
    if not child or not can_access_child(child_id):
        abort(403)
    game = q1("SELECT * FROM game WHERE code=? AND status='published'", (code,))
    if not game or (game["centre_id"] and game["centre_id"] != child["centre_id"]):
        abort(404)
    import json
    payload = json.loads(game["payload"] or "{}")
    return render_template("games/play.html", game=game, payload=payload, child=child)


@app.post("/play/<code>/complete")
@require_roles("parent", "teacher", "centre_admin")
def complete_game(code):
    child_id = session.get("play_child_id")
    if not child_id or not can_access_child(child_id):
        abort(403)
    game = q1("SELECT * FROM game WHERE code=?", (code,))
    if not game:
        abort(404)
    data = request.get_json(silent=True) or request.form
    score = int(data.get("score", 0) or 0)
    total = int(data.get("total", 0) or 0)
    support = data.get("support", "independent")
    if support not in ("independent", "supported"):
        support = "independent"
    assignment = q1(
        "SELECT * FROM game_assignment WHERE game_id=? AND (child_id=? OR classroom_id=?) ORDER BY created_at DESC LIMIT 1",
        (game["id"], child_id, q1("SELECT classroom_id FROM child WHERE id=?", (child_id,))["classroom_id"]),
    )
    sid = run(
        "INSERT INTO game_session (child_id, game_id, assignment_id, completed_at, score, total, support_level) "
        "VALUES (?,?,?,CURRENT_TIMESTAMP,?,?,?)",
        (child_id, game["id"], assignment["id"] if assignment else None, score, total, support),
    )
    audit("completed game session", "game", game["id"], f"{code} {score}/{total}")
    return jsonify(ok=True, session=sid)


# --------------------------------------------------------------------------
# Reports
# --------------------------------------------------------------------------
def build_current_report():
    """Run the shared report queries with the current request's filters."""
    return reporting.build_report(
        get_db(), current_user()["centre_id"], request.args,
        MODULE_STATUSES, DOMAINS, CATEGORIES,
    )


@app.get("/admin/reports")
@require_roles("centre_admin")
def admin_reports():
    report = build_current_report()
    summary = report["summary"]
    filters = report["filters"]
    export_query = urlencode({k: str(v) for k, v in filters.items() if v not in (None, "")})
    suffix = "?" + export_query if export_query else ""
    return render_template(
        "admin/reports.html",
        total_children=summary["total_children"], attendance_rate=summary["attendance_rate"],
        present=summary["present"], possible=summary["possible"],
        attendance_breakdown=report["attendance_breakdown"],
        classes=report["classes"], modules=report["modules"], ageing=report["ageing"],
        domains=report["domains"], games=report["games"], charts=report["charts"],
        classrooms=report["classrooms"], filters=filters, domain_options=DOMAINS,
        csv_url=url_for("admin_reports_export", fmt="csv") + suffix,
        xlsx_url=url_for("admin_reports_export", fmt="xlsx") + suffix,
    )


@app.get("/admin/reports/export/<string:fmt>")
@require_roles("centre_admin")
def admin_reports_export(fmt):
    if fmt not in ("csv", "xlsx"):
        abort(404)
    report = build_current_report()
    if fmt == "csv":
        payload = reporting.csv_bytes(report)
        mimetype = "text/csv"
    else:
        payload = reporting.xlsx_bytes(report)
        mimetype = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    response = Response(payload, mimetype=mimetype)
    if fmt == "csv":
        response.headers["Content-Type"] = "text/csv; charset=utf-8"
    response.headers["Content-Disposition"] = f'attachment; filename="{reporting.report_filename(fmt)}"'
    audit(
        "exported report", "report", None,
        f"{fmt} · {reporting.filter_summary(report['filters'], report['classrooms'])}",
    )
    return response


# --------------------------------------------------------------------------
# Fee plans
# --------------------------------------------------------------------------
def get_fee_plan(plan_id):
    plan = q1(
        "SELECT * FROM fee_plan WHERE id=? AND tenant_id=?",
        (plan_id, current_user()["tenant_id"]),
    )
    if not plan:
        abort(404)
    return plan


def fee_plan_form_values(form, plan_id=None):
    name = (form.get("name") or "").strip()
    amount_cents = parse_money_to_cents(form.get("amount"))
    cycle = form.get("billing_cycle", "monthly")
    description = (form.get("description") or "").strip()

    if not name:
        flash("Enter a fee plan name.", "error")
        return None
    if amount_cents is None:
        flash("Enter a valid amount greater than zero, for example R 3,200.", "error")
        return None
    if cycle not in BILLING_CYCLES:
        flash("Choose a valid billing cycle.", "error")
        return None

    duplicate_sql = "SELECT id FROM fee_plan WHERE tenant_id=? AND lower(name)=lower(?)"
    duplicate_args = [current_user()["tenant_id"], name]
    if plan_id:
        duplicate_sql += " AND id<>?"
        duplicate_args.append(plan_id)
    if q1(duplicate_sql, tuple(duplicate_args)):
        flash("A fee plan with that name already exists.", "error")
        return None

    return {
        "name": name, "amount_cents": amount_cents,
        "billing_cycle": cycle, "description": description,
    }


def other_active_fee_plans(plan_id=None):
    sql = "SELECT count(*) FROM fee_plan WHERE tenant_id=? AND status='active'"
    args = [current_user()["tenant_id"]]
    if plan_id:
        sql += " AND id<>?"
        args.append(plan_id)
    return scalar(sql, tuple(args))


@app.get("/admin/fee-plans")
@require_roles("centre_admin")
def admin_fee_plans():
    user = current_user()
    plans = q(
        "SELECT fp.*, "
        "(SELECT count(*) FROM enrolment e WHERE e.fee_plan_id=fp.id AND e.status='active') AS children "
        "FROM fee_plan fp WHERE fp.tenant_id=? "
        "ORDER BY CASE WHEN fp.status='active' THEN 0 ELSE 1 END, fp.id", (user["tenant_id"],)
    )
    children = q(
        "SELECT c.id, c.first_name, c.last_name, cl.name AS class_name, e.fee_plan_id AS plan_id "
        "FROM child c LEFT JOIN classroom cl ON cl.id=c.classroom_id "
        "LEFT JOIN enrolment e ON e.id=("
        " SELECT e2.id FROM enrolment e2 WHERE e2.child_id=c.id AND e2.status='active' ORDER BY e2.id DESC LIMIT 1) "
        "WHERE c.centre_id=? AND c.status='active' ORDER BY c.first_name, c.last_name", (user["centre_id"],)
    )
    return render_template(
        "admin/fee_plans.html", plans=plans, children=children,
        active_plans=[p for p in plans if p["status"] == "active"],
    )


@app.post("/admin/fee-plans")
@require_roles("centre_admin")
def create_fee_plan():
    values = fee_plan_form_values(request.form)
    if not values:
        return redirect(url_for("admin_fee_plans"))
    plan_id = run(
        "INSERT INTO fee_plan (tenant_id, name, amount_cents, billing_cycle, description, status) "
        "VALUES (?,?,?,?,?,'active')",
        (current_user()["tenant_id"], values["name"], values["amount_cents"],
         values["billing_cycle"], values["description"]),
    )
    audit("created fee plan", "fee_plan", plan_id, f"{values['name']} · {money(values['amount_cents'])}")
    flash("Fee plan created. Assign children to it below.", "success")
    return redirect(url_for("admin_fee_plans"))


@app.post("/admin/fee-plans/<int:plan_id>/edit")
@require_roles("centre_admin")
def edit_fee_plan(plan_id):
    get_fee_plan(plan_id)
    values = fee_plan_form_values(request.form, plan_id)
    if not values:
        return redirect(url_for("admin_fee_plans"))
    run(
        "UPDATE fee_plan SET name=?, amount_cents=?, billing_cycle=?, description=? WHERE id=?",
        (values["name"], values["amount_cents"], values["billing_cycle"], values["description"], plan_id),
    )
    audit("updated fee plan", "fee_plan", plan_id, f"{values['name']} · {money(values['amount_cents'])}")
    flash("Fee plan updated. Existing invoices keep their original amount.", "success")
    return redirect(url_for("admin_fee_plans"))


@app.post("/admin/fee-plans/<int:plan_id>/status")
@require_roles("centre_admin")
def set_fee_plan_status(plan_id):
    plan = get_fee_plan(plan_id)
    status = "active" if request.form.get("status") == "active" else "archived"
    if status == "archived" and plan["status"] == "active" and other_active_fee_plans(plan_id) == 0:
        flash("Keep at least one active fee plan for invoicing.", "error")
        return redirect(url_for("admin_fee_plans"))
    run("UPDATE fee_plan SET status=? WHERE id=?", (status, plan_id))
    audit("changed fee plan status", "fee_plan", plan_id, f"{plan['name']} → {status}")
    flash(f"Fee plan {status}.", "success")
    return redirect(url_for("admin_fee_plans"))


@app.post("/admin/fee-plans/<int:plan_id>/delete")
@require_roles("centre_admin")
def delete_fee_plan(plan_id):
    plan = get_fee_plan(plan_id)
    used = scalar("SELECT count(*) FROM enrolment WHERE fee_plan_id=?", (plan_id,), 0)
    if used:
        flash("This plan is assigned to children. Archive it instead of deleting it.", "error")
        return redirect(url_for("admin_fee_plans"))
    if plan["status"] == "active" and other_active_fee_plans(plan_id) == 0:
        flash("Keep at least one active fee plan for invoicing.", "error")
        return redirect(url_for("admin_fee_plans"))
    run("DELETE FROM fee_plan WHERE id=?", (plan_id,))
    audit("deleted fee plan", "fee_plan", plan_id, plan["name"])
    flash("Fee plan deleted.", "success")
    return redirect(url_for("admin_fee_plans"))


@app.post("/admin/fee-plans/assignments")
@require_roles("centre_admin")
def save_plan_assignments():
    user = current_user()
    valid_ids = {
        p["id"] for p in q("SELECT id FROM fee_plan WHERE tenant_id=? AND status='active'", (user["tenant_id"],))
    }
    changes = []
    for child in q(
        "SELECT id, classroom_id FROM child WHERE centre_id=? AND status='active'", (user["centre_id"],)
    ):
        raw = request.form.get(f"plan_{child['id']}", "")
        plan_id = int(raw) if raw.isdigit() else None
        if plan_id and plan_id not in valid_ids:
            flash("One of the selected fee plans is not available for this centre.", "error")
            return redirect(url_for("admin_fee_plans"))
        changes.append((child, plan_id))

    saved = 0
    for child, plan_id in changes:
        enrolment = q1(
            "SELECT id FROM enrolment WHERE child_id=? AND status='active' ORDER BY id DESC LIMIT 1",
            (child["id"],),
        )
        if enrolment:
            run("UPDATE enrolment SET fee_plan_id=? WHERE id=?", (plan_id, enrolment["id"]))
        else:
            run(
                "INSERT INTO enrolment (child_id, classroom_id, fee_plan_id, start_date) VALUES (?,?,?,?)",
                (child["id"], child["classroom_id"], plan_id, date.today().isoformat()),
            )
        saved += 1
    audit("updated fee plan assignments", "fee_plan", None, f"{saved} children")
    flash(f"Fee plan assignments saved for {saved} children.", "success")
    return redirect(url_for("admin_fee_plans"))


# --------------------------------------------------------------------------
# Settings, audit
# --------------------------------------------------------------------------
@app.get("/admin/settings")
@require_roles("centre_admin")
def admin_settings():
    centre = q1("SELECT * FROM centre WHERE id=?", (current_user()["centre_id"],))
    plans = q("SELECT * FROM fee_plan WHERE tenant_id=?", (current_user()["tenant_id"],))
    tenant = q1("SELECT * FROM tenant WHERE id=?", (current_user()["tenant_id"],))
    return render_template("admin/settings.html", centre=centre, plans=plans, tenant=tenant)


@app.post("/admin/settings")
@require_roles("centre_admin")
def save_settings():
    f = request.form
    run("UPDATE centre SET name=?, address=?, phone=?, email=?, hours=? WHERE id=?",
        (f.get("name", ""), f.get("address", ""), f.get("phone", ""), f.get("email", ""),
         f.get("hours", ""), current_user()["centre_id"]))
    audit("updated centre settings", "centre", current_user()["centre_id"])
    flash("Centre settings saved.", "success")
    return redirect(url_for("admin_settings"))


@app.get("/admin/audit")
@require_roles("centre_admin")
def admin_audit():
    events = q(
        "SELECT a.*, u.first_name, u.last_name, u.role FROM audit_event a LEFT JOIN user u ON u.id=a.actor_id "
        "ORDER BY a.id DESC LIMIT 200"
    )
    return render_template("admin/audit.html", events=events)


# --------------------------------------------------------------------------
# Platform administration
# --------------------------------------------------------------------------
@app.get("/platform")
@require_roles("platform_admin")
def platform_home():
    tenants = q(
        "SELECT t.*, (SELECT count(*) FROM centre c WHERE c.tenant_id=t.id) AS centres, "
        "(SELECT count(*) FROM child c WHERE c.tenant_id=t.id AND c.status='active') AS children, "
        "(SELECT count(*) FROM user u WHERE u.tenant_id=t.id AND u.status='active') AS users "
        "FROM tenant t ORDER BY t.id"
    )
    totals = {
        "tenants": len(tenants),
        "centres": scalar("SELECT count(*) FROM centre"),
        "children": scalar("SELECT count(*) FROM child WHERE status='active'"),
        "users": scalar("SELECT count(*) FROM user WHERE status='active'"),
    }
    recent = q(
        "SELECT a.*, u.first_name, u.last_name FROM audit_event a LEFT JOIN user u ON u.id=a.actor_id ORDER BY a.id DESC LIMIT 10"
    )
    return render_template("platform/home.html", tenants=tenants, totals=totals, recent=recent)


@app.get("/platform/tenants")
@require_roles("platform_admin")
def platform_tenants():
    tenants = q(
        "SELECT t.*, (SELECT count(*) FROM centre c WHERE c.tenant_id=t.id) AS centres, "
        "(SELECT count(*) FROM child c WHERE c.tenant_id=t.id AND c.status='active') AS children, "
        "(SELECT count(*) FROM user u WHERE u.tenant_id=t.id) AS users FROM tenant t ORDER BY t.id"
    )
    return render_template("platform/tenants.html", tenants=tenants)


@app.get("/platform/health")
@require_roles("platform_admin")
def platform_health():
    checks = [
        ("Database", "Operational", "SQLite store responding", "ok"),
        ("Notification queue", "Operational", "0 failed jobs · retry queue healthy", "ok"),
        ("Media storage", "Operational", "Private object store · signed URLs", "ok"),
        ("Payment provider", "Not configured", "Hosted checkout is not connected", "warn"),
        ("Email / push", "Not configured", "In-app inbox active; external delivery is not configured", "warn"),
    ]
    counts = {
        "notifications": scalar("SELECT count(*) FROM notification"),
        "unread": scalar("SELECT count(*) FROM notification WHERE read_at IS NULL"),
        "sessions": scalar("SELECT count(*) FROM game_session WHERE completed_at IS NOT NULL"),
        "audits": scalar("SELECT count(*) FROM audit_event"),
    }
    return render_template("platform/health.html", checks=checks, counts=counts)


# --------------------------------------------------------------------------
# Misc
# --------------------------------------------------------------------------
@app.get("/search")
@login_required
def search():
    term = request.args.get("q", "").strip()
    results = {"children": [], "modules": [], "threads": []}
    if term:
        user = current_user()
        like = f"%{term}%"
        if user["role"] in ("centre_admin", "teacher", "platform_admin"):
            results["children"] = q(
                "SELECT * FROM child WHERE centre_id=? AND (first_name LIKE ? OR last_name LIKE ?) LIMIT 10",
                (user["centre_id"], like, like))
        results["modules"] = q(
            "SELECT * FROM module WHERE centre_id=? AND title LIKE ? LIMIT 10", (user["centre_id"], like))
        results["threads"] = q(
            "SELECT t.* FROM message_thread t JOIN thread_participant p ON p.thread_id=t.id "
            "WHERE p.user_id=? AND t.subject LIKE ? LIMIT 10", (user["id"], like))
    return render_template("search.html", term=term, results=results)


@app.get("/healthz")
def healthz():
    return jsonify(status="ok", time=datetime.now().isoformat())


if __name__ == "__main__":
    if not DB_PATH.exists():
        raise SystemExit("Database not found. Run: python seed.py")
    app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5000)), debug=True)
