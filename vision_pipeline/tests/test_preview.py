import unittest
from collections import deque
from concurrent.futures import Future
from unittest.mock import Mock, patch

import numpy as np

from vision_pipeline.phone import Frame
from vision_pipeline.preview import Frozen, window_loop


def resolved(value):
    result = Future()
    result.set_result(value)
    return result


class PreviewChecks(unittest.TestCase):
    def test_freeze_shown_frame_and_discard_cancelled_inference(self):
        first = Frame(31, np.full((48, 48, 3), 31, np.uint8))
        second = Frame(32, np.full((48, 48, 3), 32, np.uint8))
        phone = Mock(latest=first, error=None)
        phone.request.return_value = resolved(True)
        worker = Mock()
        worker.is_alive.return_value = True
        replies = deque([(None, [], None)])
        channel = Mock()
        channel.poll.side_effect = lambda: bool(replies)
        channel.recv.side_effect = replies.popleft
        keys = iter([ord(" "), ord("R"), ord(" "), -1, 27])
        displays = []

        def wait_key(_):
            key = next(keys)
            # A newer JPEG arrives between imshow and the very first Space.
            phone.latest = second
            if len(displays) == 4:
                replies.append((0, [("old", 1, [0, 0, 10, 10])], None))
            return key

        with patch("cv2.imshow", side_effect=lambda name, view: displays.append(int(view[0, 0, 0]))), \
             patch("cv2.waitKey", side_effect=wait_key), patch("cv2.getWindowProperty", return_value=1):
            window_loop(phone, worker, channel)

        self.assertEqual(displays, [31, 31, 32, 32, 32])
        self.assertEqual([c.args for c in phone.request.call_args_list],
                         [("retain", 31), ("release", 31), ("retain", 32)])
        self.assertEqual([(token, int(image[0, 0, 0])) for ((token, image),) in
                          [c.args for c in channel.send.call_args_list]], [(0, 31), (1, 32)])

    def test_expired_depth_keeps_detection(self):
        frame = Frame(72, np.zeros((20, 20, 3), np.uint8))
        detections = [("cup", 0.9, [0, 0, 20, 20])]
        frozen = Frozen(frame, 0, resolved(False), detections=detections)
        phone = Mock()
        with patch("vision_pipeline.preview.annotate") as annotate:
            frozen.render(phone)
        annotate.assert_called_once_with(frame.image, detections, [None])
        phone.request.assert_not_called()


if __name__ == "__main__":
    unittest.main()
