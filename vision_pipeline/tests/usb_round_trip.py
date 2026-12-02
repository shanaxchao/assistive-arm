"""Run against the foreground TrueDepthStreamer app on a cable-connected iPhone."""

from vision_pipeline.phone import exchange
from vision_pipeline.usb import connect_usb


def main():
    with connect_usb() as sock:
        frame = exchange(sock, "next")
        h, w = frame.image.shape[:2]
        boxes = [[w / 4, h / 4, 3 * w / 4, 3 * h / 4], [0, 0, w / 5, h / 5], [-5, -5, -1, -1]]
        assert exchange(sock, "retain", id=frame.id)
        before = exchange(sock, "measure", id=frame.id, boxes=boxes)
        assert before[-1] is None
        latest = frame.id
        for _ in range(12):
            newer = exchange(sock, "next")
            assert newer.id > latest
            latest = newer.id
        after = exchange(sock, "measure", id=frame.id, boxes=boxes)
        assert before == after, (before, after)
        exchange(sock, "release", id=frame.id)
        assert not exchange(sock, "retain", id=frame.id)
        assert exchange(sock, "measure", id=frame.id, boxes=boxes) == [None] * len(boxes)
        print(f"Frame {frame.id} retained through frame {latest}: {after}. Release and expiry passed.")


if __name__ == "__main__":
    main()
