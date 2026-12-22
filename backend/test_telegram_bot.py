import os
import tempfile
import unittest
from unittest.mock import patch

from backend import telegram_bot


class TelegramSignalTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tempdir.name, "telegram-test.sqlite3")
        self.db_patch = patch.object(telegram_bot, "DB_PATH", self.db_path)
        self.db_patch.start()
        telegram_bot._db().close()

    def tearDown(self):
        self.db_patch.stop()
        self.tempdir.cleanup()

    def test_positional_alerts_disabled_by_default(self):
        self.assertFalse(telegram_bot.DEFAULTS["positional"])

    def test_signal_message_uses_real_line_breaks_and_declared_mode(self):
        message = telegram_bot._signal_alert_text({
            "mode": "SCALPING",
            "symbol": "GOLD",
            "status": "CONFIRMED_BUY_SETUP",
            "direction": "BUY",
            "entry": 2000.0,
            "stop_loss": 1990.0,
            "take_profits": [2020.0],
            "risk_reward": [2.0],
        })
        self.assertIn("\n", message)
        self.assertNotIn("\\n", message)
        self.assertIn("SCALPING", message)

    def test_untagged_signal_is_rejected(self):
        with self.assertRaises(ValueError):
            telegram_bot._signal_alert_text({"symbol": "GOLD", "status": "CONFIRMED"})

    def test_broadcast_is_not_reported_as_delivered_without_targets(self):
        with patch.object(telegram_bot, "_prefs", return_value=telegram_bot.DEFAULTS.copy()):
            with patch.object(telegram_bot, "_get_setting", return_value=""):
                with patch.dict(os.environ, {"TELEGRAM_CHANNEL_ID": ""}):
                    self.assertFalse(telegram_bot._broadcast("test", "scalping"))

    def test_guardian_alert_is_sent_only_to_owner(self):
        with patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "test-token", "TELEGRAM_OWNER_ID": "123456"}):
            with patch.object(telegram_bot, "_send_message") as send:
                self.assertTrue(telegram_bot.send_guardian_alert(
                    status="breached",
                    equity=1000.0,
                    floating_loss=50.0,
                    threshold=50.0,
                    remaining=0.0,
                ))
        send.assert_called_once()
        args = send.call_args.args
        self.assertEqual(args[0], "123456")
        self.assertIn("LIMIT REACHED", args[1])
        self.assertIn("no positions were closed or modified", args[1])

    def test_guardian_recovery_alert_is_sent_only_to_owner(self):
        with patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "test-token", "TELEGRAM_OWNER_ID": "123456"}):
            with patch.object(telegram_bot, "_send_message") as send:
                telegram_bot.send_guardian_alert(
                    status="recovered",
                    equity=1000.0,
                    floating_loss=30.0,
                    threshold=50.0,
                    remaining=20.0,
                )
        send.assert_called_once()
        self.assertEqual(send.call_args.args[0], "123456")
        self.assertIn("RECOVERY", send.call_args.args[1])

    def test_guardian_alert_requires_owner_and_token(self):
        with patch.dict(os.environ, {"TELEGRAM_BOT_TOKEN": "", "TELEGRAM_OWNER_ID": ""}):
            with self.assertRaises(RuntimeError):
                telegram_bot.send_guardian_alert(
                    status="breached", equity=1000.0, floating_loss=50.0,
                    threshold=50.0, remaining=0.0,
                )


if __name__ == "__main__":
    unittest.main()
