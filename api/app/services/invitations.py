"""Invitation emails for new accounts (Azure Communication Services, Entra ID auth).

The email never contains a password. Its link opens the app's welcome page,
which explains the next step and hands over to Microsoft's sign-in with the
email filled in; there the person sets their own password with "Forgot
password?" and a code sent to their mailbox.
"""
from __future__ import annotations

import html
import logging
from urllib.parse import urlencode

from azure.communication.email.aio import EmailClient
from azure.identity.aio import DefaultAzureCredential

from app.config import get_settings

logger = logging.getLogger(__name__)


class EmailNotConfigured(RuntimeError):
    """ACS_ENDPOINT / EMAIL_SENDER are not set."""


def welcome_link(email: str) -> str:
    return f"{get_settings().app_base_url.rstrip('/')}/welcome?{urlencode({'email': email})}"


def _content(name: str, link: str, invited_by: str | None) -> dict:
    who = f"{invited_by} has" if invited_by else "You have been"
    lead = f"{who} invited you to Interview Prep, a tool to practise job interviews with an AI interviewer."
    steps = [
        "Open the link below.",
        'On the sign-in page, click "Forgot password?".',
        "Enter the code we send to this email address, then choose your password.",
    ]
    plain = "\n".join(
        [f"Hi {name},", "", lead, "", "To set your password:"]
        + [f"{i}. {s}" for i, s in enumerate(steps, start=1)]
        + ["", link, "", "If you did not expect this email, you can ignore it."]
    )
    e = html.escape
    rich = (
        f"<p>Hi {e(name)},</p><p>{e(lead)}</p><p>To set your password:</p><ol>"
        + "".join(f"<li>{e(s)}</li>" for s in steps)
        + f'</ol><p><a href="{e(link)}">Set your password</a></p>'
        "<p>If you did not expect this email, you can ignore it.</p>"
    )
    return {"subject": "You're invited to Interview Prep", "plainText": plain, "html": rich}


async def send_invitation(email: str, name: str, invited_by: str | None = None) -> None:
    """Send the invitation; raises on failure so the caller can offer "Resend"."""
    s = get_settings()
    if not (s.acs_endpoint and s.email_sender):
        raise EmailNotConfigured("Set ACS_ENDPOINT and EMAIL_SENDER to send invitations")
    async with DefaultAzureCredential() as credential, EmailClient(s.acs_endpoint, credential) as client:
        poller = await client.begin_send(
            {
                "senderAddress": s.email_sender,
                "recipients": {"to": [{"address": email, "displayName": name}]},
                "content": _content(name, welcome_link(email), invited_by),
            }
        )
        result = await poller.result()
    if result["status"] != "Succeeded":
        raise RuntimeError(f"Invitation email to {email} not sent: {result['status']}")
    logger.info("Invitation sent to %s", email)
