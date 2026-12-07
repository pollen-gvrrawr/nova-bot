"""Post the Jenkins build result to the NOVA Webex room.

The Jenkinsfile runs this after every build:

    python ci\\notify_webex.py

It uses only the Python standard library, so it also works when a build failed
before requirements.txt was installed.

Settings come from environment variables:
  WEBEX_BOT_TOKEN, WEBEX_ROOM_ID  from the Jenkins credentials webex-bot-token and webex-room-id
  BUILD_RESULT                    SUCCESS, UNSTABLE, FAILURE or ABORTED (set by the Jenkinsfile)
  BUILD_NUMBER, BRANCH_NAME, GIT_COMMIT, CHANGE_ID, CHANGE_TITLE, CHANGE_URL  set by Jenkins

The message links to GitHub, not to Jenkins, so the Jenkins address is never
posted in the room. A notification problem never fails the build: the script
prints why and exits with 0.
"""

import json
import os
import sys
import urllib.error
import urllib.request

API_URL = "https://webexapis.com/v1/messages"
REPO_URL = "https://github.com/pollen-gvrrawr/nova-bot"
TIMEOUT = 10

RESULTS = {
    "SUCCESS": ("✅", "passed"),
    "UNSTABLE": ("⚠️", "is unstable (some tests failed)"),
    "FAILURE": ("❌", "failed"),
    "ABORTED": ("⏹️", "was stopped"),
}


def build_message(env):
    """Return the Markdown message for one build."""
    result = env.get("BUILD_RESULT", "UNKNOWN").upper()
    icon, outcome = RESULTS.get(result, ("❔", f"finished with result {result}"))
    number = env.get("BUILD_NUMBER", "?")

    change_id = env.get("CHANGE_ID")
    if change_id:  # a pull request build
        url = env.get("CHANGE_URL") or f"{REPO_URL}/pull/{change_id}"
        target = f"[PR #{change_id}]({url})"
        title = env.get("CHANGE_TITLE")
        if title:
            target += f" {title}"
    else:  # a branch build
        target = f"branch `{env.get('BRANCH_NAME', 'unknown')}`"
        commit = env.get("GIT_COMMIT")
        if commit:
            target += f" at [{commit[:7]}]({REPO_URL}/commit/{commit})"

    return f"{icon} Jenkins build #{number} {outcome}: {target}"


def send_message(token, room_id, markdown, urlopen=urllib.request.urlopen):
    """Post a Markdown message to a Webex room."""
    request = urllib.request.Request(
        API_URL,
        data=json.dumps({"roomId": room_id, "markdown": markdown}).encode("utf-8"),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="POST",
    )
    with urlopen(request, timeout=TIMEOUT) as response:
        return response.status


def main(env=None, send=send_message):
    env = os.environ if env is None else env
    token = env.get("WEBEX_BOT_TOKEN")
    room_id = env.get("WEBEX_ROOM_ID")
    if not token or not room_id:
        print("Webex notification skipped: WEBEX_BOT_TOKEN or WEBEX_ROOM_ID is not set.")
        return 0

    try:
        send(token, room_id, build_message(env))
    except (urllib.error.URLError, OSError) as error:
        print(f"Webex notification failed, build result unchanged: {error}")
        return 0

    print("Posted the build result to the Webex room.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
