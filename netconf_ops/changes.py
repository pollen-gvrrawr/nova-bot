import ipaddress
import re
from xml.sax.saxutils import escape

NATIVE_NS = "http://cisco.com/ns/yang/Cisco-IOS-XE-native"


# input validation

def validate_hostname(name):
    if not re.fullmatch(r"[A-Za-z][A-Za-z0-9-]{0,62}", name):
        raise ValueError("Hostname must start with a letter and use only letters, digits and hyphens (max 63).")


def split_interface(interface):
    """'GigabitEthernet1' -> ('GigabitEthernet', '1')"""
    match = re.fullmatch(r"([A-Za-z]+)([0-9/.]+)", interface)
    if not match:
        raise ValueError(f"'{interface}' is not a valid interface name, for example GigabitEthernet1.")
    return match.group(1), match.group(2)


def validate_loopback(number, ip, mask):
    if not str(number).isdigit() or not 0 <= int(number) <= 2147483647:
        raise ValueError("Loopback number must be a whole number from 0 to 2147483647.")
    try:
        ipaddress.IPv4Address(ip)
        ipaddress.IPv4Network(f"0.0.0.0/{mask}")
    except ValueError:
        raise ValueError("Use a valid IPv4 address and subnet mask, for example 10.10.10.1 255.255.255.255.")


# XML builders

def hostname_xml(name):
    validate_hostname(name)
    return f"""
<config>
  <native xmlns="{NATIVE_NS}">
    <hostname>{escape(name)}</hostname>
  </native>
</config>"""


def description_xml(interface, text):
    if_type, if_name = split_interface(interface)
    return f"""
<config>
  <native xmlns="{NATIVE_NS}">
    <interface>
      <{if_type}>
        <name>{if_name}</name>
        <description>{escape(text)}</description>
      </{if_type}>
    </interface>
  </native>
</config>"""


def loopback_xml(number, ip, mask):
    validate_loopback(number, ip, mask)
    return f"""
<config>
  <native xmlns="{NATIVE_NS}">
    <interface>
      <Loopback>
        <name>{number}</name>
        <ip>
          <address>
            <primary>
              <address>{ip}</address>
              <mask>{mask}</mask>
            </primary>
          </address>
        </ip>
      </Loopback>
    </interface>
  </native>
</config>"""


# send to router

def push_config(session, config_xml):
    """Apply the XML to the running-config."""
    session.edit_config(target="running", config=config_xml)