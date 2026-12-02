"""Decide what NOVA replies to one message.

Kept separate from the Webex and NETCONF code so it can be unit tested with
fake functions instead of a real router or Webex room.
"""

from bot.parser import HELP_TEXT, ParseError, parse


def handle(text, apply_change, notify=None):
    """Return the reply (Markdown) for one message.

    text:         the message text from Webex
    apply_change: function(command, args) -> {"success": bool, "message": str},
                  normally netconf_ops.apply_change
    notify:       optional function(markdown) used to post "Working on it"
                  before a change, because NETCONF takes a few seconds
    """
    try:
        command, args = parse(text)
    except ParseError as error:
        return str(error)

    if command == "help":
        return HELP_TEXT

    if notify:
        notify(f"Working on `/{command} {' '.join(args)}`...")

    try:
        result = apply_change(command, args)
    except Exception as error:  # apply_change should not raise, but never crash the bot
        return f"❌ Something went wrong: {error}"

    icon = "✅" if result["success"] else "❌"
    return f"{icon} {result['message']}"
