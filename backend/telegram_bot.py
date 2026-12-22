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
        [{"text": f"GOLD alerts: {'ON' if prefs['gold'] else 'OFF'}", "callback_data": "toggle:gold"},
         {"text": f"BTCUSD alerts: {'ON' if prefs['btc'] else 'OFF'}", "callback_data": "toggle:btc"}],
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
        "GOLD/BTCUSD data requires your XM MT5 desktop bridge.\n"
        "Order execution is permanently disabled in this monitor."
    )


def _send_panel(chat_id: str):
    result = _api("sendMessage", {"chat_id": chat_id, "text": _panel_text(), "reply_markup": _keyboard(_prefs())})
    with closing(_db()) as conn:
        conn.execute("INSERT INTO panels(chat_id,message_id) VALUES(?,?) ON CONFLICT(chat_id) DO UPDATE SET message_id=excluded.message_id", (chat_id, result["message_id"]))
        conn.commit()


def _refresh_all_panels(prefs: dict[str, bool]):
    with closing(_db()) as conn:
        panels = conn.execute("SELECT chat_id,message_id FROM panels").fetchall()
    for panel_chat_id, message_id in panels:
        try:
            _api("editMessageReplyMarkup", {"chat_id": panel_chat_id, "message_id": message_id, "reply_markup": _keyboard(prefs)})
        except Exception:
            log.exception("Could not refresh a Telegram control panel")


def _send_message(chat_id: str, text: str):
    _api("sendMessage", {"chat_id": chat_id, "text": text, "disable_web_page_preview": True})


def send_guardian_alert(
    status: str,
    equity: float,
    floating_loss: float,
    threshold: float,
    remaining: float,
    limit_percent: float = 5.0,
) -> bool:
    """Send private account-risk alerts to the configured owner, never to subscribers/channels."""
    if status not in ("breached", "recovered"):
        raise ValueError("Guardian alert status must be breached or recovered")
    owner = _owner_id()
    if not owner or not _token():
        raise RuntimeError("Telegram owner and bot token must be configured on the backend")

    if status == "breached":
        heading = "🚨 XM MT5 PORTFOLIO FLOATING-LOSS LIMIT REACHED"
        detail = "The aggregate floating loss has reached or exceeded the configured threshold."
    else:
        heading = "✅ XM MT5 PORTFOLIO FLOATING-LOSS RECOVERY"
        detail = "The aggregate floating loss is back below the configured threshold."

    message = "\n".join([
        heading,
        detail,
        f"Account equity: {equity:.2f}",
        f"Aggregate floating loss: {floating_loss:.2f}",
        f"Alert threshold: {threshold:.2f} ({limit_percent:.2f}% of equity)",
        f"Remaining allowance: {remaining:.2f}",
        "Alert only — no positions were closed or modified.",
    ])
    # Account equity and floating P/L are private: send only to TELEGRAM_OWNER_ID.
    _send_message(owner, message)
    return True


def _signal_badge(signal: dict) -> str:
    status = str(signal.get("status", "NO_TRADE")).upper()
    direction = str(signal.get("direction", "")).upper()
    if direction == "BUY" or status == "BUY":
        return "🟢 ↗️ BUY"
    if direction == "SELL" or status == "SELL":
        return "🔴 ↙️ SELL"
    return "🟡 ⏸ WAIT • NO TRADE"


def _broadcast(text: str, category: str) -> bool:
    prefs = _prefs()
    if category in ("gold", "btc", "signals", "scalping", "positional", "prices", "system") and not prefs.get(category, False):
        return False
    if category in ("scalping", "positional") and not prefs.get("signals", False):
        return False
    with closing(_db()) as conn:
        chats = conn.execute("SELECT chat_id FROM subscribers").fetchall()
    channel_id = os.getenv("TELEGRAM_CHANNEL_ID", "").strip() or _get_setting("channel_id")
    targets = {row[0] for row in chats}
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
    for i, target in enumerate(targets[:3]):
        rr = ratios[i] if i < len(ratios) else "—"
        lines.append(f"TP{i+1}: {target} | RR 1:{rr}")
    fib_levels = fib.get("retracements") or {}
    if fib_levels: lines.append("Fibonacci: " + " | ".join(f"{float(k)*100:g}% {v}" for k,v in fib_levels.items()))
    lines.extend([f"Confirmation: {signal.get('reason', '—')}", f"Status: {signal.get('status', '—')}", "Informational demo signal only • No broker order placed."])
    chart = os.getenv("XM_DASHBOARD_URL", "").strip()
    if chart: lines.append("Chart: " + chart)
    return "\n".join(lines)

