from __future__ import annotations
from typing import Any
FIB_RETRACEMENTS=(0.236,0.382,0.5,0.618,0.786)
FIB_EXTENSIONS=(1.272,1.618,2.0)

def _atr(candles: list[dict[str,Any]], period: int=14)->float:
    if len(candles)<period+1:return 0.0
    tr=[]
    for p,c in zip(candles[-period-1:-1],candles[-period:]):
        tr.append(max(c["high"]-c["low"],abs(c["high"]-p["close"]),abs(c["low"]-p["close"])))
    return sum(tr)/len(tr)

def _rr(side:str,entry:float,sl:float,tp:float)->float:
    risk=entry-sl if side=="BUY" else sl-entry
    reward=tp-entry if side=="BUY" else entry-tp
    return round(reward/risk,2) if risk>0 and reward>0 else 0.0

def fibonacci_trade_plan(candles:list[dict[str,Any]],direction:str)->dict[str,Any]:
    """Read-only Fibonacci plan; caller must supply validated completed broker candles."""
    if direction not in ("BUY","SELL"):return {"valid":False,"reason":"No directional bias."}
    if len(candles)<30:return {"valid":False,"reason":"At least 30 candles are required."}
    w=candles[-48:]; atr=_atr(w)
    if atr<=0:return {"valid":False,"reason":"ATR unavailable."}
    if direction=="BUY":
        li=min(range(len(w)),key=lambda i:w[i]["low"])
        if li>=len(w)-5:return {"valid":False,"reason":"No completed bullish impulse."}
        hi=max(range(li+1,len(w)),key=lambda i:w[i]["high"])
        low,high=float(w[li]["low"]),float(w[hi]["high"]); impulse=high-low
        if impulse<3*atr:return {"valid":False,"reason":"Bullish impulse too small relative to ATR."}
        levels={str(x):round(high-impulse*x,8) for x in FIB_RETRACEMENTS}
        zl,zh=sorted((levels["0.618"],levels["0.5"]))
        entry=float(w[-1]["close"]); sl=low-0.5*atr
        tps=[low+impulse*x for x in FIB_EXTENSIONS]
    else:
        hi=max(range(len(w)),key=lambda i:w[i]["high"])
        if hi>=len(w)-5:return {"valid":False,"reason":"No completed bearish impulse."}
        li=min(range(hi+1,len(w)),key=lambda i:w[i]["low"])
        high,low=float(w[hi]["high"]),float(w[li]["low"]); impulse=high-low
        if impulse<3*atr:return {"valid":False,"reason":"Bearish impulse too small relative to ATR."}
        levels={str(x):round(low+impulse*x,8) for x in FIB_RETRACEMENTS}
        zl,zh=sorted((levels["0.5"],levels["0.618"]))
        entry=float(w[-1]["close"]); sl=high+0.5*atr
        tps=[high-impulse*x for x in FIB_EXTENSIONS]
    rr=[_rr(direction,entry,sl,float(tp)) for tp in tps]
    valid=zl<=entry<=zh and all(x>0 for x in rr)
    return {"valid":valid,"status":"FIBONACCI_PULLBACK_ZONE" if valid else "WAIT_FOR_FIBONACCI_PULLBACK",
      "direction":direction,"swing_low":round(low,8),"swing_high":round(high,8),"atr14":round(atr,8),
      "retracements":levels,"entry_zone":{"low":round(zl,8),"high":round(zh,8)},
      "entry":round(entry,8) if valid else None,"stop_loss":round(sl,8) if valid else None,
      "take_profits":[round(float(x),8) for x in tps] if valid else [],"risk_reward":rr if valid else [],
      "extension_ratios":list(FIB_EXTENSIONS),"reason":"Price is in the 50%-61.8% pullback zone with positive reward/risk." if valid else "Price is outside the entry zone or risk geometry is invalid.",
      "order_execution_enabled":False}



def confirm_fibonacci_retest(
    candles: list[dict[str, Any]],
    plan: dict[str, Any],
    direction: str,
) -> dict[str, Any]:
    """Confirm a fresh pullback-zone retest and directional reaction on the latest completed candle."""
    if direction not in ("BUY", "SELL") or not plan.get("valid") or len(candles) < 2:
        return {"confirmed": False, "reason": "Insufficient data or invalid Fibonacci plan."}
    zone = plan.get("entry_zone") or {}
    try:
        zone_low, zone_high = float(zone["low"]), float(zone["high"])
        previous_close = float(candles[-2]["close"])
        current = candles[-1]
        open_price, high, low, close = (
            float(current["open"]), float(current["high"]),
            float(current["low"]), float(current["close"])
        )
    except (KeyError, TypeError, ValueError):
        return {"confirmed": False, "reason": "Retest candle data is incomplete."}
    if not (zone_low > 0 and zone_high >= zone_low):
        return {"confirmed": False, "reason": "Fibonacci retest zone is invalid."}
    touched = low <= zone_high and high >= zone_low
    if direction == "BUY":
        approached = previous_close > zone_high
        reaction = close > open_price and close >= zone_low
    else:
        approached = previous_close < zone_low
        reaction = close < open_price and close <= zone_high
    confirmed = touched and approached and reaction
    return {
        "confirmed": confirmed,
        "zone_touched": touched,
        "reaction_confirmed": reaction,
        "reason": "Fresh Fibonacci pullback retest and directional candle reaction confirmed." if confirmed else "Waiting for a fresh Fibonacci-zone retest and directional reaction.",
    }
