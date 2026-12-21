import unittest
from datetime import datetime, timedelta, timezone

from backend.main import merge_candle_history


def candle(timestamp, close):
    return {
        "time_utc": timestamp,
        "open": close - 0.5,
        "high": close + 1.0,
        "low": close - 1.0,
        "close": close,
    }


class CandleHistoryMergeTests(unittest.TestCase):
    def test_first_batch_is_all_new(self):
        start = datetime(2026, 12, 22, tzinfo=timezone.utc)
        incoming = [candle(start + timedelta(minutes=i), 100 + i) for i in range(60)]

        merged, new_candles = merge_candle_history([], incoming)

        self.assertEqual(len(merged), 60)
        self.assertEqual(len(new_candles), 60)

    def test_overlapping_batch_only_returns_newer_candles(self):
        start = datetime(2026, 12, 22, tzinfo=timezone.utc)
        existing = [candle(start + timedelta(minutes=i), 100 + i) for i in range(60)]
        incoming = [candle(start + timedelta(minutes=i), 100 + i) for i in range(20, 65)]

        merged, new_candles = merge_candle_history(existing, incoming)

        self.assertEqual(len(new_candles), 5)
        self.assertEqual(
            [item["time_utc"] for item in new_candles],
            [start + timedelta(minutes=i) for i in range(60, 65)],
        )
        self.assertEqual(len(merged), 65)
        self.assertEqual(merged[-1]["time_utc"], start + timedelta(minutes=64))

    def test_history_is_capped_at_latest_300_candles(self):
        start = datetime(2026, 12, 22, tzinfo=timezone.utc)
        incoming = [candle(start + timedelta(minutes=i), 100 + i) for i in range(350)]

        merged, new_candles = merge_candle_history([], incoming)

        self.assertEqual(len(merged), 300)
        self.assertEqual(len(new_candles), 350)
        self.assertEqual(merged[0]["time_utc"], start + timedelta(minutes=50))
        self.assertEqual(merged[-1]["time_utc"], start + timedelta(minutes=349))


if __name__ == "__main__":
    unittest.main()