def _signal_key(signal: dict) -> str:
    return f"{signal.get('symbol', '')}:{signal.get('timeframe', '')}"


def _status_text() -> str:
    snapshot = _last_snapshot
    if not snapshot:
        return "XM TRADE BOT STATUS\\nMonitor is starting; no snapshot received yet."

    lines = [
        "XM TRADE BOT STATUS",
        f"Backend: {snapshot.get('backend_status', 'ok')}",
        f"MT5 demo feed: {'CONNECTED' if snapshot.get('mt5_connected') else 'DISCONNECTED'}",
    ]

    for market in snapshot.get("markets", {}).values():
        lines.append(
            f"{market.get('symbol', '—')}: {str(market.get('status', 'unknown')).upper()} | "
            f"Bid {market.get('bid') if market.get('bid') is not None else '—'} | "
            f"Ask {market.get('ask') if market.get('ask') is not None else '—'}"
        )

    for signal in snapshot.get("signals", {}).values():
        lines.append(
            f"{_signal_badge(signal)}  {signal.get('symbol', '—')} "
            f"• {signal.get('timeframe', '—')} • {signal.get('mode', '—')}"
        )
        lines.append(
            f"   Trend: {signal.get('trend', 'UNKNOWN')} | "
            f"Status: {signal.get('status', '—')}"
        )

    lines.append("🔒 Order execution: DISABLED")
    return "\\n".join(lines)


def _handle_update(update: dict):
    owner = _owner_id()
    message = update.get("message") or update.get("channel_post")
    if message:
        chat = message.get("chat", {})
        text = (message.get("text") or "").strip()
        chat_id = str(chat.get("id", ""))
        if message.get("from", {}).get("id") is not None:
            sender_id = str(message["from"]["id"])
            if owner and sender_id == owner and chat.get("type") == "private":
                with closing(_db()) as conn:
                    conn.execute("INSERT OR IGNORE INTO subscribers(chat_id,kind) VALUES(?,?)", (chat_id, "personal"))
                    conn.commit()
                if text.startswith("/start"):
                    _send_panel(chat_id)
                elif text.startswith("/panel"):
                    _send_panel(chat_id)
        if update.get("channel_post") and text.startswith("/link") and chat.get("type") == "channel":
            _set_setting("channel_id", chat_id)
            _send_panel(chat_id)
            log.info("Private Telegram channel linked")
    callback = update.get("callback_query")
    if callback:
        sender_id = str(callback.get("from", {}).get("id", ""))
        callback_id = callback.get("id")
        message = callback.get("message", {})
        chat_id = str(message.get("chat", {}).get("id", ""))
        data = callback.get("data", "")
        if not owner or sender_id != owner:
            _api("answerCallbackQuery", {"callback_query_id": callback_id, "text": "Not authorised"})
            return
        if data.startswith("toggle:"):
            key = data.split(":", 1)[1]
            if key in DEFAULTS:
                prefs = _prefs()
                prefs[key] = not prefs[key]
                _save_prefs(prefs)
                _refresh_all_panels(prefs)
                _api("answerCallbackQuery", {"callback_query_id": callback_id, "text": f"{key.upper()} {'ON' if prefs[key] else 'OFF'}"})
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


