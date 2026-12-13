import re

# Pattern: something@something.tld
EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
# Optional +, then 10 to 13 digits (works for +91XXXXXXXXXX and 10-digit numbers)
PHONE_RE = re.compile(r"^\+?\d{10,13}$")


def validate_lead(form, valid_courses):
    """Check form data. Returns (errors, cleaned).
    errors is a dict {field: message}; empty dict means the data is valid."""
    errors = {}

    full_name = form.get("full_name", "").strip()
    email = form.get("email", "").strip()
    phone_raw = form.get("phone", "").strip()
    course = form.get("course", "").strip()
    message = form.get("message", "").strip()

    # Remove spaces, dashes and brackets so "98765 43210" is accepted
    phone = re.sub(r"[\s\-()]", "", phone_raw)

    if len(full_name) < 2:
        errors["full_name"] = "Please enter your full name (at least 2 characters)."
    elif len(full_name) > 100:
        errors["full_name"] = "Name is too long."

    if not email:
        errors["email"] = "Email is required."
    elif not EMAIL_RE.match(email):
        errors["email"] = "Enter a valid email like name@example.com."

    if not phone:
        errors["phone"] = "Phone number is required."
    elif not PHONE_RE.match(phone):
        errors["phone"] = "Enter a valid phone number (10 to 13 digits, optional +)."

    if course not in valid_courses:
        errors["course"] = "Please choose a course or service from the list."

    if len(message) < 10:
        errors["message"] = "Please describe your requirements (at least 10 characters)."
    elif len(message) > 1000:
        errors["message"] = "Message is too long (max 1000 characters)."

    cleaned = {
        "full_name": full_name,
        "email": email,
        "phone": phone,
        "course": course,
        "message": message,
    }
    return errors, cleaned
