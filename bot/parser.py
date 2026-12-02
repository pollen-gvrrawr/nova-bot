"""Turn a Webex message into a NOVA command.

parse("NOVA /loopback 10 10.10.10.1 255.255.255.255")
    -> ("loopback", ["10", "10.10.10.1", "255.255.255.255"])
"""

HELP_TEXT = """**NOVA commands**

- `/hostname <name>`: change the device hostname. Example: `/hostname BRANCH-R1`
- `/description <interface> <text>`: set an interface description. Example: `/description GigabitEthernet2 Uplink to ISP`
- `/loopback <number> <ip> <mask>`: create a loopback interface. Example: `/loopback 10 10.10.10.1 255.255.255.255`
- `/help`: show this list

After each change, NOVA reads the running-config and tells you whether the change was applied."""

USAGE = {
    "hostname": "/hostname <name>",
    "description": "/description <interface> <text>",
    "loopback": "/loopback <number> <ip> <mask>",
    "help": "/help",
}


class ParseError(ValueError):
    """The message is not a valid command. str(error) is the reply for the user."""


def _check_arg_count(command, args):
    if command == "hostname":
        ok = len(args) == 1
    elif command == "description":
        ok = len(args) >= 2  # interface plus at least one word of text
    elif command == "loopback":
        ok = len(args) == 3
    else:  # help takes no arguments; extra words are ignored
        ok = True
    if not ok:
        raise ParseError(f"Usage: `{USAGE[command]}`")


def parse(text):
    """Return (command, args) for a message, or raise ParseError.

    The command is the first word that starts with "/". Anything before it is
    ignored, because in a group space the message text starts with the bot's
    name (for example "NOVA /hostname R1").
    """
    words = (text or "").split()
    for index, word in enumerate(words):
        if word.startswith("/"):
            command = word[1:].lower()
            args = words[index + 1:]
            break
    else:
        raise ParseError("I didn't see a command. Send `/help` to see what I can do.")

    if command not in USAGE:
        raise ParseError(f"Unknown command `/{command}`. Send `/help` to see what I can do.")

    _check_arg_count(command, args)
    return command, args
