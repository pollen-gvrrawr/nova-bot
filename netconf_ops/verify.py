import xml.etree.ElementTree as ET

from netconf_ops.changes import NATIVE_NS, split_interface

NS = {"n": NATIVE_NS}


def read_native(session, inner_filter):
    """Read part of the running-config and return it as an XML element."""
    subtree = f'<native xmlns="{NATIVE_NS}">{inner_filter}</native>'
    reply = session.get_config(source="running", filter=("subtree", subtree))
    return ET.fromstring(reply.data_xml)


def verify_hostname(session, expected):
    data = read_native(session, "<hostname/>")
    actual = data.findtext(".//n:hostname", namespaces=NS)
    return actual == expected, actual


def verify_description(session, interface, expected):
    if_type, if_name = split_interface(interface)
    data = read_native(session, f"<interface><{if_type}><name>{if_name}</name></{if_type}></interface>")
    actual = data.findtext(f".//n:{if_type}/n:description", namespaces=NS)
    return actual == expected, actual


def verify_loopback(session, number, ip, mask):
    data = read_native(session, f"<interface><Loopback><name>{number}</name></Loopback></interface>")
    actual_ip = data.findtext(".//n:Loopback/n:ip/n:address/n:primary/n:address", namespaces=NS)
    actual_mask = data.findtext(".//n:Loopback/n:ip/n:address/n:primary/n:mask", namespaces=NS)
    return (actual_ip, actual_mask) == (ip, mask), f"{actual_ip} {actual_mask}"