"""One outstanding USB request at a time, with controls ahead of the next JPEG."""

import json
import math
import queue
import socket
import struct
import threading
from concurrent.futures import Future
from dataclasses import dataclass

import cv2
import numpy as np

from .usb import read_exact


@dataclass
class Frame:
    id: int
    image: np.ndarray


def exchange(sock, op, **fields):
    body = json.dumps(dict(op=op, **fields), allow_nan=False).encode()
    sock.sendall(struct.pack(">I", len(body)) + body)
    size, = struct.unpack(">I", read_exact(sock, 4))
    if not 0 < size <= 131072:
        raise ConnectionError("Invalid phone reply length")
    header = json.loads(read_exact(sock, size))
    if type(header.get("id")) is not int:
        raise ConnectionError("Missing phone frame ID")
    if op == "next":
        size = header.get("jpeg")
        if type(size) is not int or not 0 < size <= 4 * 1024 * 1024:
            raise ConnectionError("Invalid JPEG length")
        image = cv2.imdecode(np.frombuffer(read_exact(sock, size), np.uint8),
                             cv2.IMREAD_COLOR | cv2.IMREAD_IGNORE_ORIENTATION)
        if image is None:
            raise ConnectionError("Could not decode the phone's JPEG")
        return Frame(header["id"], image)
    if header["id"] != fields["id"]:
        raise ConnectionError("Phone replied for a different frame")
    if op == "retain":
        if type(header.get("retained")) is not bool:
            raise ConnectionError("Invalid retain acknowledgement")
        return header["retained"]
    if op == "measure":
        meters = header.get("meters")
        if not isinstance(meters, list) or len(meters) != len(fields["boxes"]):
            raise ConnectionError("Expected one distance per box")
        for z in meters:
            if z is not None and (type(z) not in (int, float) or not math.isfinite(z) or z <= 0):
                raise ConnectionError("Invalid depth estimate")
        return meters


class Phone:
    def __init__(self, sock, first_frame=None):
        self.sock = sock
        self.latest = first_frame
        self.error = None
        self.commands = queue.Queue()
        self.lock = threading.Lock()
        self.worker = threading.Thread(target=self._run, daemon=True)
        self.worker.start()

    def request(self, op, frame_id, **fields):
        result = Future()
        with self.lock:
            if self.error is None:
                self.commands.put((op, dict(id=frame_id, **fields), result))
            else:
                result.set_exception(self.error)
        return result

    def _run(self):
        pending = None
        try:
            while True:
                try:
                    op, fields, pending = self.commands.get_nowait()
                except queue.Empty:
                    self.latest = exchange(self.sock, "next")
                else:
                    pending.set_result(exchange(self.sock, op, **fields))
                    pending = None
        except Exception as exc:
            with self.lock:
                self.error = exc
                if pending is not None:
                    pending.set_exception(exc)
                while not self.commands.empty():
                    self.commands.get_nowait()[2].set_exception(exc)

    def close(self):
        try:
            self.sock.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self.worker.join()
        self.sock.close()
