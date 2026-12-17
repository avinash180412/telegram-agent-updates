"""Allowlisted diagnostics. Never print raw provider responses or exceptions."""

import sqlite3
import requests
from twilio.base.exceptions import TwilioRestException

HINTS = {
    20003: "Check live Account SID and Auth Token belong to the same account.",
    21211: "Check destination number and country code.",
    21212: "Check the Twilio caller number.",
    21215: "Check destination geographic permissions and regional restrictions.",
    21219: "Verify your destination number in the trial account.",
    21210: "Use a Twilio number or verified outbound caller ID.",
    21214: "Check destination number reachability.",
    20429: "Twilio rate limit. Wait before retrying.",
}


def explain(exc):
    if isinstance(exc, TwilioRestException):
        code = exc.code if isinstance(exc.code, int) else 0
        status = exc.status if isinstance(exc.status, int) else 0
        hint = HINTS.get(code, "Check Twilio Console error logs.")
        return f"Twilio HTTP {status}, code {code}. {hint}"
    if isinstance(exc, requests.Timeout):
        return "Network timeout. Check Twilio call logs before retrying."
    if isinstance(exc, requests.RequestException):
        return "Network error. Check HTTPS connectivity."
    if isinstance(exc, sqlite3.Error):
        return "Local database error. Check permissions or database locks."
    return "Unexpected error. Check installation and configuration."


def provider_report(client, c):
    account = client.api.accounts(c["sid"]).fetch()
    report = {
        "account": "trial" if account.type == "Trial" else "non-trial",
        "active": account.status == "active",
    }
    numbers = client.incoming_phone_numbers.list(phone_number=c["source"], limit=1)
    report["source"] = (
        ("voice enabled" if numbers[0].capabilities.get("voice") else "voice disabled")
        if numbers
        else "not found among owned numbers; check verified caller IDs"
    )
    if report["account"] == "trial":
        report["trial_destination_listed"] = bool(
            client.outgoing_caller_ids.list(phone_number=c["target"], limit=1)
        )
    return report
