import os
import requests
from dotenv import load_dotenv

load_dotenv()
headers = {"Authorization": f"Bearer {os.getenv('WEBEX_BOT_TOKEN')}"}

rooms = requests.get("https://webexapis.com/v1/rooms", headers=headers).json()
for room in rooms["items"]:
    print(room["title"], "->", room["id"])

response = requests.post(
    "https://webexapis.com/v1/messages",
    headers=headers,
    json={"roomId": os.getenv("WEBEX_ROOM_ID"), "markdown": "Hello, Gwen, Gail, and Sam!"},
)

if response.ok:
    print("Message sent to the room.")
else:
    print("Message failed:", response.status_code, response.json().get("message"))