async def _monitor_loop(snapshot_provider):
    global _last_snapshot, _last_status_push

    while True:
        try:
            snapshot = snapshot_provider()
            health = snapshot.get("health", {})
            markets = snapshot.get("markets", [])
            signals = snapshot.get("signals", [])

            if _last_snapshot:
                if health.get("mt5_connected") != _last_snapshot.get("mt5_connected"):
                    state = "connected" if health.get("mt5_connected") else "disconnected"
                    _broadcast(f"XM MT5 demo feed {state.upper()}.", "system")

                previous = _last_snapshot.get("signals", {})
                confirmed = {
                    "CONFIRMED_BUY_SETUP",
                    "CONFIRMED_SELL_SETUP",
                    "CONFIRMED",
                }

                for signal in signals:
                    key = _signal_key(signal)
                    old = previous.get(key)
                    mode = str(
                        signal.get("mode") or signal.get("strategy_type") or ""
                    ).upper()

                    if (
                        signal.get("status") in confirmed
                        and signal.get("status") != (old or {}).get("status")
                        and mode in ("SCALPING", "POSITIONAL")
                    ):
                        symbol = str(signal.get("symbol", "")).upper()
                        prefs = _prefs()

                        # Respect symbol-specific notification switches.
                        if symbol == "GOLD" and not prefs.get("gold", False):
                            continue
                        if symbol == "BTCUSD" and not prefs.get("btc", False):
                            continue

                        fingerprint_data = {
                            "symbol": symbol,
                            "timeframe": signal.get("timeframe"),
                            "mode": mode,
                            "status": signal.get("status"),
                            "direction": signal.get("direction"),
                            "entry": signal.get("entry"),
                            "stop_loss": signal.get("stop_loss"),
                            "take_profits": signal.get("take_profits"),
                        }
                        event_key = hashlib.sha256(
                            json.dumps(fingerprint_data, sort_keys=True).encode()
                        ).hexdigest()

                        with closing(_db()) as conn:
                            already_sent = conn.execute(
                                "SELECT 1 FROM sent_signal_events WHERE event_key=?",
                                (event_key,),
                            ).fetchone()

                        if not already_sent:
                            try:
                                delivered = _broadcast(
                                    _signal_alert_text(signal),
                                    mode.lower(),
                                )
                                if delivered:
                                    with closing(_db()) as conn:
                                        conn.execute(
                                            "INSERT OR IGNORE INTO sent_signal_events(event_key, sent_at) VALUES(?, ?)",
                                            (
                                                event_key,
                                                datetime.now(timezone.utc).isoformat(),
                                            ),
                                        )
                                        conn.commit()
                            except Exception:
                                log.exception(
                                    "Could not prepare or deliver signal alert"
                                )

            # Five-minute market and strategy heartbeat.
            if (
                _prefs().get("prices")
                and time.monotonic() - _last_status_push >= 300
            ):
                lines = [
                    "XM TRADE BOT • 5-MINUTE MARKET UPDATE",
                    f"MT5 demo feed: {'CONNECTED' if health.get('mt5_connected') else 'DISCONNECTED'}",
                ]
                for market in markets:
                    lines.append(
                        f"{market.get('symbol', '—')}: "
                        f"{str(market.get('status', 'unknown')).upper()} | "
                        f"Bid {market.get('bid') if market.get('bid') is not None else '—'} | "
                        f"Ask {market.get('ask') if market.get('ask') is not None else '—'}"
                    )
                for signal in signals:
                    lines.append(
                        f"{_signal_badge(signal)}  {signal.get('symbol', '—')} "
                        f"• {signal.get('timeframe', '—')} • {signal.get('mode', '—')}\n"
                        f"   Trend: {signal.get('trend', 'UNKNOWN')} | "
                        f"Status: {signal.get('status', '—')}"
                    )
                lines.append("🔒 Order execution: DISABLED")
                _broadcast("\\n".join(lines), "prices")
                _last_status_push = time.monotonic()

            _last_snapshot = {
                "backend_status": health.get("status", "ok"),
                "mt5_connected": health.get("mt5_connected"),
                "signals": {
                    _signal_key(item): item for item in signals
                },
                "markets": {
                    item["symbol"]: item for item in markets
                },
            }

        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("Telegram market monitor failed")

        await asyncio.sleep(15)


def start_telegram_tasks(app, snapshot_provider):
    if not _token():
        log.warning("TELEGRAM_BOT_TOKEN is not configured; Telegram bot is disabled")
        return
    if not _owner_id():
        log.warning("TELEGRAM_OWNER_ID is missing; Telegram bot is disabled until owner is configured")
        return
    app.state.telegram_tasks = [
        asyncio.create_task(_poll_loop(), name="telegram-poll"),
        asyncio.create_task(
            _monitor_loop(snapshot_provider),
            name="telegram-monitor",
        ),
    ]


async def stop_telegram_tasks(app):
    tasks = getattr(app.state, "telegram_tasks", [])
    for task in tasks:
        task.cancel()
    if tasks:
        await asyncio.gather(*tasks, return_exceptions=True)
