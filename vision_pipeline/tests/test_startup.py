import unittest
from unittest.mock import MagicMock, patch

from vision_pipeline import preview


class StartupChecks(unittest.TestCase):
    def setUp(self):
        self.device = {"DeviceID": 8, "Properties": {"SerialNumber": "phone-id"}}
        self.sock = MagicMock()
        self.sock.gettimeout.return_value = 5
        self.select = self.enterContext(patch.object(preview, "select_device", return_value=self.device))
        self.connect = self.enterContext(patch.object(preview, "connect_device", return_value=self.sock))
        self.launch = self.enterContext(patch.object(preview, "launch_ios"))
        self.exchange = self.enterContext(patch.object(preview, "exchange"))
        self.enterContext(patch("time.sleep"))

    def test_cold_start_retries_until_first_frame_on_selected_device(self):
        self.connect.side_effect = [ConnectionRefusedError(), ConnectionRefusedError(), self.sock]
        with preview.open_stream("phone-id", False) as (sock, first):
            self.assertIs(sock, self.sock)
            self.assertIs(first, self.exchange.return_value)
            self.sock.settimeout.assert_called_with(5)
        self.select.assert_called_once_with("phone-id")
        self.launch.assert_called_once_with("phone-id", False)
        self.assertEqual([c.args for c in self.connect.call_args_list], [(self.device,)] * 3)
        self.exchange.assert_called_once_with(self.sock, "next")

    def test_active_stream_skips_launch(self):
        with preview.open_stream(None, False):
            pass
        self.launch.assert_not_called()
        self.connect.assert_called_once_with(self.device)

    def test_rebuild_launches_before_connecting(self):
        self.launch.side_effect = lambda *_: self.connect.assert_not_called()
        with preview.open_stream(None, True):
            pass
        self.launch.assert_called_once_with("phone-id", True)

    def test_service_timeout_reports_successful_launch(self):
        self.connect.side_effect = ConnectionRefusedError()
        with self.assertRaisesRegex(ConnectionError, "launched, but its USB service"):
            with preview.open_stream(None, False, timeout=0):
                self.fail("Stream reported ready")

    def test_frame_failure_closes_socket_before_detector_start(self):
        self.exchange.side_effect = TimeoutError("timed out")
        with patch.object(preview.multiprocessing, "get_context") as worker_context:
            with self.assertRaisesRegex(ConnectionError, "could not receive the first frame"):
                preview.run(["cup"], 0.35)
        worker_context.assert_not_called()
        self.sock.__exit__.assert_called_once()
