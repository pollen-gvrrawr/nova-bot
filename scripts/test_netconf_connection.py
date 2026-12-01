import os
from dotenv import load_dotenv
from ncclient import manager

load_dotenv()

with manager.connect(
    host=os.getenv("DEVICE_HOST"),
    port=830,
    username=os.getenv("DEVICE_USER"),
    password=os.getenv("DEVICE_PASS"),
    hostkey_verify=False,
    device_params={"name": "iosxe"},
) as m:
    print("Connected. Session ID:", m.session_id)

    hostname_filter = """
    <filter>
      <native xmlns="http://cisco.com/ns/yang/Cisco-IOS-XE-native">
        <hostname/>
      </native>
    </filter>"""
    print(m.get_config(source="running", filter=hostname_filter).xml)