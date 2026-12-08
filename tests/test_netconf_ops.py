"""Unit tests for netconf_ops with mocked device responses.

No router is needed: a MagicMock stands in for the ncclient session, and
get_config returns XML shaped like a real IOS XE NETCONF reply.
"""

from unittest.mock import MagicMock, patch

import pytest

import netconf_ops
from netconf_ops import changes, verify
from netconf_ops.changes import NATIVE_NS


# helpers

def device_reply(native_inner):
    """A get-config reply as the CSR1000v sends it, wrapped around <native>."""
    return f"""<data xmlns="urn:ietf:params:xml:ns:netconf:base:1.0">
  <native xmlns="{NATIVE_NS}">{native_inner}</native>
</data>"""


def fake_session(native_inner):
    """A mocked ncclient session whose get_config returns the given config."""
    session = MagicMock()
    session.get_config.return_value.data_xml = device_reply(native_inner)
    return session


HOSTNAME_R1 = "<hostname>R1</hostname>"
DESCRIPTION_GI2 = """<interface><GigabitEthernet>
  <name>2</name><description>Uplink to ISP</description>
</GigabitEthernet></interface>"""
LOOPBACK_10 = """<interface><Loopback>
  <name>10</name>
  <ip><address><primary>
    <address>10.10.10.1</address><mask>255.255.255.255</mask>
  </primary></address></ip>
</Loopback></interface>"""
EMPTY = ""


# input validation (changes.py)

@pytest.mark.parametrize("name", ["R1", "BRANCH-R1", "a", "A" * 63])
def test_valid_hostnames(name):
    changes.validate_hostname(name)


@pytest.mark.parametrize("name", ["1bad", "-R1", "R_1", "R 1", "", "A" * 64, "R1<x>"])
def test_invalid_hostnames(name):
    with pytest.raises(ValueError, match="Hostname must start with a letter"):
        changes.validate_hostname(name)


@pytest.mark.parametrize(
    "interface, expected",
    [
        ("GigabitEthernet1", ("GigabitEthernet", "1")),
        ("GigabitEthernet0/0/1", ("GigabitEthernet", "0/0/1")),
        ("Loopback10", ("Loopback", "10")),
        ("GigabitEthernet2.100", ("GigabitEthernet", "2.100")),
        ("gigabitethernet1", ("GigabitEthernet", "1")),
        ("GIGABITETHERNET1", ("GigabitEthernet", "1")),
        ("gigabitEthernet0/0/1", ("GigabitEthernet", "0/0/1")),
        ("loopback10", ("Loopback", "10")),
        ("tengigabitethernet1/0/1", ("TenGigabitEthernet", "1/0/1")),
        # short names, like the IOS CLI
        ("Gi1", ("GigabitEthernet", "1")),
        ("gi1", ("GigabitEthernet", "1")),
        ("Gig1", ("GigabitEthernet", "1")),
        ("g1", ("GigabitEthernet", "1")),
        ("Gi0/0/1.100", ("GigabitEthernet", "0/0/1.100")),
        ("Lo10", ("Loopback", "10")),
        ("Tu0", ("Tunnel", "0")),
        ("Te1/0/1", ("TenGigabitEthernet", "1/0/1")),
        ("Fa0/1", ("FastEthernet", "0/1")),
        ("Fo1/0/1", ("FortyGigabitEthernet", "1/0/1")),
        ("Hu0/0/1", ("HundredGigE", "0/0/1")),
        ("Vl10", ("Vlan", "10")),
        ("Se0/0/0", ("Serial", "0/0/0")),
        ("Eth0", ("Ethernet", "0")),
        # a type NOVA does not know is passed on as typed, and the router decides
        ("BDI1", ("BDI", "1")),
    ],
)
def test_split_interface(interface, expected):
    assert changes.split_interface(interface) == expected


@pytest.mark.parametrize(
    "interface, choices",
    [
        ("T1", "Tunnel or TenGigabitEthernet"),
        ("f0/1", "FortyGigabitEthernet or FastEthernet"),
    ],
)
def test_split_interface_rejects_ambiguous_short_names(interface, choices):
    with pytest.raises(ValueError, match="Type more of the interface name") as error:
        changes.split_interface(interface)
    for choice in choices.split(" or "):
        assert choice in str(error.value)


def test_short_name_reaches_the_device_as_the_full_name():
    xml = changes.description_xml("Gi1", "Uplink to ISP")
    assert "<GigabitEthernet>" in xml
    assert "<name>1</name>" in xml


