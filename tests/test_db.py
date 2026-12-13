import re

import pytest

import db
from conftest import make_lead


def test_add_and_get_lead(temp_db):
    lead_id = db.add_lead(**make_lead())
    lead = db.get_lead(lead_id)
    assert lead["full_name"] == "Asha Verma"
    assert lead["status"] == "New"


def test_lead_id_format(temp_db):
    lead_id = db.add_lead(**make_lead())
    assert re.fullmatch(r"LEAD-\d{8}-[A-Z0-9]{6}", lead_id)


def test_duplicate_email_and_course_is_blocked(temp_db):
    db.add_lead(**make_lead())
    with pytest.raises(db.DuplicateLeadError):
        db.add_lead(**make_lead())


def test_same_email_different_course_is_allowed(temp_db):
    db.add_lead(**make_lead())
    db.add_lead(**make_lead(course="AI & LLM Development"))
    assert db.get_stats()["total"] == 2


def test_update_status(temp_db):
    lead_id = db.add_lead(**make_lead())
    db.update_status(lead_id, "Contacted")
    assert db.get_lead(lead_id)["status"] == "Contacted"


def test_search_finds_by_name(temp_db):
    db.add_lead(**make_lead())
    db.add_lead(**make_lead(full_name="Ravi Kumar", email="ravi@example.com"))
    results = db.list_leads(search="Ravi")
    assert len(results) == 1
    assert results[0]["full_name"] == "Ravi Kumar"


def test_automation_log_round_trip(temp_db):
    db.add_log("LEAD-X", "admin_email", "success", "Sent")
    logs = db.list_logs(5)
    assert logs[0]["action"] == "admin_email"