from security import admin_only

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from config import AUTOPOST_CHANNEL
from database import get_connection
from datetime import datetime, timezone, timedelta

# تنظیمات زمان‌بندی (به وقت تهران)
START_HOUR = 9        # از ساعت ۹ صبح
END_HOUR = 20         # تا ساعت ۸ شب (۲۰)
TRIGGER_MINUTE = 40   # در دقیقه‌ی ۴۰ هر ساعت
GAP_SECONDS = 30      # فاصله‌ی بین پست‌ها

# منطقه‌ی زمانی تهران: UTC + ۳:۳۰
TEHRAN_TZ = timezone(timedelta(hours=3, minutes=30))

# مرحله‌ی افزودن پست
ADD_POST_TEXT = 500


# ---------------- توابع دیتابیس ----------------

def get_posts():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, content FROM autoposts ORDER BY id ASC")
    rows = cur.fetchall()
    conn.close()
    return rows


def is_enabled():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT enabled FROM autopost_settings WHERE id = 1")
    row = cur.fetchone()
    conn.close()
    return bool(row[0]) if row else False


def set_enabled(value):
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE autopost_settings SET enabled = ? WHERE id = 1", (1 if value else 0,))
    conn.commit()
    conn.close()


# ---------------- پنل ادمین ----------------

@admin_only
async def autopost_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    posts = get_posts()
    enabled = is_enabled()
    status = "🟢 روشن" if enabled else "🔴 خاموش"

    text = (
        "📢 پست خودکار کانال\n"
        "━━━━━━━━━━━━━━\n"
        f"کانال: {AUTOPOST_CHANNEL}\n"
        f"وضعیت: {status}\n"
        f"تعداد پست‌ها: {len(posts)}\n"
        f"⏰ هر ساعت از {START_HOUR} تا {END_HOUR} (دقیقه {TRIGGER_MINUTE}) — فاصله {GAP_SECONDS} ثانیه\n"
        "━━━━━━━━━━━━━━\n\n"
    )
    if posts:
        text += "پست‌های ثبت‌شده:\n"
        for i, (pid, content) in enumerate(posts, start=1):
            preview = content[:40].replace("\n", " ") + ("..." if len(content) > 40 else "")
            text += f"{i}. {preview}\n"

    toggle_label = "🔴 خاموش کردن" if enabled else "🟢 روشن کردن"
    keyboard = [
        [InlineKeyboardButton("➕ افزودن پست", callback_data="autopost_add")],
        [InlineKeyboardButton("🗑 حذف پست‌ها", callback_data="autopost_del_list")],
        [InlineKeyboardButton(toggle_label, callback_data="autopost_toggle")],
        [InlineKeyboardButton("📤 ارسال فوری (تست)", callback_data="autopost_now")],
        [InlineKeyboardButton("🔙 بازگشت", callback_data="back_admin")],
    ]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))


@admin_only
async def autopost_toggle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    set_enabled(not is_enabled())
    await autopost_menu(update, context)


@admin_only
async def autopost_add_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    cancel_kb = InlineKeyboardMarkup([[InlineKeyboardButton("❌ لغو", callback_data="autopost_cancel")]])
    await query.edit_message_text(
        "📝 متن پست را بفرستید (هر پیام = یک پست):",
        reply_markup=cancel_kb
    )
    return ADD_POST_TEXT


