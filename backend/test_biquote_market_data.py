import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from backend import biquote_market_data as market_data


def bar(minutes, *, opened=100.0, high=102.0, low=99.0, close=101.0, is_open=False):
    return {
        "time_utc": datetime(2026, 12, 23, 0, 0, tzinfo=timezone.utc) + timedelta(minutes=minutes),
        "open": opened,
        "high": high,
        "low": low,
        "close": close,
        "is_open": is_open,
    }


class BiQuoteAggregationTests(unittest.TestCase):
    def test_m3_requires_three_contiguous_closed_m1_bars(self):
        bars = [
            bar(0, opened=100, high=103, low=99, close=102),
            bar(1, opened=102, high=104, low=101, close=103),
            bar(2, opened=103, high=105, low=102, close=104),
            # Incomplete second bucket must not be fabricated.
            bar(3, opened=104, high=106, low=103, close=105),
            bar(5, opened=105, high=107, low=104, close=106),
        ]
        result = market_data._aggregate(bars, "1m", 3)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["open"], 100)
        self.assertEqual(result[0]["high"], 105)
        self.assertEqual(result[0]["low"], 99)
        self.assertEqual(result[0]["close"], 104)

    def test_aggregation_excludes_open_base_candle(self):
        bars = [bar(0), bar(1), bar(2, is_open=True)]
        self.assertEqual(market_data._aggregate(bars, "1m", 3), [])

    def test_all_requested_timeframes_have_provider_mapping(self):
        self.assertEqual(
            set(market_data.PROVIDER_INTERVALS),
            {"M1", "M3", "M5", "M15", "M30", "H1", "H2", "H4", "H8", "D1"},
        )

    def test_symbol_aliases_are_display_only(self):
        self.assertEqual(market_data.PROVIDER_SYMBOLS["GOLD"], "XAUUSD")
        self.assertEqual(market_data.PROVIDER_SYMBOLS["GER40Cash"], "DE30")
        self.assertNotIn("EURUSD", market_data.PROVIDER_SYMBOLS)


class BiQuoteChartTests(unittest.TestCase):
    @patch.object(market_data, "_quote")
    @patch.object(market_data, "_fetch_bars")
    def test_chart_payload_keeps_provider_separate(self, fetch_bars, quote):
        fetch_bars.side_effect = [
            [bar(i * 15) for i in range(60)],
            [bar(i * 1440) for i in range(3)],
        ]
        quote.return_value = {
            "quote": {"bid": 100.0, "ask": 100.1, "time_utc": datetime.now(timezone.utc)},
            "quote_fresh": True,
            "quote_age_seconds": 1.0,
            "market_state": "open",
            "quote_source": "provider",
        }
        result = market_data.fetch_biquote_chart("GOLD", "M15")
        self.assertIsNotNone(result)
        self.assertEqual(result["provider_symbol"], "XAUUSD")
        self.assertEqual(result["source"], "BiQuote reference feed (not XM broker feed)")
        self.assertTrue(result["quote_fresh"])
        self.assertEqual(len(result["candles"]), 60)

    def test_unknown_symbol_returns_none_without_network(self):
        self.assertIsNone(market_data.fetch_biquote_chart("UNKNOWN", "M15"))


if __name__ == "__main__":
    unittest.main()
