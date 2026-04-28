import smtplib
import time
import json
import logging
import urllib.request
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

logger = logging.getLogger("medicore-worker.email")


def start_email_worker(config: dict):
    poll_interval = int(config.get("email_poll_interval", 10))

    while True:
        try:
            req = urllib.request.Request(
                f"{config['backend_url']}/api/notifications/pending",
                headers={"Authorization": f"Bearer {config.get('worker_token', '')}"},
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read())
                notifications = data.get("notifications", [])

            for notif in notifications:
                send_notification_email(notif, config)
                mark_sent(notif["id"], config)

        except Exception as e:
            logger.error("Email worker error: %s", e)

        time.sleep(poll_interval)


def send_notification_email(notification: dict, config: dict):
    to_email = notification.get("email", "")
    subject = notification.get("subject", "MediCore Notification")
    body = notification.get("body", "")

    if not to_email:
        logger.warning("No email address for notification %s", notification.get("id"))
        return

    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = config.get("from_email", "noreply@medicore.local")
    msg["To"] = to_email

    text_part = MIMEText(body, "plain")
    html_body = f"""
    <html><body style="font-family: Arial, sans-serif; padding: 20px;">
        <div style="max-width: 600px; margin: 0 auto; background: #f8f9fa; border-radius: 8px; padding: 30px;">
            <h2 style="color: #2c3e50;">MediCore Hospital</h2>
            <div style="background: white; padding: 20px; border-radius: 8px; margin-top: 15px;">
                {body}
            </div>
            <p style="color: #888; font-size: 12px; margin-top: 20px;">
                This is an automated message from MediCore Hospital Management System.
            </p>
        </div>
    </body></html>"""
    html_part = MIMEText(html_body, "html")

    msg.attach(text_part)
    msg.attach(html_part)

    try:
        smtp_host = config.get("smtp_host", "localhost")
        smtp_port = int(config.get("smtp_port", 587))

        with smtplib.SMTP(smtp_host, smtp_port, timeout=30) as server:
            server.ehlo()
            if smtp_port == 587:
                server.starttls()
            smtp_user = config.get("smtp_user")
            smtp_pass = config.get("smtp_password")
            if smtp_user and smtp_pass:
                server.login(smtp_user, smtp_pass)
            server.send_message(msg)

        logger.info("Email sent to %s: %s", to_email, subject)
    except Exception as e:
        logger.error("Failed to send email to %s: %s", to_email, e)
        raise


def mark_sent(notification_id: int, config: dict):
    try:
        data = json.dumps({"status": "sent"}).encode()
        req = urllib.request.Request(
            f"{config['backend_url']}/api/notifications/{notification_id}",
            data=data,
            headers={
                "Authorization": f"Bearer {config.get('worker_token', '')}",
                "Content-Type": "application/json",
            },
            method="PUT",
        )
        urllib.request.urlopen(req, timeout=10)
    except Exception as e:
        logger.error("Failed to mark notification %s as sent: %s", notification_id, e)
