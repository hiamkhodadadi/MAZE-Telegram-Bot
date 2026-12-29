from telegram import Update
from telegram.ext import ContextTypes, MessageHandler, filters
from config import FORWARD_SOURCE, FORWARD_TARGETS
from database import get_connection
from datetime import datetime, timezone, timedelta
import asyncio

# بازه‌ی ساعتی تکرار (به وقت تهران)
START_HOUR = 9
END_HOUR = 20
TRIGGER_MINUTE = 0     # هر ساعت در دقیقه‌ی 0
GAP_SECONDS = 30       # فاصله‌ی بین فورواردها

TEHRAN_TZ = timezone(timedelta(hours=3, minutes=30))


def _norm(username):
    return username.lstrip("@").lower() if username else ""


def today_str():
    return datetime.now(TEHRAN_TZ).strftime("%Y-%m-%d")


# ---------------- دریافت پست جدید کانال مبدأ ----------------

async def forward_channel_post(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """پست جدید کانال مبدأ: فوری فوروارد می‌شود و در لیست امروز ثبت می‌شود."""
    post = update.channel_post
    if post is None:
        return
    if _norm(post.chat.username) != _norm(FORWARD_SOURCE):
        return

    source_mid = post.message_id
    source_chat_id = post.chat.id

    # ثبت در لیست پست‌های امروز
    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO source_posts (source_message_id, post_date, created_at) VALUES (?, ?, ?)",
        (source_mid, today_str(), datetime.now(TEHRAN_TZ).strftime("%Y-%m-%d %H:%M:%S"))
    )
    conn.commit()
    conn.close()

    # فوروارد فوری به مقصدها + ثبت message_id فوروارد
    await _forward_one(context, source_chat_id, source_mid)


async def _forward_one(context, source_chat_id, source_mid):
    """یک پست را به همه‌ی مقصدها فوروارد می‌کند و message_idها را ثبت می‌کند."""
    conn = get_connection()
    cur = conn.cursor()
    for target in FORWARD_TARGETS:
        try:
            sent = await context.bot.forward_message(
                chat_id=target,
                from_chat_id=source_chat_id,
                message_id=source_mid
            )
            cur.execute(
                "INSERT INTO forwarded_messages (target_chat, message_id, created_at) VALUES (?, ?, ?)",
                (target, sent.message_id, datetime.now(TEHRAN_TZ).strftime("%Y-%m-%d %H:%M:%S"))
            )
        except Exception as e:
            print(f"Forward error to {target}: {e}")
    conn.commit()
    conn.close()


# ---------------- Job ساعتی: پاک‌کردن قبلی‌ها + فوروارد دوباره ----------------

_last_run_key = {"value": None}


async def hourly_forward_job(context: ContextTypes.DEFAULT_TYPE):
    """هر ساعت (۹ تا ۲۰): فورواردهای قبلی را پاک می‌کند و پست‌های امروز را دوباره فوروارد می‌کند."""
    now = datetime.now(TEHRAN_TZ)

    if now.minute != TRIGGER_MINUTE:
        return
    if not (START_HOUR <= now.hour <= END_HOUR):
        return

    run_key = now.strftime("%Y-%m-%d %H:%M")
    if _last_run_key["value"] == run_key:
        return
    _last_run_key["value"] = run_key

    # ۱) پاک‌کردن همه‌ی فورواردهای قبلی از کانال‌های مقصد
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, target_chat, message_id FROM forwarded_messages")
    old = cur.fetchall()
    for row_id, target_chat, mid in old:
        try:
            await context.bot.delete_message(chat_id=target_chat, message_id=mid)
        except Exception as e:
            print(f"Delete error {target_chat}/{mid}: {e}")
        cur.execute("DELETE FROM forwarded_messages WHERE id = ?", (row_id,))
    conn.commit()

    # ۲) پست‌های امروز را بگیر
    cur.execute("SELECT source_message_id FROM source_posts WHERE post_date = ? ORDER BY id ASC", (today_str(),))
    posts = cur.fetchall()
    conn.close()

    if not posts:
        return

    # آیدی عددی کانال مبدأ را لازم داریم؛ از روی یوزرنیم می‌گیریم
    try:
        src_chat = await context.bot.get_chat(FORWARD_SOURCE)
        source_chat_id = src_chat.id
    except Exception as e:
        print(f"Cannot resolve source channel: {e}")
        return

    # ۳) دوباره فوروارد کن (با فاصله)
    for (source_mid,) in posts:
        await _forward_one(context, source_chat_id, source_mid)
        await asyncio.sleep(GAP_SECONDS)


async def cleanup_old_posts_job(context: ContextTypes.DEFAULT_TYPE):
    """هر روز: پست‌های روزهای قبل را از لیست پاک می‌کند (نیمه‌شب تهران)."""
    now = datetime.now(TEHRAN_TZ)
    if now.hour != 0 or now.minute != 5:
        return
    key = now.strftime("%Y-%m-%d")
    if _last_run_key.get("cleanup") == key:
        return
    _last_run_key["cleanup"] = key

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM source_posts WHERE post_date != ?", (today_str(),))
    conn.commit()
    conn.close()


def register_forwarder_jobs(application):
    jq = application.job_queue
    if jq is None:
        print("⚠️ Job queue در دسترس نیست! نصب: pip install \"python-telegram-bot[job-queue]\"")
        return
    jq.run_repeating(hourly_forward_job, interval=60, first=15)
    jq.run_repeating(cleanup_old_posts_job, interval=60, first=20)
    print("✅ Forwarder jobs registered")


def get_forwarder_handler():
    return MessageHandler(filters.UpdateType.CHANNEL_POST, forward_channel_post)