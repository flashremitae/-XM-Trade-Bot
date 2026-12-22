import unittest
from backend.strategy import confirm_fibonacci_retest, fibonacci_trade_plan
def candles(n=40):
    return [{"time_utc":i,"open":100+i-.1,"high":100+i+1,"low":100+i-1,"close":100+i} for i in range(n)]
class FibonacciTests(unittest.TestCase):
    def test_short_history_waits(self): self.assertFalse(fibonacci_trade_plan(candles(10),"BUY")["valid"])
    def test_unknown_side_waits(self): self.assertFalse(fibonacci_trade_plan(candles(),"WAIT")["valid"])
    def test_no_execution(self): self.assertFalse(fibonacci_trade_plan(candles(),"BUY").get("order_execution_enabled",False))

    def test_buy_retest_requires_approach_touch_and_bullish_reaction(self):
        plan = {"valid": True, "entry_zone": {"low": 100.0, "high": 110.0}}
        candles = [{"close": 115.0}, {"open": 105.0, "high": 112.0, "low": 102.0, "close": 108.0}]
        self.assertTrue(confirm_fibonacci_retest(candles, plan, "BUY")["confirmed"])

    def test_sell_retest_requires_approach_touch_and_bearish_reaction(self):
        plan = {"valid": True, "entry_zone": {"low": 100.0, "high": 110.0}}
        candles = [{"close": 95.0}, {"open": 105.0, "high": 108.0, "low": 98.0, "close": 102.0}]
        self.assertTrue(confirm_fibonacci_retest(candles, plan, "SELL")["confirmed"])

    def test_retest_rejects_no_fresh_approach_or_wrong_candle_direction(self):
        plan = {"valid": True, "entry_zone": {"low": 100.0, "high": 110.0}}
        no_approach = [{"close": 105.0}, {"open": 104.0, "high": 109.0, "low": 101.0, "close": 108.0}]
        bearish_reaction = [{"close": 115.0}, {"open": 108.0, "high": 112.0, "low": 102.0, "close": 105.0}]
        self.assertFalse(confirm_fibonacci_retest(no_approach, plan, "BUY")["confirmed"])
        self.assertFalse(confirm_fibonacci_retest(bearish_reaction, plan, "BUY")["confirmed"])

if __name__=="__main__": unittest.main()
