from telegram import (
    Update, InlineKeyboardButton, InlineKeyboardMarkup, ChatMember,
    ReplyKeyboardRemove
)
from telegram.ext import ContextTypes
from config import CHANNELS, SUPPORTS, STORE_NAME
from database import get_connection
from datetime import datetime
import asyncio
import os

REWARD_THRESHOLD = 100

WELCOME_IMAGE = os.path.join(os.path.dirname(__file__), "welcome.jpg")


async def safe_replace(query, text, reply_markup=None):
    """پیام فعلی را حذف می‌کند و یک پیام متنی جدید می‌فرستد."""
    try:
        await query.message.delete()
    except Exception:
        pass
    await query.message.chat.send_message(text, reply_markup=reply_markup)


async def safe_replace_photo(query, caption, reply_markup=None):
    """پیام فعلی را حذف می‌کند و یک پیام جدید با عکس welcome.jpg می‌فرستد."""
    try:
        await query.message.delete()
    except Exception:
        pass

    if os.path.exists(WELCOME_IMAGE):
        with open(WELCOME_IMAGE, "rb") as photo:
            await query.message.chat.send_photo(
                photo=photo,
                caption=caption,
                reply_markup=reply_markup
            )
    else:
        await query.message.chat.send_message(caption, reply_markup=reply_markup)


async def _check_single_channel(channel, user_id, bot):
    """عضویت کاربر را در یک کانال بررسی می‌کند."""
    try:
        member = await bot.get_chat_member(channel, user_id)
        if member.status in [ChatMember.LEFT, ChatMember.BANNED]:
            return False
        return True
    except Exception:
        return False