@admin_only
async def autopost_add_save(update: Update, context: ContextTypes.DEFAULT_TYPE):
    content = update.message.text
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("INSERT INTO autoposts (content, created_at) VALUES (?, ?)",
                (content, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    conn.commit()
    conn.close()

    total = len(get_posts())
    keyboard = [
        [InlineKeyboardButton("➕ افزودن پست دیگر", callback_data="autopost_add")],
        [InlineKeyboardButton("🔙 بازگشت", callback_data="admin_autopost")],
    ]
    await update.message.reply_text(
        f"✅ پست اضافه شد. (مجموع: {total} پست)",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return ConversationHandler.END


@admin_only
async def autopost_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    keyboard = [[InlineKeyboardButton("🔙 بازگشت", callback_data="admin_autopost")]]
    await query.edit_message_text("❌ لغو شد.", reply_markup=InlineKeyboardMarkup(keyboard))
    return ConversationHandler.END


@admin_only
async def autopost_del_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    posts = get_posts()
    if not posts:
        keyboard = [[InlineKeyboardButton("🔙 بازگشت", callback_data="admin_autopost")]]
        await query.edit_message_text("هیچ پستی نیست.", reply_markup=InlineKeyboardMarkup(keyboard))
        return
    keyboard = []
    for i, (pid, content) in enumerate(posts, start=1):
        preview = content[:30].replace("\n", " ")
        keyboard.append([InlineKeyboardButton(f"🗑 {i}. {preview}", callback_data=f"autopost_del_{pid}")])
    keyboard.append([InlineKeyboardButton("🧹 حذف همه", callback_data="autopost_del_all")])
    keyboard.append([InlineKeyboardButton("🔙 بازگشت", callback_data="admin_autopost")])
    await query.edit_message_text("کدام پست حذف شود؟", reply_markup=InlineKeyboardMarkup(keyboard))


@admin_only
async def autopost_delete(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data
    conn = get_connection()
    cur = conn.cursor()
    if data == "autopost_del_all":
        cur.execute("DELETE FROM autoposts")
    else:
        pid = int(data.split("_")[2])
        cur.execute("DELETE FROM autoposts WHERE id = ?", (pid,))
    conn.commit()
    conn.close()
    await autopost_del_list(update, context)


@admin_only
async def autopost_send_now(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """ارسال فوری همه‌ی پست‌ها (برای تست)."""
    query = update.callback_query
    await query.answer("در حال ارسال...", show_alert=False)
    posts = get_posts()
    if not posts:
        return
    sent = 0
    for pid, content in posts:
        try:
            await context.bot.send_message(chat_id=AUTOPOST_CHANNEL, text=content)
            sent += 1
        except Exception as e:
            print(f"Autopost (now) error: {e}")
    keyboard = [[InlineKeyboardButton("🔙 بازگشت", callback_data="admin_autopost")]]
    try:
        await query.edit_message_text(
            f"📤 {sent} پست به {AUTOPOST_CHANNEL} ارسال شد.",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    except Exception:
        pass


# ---------------- Job زمان‌بندی ----------------

# برای جلوگیری از ارسال دوباره در همان دقیقه
_last_run_key = {"value": None}


async def autopost_job(context: ContextTypes.DEFAULT_TYPE):
    """هر دقیقه اجرا می‌شود؛ اگر ساعت تهران درست بود، همه‌ی پست‌ها را می‌فرستد."""
    now = datetime.now(TEHRAN_TZ)

    # فقط اگر روشن است
    if not is_enabled():
        return

    # فقط در دقیقه‌ی TRIGGER_MINUTE و در بازه‌ی ساعتی مجاز
    if now.minute != TRIGGER_MINUTE:
        return
    if not (START_HOUR <= now.hour <= END_HOUR):
        return

    # جلوگیری از اجرای دوباره در همان ساعت/دقیقه
    run_key = now.strftime("%Y-%m-%d %H:%M")
    if _last_run_key["value"] == run_key:
        return
    _last_run_key["value"] = run_key

    posts = get_posts()
    if not posts:
        return

    import asyncio
    for pid, content in posts:
        try:
            await context.bot.send_message(chat_id=AUTOPOST_CHANNEL, text=content)
        except Exception as e:
            print(f"Autopost error: {e}")
        await asyncio.sleep(GAP_SECONDS)


def register_autopost_job(application):
    """job را هر ۶۰ ثانیه اجرا می‌کند (در main صدا زده می‌شود)."""
    jq = application.job_queue
    if jq is None:
        print("⚠️ Job queue در دسترس نیست! نصب کنید: pip install \"python-telegram-bot[job-queue]\"")
        return
    jq.run_repeating(autopost_job, interval=60, first=10)
    print("✅ Autopost job registered")


def get_autopost_add_conversation():
    return ConversationHandler(
        entry_points=[CallbackQueryHandler(autopost_add_start, pattern="^autopost_add$")],
        states={
            ADD_POST_TEXT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, autopost_add_save),
                CallbackQueryHandler(autopost_cancel, pattern="^autopost_cancel$"),
            ],
        },
        fallbacks=[CommandHandler("cancel", lambda u, c: ConversationHandler.END)],
        allow_reentry=True
    )