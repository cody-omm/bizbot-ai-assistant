import os
from dotenv import load_dotenv

# Reads the .env file (if it exists) and puts its values into environment variables.
load_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# os.getenv("NAME", "default") returns the env variable, or the default if missing.
DB_PATH = os.getenv("DB_PATH", os.path.join(BASE_DIR, "leads.db"))
SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-me")
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
SMTP_USER = os.getenv("SMTP_USER", "")
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
NOTIFY_EMAIL = os.getenv("NOTIFY_EMAIL", "")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")
