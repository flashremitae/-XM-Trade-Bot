"""
XM MT5 manual-position protective stop guardian.

This is separate from windows_mt5_bridge.py and never opens trades.
Defaults are fail-closed: guardian disabled and dry-run enabled.
Set MANUAL_SL_GUARD_ENABLED=true only after reviewing the settings.
"""
import math
import os
import time
from decimal import Decimal, ROUND_CEILING, ROUND_FLOOR

import MetaTrader5 as mt5

SERVER = "XMGlobalMU-MT5 2"
TERMINAL_PATH = os.getenv("MT5_TERMINAL_PATH", r"C:\Program Files\MetaTrader 5\terminal64.exe")
ENABLED = os.getenv("MANUAL_SL_GUARD_ENABLED", "false").strip().lower() == "true"
DRY_RUN = os.getenv("MANUAL_SL_GUARD_DRY_RUN", "true").strip().lower() != "false"
RISK_PERCENT = float(os.getenv("MANUAL_SL_GUARD_RISK_PERCENT", "0.5"))
POLL_SECONDS = max(1.0, float(os.getenv("MANUAL_SL_GUARD_POLL_SECONDS", "2")))


def protective_stop(position, info, tick, equity, risk_percent=0.5):
    """Return (stop_price, estimated_loss, reason); never exceed the risk budget."""
    if position.sl and position.sl > 0:
        return None, 0.0, "already_protected"
    if risk_percent <= 0 or risk_percent > 0.5:
        return None, 0.0, "risk_percent_out_of_range"
    tick_size = float(getattr(info, "trade_tick_size", 0) or 0)
    tick_value = float(
        getattr(info, "trade_tick_value_loss", 0)
        or getattr(info, "trade_tick_value", 0)
        or 0
    )
    point = float(getattr(info, "point", 0) or 0)
    volume = float(position.volume)
    entry = float(position.price_open)
    if min(tick_size, tick_value, point, volume, entry, equity) <= 0:
        return None, 0.0, "invalid_symbol_or_account_specification"

    budget = equity * risk_percent / 100.0
    ticks_allowed = math.floor(budget / (volume * tick_value))
    if ticks_allowed < 1:
        return None, 0.0, "risk_budget_below_one_tick"
    distance = ticks_allowed * tick_size
    min_stop_distance = max(
        float(getattr(info, "trade_stops_level", 0) or 0),
        float(getattr(info, "trade_freeze_level", 0) or 0),
    ) * point
    if distance < min_stop_distance:
        return None, 0.0, "broker_minimum_stop_distance_exceeds_risk_budget"

    digits = int(getattr(info, "digits", 5))
    if position.type == mt5.POSITION_TYPE_BUY:
        raw = Decimal(str(entry - distance)) / Decimal(str(tick_size))
        price = float(raw.to_integral_value(rounding=ROUND_CEILING) * Decimal(str(tick_size)))
        market = float(tick.bid)
        if price >= market or market - price < min_stop_distance:
            return None, 0.0, "buy_stop_invalid_or_inside_broker_distance"
    elif position.type == mt5.POSITION_TYPE_SELL:
        raw = Decimal(str(entry + distance)) / Decimal(str(tick_size))
        price = float(raw.to_integral_value(rounding=ROUND_FLOOR) * Decimal(str(tick_size)))
        market = float(tick.ask)
        if price <= market or price - market < min_stop_distance:
            return None, 0.0, "sell_stop_invalid_or_inside_broker_distance"
    else:
        return None, 0.0, "unknown_position_type"

    price = round(price, digits)
    actual_ticks = abs(entry - price) / tick_size
    estimated_loss = actual_ticks * tick_value * volume
    if estimated_loss > budget + max(0.01, budget * 0.001):
        return None, 0.0, "rounded_stop_exceeds_risk_budget"
    return price, estimated_loss, "ok"


