from validators import validate_lead
from conftest import make_lead

COURSES = ["Python Programming", "AI & LLM Development"]


def test_valid_form_passes():
    errors, cleaned = validate_lead(make_lead(), COURSES)
    assert errors == {}
    assert cleaned["email"] == "asha@example.com"


def test_empty_name_is_rejected():
    errors, _ = validate_lead(make_lead(full_name="   "), COURSES)
    assert "full_name" in errors


def test_bad_email_is_rejected():
    errors, _ = validate_lead(make_lead(email="not-an-email"), COURSES)
    assert "email" in errors


def test_bad_phone_is_rejected():
    errors, _ = validate_lead(make_lead(phone="12"), COURSES)
    assert "phone" in errors


def test_unknown_course_is_rejected():
    errors, _ = validate_lead(make_lead(course="Underwater Basket Weaving"), COURSES)
    assert "course" in errors