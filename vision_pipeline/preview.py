from __future__ import annotations

import multiprocessing
import signal
import time
from concurrent.futures import Future
from contextlib import contextmanager
from dataclasses import dataclass
from itertools import count

import cv2
import numpy as np
from PIL import Image, ImageDraw

from .ios_launcher import launch_ios
from .phone import Frame, Phone, exchange
from .usb import connect_device, select_device


def inference(labels, threshold, channel):
    # The parent handles Ctrl-C and shuts down this worker.
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    from .detector import load_detector

    try:
        detect = load_detector(labels, threshold)
        channel.send((None, [], None))  # Ready for the first frame.
        while True:
            job = channel.recv()
            if job is None:
                return
            token, frame = job
            image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
            channel.send((token, detect(image), None))
    except Exception as exc:
        channel.send((None, [], str(exc)))


def annotate(frame, detections, distances):
    image = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
    draw = ImageDraw.Draw(image)
    for (label, score, box), depth in zip(detections, distances):
        left, top, right, bottom = map(round, box)
        if left > right or top > bottom:
            continue
        distance = "depth unavailable" if depth is None else f"{depth:.2f} m"
        caption = f"{label.strip() or 'object'} · {score:.2f} confidence · {distance}"
        print(f"{box}: {caption}", flush=True)
        draw.rectangle((left, top, right, bottom), outline="lime", width=2)
        bounds = draw.textbbox((0, 0), caption)
        width, height = bounds[2] - bounds[0] + 8, bounds[3] - bounds[1] + 6
        x = max(0, min(left, image.width - width))
        y = max(0, min(top - height, image.height - height))
        draw.rectangle((x, y, x + width, y + height), fill="black")
        draw.text((x + 4 - bounds[0], y + 3 - bounds[1]), caption, fill="white")
    return cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)


@dataclass
class Frozen:
    frame: Frame
    token: int
    retain: Future
    submitted: bool = False
    detections: list | None = None
    measure: Future | None = None
    annotated: np.ndarray | None = None

    def render(self, phone):
        if self.detections is None or not self.retain.done():
            return self.frame.image, "Detecting..."
        if self.annotated is None:
            meters = [None] * len(self.detections)
            if self.detections and self.retain.exception() is None and self.retain.result():
                if self.measure is None:
                    self.measure = phone.request("measure", self.frame.id, boxes=[d[2] for d in self.detections])
                if not self.measure.done():
                    return self.frame.image, "Measuring..."
                if self.measure.exception() is None:
                    meters = self.measure.result()
            print(f"Frozen frame {self.frame.id}", flush=True)
            self.annotated = annotate(self.frame.image, self.detections, meters)
        return self.annotated, "Frozen" if self.detections else "No detections"


def window_loop(phone, worker, channel):
    window = "Grounding DINO Tiny"
    blank = np.zeros((640, 480, 3), dtype=np.uint8)
    frozen = None
    busy = True  # Model is still loading.
    tokens = count()
    print("Space: freeze and detect | R: live | Esc: quit", flush=True)
    while True:
        if not worker.is_alive() and not channel.poll():
            raise RuntimeError("Grounding DINO worker exited")
        if channel.poll():
            try:
                token, detections, error = channel.recv()
            except EOFError as exc:
                raise RuntimeError("Grounding DINO worker exited") from exc
            busy = False
            if error is not None:
                raise RuntimeError(f"Grounding DINO failed: {error}")
            if frozen and frozen.token == token:
                frozen.detections = detections

        if frozen is None:
            if phone.error is not None:
                raise ConnectionError(f"USB preview ended: {phone.error}")
            shown = phone.latest
            canvas = blank if shown is None else shown.image
            status = "Waiting for iPhone" if shown is None else f"Live {shown.id}"
        else:
            shown = frozen.frame
            if not busy and not frozen.submitted:
                channel.send((frozen.token, shown.image))
                busy = True
                frozen.submitted = True
            canvas, status = frozen.render(phone)
            status = f"{status}  {shown.id}"
        # A separate status strip keeps controls and frame IDs off the camera pixels.
        view = cv2.copyMakeBorder(canvas, 0, 28, 0, 0, cv2.BORDER_CONSTANT)
        cv2.putText(view, status, (8, view.shape[0] - 8), cv2.FONT_HERSHEY_SIMPLEX,
                    0.5, (255, 255, 255), 1, cv2.LINE_AA)
        cv2.imshow(window, view)
        key = cv2.waitKey(10) & 0xff
        if key in (27, ord("q")):
            return
        try:
            if cv2.getWindowProperty(window, cv2.WND_PROP_VISIBLE) == 0:
                return
        except cv2.error:
            return
        if key in (ord("r"), ord("R")) and frozen is not None:
            phone.request("release", frozen.frame.id)
            frozen = None
        elif key == ord(" ") and frozen is None and shown is not None:
            frozen = Frozen(shown, next(tokens), phone.request("retain", shown.id))


@contextmanager
def open_stream(udid, rebuild, timeout=30):
    device = select_device(udid)
    sock = None
    if not rebuild:
        try:
            sock = connect_device(device)
        except ConnectionRefusedError:
            pass  # The installed app needs to be brought to the foreground.

    if sock is None:
        launch_ios(device["Properties"]["SerialNumber"], rebuild)
        print("TrueDepthStreamer launched. Waiting for the camera over USB…", flush=True)
    deadline = time.monotonic() + timeout
    while sock is None:
        try:
            sock = connect_device(device)
        except ConnectionRefusedError as exc:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise ConnectionError("TrueDepthStreamer launched, but its USB service did not become ready. "
                                      "Check camera permission and keep the app in the foreground.") from exc
            time.sleep(min(0.25, remaining))

    with sock:
        previous_timeout = sock.gettimeout()
        sock.settimeout(max(0.001, deadline - time.monotonic()))
        try:
            frame = exchange(sock, "next")
        except (OSError, ValueError) as exc:
            raise ConnectionError(f"Connected to TrueDepthStreamer, but could not receive the first frame ({exc}). "
                                  "Check the camera preview on the iPhone.") from exc
        sock.settimeout(previous_timeout)
        print(f"TrueDepth stream ready (frame {frame.id}).", flush=True)
        yield sock, frame


def run(labels, threshold, udid=None, probe=False, rebuild_ios=False):
    with open_stream(udid, rebuild_ios) as (sock, frame):
        if probe:
            h, w = frame.image.shape[:2]
            if not exchange(sock, "retain", id=frame.id):
                raise ConnectionError("Could not retain the probe frame")
            depth, = exchange(sock, "measure", id=frame.id, boxes=[[w / 3, h / 3, 2 * w / 3, 2 * h / 3]])
            exchange(sock, "release", id=frame.id)
            distance = "depth unavailable" if depth is None else f"{depth:.2f} m"
            print(f"USB round trip OK. Frame {frame.id}, {w}x{h}, center box: {distance}")
            return

        # The model can be stopped even while a native inference call is in progress.
        ctx = multiprocessing.get_context("spawn")
        channel, child = ctx.Pipe()
        worker = ctx.Process(target=inference, args=(labels, threshold, child), daemon=True)
        worker.start()
        child.close()
        phone = Phone(sock, frame)
        try:
            window_loop(phone, worker, channel)
        finally:
            cv2.destroyAllWindows()
            # Let an idle worker release the model and multiprocessing resources.
            if worker.is_alive():
                try:
                    channel.send(None)
                except OSError:
                    pass
                worker.join(timeout=0.5)
            if worker.is_alive():
                worker.terminate()
                worker.join()
            channel.close()
            phone.close()
