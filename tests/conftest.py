import pytest

import config
import db


@pytest.fixture
def temp_db(tmp_path, monkeypatch):
    """Gives each test its own empty database file."""
    path = str(tmp_path / "test_leads.db")
    monkeypatch.setattr(config, "DB_PATH", path)
    if hasattr(db, "DB_PATH"):
        monkeypatch.setattr(db, "DB_PATH", path)
    db.init_db()
    return path


@pytest.fixture
def app_module(temp_db, monkeypatch):
    """The Flask app, with emails and Gemini replaced by harmless fakes."""
    import app as app_module

    monkeypatch.setattr(config, "ADMIN_PASSWORD", "test-password")
    monkeypatch.setattr(app_module.automation, "process_new_lead_async", lambda lead: None)
    monkeypatch.setattr(
        app_module.ai_service, "get_reply", lambda history, knowledge: (True, "Test reply")
    )
    app_module.app.config.update(TESTING=True, WTF_CSRF_ENABLED=False)
    app_module.login_limiter.hits.clear()
    app_module.chat_limiter.hits.clear()
    return app_module


@pytest.fixture
def client(app_module):
    with app_module.app.test_client() as c:
        yield c


def make_lead(**overrides):
    """A valid lead as a dict, for tests that need one."""
    lead = {
        "full_name": "Asha Verma",
        "email": "asha@example.com",
        "phone": "9876543210",
        "course": "Python Programming",
        "message": "I would like to know the batch timings and fees.",
    }
    lead.update(overrides)
    return lead