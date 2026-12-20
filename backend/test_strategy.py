import unittest
from backend.strategy import fibonacci_trade_plan
def candles(n=40):
    return [{"time_utc":i,"open":100+i-.1,"high":100+i+1,"low":100+i-1,"close":100+i} for i in range(n)]
class FibonacciTests(unittest.TestCase):
    def test_short_history_waits(self): self.assertFalse(fibonacci_trade_plan(candles(10),"BUY")["valid"])
    def test_unknown_side_waits(self): self.assertFalse(fibonacci_trade_plan(candles(),"WAIT")["valid"])
    def test_no_execution(self): self.assertFalse(fibonacci_trade_plan(candles(),"BUY").get("order_execution_enabled",False))
if __name__=="__main__": unittest.main()
