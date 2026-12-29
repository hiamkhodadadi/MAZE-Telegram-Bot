# MAZE Telegram Store Bot

A bilingual (Persian / English) Telegram store bot built with Python, python-telegram-bot and SQLite.

## Features

- PlayStation account and subscription listings
- Orders, discounts, points, reviews and support
- Admin panel and database backups
- Scheduled channel posts and forwarding
- Free account claims

## Setup

1. Install Python 3.10+ and run `python -m pip install -r requirements.txt`.
2. Copy `.env.example` to `.env` locally. Fill in your own bot token, numeric admin IDs, channel and support usernames, and payment details. Use comma-separated values for `ADMINS`, `CHANNELS`, `SUPPORTS` and `FORWARD_TARGETS`. `CHANNELS` needs at least two channel usernames. `PAYMENT_FA` can be a quoted string using `\n` for line breaks. Use correct receiving addresses for each network.
3. Give the bot the necessary Telegram permissions on your channels. Use a separate test bot before production.
4. Run `python main.py`. A new SQLite database is initialized automatically if one is not present.

## Security and privacy

Never commit `.env`, live databases, session files or backups. The public repository contains source code only, with private configuration removed. The original source has been adapted to check admin authorization on privileged callbacks; this is not a full security audit. Payment and channel settings are intentionally blank and must be configured privately. The original Plus and EA purchase modules are included; their standalone conversations were not registered in the supplied `main.py`.

Source and logo are provided for review. No open-source license is specified.
