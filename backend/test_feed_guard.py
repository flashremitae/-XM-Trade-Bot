import os
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from backend.main import quote_quality, spread_limit_for_symbol


class QuoteQualityTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 22, 12, 0, tzinfo=timezone.utc)

    def quote(self, bid=100.0, ask=100.01, age_seconds=0):
        return {
            "bid": bid,
            "ask": ask,
            "time_utc": self.now - timedelta(seconds=age_seconds),
        }

    def test_missing_quote_blocks_signals(self):
        result = quote_quality(None, self.now, 10.0)
        self.assertFalse(result["fresh"])
        self.assertEqual(result["status"], "QUOTE_MISSING")

    def test_stale_quote_blocks_signals(self):
        result = quote_quality(self.quote(age_seconds=91), self.now, 10.0)
        self.assertFalse(result["fresh"])
        self.assertEqual(result["status"], "QUOTE_STALE_OR_INVALID")

    def test_future_quote_is_rejected(self):
        quote = self.quote()
        quote["time_utc"] = self.now + timedelta(seconds=1)
        result = quote_quality(quote, self.now, 10.0)
        self.assertFalse(result["fresh"])

    def test_crossed_quote_is_rejected(self):
        result = quote_quality(self.quote(bid=100.1, ask=100.0), self.now, 10.0)
        self.assertFalse(result["fresh"])

    def test_missing_spread_limit_blocks_signals(self):
        result = quote_quality(self.quote(), self.now, None)
        self.assertTrue(result["fresh"])
        self.assertEqual(result["status"], "SPREAD_LIMIT_UNCONFIGURED")

    def test_acceptable_spread_passes(self):
        result = quote_quality(self.quote(bid=100.0, ask=100.01), self.now, 5.0)
        self.assertEqual(result["status"], "ACCEPTABLE")
        self.assertLessEqual(result["spread_bps"], 5.0)

    def test_excessive_spread_blocks_signal(self):
        result = quote_quality(self.quote(bid=100.0, ask=100.5), self.now, 5.0)
        self.assertEqual(result["status"], "SPREAD_TOO_WIDE")
        self.assertGreater(result["spread_bps"], 5.0)

    def test_symbol_spread_limit_reads_valid_json(self):
        with patch.dict(os.environ, {"MAX_SPREAD_BPS_BY_SYMBOL": '{"GOLD": 8.5}'}):
            self.assertEqual(spread_limit_for_symbol("GOLD"), 8.5)

    def test_missing_or_invalid_symbol_limit_fails_closed(self):
        with patch.dict(os.environ, {"MAX_SPREAD_BPS_BY_SYMBOL": '{"GOLD": 0}'}):
            self.assertIsNone(spread_limit_for_symbol("GOLD"))
        with patch.dict(os.environ, {"MAX_SPREAD_BPS_BY_SYMBOL": "not-json"}):
            self.assertIsNone(spread_limit_for_symbol("GOLD"))


if __name__ == "__main__":
    unittest.main()
