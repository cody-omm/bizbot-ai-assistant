# BizBot Academy: AI-Powered Business Automation Assistant

A Flask web app that answers course questions with an LLM, captures leads, stores them in SQLite, runs an automation workflow (log + email notifications), and gives staff a protected admin dashboard.

**Live demo:** [add your Render URL]  
**Demo video:** [add link]

## Features
- **AI chatbot** (Google Gemini API) that answers from a course catalog and points users to the lead form when it doesn't know something
- **Lead capture form** with server-side validation, a unique lead ID (`LEAD-YYYYMMDD-XXXXXX`), and duplicate protection (same email + course)
- **SQLite storage** using the built-in `sqlite3` module (parameterized queries, no ORM)
- **Automation workflow:** after a lead is saved, the app logs each step, emails the admin, and emails the lead a confirmation, all in a background thread. Failures are recorded and never break the form.
- **Admin dashboard** (password login): stat cards, search, status filter, sortable columns, pagination, status changes, CSV export, leads-per-day chart, course-interest bars, recent automation log, and a resend-emails button
- **Security:** CSRF protection, login and chat rate limiting, HttpOnly/SameSite cookies, security headers, CSV formula-injection protection, no default passwords
- **Automated tests** with pytest (validation, database, routes, login protection)

## Architecture
```mermaid
flowchart LR
    V[Visitor] -->|asks question| C[Chat page]
    V -->|submits form| F[Lead form]
    C -->|POST /api/chat| A[Flask app]
    F -->|POST /lead| A
    A -->|prompt + catalog| G[Gemini API]
    A -->|save lead| D[(SQLite)]
    A -->|background thread| W[Automation workflow]
    W -->|log each step| D
    W -->|admin alert + confirmation| E[Email provider]
    S[Admin] -->|password login| A
    A -->|dashboard, search, export| S
```

## Tech stack
Python 3.13, Flask, SQLite (`sqlite3`), Bootstrap 5 and Chart.js (CDN), Gemini REST API via `requests`, Brevo API or Gmail SMTP for email, Flask-WTF (CSRF), gunicorn, pytest. Hosted on Render.

## Project structure
```
app.py            routes, security settings, dashboard logic
config.py         settings read from environment variables
db.py             SQLite access: leads, stats, automation log
validators.py     lead form validation
ai_service.py     Gemini API calls and system prompt
automation.py     lead workflow (log, admin email, confirmation email)
email_service.py  email sending (Brevo API or Gmail SMTP)
ratelimit.py      in-memory rate limiter
knowledge.json    company info and course catalog
templates/        Jinja2 pages (Bootstrap)
static/chat.js    chat page script
tests/            pytest test suite
```

## Setup (Windows, VS Code)
```
git clone https://github.com/cody-omm/bizbot-ai-assistant.git
cd bizbot-ai-assistant
python -m venv venv
venv\Scripts\activate
pip install -r requirements-dev.txt
```
Create a `.env` file (never commit it):
```
SECRET_KEY=any-long-random-string
ADMIN_PASSWORD=choose-a-strong-password
GEMINI_API_KEY=your-gemini-key
GEMINI_MODEL=gemini-3.5-flash-lite
NOTIFY_EMAIL=where-admin-alerts-go@example.com
# Email option A (Brevo API, works on Render free tier):
BREVO_API_KEY=your-brevo-key
BREVO_SENDER_EMAIL=your-verified-sender@example.com
# Email option B (Gmail SMTP, local use):
SMTP_USER=your-gmail@gmail.com
SMTP_PASSWORD=your-gmail-app-password
```
Run it: `python app.py`, then open http://127.0.0.1:5000. Email is optional: with no email settings, the workflow only logs.

## Usage
- `/chat` is the assistant, `/lead` is the contact form, `/admin/login` is the dashboard
- Run tests with `python -m pytest -v`

## Configuration
| Variable | Purpose |
|---|---|
| `SECRET_KEY` | Signs session cookies (required in production) |
| `ADMIN_PASSWORD` | Admin login (login is disabled if empty) |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Chatbot |
| `NOTIFY_EMAIL` | Receives new-lead alerts |
| `BREVO_API_KEY`, `BREVO_SENDER_EMAIL` | Email via Brevo API |
| `SMTP_USER`, `SMTP_PASSWORD` | Email via Gmail SMTP |

## Deployment (Render)
Build command: `pip install -r requirements.txt`  
Start command: `gunicorn app:app --workers 1 --threads 4 --timeout 60`  
Health check path: `/health`

## Known limitations
- On Render's free tier the SQLite file is ephemeral, so leads reset on restart or redeploy
- Rate-limit counters are in memory and reset on restart, so the app runs a single worker
- The free tier sleeps when idle, so the first request after a pause is slow
- Render's free tier blocks SMTP ports, which is why the Brevo HTTPS API is used there

## Future improvements
Managed Postgres, SQL-level pagination, background job queue, role-based admin accounts.

## Author
[Your name] · [GitHub] · [LinkedIn]