def test_apply_change_reports_an_ambiguous_interface_without_contacting_the_router(monkeypatch):
    connect = MagicMock()
    monkeypatch.setattr(netconf_ops, "connect", connect)
    result = netconf_ops.apply_change("description", ["T1", "Uplink"])
    assert result["success"] is False
    assert "Type more of the interface name" in result["message"]
    connect.assert_not_called()


@pytest.mark.parametrize("interface", ["Gi", "1", "Gigabit Ethernet1", "", "Gi1<x>"])
def test_split_interface_rejects_bad_names(interface):
    with pytest.raises(ValueError, match="not a valid interface name"):
        changes.split_interface(interface)


@pytest.mark.parametrize(
    "number, ip, mask",
    [("0", "10.0.0.1", "255.255.255.255"), ("2147483647", "192.168.1.1", "255.255.255.0")],
)
def test_valid_loopback(number, ip, mask):
    changes.validate_loopback(number, ip, mask)


@pytest.mark.parametrize("number", ["-1", "abc", "2147483648", ""])
def test_invalid_loopback_number(number):
    with pytest.raises(ValueError, match="Loopback number"):
        changes.validate_loopback(number, "10.0.0.1", "255.255.255.255")


@pytest.mark.parametrize(
    "ip, mask",
    [("10.0.0.256", "255.255.255.255"), ("not-an-ip", "255.255.255.255"), ("10.0.0.1", "255.0.255.0"), ("10.0.0.1", "abc")],
)
def test_invalid_loopback_address_or_mask(ip, mask):
    with pytest.raises(ValueError, match="valid IPv4 address and subnet mask"):
        changes.validate_loopback("10", ip, mask)


# XML builders (changes.py)

def test_hostname_xml():
    xml = changes.hostname_xml("BRANCH-R1")
    assert f'<native xmlns="{NATIVE_NS}">' in xml
    assert "<hostname>BRANCH-R1</hostname>" in xml


def test_hostname_xml_validates_first():
    with pytest.raises(ValueError):
        changes.hostname_xml("1bad")


def test_description_xml():
    xml = changes.description_xml("GigabitEthernet2", "Uplink to ISP")
    assert "<GigabitEthernet>" in xml
    assert "<name>2</name>" in xml
    assert "<description>Uplink to ISP</description>" in xml


def test_description_xml_accepts_any_capitalization():
    xml = changes.description_xml("gigabitethernet2", "Uplink to ISP")
    assert "<GigabitEthernet>" in xml
    assert "<name>2</name>" in xml


def test_description_xml_escapes_special_characters():
    xml = changes.description_xml("GigabitEthernet2", "R&D <lab>")
    assert "<description>R&amp;D &lt;lab&gt;</description>" in xml


def test_loopback_xml():
    xml = changes.loopback_xml("10", "10.10.10.1", "255.255.255.255")
    assert "<Loopback>" in xml
    assert "<name>10</name>" in xml
    assert "<address>10.10.10.1</address>" in xml
    assert "<mask>255.255.255.255</mask>" in xml


def test_push_config_edits_the_running_config():
    session = MagicMock()
    changes.push_config(session, "<config/>")
    session.edit_config.assert_called_once_with(target="running", config="<config/>")


# verification against mocked device replies (verify.py)

def test_read_native_sends_a_subtree_filter():
    session = fake_session(HOSTNAME_R1)
    verify.read_native(session, "<hostname/>")
    session.get_config.assert_called_once_with(
        source="running",
        filter=("subtree", f'<native xmlns="{NATIVE_NS}"><hostname/></native>'),
    )


def test_verify_hostname_matches():
    assert verify.verify_hostname(fake_session(HOSTNAME_R1), "R1") == (True, "R1")


def test_verify_hostname_differs():
    assert verify.verify_hostname(fake_session(HOSTNAME_R1), "BRANCH-R1") == (False, "R1")


def test_verify_hostname_missing():
    assert verify.verify_hostname(fake_session(EMPTY), "R1") == (False, None)


def test_verify_description_matches():
    session = fake_session(DESCRIPTION_GI2)
    assert verify.verify_description(session, "GigabitEthernet2", "Uplink to ISP") == (True, "Uplink to ISP")


def test_verify_description_accepts_any_capitalization():
    session = fake_session(DESCRIPTION_GI2)
    assert verify.verify_description(session, "GIGABITETHERNET2", "Uplink to ISP") == (True, "Uplink to ISP")
    assert "<GigabitEthernet><name>2</name></GigabitEthernet>" in session.get_config.call_args.kwargs["filter"][1]


def test_verify_description_differs():
    session = fake_session(DESCRIPTION_GI2)
    assert verify.verify_description(session, "GigabitEthernet2", "Other text") == (False, "Uplink to ISP")


