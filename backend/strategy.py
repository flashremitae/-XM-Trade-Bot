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
        hi=max(range(li+1,len(w)),key=lambda i:w[i]["high"])
        if hi>=len(w)-5:return {"valid":False,"reason":"Bullish impulse endpoint is too recent; wait for at least five completed pullback candles."}
        low,high=float(w[li]["low"]),float(w[hi]["high"]); impulse=high-low
        if impulse<3*atr:return {"valid":False,"reason":"Bullish impulse too small relative to ATR."}
        levels={str(x):round(high-impulse*x,8) for x in FIB_RETRACEMENTS}
        zl,zh=sorted((levels["0.618"],levels["0.5"]))
        entry=float(w[-1]["close"]); sl=low-0.5*atr
        tps=[low+impulse*x for x in FIB_EXTENSIONS]
    else:
        hi=max(range(len(w)),key=lambda i:w[i]["high"])
        li=min(range(hi+1,len(w)),key=lambda i:w[i]["low"])
        if li>=len(w)-5:return {"valid":False,"reason":"Bearish impulse endpoint is too recent; wait for at least five completed pullback candles."}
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
