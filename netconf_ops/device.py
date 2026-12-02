import os

from dotenv import load_dotenv
from ncclient import manager

load_dotenv()


def connect():
    """Open a NETCONF session to the lab router using the settings in .env.

    Use it with "with", so the session closes automatically:
        with connect() as session:
            ...
    """
    return manager.connect(
        host=os.getenv("DEVICE_HOST"),
        port=int(os.getenv("DEVICE_PORT", "830")),
        username=os.getenv("DEVICE_USER"),
        password=os.getenv("DEVICE_PASS"),
        hostkey_verify=False,
        device_params={"name": "iosxe"},
        timeout=30,
    )