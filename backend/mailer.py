import os
import json
import urllib.request
import urllib.error


EMAILJS_SERVICE_ID = os.getenv("EMAILJS_SERVICE_ID", "")
EMAILJS_TEMPLATE_ID = os.getenv("EMAILJS_TEMPLATE_ID", "")
EMAILJS_PUBLIC_KEY = os.getenv("EMAILJS_PUBLIC_KEY", "")
EMAILJS_PRIVATE_KEY = os.getenv("EMAILJS_PRIVATE_KEY", "")


def send_mail(to, subject, body, otp=None):
    """Send email through EmailJS."""

    if not EMAILJS_SERVICE_ID:
        print("ERROR: EMAILJS_SERVICE_ID is missing.")
        return False

    if not EMAILJS_TEMPLATE_ID:
        print("ERROR: EMAILJS_TEMPLATE_ID is missing.")
        return False

    if not EMAILJS_PUBLIC_KEY:
        print("ERROR: EMAILJS_PUBLIC_KEY is missing.")
        return False

    if not EMAILJS_PRIVATE_KEY:
        print("ERROR: EMAILJS_PRIVATE_KEY is missing.")
        return False

    if not otp:
        print("ERROR: OTP was not provided.")
        return False

    data = {
        "service_id": EMAILJS_SERVICE_ID,
        "template_id": EMAILJS_TEMPLATE_ID,
        "user_id": EMAILJS_PUBLIC_KEY,
        "accessToken": EMAILJS_PRIVATE_KEY,
        "template_params": {
            "email": to,
            "passcode": otp,
            "time": "10 minutes",
        },
    }

    request = urllib.request.Request(
        "https://api.emailjs.com/api/v1.0/email/send",
        data=json.dumps(data).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urllib.request.urlopen(request, timeout=20) as response:
            result = response.read().decode("utf-8")

            print(
                f"EmailJS response: "
                f"{response.status} {result}"
            )

            return response.status == 200

    except urllib.error.HTTPError as e:
        error = e.read().decode(
            "utf-8",
            errors="replace"
        )

        print(
            f"EmailJS HTTP error "
            f"{e.code}: {error}"
        )

        return False

    except Exception as e:
        print(
            f"EmailJS error: "
            f"{type(e).__name__}: {e}"
        )

        return False
