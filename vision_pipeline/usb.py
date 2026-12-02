"""Select a physically attached iPhone through macOS's local usbmuxd socket."""

import plistlib
import socket
import struct
from contextlib import closing

PORT = 8765
MUX_HEADER = struct.Struct("<IIII")


def read_exact(sock, size):
    data = bytearray()
    while len(data) < size:
        part = sock.recv(size - len(data))
        if not part:
            raise ConnectionError("USB connection closed")
        data.extend(part)
    return data


def mux_socket():
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        sock.settimeout(5)
        sock.connect("/var/run/usbmuxd")
    except OSError:
        sock.close()
        raise
    return sock


def mux_request(sock, op, **fields):
    body = plistlib.dumps(dict(MessageType=op, ProgName="TrueDepthPreview",
                               kLibUSBMuxVersion=3, **fields))
    sock.sendall(MUX_HEADER.pack(16 + len(body), 1, 8, 1) + body)
    size, version, kind, tag = MUX_HEADER.unpack(read_exact(sock, 16))
    if (version, kind, tag) != (1, 8, 1) or not 16 < size <= 2**20:
        raise ConnectionError("Invalid reply from usbmuxd")
    return plistlib.loads(bytes(read_exact(sock, size - 16)))


def select_device(udid=None):
    with closing(mux_socket()) as control:
        listing = mux_request(control, "ListDevices")
    devices = [d for d in listing["DeviceList"]
               if d["Properties"].get("ConnectionType") == "USB"
               and (udid is None or d["Properties"].get("SerialNumber") == udid)]
    if not devices:
        raise ConnectionError("No matching USB iPhone. Connect a data cable, unlock the phone and trust this Mac.")
    if len(devices) > 1:
        choices = ", ".join(d["Properties"]["SerialNumber"] for d in devices)
        raise ConnectionError(f"Multiple USB devices. Select one with --udid from {choices}")
    return devices[0]


def connect_device(device):
    sock = mux_socket()
    try:
        reply = mux_request(sock, "Connect", DeviceID=device["DeviceID"], PortNumber=socket.htons(PORT))
        if reply.get("MessageType") == "Result" and reply.get("Number") == 3:
            raise ConnectionRefusedError("TrueDepthStreamer is not listening on the iPhone.")
        if reply.get("Number") != 0 or reply.get("MessageType") != "Result":
            raise ConnectionError(f"USB service unavailable ({reply.get('Number')}). Open TrueDepthStreamer on the iPhone.")
        return sock
    except BaseException:
        sock.close()
        raise


def connect_usb(udid=None):
    return connect_device(select_device(udid))
