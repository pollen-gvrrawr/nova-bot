"""Unit tests for ci/notify_webex.py. Webex is never contacted."""

import json
import urllib.error
from unittest.mock import MagicMock

import pytest

from ci import notify_webex
from ci.notify_webex import REPO_URL, build_message, main, send_message

COMMIT = "c641bd7a1b2c3d4e5f60718293a4b5c6d7e8f901"


# message text

def test_pull_request_build_passed():
    env = {
        "BUILD_RESULT": "SUCCESS",
        "BUILD_NUMBER": "3",
        "CHANGE_ID": "40",
        "CHANGE_TITLE": "Document the GitHub webhook",
        "CHANGE_URL": f"{REPO_URL}/pull/40",
    }
    assert build_message(env) == (
        f"✅ Jenkins build #3 passed: [PR #40]({REPO_URL}/pull/40) Document the GitHub webhook"
    )


def test_pull_request_without_url_or_title():
    env = {"BUILD_RESULT": "SUCCESS", "BUILD_NUMBER": "1", "CHANGE_ID": "7"}
    assert build_message(env) == f"✅ Jenkins build #1 passed: [PR #7]({REPO_URL}/pull/7)"


def test_branch_build_failed_links_the_commit():
    env = {"BUILD_RESULT": "FAILURE", "BUILD_NUMBER": "12", "BRANCH_NAME": "main", "GIT_COMMIT": COMMIT}
    assert build_message(env) == (
        f"❌ Jenkins build #12 failed: branch `main` at [c641bd7]({REPO_URL}/commit/{COMMIT})"
    )


def test_branch_build_without_commit():
    env = {"BUILD_RESULT": "SUCCESS", "BUILD_NUMBER": "2", "BRANCH_NAME": "main"}
    assert build_message(env) == "✅ Jenkins build #2 passed: branch `main`"


@pytest.mark.parametrize(
    "result, start",
    [
        ("SUCCESS", "✅ Jenkins build #5 passed"),
        ("UNSTABLE", "⚠️ Jenkins build #5 is unstable (some tests failed)"),
        ("FAILURE", "❌ Jenkins build #5 failed"),
        ("ABORTED", "⏹️ Jenkins build #5 was stopped"),
        ("failure", "❌ Jenkins build #5 failed"),
        ("NOT_BUILT", "❔ Jenkins build #5 finished with result NOT_BUILT"),
    ],
)
def test_each_result(result, start):
    env = {"BUILD_RESULT": result, "BUILD_NUMBER": "5", "BRANCH_NAME": "main"}
    assert build_message(env).startswith(start)


def test_message_never_contains_the_jenkins_address():
    env = {
        "BUILD_RESULT": "SUCCESS",
        "BUILD_NUMBER": "1",
        "BRANCH_NAME": "main",
        "BUILD_URL": "https://jenkins.example/job/nova-bot/1/",
        "JENKINS_URL": "https://jenkins.example/",
    }
    assert "jenkins.example" not in build_message(env)


# sending

def test_send_message_posts_json_to_webex():
    response = MagicMock(status=200)
    urlopen = MagicMock()
    urlopen.return_value.__enter__.return_value = response

    assert send_message("tok", "room-1", "hello", urlopen=urlopen) == 200

    request = urlopen.call_args.args[0]
    assert request.full_url == "https://webexapis.com/v1/messages"
    assert request.get_method() == "POST"
    assert request.get_header("Authorization") == "Bearer tok"
    assert request.get_header("Content-type") == "application/json"
    assert json.loads(request.data) == {"roomId": "room-1", "markdown": "hello"}
    assert urlopen.call_args.kwargs["timeout"] == notify_webex.TIMEOUT


def test_main_sends_the_build_message():
    send = MagicMock()
    env = {"WEBEX_BOT_TOKEN": "tok", "WEBEX_ROOM_ID": "room-1", "BUILD_RESULT": "SUCCESS", "BUILD_NUMBER": "4", "BRANCH_NAME": "main"}
    assert main(env, send=send) == 0
    send.assert_called_once_with("tok", "room-1", "✅ Jenkins build #4 passed: branch `main`")


@pytest.mark.parametrize(
    "env",
    [{}, {"WEBEX_BOT_TOKEN": "tok"}, {"WEBEX_ROOM_ID": "room-1"}, {"WEBEX_BOT_TOKEN": "", "WEBEX_ROOM_ID": ""}],
)
def test_main_skips_without_credentials(env, capsys):
    send = MagicMock()
    assert main(env, send=send) == 0
    send.assert_not_called()
    assert "skipped" in capsys.readouterr().out


@pytest.mark.parametrize(
    "error",
    [
        urllib.error.URLError("no internet"),
        urllib.error.HTTPError(notify_webex.API_URL, 401, "Unauthorized", None, None),
        TimeoutError("timed out"),
    ],
)
def test_main_never_fails_the_build(error, capsys):
    send = MagicMock(side_effect=error)
    env = {"WEBEX_BOT_TOKEN": "secret-token", "WEBEX_ROOM_ID": "room-1", "BUILD_RESULT": "SUCCESS"}
    assert main(env, send=send) == 0
    out = capsys.readouterr().out
    assert "failed" in out
    assert "secret-token" not in out
