"""Send one plain-text agent event via Telegram."""
import argparse
import getpass
import http.client
import json
import os
import re
import tempfile
import warnings
from datetime import datetime, timezone
from pathlib import Path

CONFIG = Path.home() / ".config/telegram-agent-updates/config.json"
EVENTS = "started progress input approval problem blocked loop resumed completed failed cancelled".split()


def validate(token, chat):
    if not re.fullmatch(r"[0-9]+:[a-zA-Z0-9_-]{20,}", token):
        raise SystemExit("Invalid bot token format. Run setup again.")
    if not re.fullmatch(r"-?[1-9][0-9]*", chat):
        raise SystemExit("Expected a numeric chat ID. Run setup again.")


def setup():
    with warnings.catch_warnings():
        warnings.simplefilter("error", getpass.GetPassWarning)
        token = getpass.getpass("Telegram bot token: ").strip()
        chat = getpass.getpass("Numeric Telegram chat ID: ").strip()
    validate(token, chat)
    CONFIG.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=CONFIG.parent, delete=False) as f:
        json.dump([token, chat], f)
    os.replace(f.name, CONFIG)
    print("Saved locally. Run the test command and verify the destination.")


def send(event, task, detail):
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    token, chat = json.loads(CONFIG.read_text())
    validate(token, chat)
    message = f"{event.upper()} | {now}\nTask: {task}\nUpdate: {detail}"
    message = message.replace(token, "[hidden]").replace(chat, "[hidden]")
    body = json.dumps({"chat_id": chat, "text": message[:2000],
                       "link_preview_options": {"is_disabled": True}})
    client = http.client.HTTPSConnection("api.telegram.org", timeout=10)
    try:
        client.request("POST", f"/bot{token}/sendMessage", body,
                       {"Content-Type": "application/json"})
        response = client.getresponse()
        if response.status != 200 or not json.load(response).get("ok"):
            raise SystemExit(f"Telegram rejected delivery (HTTP {response.status}).")
    finally:
        client.close()
    print("Telegram accepted the message.")


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(required=True, dest="command")
    commands.add_parser("setup")
    commands.add_parser("test")
    notify = commands.add_parser("send")
    notify.add_argument("event", choices=EVENTS)
    notify.add_argument("task")
    notify.add_argument("detail")
    args = parser.parse_args()
    if args.command == "setup":
        setup()
    elif args.command == "test":
        send("test", "Telegram setup", "Confirm this is the intended chat.")
    else:
        send(args.event, args.task, args.detail)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, TypeError, http.client.HTTPException,
            EOFError, getpass.GetPassWarning):
        raise SystemExit("Check local setup, terminal access and network connectivity.")