async def check_membership(user_id, bot):
    """همه کانال‌ها را به صورت همزمان بررسی می‌کند."""
    results = await asyncio.gather(
        *[_check_single_channel(channel, user_id, bot) for channel in CHANNELS]
    )
    return all(results)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.message.from_user

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT OR IGNORE INTO users (telegram_id, username, full_name, register_date)
        VALUES (?, ?, ?, ?)
    """, (
        user.id,
        user.username or "",
        user.full_name or "",
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))
    conn.commit()
    conn.close()

    # حذف کیبورد پایین صفحه (دکمه‌ی Menu / منو که از قبل مانده بود)
    try:
        await update.message.reply_text("👋", reply_markup=ReplyKeyboardRemove())
    except Exception:
        pass

    keyboard = [
        [
            InlineKeyboardButton("🇮🇷 فارسی", callback_data="lang_fa"),
            InlineKeyboardButton("🇺🇸 English", callback_data="lang_en")
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    await update.message.reply_text(
        "🌐 زبان خود را انتخاب کنید\nPlease select your language:",
        reply_markup=reply_markup
    )


async def language_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    lang = query.data.split("_")[1]
    context.user_data["lang"] = lang

    user_id = query.from_user.id
    is_member = await check_membership(user_id, context.bot)

    if not is_member:
        keyboard = [
            [
                InlineKeyboardButton("📢 کانال اول | Channel 1", url=f"https://t.me/{CHANNELS[0][1:]}"),
                InlineKeyboardButton("📢 کانال دوم | Channel 2", url=f"https://t.me/{CHANNELS[1][1:]}")
            ],
            [InlineKeyboardButton("✅ عضو شدم | I Joined", callback_data=f"check_join_{lang}")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)

        if lang == "fa":
            text = "⚠️ برای استفاده از ربات باید در کانال‌های زیر عضو شوید:"
        else:
            text = "⚠️ To use the bot, please join our channels:"

        await safe_replace(query, text, reply_markup=reply_markup)
    else:
        await show_main_menu(query, lang)


async def check_join_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    lang = query.data.split("_")[2]
    context.user_data["lang"] = lang
    user_id = query.from_user.id
    is_member = await check_membership(user_id, context.bot)

    if not is_member:
        if lang == "fa":
            text = "❌ هنوز عضو نشدید!\n\nلطفاً ابتدا در هر دو کانال عضو شوید و دوباره امتحان کنید."
        else:
            text = "❌ You haven't joined yet!\n\nPlease join both channels and try again."

        keyboard = [
            [
                InlineKeyboardButton("📢 کانال اول | Channel 1", url=f"https://t.me/{CHANNELS[0][1:]}"),
                InlineKeyboardButton("📢 کانال دوم | Channel 2", url=f"https://t.me/{CHANNELS[1][1:]}")
            ],
            [InlineKeyboardButton("✅ عضو شدم | I Joined", callback_data=f"check_join_{lang}")]
        ]
        reply_markup = InlineKeyboardMarkup(keyboard)
        await safe_replace(query, text, reply_markup=reply_markup)
    else:
        await show_main_menu(query, lang)


async def main_menu_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """دکمه‌ی بازگشت به منوی اصلی"""
    query = update.callback_query
    await query.answer()
    lang = query.data.split("_")[2]
    context.user_data["lang"] = lang
    await show_main_menu(query, lang)


async def show_main_menu(query, lang):
    if lang == "fa":
        text = f"🎮 به {STORE_NAME} خوش آمدید!\n\nیک گزینه انتخاب کنید:"
        keyboard = [
            [
                InlineKeyboardButton("1️⃣ ظرفیت ۱", callback_data="cap_1"),
                InlineKeyboardButton("2️⃣ ظرفیت ۲", callback_data="cap_2")
            ],
            [InlineKeyboardButton("➕ خرید پلاس", callback_data="cap_4")],
            [InlineKeyboardButton("🎮 خرید EA", callback_data="cap_5")],
            [InlineKeyboardButton("🎲 اکانت رندوم", callback_data="cap_3")],
            [InlineKeyboardButton("🎁 امتیازهای من", callback_data="my_points")],
            [InlineKeyboardButton("⭐ نظرات مشتریان", callback_data="show_reviews")],
            [InlineKeyboardButton("📦 سفارش‌های من", callback_data="my_orders")],
            [InlineKeyboardButton("✉️ ارسال پیام به پشتیبانی از طریق بات", callback_data="support_msg")],
            [InlineKeyboardButton("📞 پشتیبانی", url=f"https://t.me/{SUPPORTS[0][1:]}")],
        ]
    else:
        text = f"🎮 Welcome to {STORE_NAME}!\n\nChoose an option:"
        keyboard = [
            [
                InlineKeyboardButton("1️⃣ Capacity 1", callback_data="cap_1"),
                InlineKeyboardButton("2️⃣ Capacity 2", callback_data="cap_2")
            ],
            [InlineKeyboardButton("➕ Plus Purchase", callback_data="cap_4")],
            [InlineKeyboardButton("🎮 Buy EA", callback_data="cap_5")],
            [InlineKeyboardButton("🎲 Random Account", callback_data="cap_3")],
            [InlineKeyboardButton("🎁 Free Account", callback_data="free_games")],
            [InlineKeyboardButton("🎁 My Points", callback_data="my_points")],
            [InlineKeyboardButton("⭐ Customer Reviews", callback_data="show_reviews")],
            [InlineKeyboardButton("📦 My Orders", callback_data="my_orders")],
            [InlineKeyboardButton("✉️ Message Support", callback_data="support_msg")],
            [InlineKeyboardButton("📞 Support", url=f"https://t.me/{SUPPORTS[0][1:]}")],
        ]

    reply_markup = InlineKeyboardMarkup(keyboard)
    await safe_replace_photo(query, text, reply_markup=reply_markup)


async def show_capacity(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    cap = int(query.data.split("_")[1])
    lang = context.user_data.get("lang", "fa")
    context.user_data["last_capacity"] = cap

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, content FROM games WHERE capacity = ? ORDER BY created_at DESC", (cap,))
    games = cur.fetchall()
    conn.close()

    cap_label_fa = {3: "اکانت رندوم", 4: "پلاس", 5: "EA"}.get(cap, f"ظرفیت {cap}")
    cap_label_en = {3: "Random Account", 4: "Plus", 5: "EA"}.get(cap, f"Capacity {cap}")

    if not games:
        if lang == "fa":
            text = f"❌ در حال حاضر اکانتی برای {cap_label_fa} موجود نیست."
        else:
            text = f"❌ No accounts available for {cap_label_en} at the moment."
        keyboard = [[InlineKeyboardButton("🔙 بازگشت | Back", callback_data=f"main_menu_{lang}")]]
        await safe_replace(query, text, reply_markup=InlineKeyboardMarkup(keyboard))
        return

    try:
        await query.message.delete()
    except Exception:
        pass

    for game_id, content in games:
        keyboard = [
            [InlineKeyboardButton("🛒 خرید | Buy", callback_data=f"buy_{game_id}")],
        ]
        await query.message.chat.send_message(content, reply_markup=InlineKeyboardMarkup(keyboard))

    keyboard = [[InlineKeyboardButton("🔙 بازگشت | Back", callback_data=f"main_menu_{lang}")]]
    await query.message.chat.send_message(
        "👆 اکانت‌های موجود | Available accounts:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


async def my_points(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """نمایش امتیاز کاربر و وضعیت جایزه."""
    query = update.callback_query
    await query.answer()

    lang = context.user_data.get("lang", "fa")
    user_id = query.from_user.id

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("INSERT OR IGNORE INTO users (telegram_id, points, rewarded_points) VALUES (?, 0, 0)", (user_id,))
    conn.commit()
    cur.execute("SELECT points, rewarded_points FROM users WHERE telegram_id = ?", (user_id,))
    row = cur.fetchone()
    conn.close()

    points = (row[0] or 0) if row else 0
    rewarded = (row[1] or 0) if row else 0

    milestone = (points // REWARD_THRESHOLD) * REWARD_THRESHOLD
    to_next = REWARD_THRESHOLD - (points % REWARD_THRESHOLD)
    if to_next == REWARD_THRESHOLD:
        to_next = 0

    pending = milestone >= REWARD_THRESHOLD and milestone > rewarded

    if lang == "fa":
        text = (
            "🎁 امتیازهای من\n"
            "━━━━━━━━━━━━━━\n"
            f"⭐ امتیاز کل شما: {points}\n"
            f"🛒 هر خرید: ۱۰ امتیاز\n"
            f"🏆 هر ۱۰۰ امتیاز: یک کد تخفیف ۱۰۰٪\n"
            "━━━━━━━━━━━━━━\n"
        )
        if pending:
            text += f"🎉 تبریک! شما به {milestone} امتیاز رسیدید.\n⏳ جایزه‌ی شما در حال بررسی توسط پشتیبانی است.\n"
        else:
            if points < REWARD_THRESHOLD:
                text += f"📈 تا اولین جایزه: {to_next} امتیاز دیگر\n"
            else:
                text += f"✅ آخرین جایزه دریافتی: تا {rewarded} امتیاز\n"
                text += f"📈 تا جایزه‌ی بعدی: {to_next} امتیاز دیگر\n"
    else:
        text = (
            "🎁 My Points\n"
            "━━━━━━━━━━━━━━\n"
            f"⭐ Total points: {points}\n"
            f"🛒 Each purchase: 10 points\n"
            f"🏆 Every 100 points: a 100% discount code\n"
            "━━━━━━━━━━━━━━\n"
        )
        if pending:
            text += f"🎉 Congrats! You reached {milestone} points.\n⏳ Your reward is being reviewed by support.\n"
        else:
            if points < REWARD_THRESHOLD:
                text += f"📈 To first reward: {to_next} more points\n"
            else:
                text += f"✅ Last reward received: up to {rewarded} points\n"
                text += f"📈 To next reward: {to_next} more points\n"

    keyboard = [[InlineKeyboardButton("🔙 بازگشت | Back", callback_data=f"main_menu_{lang}")]]
    await safe_replace(query, text, reply_markup=InlineKeyboardMarkup(keyboard))


async def my_orders(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    lang = context.user_data.get("lang", "fa")
    user_id = query.from_user.id

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT o.id, o.status, o.created_at, g.content
        FROM orders o
        LEFT JOIN games g ON o.game_id = g.id
        WHERE o.user_id = ?
        ORDER BY o.created_at DESC
        LIMIT 10
    """, (user_id,))
    orders = cur.fetchall()
    conn.close()

    if not orders:
        if lang == "fa":
            text = "📦 شما هیچ سفارشی ندارید."
        else:
            text = "📦 You have no orders."
        keyboard = [[InlineKeyboardButton("🔙 بازگشت | Back", callback_data=f"main_menu_{lang}")]]
        await safe_replace(query, text, reply_markup=InlineKeyboardMarkup(keyboard))
        return

    if lang == "fa":
        text = "📦 سفارش‌های من:\n\n"
    else:
        text = "📦 My Orders:\n\n"

    status_map = {
        "pending": "⏳ در انتظار تایید | Pending",
        "approved": "✅ تایید شده | Approved",
        "rejected": "❌ رد شده | Rejected",
    }

    for order_id, status, created_at, content in orders:
        preview = content[:30] + "..." if content and len(content) > 30 else content or "-"
        status_text = status_map.get(status, status)
        text += f"🔢 #{order_id}\n"
        text += f"📋 {preview}\n"
        text += f"📊 {status_text}\n"
        text += f"📅 {created_at}\n"
        text += "━━━━━━━━━━━━━━\n"

    keyboard = [[InlineKeyboardButton("🔙 بازگشت | Back", callback_data=f"main_menu_{lang}")]]
    await safe_replace(query, text, reply_markup=InlineKeyboardMarkup(keyboard))