# Telegram bot setup (Android-friendly)

The Telegram bot is a notification and monitoring interface only. It cannot place, modify, or close trades. Order execution remains disabled.

## Required Codespaces repository secrets

- `TELEGRAM_BOT_TOKEN`: token from @BotFather (never commit or share it).
- `TELEGRAM_OWNER_ID`: your numeric Telegram user ID. Retrieve it by messaging a trusted ID helper such as @userinfobot, then save the number as a Codespaces repository secret.

Optional:
- `TELEGRAM_CHANNEL_ID`: not required if using the one-time channel linking flow below.
- `XM_BOT_API_URL`: backend URL; defaults to http://127.0.0.1:8000 when the bot runs in the same backend process.

## Start the bot

Install backend dependencies and restart the API:

```bash
cd /workspaces/-XM-Trade-Bot
source .venv/bin/activate
pip install -r backend/requirements.txt
uvicorn backend.main:app --host 0.0.0.0 --port 8000 --reload
```

Open the bot in Telegram and tap **Start**. The bot sends a control panel with inline switches. Only the Telegram account matching `TELEGRAM_OWNER_ID` can operate the controls.

## Link a private channel

1. Add the bot to your private channel as an administrator with permission to post.
2. From the channel itself, publish the one-time message `/link`.
3. The bot detects the channel post and sends its control panel into the channel.
4. Delete the one-time `/link` post if desired.

The personal chat and channel control panels share the same saved notification preferences. The bot sends alerts to both destinations.

## Switches

- GOLD alerts
- BTCUSD alerts
- Strategy signals
- Price updates (off by default to avoid excessive messages)
- System and feed connection alerts

The **Refresh status** button fetches current backend status. Telegram polling and monitoring work only while the backend process is running. A Codespace that is stopped cannot deliver alerts; continuous service requires an always-on hosted backend or Windows VPS later.

## Security

Keep the repository private. Never put Telegram tokens, MT5 tokens, or broker passwords in source files. Rotate the BotFather token immediately if it is exposed. The bot does not accept trading commands and all order execution remains disabled.
