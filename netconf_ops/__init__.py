from netconf_ops import changes, verify
from netconf_ops.device import connect


def apply_change(command, args):
    """Apply one config change and confirm it in the running-config.

    command: "hostname", "description" or "loopback"
    args:    list of strings from the Webex command
    Returns: {"success": bool, "message": str}
    """
    try:
        if command == "hostname":
            (name,) = args
            config, check = changes.hostname_xml(name), lambda s: verify.verify_hostname(s, name)
        elif command == "description":
            interface, *words = args
            text = " ".join(words)
            config, check = changes.description_xml(interface, text), lambda s: verify.verify_description(s, interface, text)
        elif command == "loopback":
            number, ip, mask = args
            config, check = changes.loopback_xml(number, ip, mask), lambda s: verify.verify_loopback(s, number, ip, mask)
        else:
            return {"success": False, "message": f"Unknown command: {command}"}
    except ValueError as error:  # wrong number of arguments or invalid input
        return {"success": False, "message": str(error) or "Wrong number of arguments."}

    try:
        with connect() as session:
            changes.push_config(session, config)
            ok, actual = check(session)
    except Exception as error:
        return {"success": False, "message": f"Could not apply the change: {error}"}

    if ok:
        return {"success": True, "message": f"{command} applied and verified in the running-config."}
    return {"success": False, "message": f"{command} was sent, but the running-config shows: {actual}"}