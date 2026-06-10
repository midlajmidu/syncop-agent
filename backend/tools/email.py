"""
Gmail SMTP email sending via SSL.
"""
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from config import settings
from logger import logger


def _normalized_app_password() -> str:
    return (settings.EMAIL_APP_PASSWORD or "").replace(" ", "")


def send_email(
    to: list[str],
    subject: str,
    body: str,
    cc: list[str] | None = None,
    bcc: list[str] | None = None,
) -> dict:
    """
    Send an email through Gmail SMTP (SSL, port 465).
    Returns {"success": True} or {"success": False, "error": "..."}.
    """
    cc = cc or []
    bcc = bcc or []

    if not settings.EMAIL_ADDRESS or not _normalized_app_password():
        logger.error(
            "EMAIL_FAILED",
            extra={"reason": "missing_credentials"},
        )
        return {
            "success": False,
            "error": "Email credentials are not configured.",
        }

    if not to:
        return {"success": False, "error": "No recipients specified."}

    recipients = list(dict.fromkeys(to + cc + bcc))

    message = MIMEMultipart()
    message["From"] = settings.EMAIL_ADDRESS
    message["To"] = ", ".join(to)
    message["Subject"] = subject
    if cc:
        message["Cc"] = ", ".join(cc)
    message.attach(MIMEText(body, "plain", "utf-8"))

    logger.info(
        "SMTP_CONNECTING",
        extra={
            "smtp_host": "smtp.gmail.com",
            "smtp_port": 465,
            "to_count": len(to),
            "cc_count": len(cc),
            "bcc_count": len(bcc),
        },
    )

    try:
        with smtplib.SMTP_SSL("smtp.gmail.com", 465, timeout=30) as server:
            server.login(settings.EMAIL_ADDRESS, _normalized_app_password())
            server.sendmail(settings.EMAIL_ADDRESS, recipients, message.as_string())

        logger.info(
            "EMAIL_SENT",
            extra={
                "to": to,
                "cc": cc,
                "bcc_count": len(bcc),
                "subject": subject,
            },
        )
        return {
            "success": True,
            "to": to,
            "cc": cc,
            "bcc": bcc,
            "subject": subject,
        }

    except smtplib.SMTPAuthenticationError as exc:
        logger.error("EMAIL_FAILED", extra={"reason": "authentication", "error": str(exc)})
        return {
            "success": False,
            "error": "Authentication failed. Check EMAIL_ADDRESS and EMAIL_APP_PASSWORD.",
        }
    except Exception as exc:
        logger.error("EMAIL_FAILED", extra={"reason": "smtp_error", "error": str(exc)})
        return {
            "success": False,
            "error": str(exc),
        }
