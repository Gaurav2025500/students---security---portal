"""Sends e-mail using Resend HTTPS API."""

import os
import resend


RESEND_API_KEY = os.getenv("RESEND_API_KEY", "")
RESEND_FROM = os.getenv(
    "RESEND_FROM",
    "onboarding@resend.dev"
)


def send_mail(to, subject, body):
    if not RESEND_API_KEY:
        print("ERROR: RESEND_API_KEY is not configured.")
        return False

    try:
        resend.api_key = RESEND_API_KEY

        params = {
            "from": RESEND_FROM,
            "to": [to],
            "subject": subject,
            "text": body,
        }

        resend.Emails.send(params)
        return True

    except Exception as e:
        print(f"Email sending failed: {e}")
        return False
