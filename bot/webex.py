"""Small wrapper around the Webex REST API calls NOVA needs."""

import os

import requests
from dotenv import load_dotenv

load_dotenv()

API = "https://webexapis.com/v1"
TIMEOUT = 10


def _headers():
    token = os.getenv("WEBEX_BOT_TOKEN")
    if not token:
        raise RuntimeError("WEBEX_BOT_TOKEN is not set. Add it to your .env file.")
    return {"Authorization": f"Bearer {token}"}


def _get(path, params=None):
    response = requests.get(f"{API}{path}", headers=_headers(), params=params, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()


def get_me():
    """The bot's own person record. Its "id" is used to skip the bot's own messages."""
    return _get("/people/me")


def get_room(room_id):
    """Room details. "type" is "group" for a space or "direct" for a 1:1 chat."""
    return _get(f"/rooms/{room_id}")


def list_messages(room_id, mentioned_only, max_items=50):
    """The newest messages in the room, newest first.

    In a group space a bot may only list messages that mention it, so
    mentioned_only must be True there.
    """
    params = {"roomId": room_id, "max": max_items}
    if mentioned_only:
        params["mentionedPeople"] = "me"
    return _get("/messages", params)["items"]


def send_message(room_id, markdown):
    response = requests.post(
        f"{API}/messages",
        headers=_headers(),
        json={"roomId": room_id, "markdown": markdown},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    return response.json()
