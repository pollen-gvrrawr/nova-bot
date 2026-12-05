"""Run NOVA: poll the Webex room, run commands, post the results.

    python -m bot

Stop it with Ctrl+C.
"""

import os
import time

import requests
from dotenv import load_dotenv

from bot import webex
from bot.handler import handle
from netconf_ops import apply_change

load_dotenv()

POLL_SECONDS = int(os.getenv("POLL_SECONDS", "5"))


def send(room_id, markdown):
    """Post a message, but keep the bot running if Webex refuses it."""
    try:
        webex.send_message(room_id, markdown)
    except requests.RequestException as error:
        print("Could not send message:", error)


def wait_after_error(error):
    """Wait before the next poll. On HTTP 429, wait as long as Webex asks."""
    delay = POLL_SECONDS
    response = getattr(error, "response", None)
    if response is not None and response.status_code == 429:
        delay = int(response.headers.get("Retry-After", 60))
        print(f"Webex rate limit hit, waiting {delay}s")
    else:
        print("Polling failed:", error)
    time.sleep(delay)


def run():
    room_id = os.getenv("WEBEX_ROOM_ID")
    if not room_id:
        raise SystemExit("WEBEX_ROOM_ID is not set. Add it to your .env file.")

    bot_id = webex.get_me()["id"]
    room = webex.get_room(room_id)
    mentioned_only = room["type"] == "group"

    # Start after the newest existing message, so old commands are not run again.
    existing = webex.list_messages(room_id, mentioned_only)
    last_seen = existing[0]["created"] if existing else ""

    print(f"NOVA is listening in '{room['title']}' (checking every {POLL_SECONDS}s). Press Ctrl+C to stop.")

    while True:
        try:
            messages = webex.list_messages(room_id, mentioned_only)
        except requests.RequestException as error:
            wait_after_error(error)
            continue

        # Webex lists newest first; handle new messages oldest first.
        # "created" is an ISO 8601 timestamp, so string comparison orders it.
        new_messages = [m for m in reversed(messages) if m["created"] > last_seen]
        for message in new_messages:
            last_seen = message["created"]
            if message["personId"] == bot_id:
                continue

            text = message.get("text", "")
            print(f"{message.get('personEmail', 'someone')}: {text}")
            reply = handle(text, apply_change, notify=lambda markdown: send(room_id, markdown))
            send(room_id, reply)

        time.sleep(POLL_SECONDS)


def main():
    try:
        run()
    except KeyboardInterrupt:
        print("\nNOVA stopped.")


if __name__ == "__main__":
    main()
