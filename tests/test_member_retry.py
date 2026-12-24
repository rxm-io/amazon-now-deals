import unittest
import io
from unittest.mock import Mock, patch, call
import requests
from bot.telegram import TelegramNotifier

class MemberRetry(unittest.TestCase):
    def setUp(self):
        # Do not mix simulated Telegram failures into live Actions logs.
        capture = patch("sys.stderr", new_callable=io.StringIO)
        self.logs = capture.start()
        self.addCleanup(capture.stop)

    @patch("bot.telegram.time.sleep")
    def test_recovery(self, sleep):
        bot=TelegramNotifier("mock","2")
        limited=Mock(status_code=429)
        limited.json.return_value={"parameters":{"retry_after":3}}
        ok=Mock(status_code=200)
        ok.json.return_value={"ok":True,"result":{"message_id":1}}
        bot.session.post=Mock(side_effect=[limited,requests.Timeout(),ok])
        self.assertTrue(bot._send_text("test",recipient="member"))
        self.assertEqual(sleep.call_args_list,[call(4),call(4)])
        self.assertEqual(bot.session.post.call_count,3)

    @patch("bot.telegram.time.sleep")
    def test_permanent_failure(self, sleep):
        bot=TelegramNotifier("mock","2")
        denied=Mock(status_code=403)
        denied.json.return_value={"ok":False}
        bot.session.post=Mock(return_value=denied)
        self.assertFalse(bot._send_text("test",recipient="member"))
        self.assertIn("code=403", self.logs.getvalue())
        sleep.assert_not_called()
        self.assertEqual(bot.session.post.call_count,1)
