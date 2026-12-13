import csv
import hmac
import io
import json
import logging
import math
import os
from datetime import datetime, timedelta
from functools import wraps

from flask import (
    Flask, Response, render_template, request, redirect, url_for,
    abort, session, jsonify, flash,
)
from flask_wtf.csrf import CSRFProtect
from werkzeug.middleware.proxy_fix import ProxyFix

import config
import db
import ai_service
import automation
from ratelimit import RateLimiter
from validators import validate_lead

# ---------------------------------------------------------------
# Logging
# ---------------------------------------------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("bizbot")

# ---------------------------------------------------------------
# App setup and security settings
# ---------------------------------------------------------------
IS_PRODUCTION = bool(os.getenv("RENDER"))  # Render sets this automatically


def check_config():
    """Fail fast in production if required settings are missing."""
    if IS_PRODUCTION:
        missing = []
        if not config.SECRET_KEY:
            missing.append("SECRET_KEY")
        if not config.ADMIN_PASSWORD:
            missing.append("ADMIN_PASSWORD")
        if missing:
            raise RuntimeError("Missing required settings: " + ", ".join(missing))
    if not config.GEMINI_API_KEY:
        logger.warning("GEMINI_API_KEY is not set: the chatbot will show fallback replies")
    if not (config.SMTP_USER and config.SMTP_PASSWORD):
        logger.warning("Email is not configured: automation will only log")


check_config()

app = Flask(__name__)
app.secret_key = config.SECRET_KEY
csrf = CSRFProtect(app)

# Render sits behind a proxy; this makes request.remote_addr the real visitor IP
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1)

app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SECURE"] = IS_PRODUCTION
app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=2)

login_limiter = RateLimiter(max_hits=5, window_seconds=300)
chat_limiter = RateLimiter(max_hits=15, window_seconds=60)

STATUSES = ["New", "Contacted", "Converted", "Closed"]
PER_PAGE = 10
SORTABLE = {"created_at", "full_name", "course", "status", "lead_id"}

# Load the course catalog once when the app starts.
with open(os.path.join(config.BASE_DIR, "knowledge.json"), encoding="utf-8") as f:
    KNOWLEDGE = json.load(f)
COURSES = [c["name"] for c in KNOWLEDGE["courses"]]

db.init_db()  # make sure the tables exist


@app.after_request
def add_security_headers(resp):
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    return resp


# ---------------------------------------------------------------
# Public pages
# ---------------------------------------------------------------
@app.route("/")
def home():
    return redirect(url_for("chat"))


@app.route("/health")
def health():
    """Used by Render to check the app is alive and the database works."""
    try:
        db.get_stats()
        return jsonify({"status": "ok"}), 200
    except Exception:
        logger.exception("Health check failed")
        return jsonify({"status": "error"}), 503


@app.route("/lead", methods=["GET", "POST"])
def lead_form():
    errors = {}
    form = {}
    if request.method == "POST":
        form = request.form
        errors, cleaned = validate_lead(request.form, COURSES)
        if not errors:
            try:
                lead_id = db.add_lead(**cleaned)
                logger.info("New lead saved: %s", lead_id)
                saved = db.get_lead(lead_id)
                if saved:
                    automation.process_new_lead_async(dict(saved))
                return redirect(url_for("success", lead_id=lead_id))
            except db.DuplicateLeadError as e:
                errors["form"] = str(e)
    return render_template("lead_form.html", courses=COURSES, errors=errors, form=form)


@app.route("/success/<lead_id>")
def success(lead_id):
    lead = db.get_lead(lead_id)
    if not lead:
        abort(404)
    return render_template("success.html", lead=lead)


@app.route("/chat")
def chat():
    return render_template("chat.html")


@app.route("/api/chat", methods=["POST"])
@csrf.exempt
def api_chat():
    ip = request.remote_addr or "unknown"
    if chat_limiter.is_blocked(ip):
        return jsonify({"ok": False, "reply": "You're sending messages too fast. Please wait a minute."}), 429
    chat_limiter.record(ip)

    data = request.get_json(silent=True) or {}
    history = data.get("history", [])

    clean = []
    for m in history[-10:]:
        if isinstance(m, dict) and m.get("role") in ("user", "assistant") \
                and isinstance(m.get("content"), str) and m["content"].strip():
            clean.append({"role": m["role"], "content": m["content"][:1000]})

    if not clean or clean[-1]["role"] != "user":
        return jsonify({"ok": False, "reply": "Please type a message."}), 400

    ok, text = ai_service.get_reply(clean, KNOWLEDGE)
    if not ok:
        logger.warning("Chatbot returned an error reply")
    return jsonify({"ok": ok, "reply": text})


