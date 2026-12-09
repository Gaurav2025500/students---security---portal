"""Sends e-mail using Gmail SMTP SSL."""

import smtplib
from email.message import EmailMessage
import config as cfg


def send_mail(to, subject, body):
    if not cfg.SMTP_HOST:
        print(f"\n[mail to {to}] {subject}\n{body}\n")
        return False

    msg = EmailMessage()
    msg["From"] = cfg.SMTP_FROM
    msg["To"] = to
    msg["Subject"] = subject
    msg.set_content(body)

    # Gmail SSL connection: port 465
    with smtplib.SMTP_SSL(
        cfg.SMTP_HOST,
        cfg.SMTP_PORT,
        timeout=20
    ) as s:

        if cfg.SMTP_USER:
            s.login(
                cfg.SMTP_USER,
                cfg.SMTP_PASSWORD
            )

        s.send_message(msg)

    return True