def test_verify_description_interface_not_found():
    session = fake_session(EMPTY)
    assert verify.verify_description(session, "GigabitEthernet2", "Uplink to ISP") == (False, None)


def test_verify_loopback_matches():
    session = fake_session(LOOPBACK_10)
    ok, actual = verify.verify_loopback(session, "10", "10.10.10.1", "255.255.255.255")
    assert ok is True
    assert actual == "10.10.10.1 255.255.255.255"


def test_verify_loopback_wrong_address():
    session = fake_session(LOOPBACK_10)
    ok, actual = verify.verify_loopback(session, "10", "10.10.10.2", "255.255.255.255")
    assert ok is False
    assert actual == "10.10.10.1 255.255.255.255"


def test_verify_loopback_not_found():
    ok, actual = verify.verify_loopback(fake_session(EMPTY), "10", "10.10.10.1", "255.255.255.255")
    assert ok is False
    assert actual == "None None"


# apply_change end to end, with the router connection mocked (__init__.py)

@pytest.fixture
def mock_connect():
    """Replace netconf_ops.connect so no NETCONF session is opened.

    Set mock_connect.session_config to the <native> content the router should return.
    """
    with patch("netconf_ops.connect") as connect:
        connect.session_config = EMPTY

        def open_session():
            session = fake_session(connect.session_config)
            connect.last_session = session
            manager = MagicMock()
            manager.__enter__.return_value = session
            return manager

        connect.side_effect = open_session
        yield connect


def test_apply_hostname_success(mock_connect):
    mock_connect.session_config = "<hostname>BRANCH-R1</hostname>"
    result = netconf_ops.apply_change("hostname", ["BRANCH-R1"])
    assert result == {"success": True, "message": "hostname applied and verified in the running-config."}
    sent = mock_connect.last_session.edit_config.call_args.kwargs
    assert sent["target"] == "running"
    assert "<hostname>BRANCH-R1</hostname>" in sent["config"]


def test_apply_description_success(mock_connect):
    mock_connect.session_config = DESCRIPTION_GI2
    result = netconf_ops.apply_change("description", ["GigabitEthernet2", "Uplink", "to", "ISP"])
    assert result["success"] is True
    assert "<description>Uplink to ISP</description>" in mock_connect.last_session.edit_config.call_args.kwargs["config"]


def test_apply_loopback_success(mock_connect):
    mock_connect.session_config = LOOPBACK_10
    result = netconf_ops.apply_change("loopback", ["10", "10.10.10.1", "255.255.255.255"])
    assert result["success"] is True


def test_apply_change_not_confirmed_by_running_config(mock_connect):
    mock_connect.session_config = HOSTNAME_R1  # router still says R1
    result = netconf_ops.apply_change("hostname", ["BRANCH-R1"])
    assert result == {
        "success": False,
        "message": "hostname was sent, but the running-config shows: R1",
    }


def test_apply_change_invalid_input_never_connects(mock_connect):
    result = netconf_ops.apply_change("hostname", ["1bad"])
    assert result["success"] is False
    assert "Hostname must start with a letter" in result["message"]
    mock_connect.assert_not_called()


@pytest.mark.parametrize(
    "command, args",
    [("hostname", []), ("hostname", ["R1", "R2"]), ("loopback", ["10", "10.10.10.1"]), ("description", [])],
)
def test_apply_change_wrong_argument_count(mock_connect, command, args):
    result = netconf_ops.apply_change(command, args)
    assert result["success"] is False
    assert result["message"]
    mock_connect.assert_not_called()


def test_apply_change_unknown_command(mock_connect):
    result = netconf_ops.apply_change("reboot", [])
    assert result == {"success": False, "message": "Unknown command: reboot"}
    mock_connect.assert_not_called()


def test_apply_change_router_unreachable(mock_connect):
    mock_connect.side_effect = OSError("No route to host")
    result = netconf_ops.apply_change("hostname", ["R1"])
    assert result == {"success": False, "message": "Could not apply the change: No route to host"}


def test_apply_change_device_refuses_the_config(mock_connect):
    def refusing_session():
        session = MagicMock()
        session.edit_config.side_effect = Exception("Device refused one or more commands")
        manager = MagicMock()
        manager.__enter__.return_value = session
        return manager

    mock_connect.side_effect = refusing_session
    result = netconf_ops.apply_change("description", ["GigabitEthernet2", "Uplink"])
    assert result == {
        "success": False,
        "message": "Could not apply the change: Device refused one or more commands",
    }
