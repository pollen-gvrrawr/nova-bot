"""Unit tests for bot/parser.py (the Webex command parser)."""

import pytest

from bot.parser import HELP_TEXT, USAGE, ParseError, parse


# valid commands

def test_hostname():
    assert parse("/hostname BRANCH-R1") == ("hostname", ["BRANCH-R1"])


def test_description_keeps_every_word_of_the_text():
    assert parse("/description GigabitEthernet2 Uplink to ISP") == (
        "description",
        ["GigabitEthernet2", "Uplink", "to", "ISP"],
    )


def test_loopback():
    assert parse("/loopback 10 10.10.10.1 255.255.255.255") == (
        "loopback",
        ["10", "10.10.10.1", "255.255.255.255"],
    )


def test_help():
    assert parse("/help") == ("help", [])


def test_help_ignores_extra_words():
    assert parse("/help me please") == ("help", ["me", "please"])


# how Webex delivers messages

def test_ignores_the_bot_mention_in_a_group_space():
    # In a group space the text starts with the bot's name.
    assert parse("NOVA /hostname R1") == ("hostname", ["R1"])


def test_command_is_case_insensitive():
    assert parse("/HOSTNAME R1") == ("hostname", ["R1"])


def test_hostname_argument_keeps_its_case():
    assert parse("/hostname Branch-R1") == ("hostname", ["Branch-R1"])


def test_extra_spaces_are_ignored():
    assert parse("  NOVA   /hostname    R1  ") == ("hostname", ["R1"])


def test_first_slash_word_is_the_command():
    assert parse("NOVA /description Gi2 /path/in/text") == ("description", ["Gi2", "/path/in/text"])


# wrong number of arguments: reply with the usage

@pytest.mark.parametrize(
    "text, command",
    [
        ("/hostname", "hostname"),
        ("/hostname R1 R2", "hostname"),
        ("/description", "description"),
        ("/description GigabitEthernet2", "description"),
        ("/loopback", "loopback"),
        ("/loopback 10 10.10.10.1", "loopback"),
        ("/loopback 10 10.10.10.1 255.255.255.255 extra", "loopback"),
    ],
)
def test_wrong_argument_count_replies_with_usage(text, command):
    with pytest.raises(ParseError) as error:
        parse(text)
    assert str(error.value) == f"Usage: `{USAGE[command]}`"


# not a command

def test_unknown_command():
    with pytest.raises(ParseError, match="Unknown command `/reboot`"):
        parse("/reboot now")


@pytest.mark.parametrize("text", ["", "   ", None, "hello NOVA", "NOVA hostname R1"])
def test_message_without_a_command(text):
    with pytest.raises(ParseError, match="didn't see a command"):
        parse(text)


def test_parse_error_is_a_value_error():
    # handler.py and other callers may catch ValueError.
    assert issubclass(ParseError, ValueError)


# help text

@pytest.mark.parametrize("command", ["/hostname", "/description", "/loopback", "/help"])
def test_help_text_lists_every_command(command):
    assert command in HELP_TEXT
