import logging
import threading

import config
import db
import email_service

logger = logging.getLogger(__name__)


def _record(lead_id, action, ok, detail):
    """Writes one step to automation_log. Never raises."""
    try:
        db.add_log(lead_id, action, "success" if ok else "failed", detail)
    except Exception:
        logger.exception("Could not write automation log for %s", lead_id)


def process_new_lead(lead):
    """Runs after a lead is saved: log it, email admin, email the lead.
    Every step is recorded, and this function never raises."""
    lead_id = lead.get("lead_id", "UNKNOWN")
    name = lead.get("full_name") or lead.get("name", "")
    course = lead.get("course", "")
    logger.info("Automation started for %s", lead_id)

    # Step 1: record that the lead was stored
    _record(lead_id, "lead_saved", True, f"{name} interested in {course}")

    # Step 2: if email is off, log it and stop (fallback mode)
    if not email_service.email_configured():
        _record(lead_id, "email_skipped", True, "Email not configured")
        logger.warning("Email not configured, skipped emails for %s", lead_id)
        return

    # Step 3: notify the admin
    try:
        admin_body = (
            f"New lead received\n\n"
            f"Lead ID: {lead_id}\n"
            f"Name: {name}\n"
            f"Email: {lead.get('email', '')}\n"
            f"Phone: {lead.get('phone', '')}\n"
            f"Course: {course}\n"
            f"Message: {lead.get('message', '')}\n"
        )
        ok, msg = email_service.send_email(
            config.NOTIFY_EMAIL, f"New lead: {name} ({lead_id})", admin_body
        )
        _record(lead_id, "admin_email", ok, msg)
        if not ok:
            logger.warning("Admin email failed for %s: %s", lead_id, msg)
    except Exception as e:
        logger.exception("Admin email crashed for %s", lead_id)
        _record(lead_id, "admin_email", False, type(e).__name__)

    # Step 4: confirmation email to the lead
    try:
        user_body = (
            f"Hi {name},\n\n"
            f"Thanks for your interest in {course} at BizBot Academy.\n"
            f"Your reference ID is {lead_id}. Our team will contact you soon.\n\n"
            f"Regards,\nBizBot Academy"
        )
        ok, msg = email_service.send_email(
            lead.get("email", ""), "We received your request", user_body
        )
        _record(lead_id, "lead_confirmation_email", ok, msg)
        if not ok:
            logger.warning("Confirmation email failed for %s: %s", lead_id, msg)
    except Exception as e:
        logger.exception("Confirmation email crashed for %s", lead_id)
        _record(lead_id, "lead_confirmation_email", False, type(e).__name__)

    logger.info("Automation finished for %s", lead_id)


def process_new_lead_async(lead):
    """Runs the automation in a background thread so the web page
    does not wait for Gmail. Never raises."""
    try:
        threading.Thread(
            target=process_new_lead, args=(lead,), daemon=True
        ).start()
    except Exception:
        logger.exception("Could not start automation thread")