def inspect_manual_positions():
    account = mt5.account_info()
    if account is None or account.server != SERVER or account.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
        raise RuntimeError("Safety lock: expected the XM demo account on XMGlobalMU-MT5 2.")
    if not account.trade_allowed or not account.trade_expert:
        print("MT5 trading permissions are unavailable; no SL changes will be sent.")
        return

    positions = mt5.positions_get()
    if positions is None:
        print("Could not retrieve MT5 positions; no changes will be sent:", mt5.last_error())
        return

    for position in positions:
        # MT5 manual trades normally have magic=0. Never modify EA-owned positions.
        if int(position.magic) != 0:
            continue
        if position.sl and position.sl > 0:
            continue

        info = mt5.symbol_info(position.symbol)
        tick = mt5.symbol_info_tick(position.symbol)
        if info is None or tick is None:
            print(f"ALERT: {position.symbol} ticket {position.ticket}: symbol quote/spec unavailable; NO SL applied.")
            continue

        stop, loss, reason = protective_stop(position, info, tick, float(account.equity), RISK_PERCENT)
        if stop is not None:
            order_type = mt5.ORDER_TYPE_BUY if position.type == mt5.POSITION_TYPE_BUY else mt5.ORDER_TYPE_SELL
            broker_profit = mt5.order_calc_profit(order_type, position.symbol, float(position.volume), float(position.price_open), float(stop))
            budget = float(account.equity) * RISK_PERCENT / 100.0
            if broker_profit is None or abs(float(broker_profit)) > budget + max(0.01, budget * 0.001):
                stop, loss, reason = None, 0.0, "MT5_order_calc_profit_unavailable_or_over_budget"
            else:
                loss = abs(float(broker_profit))
        if stop is None:
            print(f"ALERT: {position.symbol} ticket {position.ticket}: cannot safely set SL ({reason}); manual action required.")
            continue

        print(
            f"MANUAL POSITION {position.ticket} {position.symbol}: "
            f"proposed SL={stop} estimated loss={loss:.2f} "
            f"({RISK_PERCENT:.2f}% equity cap)."
        )
        if DRY_RUN:
            print("DRY RUN: no MT5 modification sent.")
            continue

        request = {
            "action": mt5.TRADE_ACTION_SLTP,
            "position": int(position.ticket),
            "symbol": position.symbol,
            "sl": stop,
            "tp": float(position.tp) if position.tp else 0.0,
        }
        checked = mt5.order_check(request)
        if checked is None or getattr(checked, "retcode", None) not in (0, mt5.TRADE_RETCODE_DONE):
            print(f"ALERT: order_check rejected SL for ticket {position.ticket}: {checked}")
            continue

        result = mt5.order_send(request)
        if result is None or result.retcode != mt5.TRADE_RETCODE_DONE:
            print(f"ALERT: SL update failed for ticket {position.ticket}: {result}")
            continue

        # Re-read position and verify broker-confirmed protection.
        refreshed = mt5.positions_get(ticket=int(position.ticket))
        if not refreshed or not refreshed[0].sl or abs(float(refreshed[0].sl) - stop) > float(info.point) / 2:
            print(f"CRITICAL ALERT: SL update was not verified for ticket {position.ticket}. Check MT5 immediately.")
        else:
            print(f"PROTECTED: ticket {position.ticket} broker-confirmed SL={refreshed[0].sl}.")


def main():
    if not ENABLED:
        raise SystemExit(
            "Manual SL guardian is DISABLED by default. Set "
            "MANUAL_SL_GUARD_ENABLED=true after reviewing this worker."
        )
    if not (0 < RISK_PERCENT <= 0.5):
        raise SystemExit("MANUAL_SL_GUARD_RISK_PERCENT must be >0 and <=0.5.")
    if not mt5.initialize(path=TERMINAL_PATH, timeout=60000):
        raise SystemExit(f"MT5 initialize failed: {mt5.last_error()}")
    try:
        account = mt5.account_info()
        if account is None or account.server != SERVER or account.trade_mode != mt5.ACCOUNT_TRADE_MODE_DEMO:
            raise SystemExit("Safety lock: not connected to the expected XM demo account.")
        print(f"Manual SL guardian connected: {account.server}; equity={account.equity:.2f}")
        print(f"Risk cap={RISK_PERCENT:.2f}% equity; dry_run={DRY_RUN}; bot/EA positions ignored.")
        while True:
            try:
                inspect_manual_positions()
            except Exception as exc:
                print(f"Guardian cycle failed closed: {type(exc).__name__}: {exc}")
            time.sleep(POLL_SECONDS)
    except KeyboardInterrupt:
        print("Stopping manual SL guardian.")
    finally:
        mt5.shutdown()


if __name__ == "__main__":
    main()
