import asyncio
from contextlib import closing
import json
import hashlib
import logging
import os
import sqlite3
import time
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from typing import Any

log = logging.getLogger("telegram_bot")
API_BASE = "https://api.telegram.org/bot"
DB_PATH = os.getenv("TELEGRAM_STATE_DB", "telegram_state.sqlite3")
DEFAULTS = {
    "gold": True,
    "btc": True,
    "signals": True,
    "scalping": True,
    "positional": False,
    "prices": False,
    "system": True,
}
_last_snapshot: dict[str, Any] = {}
_last_status_push = 0.0


def _db():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS subscribers (chat_id TEXT PRIMARY KEY, kind TEXT NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS subscriber_preferences (chat_id TEXT NOT NULL, key TEXT NOT NULL, value INTEGER NOT NULL, PRIMARY KEY(chat_id, key))" )
    conn.execute("CREATE TABLE IF NOT EXISTS panels (chat_id TEXT PRIMARY KEY, message_id INTEGER NOT NULL)")
    conn.execute("CREATE TABLE IF NOT EXISTS sent_signal_events (event_key TEXT PRIMARY KEY, sent_at TEXT NOT NULL)")
    conn.commit()
    return conn


def _get_setting(key: str, default: str = "") -> str:
    with closing(_db()) as conn:
        row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row[0] if row else default


def _set_setting(key: str, value: str):
    with closing(_db()) as conn:
        conn.execute("INSERT INTO settings(key,value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", (key, value))
        conn.commit()


def _prefs() -> dict[str, bool]:
    saved = json.loads(_get_setting("preferences", "{}"))
    return {key: bool(saved.get(key, value)) for key, value in DEFAULTS.items()}


def _save_prefs(prefs: dict[str, bool]):
    _set_setting("preferences", json.dumps(prefs))


def _subscriber_prefs(chat_id: str) -> dict[str, bool]:
    with closing(_db()) as conn:
        rows = conn.execute("SELECT key, value FROM subscriber_preferences WHERE chat_id=?", (str(chat_id),)).fetchall()
    saved = {key: bool(value) for key, value in rows}
    return {key: saved.get(key, default) for key, default in DEFAULTS.items()}


def _save_subscriber_pref(chat_id: str, key: str, value: bool):
    if key not in DEFAULTS:
        raise ValueError("Unknown Telegram preference")
    with closing(_db()) as conn:
        conn.execute("INSERT INTO subscriber_preferences(chat_id,key,value) VALUES(?,?,?) ON CONFLICT(chat_id,key) DO UPDATE SET value=excluded.value", (str(chat_id), key, int(bool(value))))
        conn.commit()


def _subscriber_allowed(chat_id: str, category: str, symbol: str | None = None) -> bool:
    prefs = _subscriber_prefs(chat_id)
    if category in DEFAULTS and not prefs.get(category, False):
        return False
    if category in ("scalping", "positional") and not prefs.get("signals", False):
        return False
    symbol = str(symbol or "").upper()
    if symbol in ("GOLD", "XAUUSD") and not prefs["gold"]:
        return False
    if symbol in ("BTC", "BTCUSD") and not prefs["btc"]:
        return False
    return True


def _owner_id() -> str:
    return os.getenv("TELEGRAM_OWNER_ID", "").strip()


def _token() -> str:
    return os.getenv("TELEGRAM_BOT_TOKEN", "").strip()


def _api(method: str, payload: dict | None = None) -> dict:
    data = urllib.parse.urlencode({
        key: json.dumps(value) if isinstance(value, (dict, list, bool)) else str(value)
        for key, value in (payload or {}).items()
    }).encode()
    request = urllib.request.Request(API_BASE + _token() + "/" + method, data=data, method="POST")
    with urllib.request.urlopen(request, timeout=35) as response:
        result = json.loads(response.read().decode("utf-8"))
    if not result.get("ok"):
        raise RuntimeError(f"Telegram API {method} failed")
    return result["result"]


def _keyboard(prefs: dict[str, bool]) -> dict:
    rows = [
        [{"text": f"GOLD signal alerts: {'ON' if prefs['gold'] else 'OFF'}", "callback_data": "toggle:gold"},
         {"text": f"BTCUSD signal alerts: {'ON' if prefs['btc'] else 'OFF'}", "callback_data": "toggle:btc"}],
        [{"text": f"All strategy alerts: {'ON' if prefs['signals'] else 'OFF'}", "callback_data": "toggle:signals"}],
        [{"text": f"Scalping alerts: {'ON' if prefs['scalping'] else 'OFF'}", "callback_data": "toggle:scalping"},
         {"text": f"Positional alerts: {'ON' if prefs['positional'] else 'OFF'}", "callback_data": "toggle:positional"}],
        [{"text": f"5-min status updates: {'ON' if prefs['prices'] else 'OFF'}", "callback_data": "toggle:prices"}],
        [{"text": f"System/feed alerts: {'ON' if prefs['system'] else 'OFF'}", "callback_data": "toggle:system"}],
        [{"text": "Refresh status", "callback_data": "status"}],
    ]
    return {"inline_keyboard": rows}


def _panel_text() -> str:
    return (
        "XM TRADE BOT • DEMO MONITOR\n"
        "Use the switches below to control notifications.\n"
        "GOLD/BTCUSD switches filter strategy signals; 5-minute updates are combined market summaries.\n"
        "Order execution is permanently disabled in this monitor."
    )


def _send_panel(chat_id: str):
    panel_prefs = _prefs() if chat_id == _owner_id() else _subscriber_prefs(chat_id)
    result = _api("sendMessage", {"chat_id": chat_id, "text": _panel_text(), "reply_markup": _keyboard(panel_prefs)})
    with closing(_db()) as conn:
        conn.execute("INSERT INTO panels(chat_id,message_id) VALUES(?,?) ON CONFLICT(chat_id) DO UPDATE SET message_id=excluded.message_id", (chat_id, result["message_id"]))
        conn.commit()


def _refresh_panel(chat_id: str, message_id: int):
    try:
        panel_prefs = _prefs() if chat_id == _owner_id() else _subscriber_prefs(chat_id)
        _api("editMessageReplyMarkup", {"chat_id": chat_id, "message_id": message_id, "reply_markup": _keyboard(panel_prefs)})
    except Exception:
        log.exception("Could not refresh a Telegram subscriber panel")


def _send_message(chat_id: str, text: str):
    _api("sendMessage", {"chat_id": chat_id, "text": text, "disable_web_page_preview": True})


def _signal_badge(signal: dict) -> str:
    status = str(signal.get("status", "NO_TRADE")).upper()
    direction = str(signal.get("direction", "")).upper()
    if direction == "BUY" or status == "BUY":
        return "🟢 ↗️ BUY"
    if direction == "SELL" or status == "SELL":
        return "🔴 ↙️ SELL"
    return "🟡 ⏸ WAIT • NO TRADE"


def _broadcast(text: str, category: str, symbol: str | None = None) -> bool:
    # Owner-level settings remain global master switches; subscriber preferences only narrow delivery.
    global_prefs = _prefs()
    if category in DEFAULTS and not global_prefs.get(category, False):
        return False
    if category in ("scalping", "positional") and not global_prefs.get("signals", False):
        return False
    normalized_symbol = str(symbol or "").upper()
    if normalized_symbol in ("GOLD", "XAUUSD") and not global_prefs.get("gold", False):
        return False
    if normalized_symbol in ("BTC", "BTCUSD") and not global_prefs.get("btc", False):
        return False
    with closing(_db()) as conn:
        chats = conn.execute("SELECT chat_id FROM subscribers").fetchall()
    targets = {str(row[0]) for row in chats if _subscriber_allowed(str(row[0]), category, symbol)}
    channel_id = os.getenv("TELEGRAM_CHANNEL_ID", "").strip() or _get_setting("channel_id")
    # Channels have no per-member preferences; owner-level switches govern them.
    if channel_id:
        targets.add(channel_id)
    if not targets:
        return False
    delivered = 0
    for chat_id in targets:
        try:
            _send_message(chat_id, text)
            delivered += 1
        except Exception:
            log.exception("Telegram notification delivery failed")
    return delivered == len(targets)


def _signal_alert_text(signal: dict) -> str:
    mode = str(signal.get("mode") or signal.get("strategy_type") or "").upper()
    if mode not in ("SCALPING", "POSITIONAL"):
        raise ValueError("Signal must declare an explicit SCALPING or POSITIONAL mode")
    fib = signal.get("fibonacci") or {}
    targets = signal.get("take_profits") or []
    ratios = signal.get("risk_reward") or []
    lines = [f"XM TRADE SIGNAL • {mode}", f"{_signal_badge(signal)}  {signal.get('symbol', '—')}",
        f"Timeframe: {signal.get('timeframe') or ('M15 / H1' if mode == 'SCALPING' else 'H4 / D1')}",
        f"Entry: {signal.get('entry') if signal.get('entry') is not None else '—'}",
        f"Stop Loss: {signal.get('stop_loss') if signal.get('stop_loss') is not None else '—'}"]
    entry_zone = fib.get("entry_zone") or {}
    if entry_zone.get("low") is not None and entry_zone.get("high") is not None:
        lines.insert(4, f"Entry Zone: {entry_zone['low']} – {entry_zone['high']}")
    for i, target in enumerate(targets[:3]):
        rr = ratios[i] if i < len(ratios) else "—"
        lines.append(f"TP{i+1}: {target} | RR 1:{rr}")
    fib_levels = fib.get("retracements") or {}
    if fib_levels: lines.append("Fibonacci: " + " | ".join(f"{float(k)*100:g}% {v}" for k,v in fib_levels.items()))
    lines.extend([f"Confirmation: {signal.get('reason', '—')}", f"Status: {signal.get('status', '—')}", "Informational demo signal only • No broker order placed."])
    chart = os.getenv("XM_DASHBOARD_URL", "").strip()
    if chart: lines.append("Chart: " + chart)
    return "\n".join(lines)


def _telegram_signal_ready(signal: dict, market: dict | None, health: dict) -> bool:
    """Fail-closed gate: only fresh, fully specified, retest-confirmed setups may be broadcast."""
    mode = str(signal.get("mode") or signal.get("strategy_type") or "").upper()
    direction = str(signal.get("direction") or "").upper()
    status = str(signal.get("status") or "").upper()
    targets = signal.get("take_profits") or []
    ratios = signal.get("risk_reward") or []
    try:
        best_rr = max(float(value) for value in ratios)
        numeric_plan = (
            float(signal.get("entry")) > 0
            and float(signal.get("stop_loss")) > 0
            and len(targets) > 0
            and all(float(value) > 0 for value in targets)
        )
    except (TypeError, ValueError):
        return False
    return all((
        status in {"CONFIRMED_BUY_SETUP", "CONFIRMED_SELL_SETUP", "CONFIRMED"},
        direction in {"BUY", "SELL"},
        mode in {"SCALPING", "POSITIONAL"},
        health.get("mt5_connected") is True,
        isinstance(market, dict) and market.get("status") == "connected",
        signal.get("telegram_eligible") is True,
        signal.get("retest_confirmed") is True,
        signal.get("retest_reaction_confirmed") is True,
        numeric_plan,
        best_rr >= 1.5,
    ))


def _signal_event_key(signal: dict) -> str:
    fingerprint_data = {
        "symbol": signal.get("symbol"),
        "timeframe": signal.get("timeframe"),
        "mode": signal.get("mode") or signal.get("strategy_type"),
        "direction": signal.get("direction"),
        "entry": signal.get("entry"),
        "stop_loss": signal.get("stop_loss"),
        "take_profits": signal.get("take_profits"),
    }
    return hashlib.sha256(json.dumps(fingerprint_data, sort_keys=True).encode()).hexdigest()


def _backend_headers() -> dict[str, str]:
    token = os.getenv("WEB_API_TOKEN", "").strip()
    if not token:
        raise RuntimeError("WEB_API_TOKEN is required for protected market-data endpoints")
    return {"X-Web-Api-Token": token}


def _status_text() -> str:
    import requests
    base = os.getenv("XM_BOT_API_URL", "http://127.0.0.1:8000").rstrip("/")
    headers = _backend_headers()
    health = requests.get(base + "/health", timeout=8).json()
    markets = requests.get(base + "/api/markets", headers=headers, timeout=8).json()
    signals = requests.get(base + "/api/signals", headers=headers, timeout=8).json().get("signals", [])
    lines = [
        "XM TRADE BOT STATUS",
        f"Backend: {health.get('status', 'unknown')}",
        f"MT5 demo feed: {'CONNECTED' if health.get('mt5_connected') else 'DISCONNECTED'}",
    ]
    for market in markets:
        lines.append(f"{market['symbol']}: {market['status'].upper()} | Bid {market.get('bid') or '—'} | Ask {market.get('ask') or '—'}")
    for signal in signals:
        lines.append(f"{_signal_badge(signal)}  {signal['symbol']}")
        lines.append(f"   H1 trend: {signal.get('h1_trend')}  •  M15: {signal.get('m15_confirmation')}")
    lines.append("🔒 Order execution: DISABLED")
    return "\n".join(lines)


def _handle_update(update: dict):
    owner = _owner_id()
    message = update.get("message") or update.get("channel_post")
    if message:
        chat = message.get("chat", {})
        text = (message.get("text") or "").strip()
        chat_id = str(chat.get("id", ""))
        if message.get("from", {}).get("id") is not None:
            sender_id = str(message["from"]["id"])
            if chat.get("type") == "private" and sender_id == chat_id:
                if text.startswith("/start") or text.startswith("/panel"):
                    with closing(_db()) as conn:
                        conn.execute("INSERT OR IGNORE INTO subscribers(chat_id,kind) VALUES(?,?)", (chat_id, "personal"))
                        conn.commit()
                    _send_panel(chat_id)
                elif text.startswith("/stop"):
                    with closing(_db()) as conn:
                        conn.execute("DELETE FROM subscribers WHERE chat_id=?", (chat_id,))
                        conn.commit()
                    _send_message(chat_id, "You are unsubscribed from XM Trade Bot notifications. Send /start to subscribe again.")
        if update.get("channel_post") and text.startswith("/link") and chat.get("type") == "channel":
            _set_setting("channel_id", chat_id)
            _send_message(chat_id, "Telegram channel linked. Owner global switches control channel notifications.")
            log.info("Private Telegram channel linked")
    callback = update.get("callback_query")
    if callback:
        sender_id = str(callback.get("from", {}).get("id", ""))
        callback_id = callback.get("id")
        message = callback.get("message", {})
        chat_id = str(message.get("chat", {}).get("id", ""))
        chat = message.get("chat", {})
        data = callback.get("data", "")
        if chat.get("type") != "private" or sender_id != chat_id:
            _api("answerCallbackQuery", {"callback_query_id": callback_id, "text": "Use your private bot chat to change preferences"})
            return
        if data.startswith("toggle:"):
            key = data.split(":", 1)[1]
            if key in DEFAULTS:
                if owner and sender_id == owner:
                    prefs = _prefs()
                    prefs[key] = not prefs[key]
                    _save_prefs(prefs)
                    response = "GLOBAL "
                else:
                    prefs = _subscriber_prefs(chat_id)
                    prefs[key] = not prefs[key]
                    _save_subscriber_pref(chat_id, key, prefs[key])
                    response = "Your "
                _refresh_panel(chat_id, message.get("message_id"))
                result_text = "{}{} {}".format(response, key.upper(), "ON" if prefs[key] else "OFF")
                _api("answerCallbackQuery", {"callback_query_id": callback_id, "text": result_text})
        elif data == "status":
            try:
                _send_message(chat_id, _status_text())
            except Exception:
                _send_message(chat_id, "Status unavailable. Check that the backend is running.")
            _api("answerCallbackQuery", {"callback_query_id": callback_id, "text": "Status refreshed"})


async def _poll_loop():
    offset = 0
    while True:
        try:
            updates = await asyncio.to_thread(_api, "getUpdates", {
                "offset": offset, "timeout": 25,
                "allowed_updates": ["message", "channel_post", "callback_query"],
            })
            for update in updates:
                offset = max(offset, update["update_id"] + 1)
                try:
                    await asyncio.to_thread(_handle_update, update)
                except Exception:
                    log.exception("Telegram update handling failed")
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Telegram polling failed; retrying")
            await asyncio.sleep(5)


async def _monitor_loop():
    global _last_snapshot
    import requests
    base = os.getenv("XM_BOT_API_URL", "http://127.0.0.1:8000").rstrip("/")
    while True:
        try:
            headers = _backend_headers()
            health = await asyncio.to_thread(lambda: requests.get(base + "/health", timeout=8).json())
            markets = await asyncio.to_thread(lambda: requests.get(base + "/api/markets", headers=headers, timeout=8).json())
            signals = await asyncio.to_thread(lambda: requests.get(base + "/api/signals", headers=headers, timeout=8).json().get("signals", []))
            current_feed_state = "connected" if health.get("mt5_connected") is True else "disconnected"
            previous_feed_state = _get_setting("central_feed_state")
            if current_feed_state != previous_feed_state:
                if current_feed_state == "connected" or previous_feed_state == "connected":
                    notification = (
                        "Signals Service has been successfully connected."
                        if current_feed_state == "connected"
                        else "Signals Service has been paused. The central MT5 bridge is disconnected or its market data is stale. New signals are temporarily paused."
                    )
                    _broadcast(notification, "system")
                _set_setting("central_feed_state", current_feed_state)

            if _last_snapshot:
                market_by_symbol = {item.get("symbol"): item for item in markets}
                for signal in signals:
                    mode = str(signal.get("mode") or signal.get("strategy_type") or "").upper()
                    category = mode.lower()
                    market = market_by_symbol.get(signal.get("symbol"))
                    if not _telegram_signal_ready(signal, market, health):
                        continue
                    event_key = _signal_event_key(signal)
                    with closing(_db()) as conn:
                        already_sent = conn.execute("SELECT 1 FROM sent_signal_events WHERE event_key=?", (event_key,)).fetchone()
                    if not already_sent:
                        try:
                            delivered = _broadcast(_signal_alert_text(signal), category, signal.get("symbol"))
                            if delivered:
                                with closing(_db()) as conn:
                                    conn.execute("INSERT OR IGNORE INTO sent_signal_events(event_key, sent_at) VALUES(?, ?)", (event_key, datetime.now(timezone.utc).isoformat()))
                                    conn.commit()
                        except Exception:
                            log.exception("Could not prepare or deliver signal alert")
            # Send a complete market/strategy heartbeat immediately, then every five minutes.
            # This also reports DISCONNECTED and NO_TRADE states; it never places orders.
            global _last_status_push
            if _prefs().get("prices") and time.monotonic() - _last_status_push >= 300:
                lines = [
                    "XM TRADE BOT • 5-MINUTE MARKET UPDATE",
                    f"MT5 demo feed: {'CONNECTED' if health.get('mt5_connected') else 'DISCONNECTED'}",
                ]
                for market in markets:
                    lines.append(
                        f"{market['symbol']}: {market.get('status', 'unknown').upper()} | "
                        f"Bid {market.get('bid') if market.get('bid') is not None else '—'} | "
                        f"Ask {market.get('ask') if market.get('ask') is not None else '—'}"
                    )
                for signal in signals:
                    lines.append(
                        f"{_signal_badge(signal)}  {signal['symbol']}\n"
                        f"   H1 trend: {signal.get('h1_trend')}  •  M15: {signal.get('m15_confirmation')}"
                    )
                lines.append("🔒 Order execution: DISABLED")
                _broadcast("\n".join(lines), "prices")
                _last_status_push = time.monotonic()
            _last_snapshot = {
                "mt5_connected": health.get("mt5_connected"),
                "signals": {f"{item.get('symbol')}:{item.get('timeframe')}": item for item in signals},
                "markets": {item["symbol"]: item for item in markets},
            }
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Telegram market monitor failed")
        await asyncio.sleep(15)


def start_telegram_tasks(app):
    if not _token():
        log.warning("TELEGRAM_BOT_TOKEN is not configured; Telegram bot is disabled")
        return
    if not _owner_id():
        log.warning("TELEGRAM_OWNER_ID is missing; Telegram bot is disabled until owner is configured")
        return
    app.state.telegram_tasks = [
        asyncio.create_task(_poll_loop(), name="telegram-poll"),
        asyncio.create_task(_monitor_loop(), name="telegram-monitor"),
    ]


async def stop_telegram_tasks(app):
    tasks = getattr(app.state, "telegram_tasks", [])
    for task in tasks:
        task.cancel()
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)
