import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"))


def csv_env(name):
    return [v.strip() for v in os.getenv(name, "").split(",") if v.strip()]


BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMINS = [int(v) for v in csv_env("ADMINS")]
CHANNELS = csv_env("CHANNELS")
SUPPORTS = csv_env("SUPPORTS")
SUPPORT_CONTACT = os.getenv("SUPPORT_CONTACT", "")
BOT_USERNAME = os.getenv("BOT_USERNAME", "")
STORE_NAME = os.getenv("STORE_NAME", "Maze Store")
DB_NAME = os.getenv("DB_NAME", "database.db")
SUPPORT_ADMIN = int(os.getenv("SUPPORT_ADMIN") or 0)
AUTOPOST_CHANNEL = os.getenv("AUTOPOST_CHANNEL", "")
FORWARD_SOURCE = os.getenv("FORWARD_SOURCE", "")
FORWARD_TARGETS = csv_env("FORWARD_TARGETS")
PAYMENT_FA = os.getenv("PAYMENT_FA", "").replace("\\n", "\n")
WALLETS = {
    "usdt_trc20": ("USDT TRC20", os.getenv("WALLET_USDT_TRC20", "")),
    "usdt_bep20": ("USDT BEP20", os.getenv("WALLET_USDT_BEP20", "")),
    "ltc": ("LTC", os.getenv("WALLET_LTC", "")),
    "btc": ("BTC", os.getenv("WALLET_BTC", "")),
    "trx": ("TRX", os.getenv("WALLET_TRX", "")),
}


def validate_config():
    required = ["BOT_TOKEN", "ADMINS", "CHANNELS", "SUPPORTS", "SUPPORT_CONTACT",
                "SUPPORT_ADMIN", "AUTOPOST_CHANNEL", "FORWARD_SOURCE", "FORWARD_TARGETS",
                "PAYMENT_FA", "WALLET_USDT_TRC20", "WALLET_USDT_BEP20", "WALLET_LTC",
                "WALLET_BTC", "WALLET_TRX"]
    missing = [k for k in required if not os.getenv(k, "").strip()]
    if len(CHANNELS) < 2 and "CHANNELS" not in missing:
        missing.append("CHANNELS (at least two)")
    if not SUPPORTS and "SUPPORTS" not in missing:
        missing.append("SUPPORTS")
    if missing:
        raise RuntimeError("Configure private environment variables: " + ", ".join(missing))
