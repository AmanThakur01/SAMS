"""
Email service using Gmail SMTP.
Sends all 6 email types: absence, dress violation, leave status,
fee receipt, fee reminder, holiday/broadcast notice.
"""

import smtplib
import traceback
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from jinja2 import Environment, FileSystemLoader, select_autoescape
import os
from typing import List, Optional

from app.config import settings

# ── Jinja2 template loader ────────────────────────────────────────────────────
template_dir = os.path.join(
    os.path.dirname(os.path.dirname(__file__)), "email_templates"
)
jinja_env = Environment(
    loader=FileSystemLoader(template_dir),
    autoescape=select_autoescape(["html"]),
)


# ── Core send function ────────────────────────────────────────────────────────

def _send_email(to_emails: List[str], subject: str, html_body: str) -> bool:
    """Send HTML email via Gmail SMTP. Returns True on success."""

    if not settings.SMTP_USER or not settings.SMTP_PASSWORD:
        print("[Email] SKIPPED — SMTP_USER or SMTP_PASSWORD not set in .env")
        return False

    # Clean recipient list
    to_emails = [e.strip() for e in to_emails if e and e.strip()]
    if not to_emails:
        print("[Email] SKIPPED — empty recipient list")
        return False

    # Strip spaces Google adds to displayed App Password
    password = settings.SMTP_PASSWORD.replace(" ", "")

    sender_addr  = settings.MAIL_FROM or settings.SMTP_USER
    display_name = settings.MAIL_FROM_NAME or "SAMS System"
    host         = settings.SMTP_HOST or "smtp.gmail.com"
    port         = int(settings.SMTP_PORT or 587)

    msg = MIMEMultipart("alternative")
    msg["Subject"]  = subject
    msg["From"]     = f"{display_name} <{sender_addr}>"
    msg["To"]       = ", ".join(to_emails)
    msg["Reply-To"] = sender_addr

    plain = f"{subject}\n\nPlease view this email in an HTML-capable client.\n\n— {display_name}"
    msg.attach(MIMEText(plain, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    print(f"[Email] Sending '{subject}' → {to_emails} via {host}:{port}")

    try:
        with smtplib.SMTP(host, port, timeout=20) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(settings.SMTP_USER, password)
            server.sendmail(sender_addr, to_emails, msg.as_string())

        print(f"[Email] ✓ Delivered to {to_emails}")
        return True

    except smtplib.SMTPAuthenticationError as e:
        print(
            f"[Email] ✗ Auth failed: {e}\n"
            "  → Use a Gmail App Password, not your real password\n"
            "  → Generate at: https://myaccount.google.com/apppasswords"
        )
        return False

    except smtplib.SMTPConnectError as e:
        print(f"[Email] ✗ Cannot connect to {host}:{port} — {e}")
        return False

    except smtplib.SMTPRecipientsRefused as e:
        print(f"[Email] ✗ Recipients refused: {e}")
        return False

    except smtplib.SMTPSenderRefused as e:
        print(f"[Email] ✗ Sender refused: {e} — MAIL_FROM must match SMTP_USER")
        return False

    except TimeoutError:
        print(f"[Email] ✗ Timeout connecting to {host}:{port}")
        return False

    except Exception as e:
        print(f"[Email] ✗ Unexpected error: {type(e).__name__}: {e}")
        traceback.print_exc()
        return False


def _render(template_name: str, **kwargs) -> str:
    """Render a Jinja2 HTML email template."""
    tmpl = jinja_env.get_template(template_name)
    return tmpl.render(institution_name=settings.INSTITUTION_NAME, **kwargs)


# ── Public email functions ────────────────────────────────────────────────────

def send_absence_alert(
    parent_emails: List[str],
    parent_name: str,
    student_name: str,
    date: str,
    course_name: str,
) -> bool:
    html = _render(
        "absence_alert.html",
        parent_name=parent_name,
        student_name=student_name,
        date=date,
        course_name=course_name,
    )
    return _send_email(
        parent_emails,
        f"Absence Alert — {student_name} | {settings.INSTITUTION_NAME}",
        html,
    )


def send_dress_violation_alert(
    parent_emails: List[str],
    parent_name: str,
    student_name: str,
    date: str,
    course_name: str,
    expected_dress: str,
) -> bool:
    html = _render(
        "dress_violation.html",
        parent_name=parent_name,
        student_name=student_name,
        date=date,
        course_name=course_name,
        expected_dress=expected_dress,
    )
    return _send_email(
        parent_emails,
        f"Dress Code Violation — {student_name} | {settings.INSTITUTION_NAME}",
        html,
    )


def send_leave_status_email(
    student_email: str,
    student_name: str,
    from_date: str,
    to_date: str,
    status: str,
    admin_remark: Optional[str],
) -> bool:
    html = _render(
        "leave_status.html",
        student_name=student_name,
        from_date=from_date,
        to_date=to_date,
        status=status,
        admin_remark=admin_remark or "—",
    )
    return _send_email(
        [student_email],
        f"Leave Application {status.title()} — {settings.INSTITUTION_NAME}",
        html,
    )


def send_fee_receipt(
    student_email: str,
    student_name: str,
    course_name: str,
    amount: str,
    payment_id: str,
    paid_at: str,
) -> bool:
    html = _render(
        "fee_receipt.html",
        student_name=student_name,
        course_name=course_name,
        amount=amount,
        payment_id=payment_id,
        paid_at=paid_at,
    )
    return _send_email(
        [student_email],
        f"Payment Receipt — {course_name} | {settings.INSTITUTION_NAME}",
        html,
    )


def send_fee_reminder(
    parent_emails: List[str],
    parent_name: str,
    student_name: str,
    course_name: str,
    amount: str,
    due_date: str,
) -> bool:
    html = _render(
        "fee_reminder.html",
        parent_name=parent_name,
        student_name=student_name,
        course_name=course_name,
        amount=amount,
        due_date=due_date,
    )
    return _send_email(
        parent_emails,
        f"Fee Reminder — {student_name} | {course_name}",
        html,
    )


def send_holiday_notice(
    recipient_emails: List[str],
    student_name: str,
    title: str,
    message: str,
    date: str,
) -> bool:
    html = _render(
        "holiday_notice.html",
        student_name=student_name,
        title=title,
        message=message,
        date=date,
    )
    return _send_email(
        recipient_emails,
        f"{title} — {settings.INSTITUTION_NAME}",
        html,
    )


# ── Connection test ───────────────────────────────────────────────────────────

def test_email_connection() -> dict:
    """
    Test SMTP credentials without sending an email.
    Call via GET /auth/test-email (admin only).
    """
    if not settings.SMTP_USER or not settings.SMTP_PASSWORD:
        return {"status": "error", "message": "SMTP credentials not set in .env"}

    password = settings.SMTP_PASSWORD.replace(" ", "")
    host = settings.SMTP_HOST or "smtp.gmail.com"
    port = int(settings.SMTP_PORT or 587)

    try:
        with smtplib.SMTP(host, port, timeout=15) as server:
            server.ehlo()
            server.starttls()
            server.ehlo()
            server.login(settings.SMTP_USER, password)
        return {
            "status": "ok",
            "message": f"SMTP login successful as {settings.SMTP_USER}",
            "host": f"{host}:{port}",
        }
    except smtplib.SMTPAuthenticationError:
        return {
            "status": "error",
            "message": "Authentication failed — use a Gmail App Password",
            "fix": "https://myaccount.google.com/apppasswords",
        }
    except Exception as e:
        return {"status": "error", "message": str(e), "type": type(e).__name__}
