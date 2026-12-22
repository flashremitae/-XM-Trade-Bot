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
            "fibonacci": {"entry_zone": {"low": 1995.0, "high": 2005.0}},
        })
        self.assertIn("\n", message)
        self.assertNotIn("\\n", message)
        self.assertIn("SCALPING", message)
        self.assertIn("Entry Zone: 1995.0", message)

    def test_untagged_signal_is_rejected(self):
        with self.assertRaises(ValueError):
            telegram_bot._signal_alert_text({"symbol": "GOLD", "status": "CONFIRMED"})


    def test_signal_gate_requires_fresh_feed_and_retest_confirmation(self):
        signal = {
            "symbol": "GOLD", "timeframe": "M15", "mode": "SCALPING",
            "status": "CONFIRMED_BUY_SETUP", "direction": "BUY",
            "entry": 2000.0, "stop_loss": 1990.0,
            "take_profits": [2020.0], "risk_reward": [2.0],
            "telegram_eligible": True, "retest_confirmed": True,
            "retest_reaction_confirmed": True,
        }
        market = {"symbol": "GOLD", "status": "connected"}
        health = {"mt5_connected": True}
        self.assertTrue(telegram_bot._telegram_signal_ready(signal, market, health))
        signal["retest_reaction_confirmed"] = False
        self.assertFalse(telegram_bot._telegram_signal_ready(signal, market, health))

    def test_signal_gate_rejects_stale_market_and_low_reward_risk(self):
        signal = {
            "symbol": "GOLD", "timeframe": "M15", "mode": "SCALPING",
            "status": "CONFIRMED_BUY_SETUP", "direction": "BUY",
            "entry": 2000.0, "stop_loss": 1990.0,
            "take_profits": [2010.0], "risk_reward": [1.0],
            "telegram_eligible": True, "retest_confirmed": True,
            "retest_reaction_confirmed": True,
        }
        self.assertFalse(telegram_bot._telegram_signal_ready(
            signal, {"status": "disconnected"}, {"mt5_connected": True}
        ))
        self.assertFalse(telegram_bot._telegram_signal_ready(
            signal, {"status": "connected"}, {"mt5_connected": True}
        ))

    def test_event_key_distinguishes_timeframes(self):
        signal = {"symbol": "GOLD", "timeframe": "M15", "mode": "SCALPING",
                  "direction": "BUY", "entry": 2000, "stop_loss": 1990,
                  "take_profits": [2020]}
        other = dict(signal, timeframe="H1", mode="POSITIONAL")
        self.assertNotEqual(
            telegram_bot._signal_event_key(signal),
            telegram_bot._signal_event_key(other),
        )

    def test_broadcast_is_not_reported_as_delivered_without_targets(self):
        with patch.object(telegram_bot, "_prefs", return_value=telegram_bot.DEFAULTS.copy()):
            with patch.object(telegram_bot, "_get_setting", return_value=""):
                with patch.dict(os.environ, {"TELEGRAM_CHANNEL_ID": ""}):
                    self.assertFalse(telegram_bot._broadcast("test", "scalping"))


if __name__ == "__main__":
    unittest.main()
