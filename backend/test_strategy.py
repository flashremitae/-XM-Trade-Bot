import unittest

from backend.strategy import fibonacci_trade_plan


def bullish_pullback():
    candles = []
    for i in range(30):
        close = 100 + (40 * i / 29)
        candles.append({
            "time_utc": i,
            "open": close - 0.5,
            "high": close + 1,
            "low": close - 1,
            "close": close,
        })
    for i in range(18):
        close = 140 - (22 * (i + 1) / 18)
        candles.append({
            "time_utc": 30 + i,
            "open": close + 0.4,
            "high": close + 1,
            "low": close - 1,
            "close": close,
        })
    return candles


def bearish_pullback():
    candles = []
    for i in range(30):
        close = 150 - (40 * i / 29)
        candles.append({
            "time_utc": i,
            "open": close + 0.5,
            "high": close + 1,
            "low": close - 1,
            "close": close,
        })
    for i in range(18):
        close = 110 + (22 * (i + 1) / 18)
        candles.append({
            "time_utc": 30 + i,
            "open": close - 0.4,
            "high": close + 1,
            "low": close - 1,
            "close": close,
        })
    return candles


def recent_bullish_impulse():
    candles = []
    for i in range(48):
        close = 100 + (50 * i / 47)
        candles.append({
            "time_utc": i,
            "open": close - 0.4,
            "high": close + 1,
            "low": close - 1,
            "close": close,
        })
    return candles


def recent_bearish_impulse():
    candles = []
    for i in range(48):
        close = 150 - (40 * i / 47)
        candles.append({
            "time_utc": i,
            "open": close + 0.4,
            "high": close + 1,
            "low": close - 1,
            "close": close,
        })
    return candles


class FibonacciTests(unittest.TestCase):
    def test_short_history_waits(self):
        self.assertFalse(fibonacci_trade_plan(bullish_pullback()[:10], "BUY")["valid"])

    def test_unknown_side_waits(self):
        self.assertFalse(fibonacci_trade_plan(bullish_pullback(), "WAIT")["valid"])

    def test_valid_bullish_pullback_has_directional_risk_levels(self):
        plan = fibonacci_trade_plan(bullish_pullback(), "BUY")
        self.assertTrue(plan["valid"], plan.get("reason"))
        self.assertLess(plan["stop_loss"], plan["entry"])
        self.assertTrue(all(target > plan["entry"] for target in plan["take_profits"]))
        self.assertTrue(all(ratio > 0 for ratio in plan["risk_reward"]))
        self.assertEqual(plan["direction"], "BUY")

    def test_valid_bearish_pullback_has_directional_risk_levels(self):
        plan = fibonacci_trade_plan(bearish_pullback(), "SELL")
        self.assertTrue(plan["valid"], plan.get("reason"))
        self.assertGreater(plan["stop_loss"], plan["entry"])
        self.assertTrue(all(target < plan["entry"] for target in plan["take_profits"]))
        self.assertTrue(all(ratio > 0 for ratio in plan["risk_reward"]))
        self.assertEqual(plan["direction"], "SELL")

    def test_recent_bullish_impulse_is_rejected_until_pullback_completes(self):
        plan = fibonacci_trade_plan(recent_bullish_impulse(), "BUY")
        self.assertFalse(plan["valid"])
        self.assertIn("endpoint is too recent", plan["reason"])

    def test_recent_bearish_impulse_is_rejected_until_pullback_completes(self):
        plan = fibonacci_trade_plan(recent_bearish_impulse(), "SELL")
        self.assertFalse(plan["valid"])
        self.assertIn("endpoint is too recent", plan["reason"])

    def test_no_order_execution_is_enabled(self):
        plan = fibonacci_trade_plan(bullish_pullback(), "BUY")
        self.assertFalse(plan.get("order_execution_enabled", False))


if __name__ == "__main__":
    unittest.main()