# ---------------------------------------------------------------
# Admin: login, logout
# ---------------------------------------------------------------
def login_required(view):
    """Blocks a page unless the admin is logged in."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("admin_login"))
        return view(*args, **kwargs)
    return wrapped


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    error = None
    ip = request.remote_addr or "unknown"
    if request.method == "POST":
        if login_limiter.is_blocked(ip):
            mins = login_limiter.retry_after_minutes(ip)
            error = f"Too many failed attempts. Try again in about {mins} minute(s)."
            return render_template("admin_login.html", error=error), 429
        entered = request.form.get("password", "")
        if config.ADMIN_PASSWORD and hmac.compare_digest(entered, config.ADMIN_PASSWORD):
            login_limiter.reset(ip)
            session.clear()
            session["admin"] = True
            session.permanent = True
            logger.info("Admin logged in from %s", ip)
            return redirect(url_for("admin"))
        login_limiter.record(ip)
        logger.warning("Failed admin login from %s", ip)
        error = "Wrong password."
    return render_template("admin_login.html", error=error)


@app.route("/admin/logout")
def admin_logout():
    session.clear()
    return redirect(url_for("admin_login"))


# ---------------------------------------------------------------
# Admin: dashboard helpers
# ---------------------------------------------------------------
def get_filtered_leads(search, status, sort, direction):
    """Searches, filters by status, then sorts the leads."""
    leads = db.list_leads(search=search, status=status)
    return sorted(
        leads,
        key=lambda l: str(l.get(sort) or "").lower(),
        reverse=(direction == "desc"),
    )

def leads_per_day(days=14):
    """Counts leads per day for the last `days` days (for the chart)."""
    counts = {}
    for l in db.list_leads():
        day = str(l.get("created_at") or "")[:10]
        if day:
            counts[day] = counts.get(day, 0) + 1
    today = datetime.now().date()
    labels, values = [], []
    for i in range(days - 1, -1, -1):
        d = (today - timedelta(days=i)).isoformat()
        labels.append(d[5:])  # MM-DD
        values.append(counts.get(d, 0))
    return labels, values

def csv_safe(value):
    """Stops spreadsheet formula injection (cells starting with = + - @)."""
    text = "" if value is None else str(value)
    if text and text[0] in ("=", "+", "-", "@"):
        return "'" + text
    return text


# ---------------------------------------------------------------
# Admin: dashboard, status change, CSV export
# ---------------------------------------------------------------
@app.route("/admin")
@login_required
def admin():
    search = request.args.get("search", "").strip()
    status = request.args.get("status", "").strip()
    if status not in STATUSES:
        status = ""
    sort = request.args.get("sort", "created_at")
    if sort not in SORTABLE:
        sort = "created_at"
    direction = "asc" if request.args.get("dir") == "asc" else "desc"
    try:
        page = max(1, int(request.args.get("page", "1")))
    except ValueError:
        page = 1

    all_leads = get_filtered_leads(search, status, sort, direction)
    total = len(all_leads)
    pages = max(1, math.ceil(total / PER_PAGE))
    page = min(page, pages)
    start = (page - 1) * PER_PAGE
    leads = all_leads[start:start + PER_PAGE]

    stats = db.get_stats()
    logs = db.list_logs(10)
    max_course = max(stats["by_course"].values(), default=1)
    chart_labels, chart_values = leads_per_day()
    return render_template(
        "admin.html",
        leads=leads, stats=stats, logs=logs, statuses=STATUSES,
        search=search, status=status, max_course=max_course,
        sort=sort, direction=direction,
        page=page, pages=pages, total=total,
        chart_labels=chart_labels, chart_values=chart_values,
        show_from=(start + 1 if total else 0), show_to=start + len(leads),
    )


@app.route("/admin/leads/<lead_id>/status", methods=["POST"])
@login_required
def admin_update_status(lead_id):
    new_status = request.form.get("status", "")
    if new_status in STATUSES:
        db.update_status(lead_id, new_status)
        logger.info("Lead %s status changed to %s", lead_id, new_status)
        flash(f"{lead_id} marked as {new_status}.", "success")
    else:
        flash("Invalid status.", "danger")
    return redirect(url_for(
        "admin",
        search=request.form.get("search", ""),
        status=request.form.get("filter_status", ""),
        sort=request.form.get("sort", ""),
        dir=request.form.get("dir", ""),
        page=request.form.get("page", ""),
    ))
@app.route("/admin/leads/<lead_id>/resend", methods=["POST"])
@login_required
def admin_resend(lead_id):
    lead = db.get_lead(lead_id)
    if not lead:
        abort(404)
    automation.process_new_lead_async(dict(lead))
    logger.info("Emails re-sent for %s", lead_id)
    flash(f"Emails for {lead_id} are being re-sent.", "info")
    return redirect(url_for("admin"))

@app.route("/admin/export.csv")
@login_required
def admin_export():
    search = request.args.get("search", "").strip()
    status = request.args.get("status", "").strip()
    if status not in STATUSES:
        status = ""

    leads = get_filtered_leads(search, status, "created_at", "desc")

    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["Lead ID", "Name", "Email", "Phone", "Course", "Message", "Status", "Created"])
    for l in leads:
        writer.writerow([
            csv_safe(l.get("lead_id")),
            csv_safe(l.get("full_name")),
            l.get("email", ""),   # validated by regex, cannot be a formula
            l.get("phone", ""),   # validated by regex, cannot be a formula
            csv_safe(l.get("course")),
            csv_safe(l.get("message")),
            csv_safe(l.get("status")),
            csv_safe(l.get("created_at")),
        ])

    filename = f"leads_{datetime.now():%Y%m%d_%H%M}.csv"
    logger.info("CSV export of %d leads", len(leads))
    return Response(
        "\ufeff" + buffer.getvalue(),  # BOM so Excel reads UTF-8 correctly
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


if __name__ == "__main__":
    app.run(debug=not IS_PRODUCTION)