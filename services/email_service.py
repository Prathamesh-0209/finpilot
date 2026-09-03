import json
import logging
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from flask import current_app

logger = logging.getLogger(__name__)


def send_transactional_email(recipient_email, subject, html_content):
    """Send one email through Brevo's transactional-email API.

    Returns True only when Brevo accepts the message. Configuration errors are
    logged and do not interrupt the user's primary action, such as registration.
    """
    api_key = current_app.config.get("BREVO_API_KEY")
    sender_email = current_app.config.get("MAIL_SENDER_EMAIL")
    sender_name = current_app.config.get("MAIL_SENDER_NAME")
    if not api_key or not sender_email:
        logger.warning("Brevo email is not configured; email was not sent.")
        return False

    payload = json.dumps({
        "sender": {"name": sender_name, "email": sender_email},
        "to": [{"email": recipient_email}],
        "subject": subject,
        "htmlContent": html_content,
    }).encode("utf-8")
    request = Request(
        "https://api.brevo.com/v3/smtp/email",
        data=payload,
        headers={"api-key": api_key, "accept": "application/json", "content-type": "application/json"},
        method="POST",
    )
    try:
        with urlopen(request, timeout=10) as response:
            return 200 <= response.status < 300
    except HTTPError as error:
        logger.error("Brevo rejected the email request: %s", error.read().decode("utf-8", errors="replace"))
    except URLError as error:
        logger.error("Could not reach Brevo: %s", error.reason)
    return False


def send_verification_email(user, verification_url):
    return send_transactional_email(
        user.email,
        "Verify your FinPilot email address",
        f"""
        <h2>Welcome to FinPilot, {user.name}!</h2>
        <p>Please verify your email address to activate email alerts and account recovery.</p>
        <p><a href=\"{verification_url}\">Verify my email</a></p>
        <p>This link expires in 24 hours. If you did not create this account, you can ignore this email.</p>
        """,
    )


def send_welcome_email(user):
    return send_transactional_email(
        user.email,
        "Your FinPilot account is verified",
        f"""
        <h2>Your email is verified, {user.name}.</h2>
        <p>You can now use FinPilot to track your finances, budget, tasks, and focus sessions.</p>
        """,
    )
