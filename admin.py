from security import admin_only
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, InputFile
from telegram.ext import ContextTypes, ConversationHandler, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from config import ADMINS, DB_NAME
from database import get_connection
from datetime import datetime

ADD_GAME_CONTENT = 0
CONFIRM_PRICES = 5
ADD_PS4_TOMAN = 10
ADD_PS4_DOLLAR = 11
ADD_PS5_TOMAN = 12
ADD_PS5_DOLLAR = 13
BROADCAST_MESSAGE = 1
SEND_MSG_USER_ID = 2
SEND_MSG_TEXT = 3

# state های ویرایش اکانت
EDIT_WAIT_VALUE = 20

# دکمه‌ی لغو و بازگشت که در تمام مراحل مکالمه‌ای نمایش داده می‌شود
CANCEL_KEYBOARD = InlineKeyboardMarkup([
    [InlineKeyboardButton("❌ لغو و بازگشت به پنل", callback_data="admin_cancel")]
])

def cap_name(capacity):
    """نام فارسی هر دسته بر اساس capacity."""
    return {1: "ظرفیت ۱", 2: "ظرفیت ۲", 3: "رندوم", 4: "پلاس", 5: "EA"}.get(capacity, f"ظرفیت {capacity}")


def admin_menu_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("➕ افزودن اکانت ظرفیت ۱", callback_data="admin_add_cap1")],
        [InlineKeyboardButton("➕ افزودن اکانت ظرفیت ۲", callback_data="admin_add_cap2")],
        [InlineKeyboardButton("🎲 افزودن اکانت رندوم", callback_data="admin_add_random")],
        [InlineKeyboardButton("➕ افزودن پلاس", callback_data="admin_add_plus")],
        [InlineKeyboardButton("🎮 افزودن EA", callback_data="admin_add_ea")],
        [InlineKeyboardButton("🗑 حذف اکانت", callback_data="admin_delete_game")],
        [InlineKeyboardButton("✏️ ویرایش اکانت", callback_data="admin_edit_game")],
        [InlineKeyboardButton("🎟 مدیریت کدهای تخفیف", callback_data="admin_discounts")],
        [InlineKeyboardButton("📋 مشاهده سفارشات", callback_data="admin_orders")],
        [InlineKeyboardButton("📊 آمار", callback_data="admin_stats")],
        [InlineKeyboardButton("📢 پیام همگانی", callback_data="admin_broadcast")],
        [InlineKeyboardButton("📨 ارسال پیام به کاربر", callback_data="admin_send_msg")],
        [InlineKeyboardButton("🎁 بازی‌های رایگان", callback_data="admin_free_games")],
        [InlineKeyboardButton("💾 دریافت بکاپ", callback_data="admin_backup")],
    ])


def is_admin(user_id):
    return user_id in ADMINS

@admin_only
async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_admin(user_id):
        await update.message.reply_text("❌ شما دسترسی ادمین ندارید!")
        return

    await update.message.reply_text("👑 پنل ادمین Maze Store:", reply_markup=admin_menu_keyboard())

@admin_only
async def admin_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """دکمه‌ی لغو در میانه‌ی هر مکالمه: مکالمه را می‌بندد و به پنل ادمین برمی‌گردد."""
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "❌ عملیات لغو شد.\n\n👑 پنل ادمین Maze Store:",
        reply_markup=admin_menu_keyboard()
    )
    return ConversationHandler.END

@admin_only
async def add_game_cap1(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["capacity"] = 1
    context.user_data["game"] = {}
    await query.edit_message_text("📝 متن اکانت ظرفیت ۱ رو بفرست:", reply_markup=CANCEL_KEYBOARD)
    return ADD_GAME_CONTENT

@admin_only
async def add_game_cap2(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["capacity"] = 2
    context.user_data["game"] = {}
    await query.edit_message_text("📝 متن اکانت ظرفیت ۲ رو بفرست:", reply_markup=CANCEL_KEYBOARD)
    return ADD_GAME_CONTENT

@admin_only
async def add_game_random(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["capacity"] = 3
    context.user_data["game"] = {}
    await query.edit_message_text("📝 متن اکانت رندوم رو بفرست:", reply_markup=CANCEL_KEYBOARD)
    return ADD_GAME_CONTENT

@admin_only
async def add_game_plus(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["capacity"] = 4
    context.user_data["game"] = {}
    await query.edit_message_text("📝 متن پلاس رو بفرست (توضیح پلن):", reply_markup=CANCEL_KEYBOARD)
    return ADD_GAME_CONTENT

@admin_only
async def add_game_ea(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    context.user_data["capacity"] = 5
    context.user_data["game"] = {}
    await query.edit_message_text("📝 متن EA رو بفرست (توضیح پلن):", reply_markup=CANCEL_KEYBOARD)
    return ADD_GAME_CONTENT

def parse_prices_from_text(text):
    """قیمت‌های PS4/PS5 (تومان و دلار) را از متن می‌خواند.
    هر خطی که PS4 یا PS5 دارد را می‌بیند؛ اگر $ داشت دلار، وگرنه تومان.
    برمی‌گرداند: (ps4_toman, ps4_dollar, ps5_toman, ps5_dollar)
    """
    import re
    ps4_toman = ps4_dollar = ps5_toman = ps5_dollar = 0

    for line in text.split("\n"):
        low = line.lower()
        # آیا این خط مربوط به PS4 است یا PS5؟
        is_ps4 = ("ps4" in low) or ("p.4" in low) or ("p4" in low)
        is_ps5 = ("ps5" in low) or ("p.5" in low) or ("p5" in low)
        if not (is_ps4 or is_ps5):
            continue

        # آیا دلار است؟ (وجود $ یا کلمه dollar)
        is_dollar = ("$" in line) or ("dollar" in low) or ("دلار" in line)

        # عدد را دربیاور: همه‌ی ارقام و کاما/نقطه را بگیر
        # ابتدا بخش بعد از ':' را می‌گیریم اگر بود
        part = line.split(":", 1)[1] if ":" in line else line
        # فقط ارقام و جداکننده‌ها
        nums = re.findall(r'[\d][\d,.\s]*', part)
        if not nums:
            continue
        raw = nums[0]
        # حذف کاما، فاصله، و نقطه‌هایی که جداکننده‌ی هزارگان‌اند
        cleaned = raw.replace(",", "").replace(" ", "").replace(".", "").strip()
        if not cleaned.isdigit():
            continue
        value = int(cleaned)

        if is_ps4 and is_dollar:
            ps4_dollar = value
        elif is_ps4:
            ps4_toman = value
        elif is_ps5 and is_dollar:
            ps5_dollar = value
        elif is_ps5:
            ps5_toman = value

    return ps4_toman, ps4_dollar, ps5_toman, ps5_dollar


@admin_only
async def save_game_content(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text = update.message.text
    context.user_data["game"]["content"] = text

    # تلاش برای خواندن خودکار قیمت‌ها از متن
    ps4_t, ps4_d, ps5_t, ps5_d = parse_prices_from_text(text)
    context.user_data["game"]["ps4_toman"] = ps4_t
    context.user_data["game"]["ps4_dollar"] = ps4_d
    context.user_data["game"]["ps5_toman"] = ps5_t
    context.user_data["game"]["ps5_dollar"] = ps5_d

    # اگر هیچ قیمتی پیدا نشد، برگرد به روش دستی
    if ps4_t == 0 and ps4_d == 0 and ps5_t == 0 and ps5_d == 0:
        await update.message.reply_text(
            "⚠️ نتونستم قیمتی از متن بخونم.\n"
            "💰 قیمت PS4 به تومان را وارد کنید (مثلاً 2000000):\n"
            "اگر PS4 موجود نیست، 0 را وارد کنید.",
            reply_markup=CANCEL_KEYBOARD
        )
        return ADD_PS4_TOMAN

    # نمایش قیمت‌های خوانده‌شده و گرفتن تأیید
    summary = (
        "🔍 قیمت‌هایی که از متن خوندم:\n"
        "━━━━━━━━━━━━━━\n"
        f"🎮 PS4: {ps4_t:,} تومان / ${ps4_d}\n"
        f"🎮 PS5: {ps5_t:,} تومان / ${ps5_d}\n"
        "━━━━━━━━━━━━━━\n\n"
        "آیا درست است؟"
    )
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ بله، ذخیره کن", callback_data="confirm_prices_yes")],
        [InlineKeyboardButton("✏️ نه، دستی وارد می‌کنم", callback_data="confirm_prices_manual")],
        [InlineKeyboardButton("❌ لغو و بازگشت به پنل", callback_data="admin_cancel")],
    ])
    await update.message.reply_text(summary, reply_markup=keyboard)
    return CONFIRM_PRICES


@admin_only
async def confirm_prices_yes(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """ادمین قیمت‌های خوانده‌شده را تأیید کرد؛ اکانت ذخیره می‌شود."""
    query = update.callback_query
    await query.answer()

    game = context.user_data["game"]
    capacity = context.user_data.get("capacity", 1)

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO games (capacity, content, ps4_toman, ps4_dollar, ps5_toman, ps5_dollar, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, (
        capacity, game["content"], game["ps4_toman"], game["ps4_dollar"],
        game["ps5_toman"], game["ps5_dollar"],
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))
    conn.commit()
    conn.close()

    cap_label = cap_name(capacity)
    await query.edit_message_text(
        f"✅ اکانت {cap_label} با موفقیت اضافه شد!\n\n"
        f"🎮 PS4: {game['ps4_toman']:,} تومان / ${game['ps4_dollar']}\n"
        f"🎮 PS5: {game['ps5_toman']:,} تومان / ${game['ps5_dollar']}",
        reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 بازگشت به پنل ادمین", callback_data="back_admin")]])
    )
    return ConversationHandler.END


@admin_only
async def confirm_prices_manual(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """ادمین خواست دستی وارد کند؛ برگرد به روش قدیمی."""
    query = update.callback_query
    await query.answer()
    await query.edit_message_text(
        "💰 قیمت PS4 به تومان را وارد کنید (مثلاً 2000000):\n"
        "اگر PS4 موجود نیست، 0 را وارد کنید.",
        reply_markup=CANCEL_KEYBOARD
    )
    return ADD_PS4_TOMAN


@admin_only
async def save_ps4_toman(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        context.user_data["game"]["ps4_toman"] = int(update.message.text.strip().replace(",", ""))
        await update.message.reply_text(
            "💵 قیمت PS4 به دلار را وارد کنید (مثلاً 20):\n"
            "اگر PS4 موجود نیست، 0 را وارد کنید.",
            reply_markup=CANCEL_KEYBOARD
        )
        return ADD_PS4_DOLLAR
    except:
        await update.message.reply_text("❌ لطفاً یک عدد وارد کنید:", reply_markup=CANCEL_KEYBOARD)
        return ADD_PS4_TOMAN

@admin_only
async def save_ps4_dollar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        context.user_data["game"]["ps4_dollar"] = float(update.message.text.strip())
        await update.message.reply_text(
            "💰 قیمت PS5 به تومان را وارد کنید (مثلاً 2500000):\n"
            "اگر PS5 موجود نیست، 0 را وارد کنید.",
            reply_markup=CANCEL_KEYBOARD
        )
        return ADD_PS5_TOMAN
    except:
        await update.message.reply_text("❌ لطفاً یک عدد وارد کنید:", reply_markup=CANCEL_KEYBOARD)
        return ADD_PS4_DOLLAR

@admin_only
async def save_ps5_toman(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        context.user_data["game"]["ps5_toman"] = int(update.message.text.strip().replace(",", ""))
        await update.message.reply_text(
            "💵 قیمت PS5 به دلار را وارد کنید (مثلاً 25):\n"
            "اگر PS5 موجود نیست، 0 را وارد کنید.",
            reply_markup=CANCEL_KEYBOARD
        )
        return ADD_PS5_DOLLAR
    except:
        await update.message.reply_text("❌ لطفاً یک عدد وارد کنید:", reply_markup=CANCEL_KEYBOARD)
        return ADD_PS5_TOMAN

@admin_only
async def save_ps5_dollar(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        context.user_data["game"]["ps5_dollar"] = float(update.message.text.strip())
        game = context.user_data["game"]
        capacity = context.user_data.get("capacity", 1)

        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO games (capacity, content, ps4_toman, ps4_dollar, ps5_toman, ps5_dollar, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            capacity,
            game["content"],
            game["ps4_toman"],
            game["ps4_dollar"],
            game["ps5_toman"],
            game["ps5_dollar"],
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))
        conn.commit()
        conn.close()

        cap_label = cap_name(capacity)
        await update.message.reply_text(
            f"✅ اکانت {cap_label} با موفقیت اضافه شد!\n\n"
            f"🎮 PS4: {game['ps4_toman']:,} تومان / ${game['ps4_dollar']}\n"
            f"🎮 PS5: {game['ps5_toman']:,} تومان / ${game['ps5_dollar']}",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 بازگشت به پنل ادمین", callback_data="back_admin")]])
        )
    except Exception as e:
        await update.message.reply_text(f"❌ خطا: {e}")

    return ConversationHandler.END

@admin_only
async def delete_game_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, capacity, content FROM games ORDER BY capacity, created_at DESC")
    games = cur.fetchall()
    conn.close()

    # دکمه‌های حذف همگانی همیشه بالای لیست نمایش داده می‌شوند
    keyboard = [
        [InlineKeyboardButton("🧹 حذف همه ظرفیت ۱", callback_data="delall_1")],
        [InlineKeyboardButton("🧹 حذف همه ظرفیت ۲", callback_data="delall_2")],
        [InlineKeyboardButton("🧹 حذف همه رندوم", callback_data="delall_3")],
        [InlineKeyboardButton("🧹 حذف همه پلاس", callback_data="delall_4")],
        [InlineKeyboardButton("🧹 حذف همه EA", callback_data="delall_5")],
    ]

    if not games:
        keyboard.append([InlineKeyboardButton("🔙 بازگشت به پنل ادمین", callback_data="back_admin")])
        await query.edit_message_text(
            "❌ در حال حاضر هیچ اکانتی برای حذف تکی وجود ندارد.",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return

    for game_id, capacity, content in games:
        preview = content[:30] + "..." if len(content) > 30 else content
        cap_label = cap_name(capacity)
        keyboard.append([InlineKeyboardButton(
            f"🗑 {cap_label} | {preview}",
            callback_data=f"confirm_delete_{game_id}"
        )])
    keyboard.append([InlineKeyboardButton("🔙 بازگشت", callback_data="back_admin")])

    await query.edit_message_text("کدام اکانت را حذف کنید؟", reply_markup=InlineKeyboardMarkup(keyboard))

@admin_only
async def confirm_delete(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    game_id = int(query.data.split("_")[2])

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM games WHERE id = ?", (game_id,))
    conn.commit()
    conn.close()

    keyboard = [[InlineKeyboardButton("🔙 بازگشت به پنل ادمین", callback_data="back_admin")]]
    await query.edit_message_text("✅ اکانت با موفقیت حذف شد!", reply_markup=InlineKeyboardMarkup(keyboard))

@admin_only
async def delete_all_ask(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """مرحله‌ی تأیید قبل از حذف همگانی یک ظرفیت."""
    query = update.callback_query
    await query.answer()

    capacity = int(query.data.split("_")[1])  # delall_1 / delall_2 / delall_3
    cap_label = cap_name(capacity)

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM games WHERE capacity = ?", (capacity,))
    count = cur.fetchone()[0]
    conn.close()

    if count == 0:
        keyboard = [[InlineKeyboardButton("🔙 بازگشت", callback_data="admin_delete_game")]]
        await query.edit_message_text(
            f"❌ هیچ اکانتی برای {cap_label} وجود ندارد.",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return

    text = (
        f"⚠️ هشدار!\n"
        f"━━━━━━━━━━━━━━\n"
        f"شما در حال حذف *همه‌ی* اکانت‌های {cap_label} هستید.\n"
        f"🔢 تعداد: {count} اکانت\n\n"
        f"❗ این عملیات قابل بازگشت نیست. مطمئن هستید؟"
    )
    keyboard = [
        [InlineKeyboardButton(f"✅ بله، همه‌ی {cap_label} حذف شود", callback_data=f"delall_yes_{capacity}")],
        [InlineKeyboardButton("❌ نه, لغو", callback_data="admin_delete_game")],
    ]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

@admin_only
async def delete_all_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """حذف واقعی همه‌ی اکانت‌های یک ظرفیت پس از تأیید."""
    query = update.callback_query
    await query.answer()

    capacity = int(query.data.split("_")[2])  # delall_yes_1 / delall_yes_2 / delall_yes_3
    cap_label = cap_name(capacity)

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM games WHERE capacity = ?", (capacity,))
    deleted = cur.rowcount
    conn.commit()
    conn.close()

    keyboard = [[InlineKeyboardButton("🔙 بازگشت به پنل ادمین", callback_data="back_admin")]]
    await query.edit_message_text(
        f"✅ همه‌ی اکانت‌های {cap_label} حذف شدند.\n"
        f"🗑 تعداد حذف‌شده: {deleted} اکانت",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

@admin_only
async def back_admin(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("👑 پنل ادمین Maze Store:", reply_markup=admin_menu_keyboard())

@admin_only
async def admin_stats(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    conn = get_connection()
    cur = conn.cursor()

    cur.execute("SELECT COUNT(*) FROM users")
    total_users = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM orders")
    total_orders = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM orders WHERE status = 'pending'")
    pending_orders = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM orders WHERE status = 'approved'")
    approved_orders = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM orders WHERE status = 'rejected'")
    rejected_orders = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM games WHERE capacity = 1")
    cap1_count = cur.fetchone()[0]

    cur.execute("SELECT COUNT(*) FROM games WHERE capacity = 2")
    cap2_count = cur.fetchone()[0]

    conn.close()

    text = f"""
📊 آمار Maze Store
━━━━━━━━━━━━━━
👥 کل کاربران: {total_users}
━━━━━━━━━━━━━━
🎮 اکانت‌های ظرفیت ۱: {cap1_count}
🎮 اکانت‌های ظرفیت ۲: {cap2_count}
━━━━━━━━━━━━━━
📦 کل سفارشات: {total_orders}
⏳ در انتظار: {pending_orders}
✅ تایید شده: {approved_orders}
❌ رد شده: {rejected_orders}
━━━━━━━━━━━━━━
"""
    keyboard = [[InlineKeyboardButton("🔙 بازگشت", callback_data="back_admin")]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

@admin_only
async def broadcast_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("📢 پیام همگانی را بنویسید و ارسال کنید:", reply_markup=CANCEL_KEYBOARD)
    return BROADCAST_MESSAGE

@admin_only
async def broadcast_send(update: Update, context: ContextTypes.DEFAULT_TYPE):
    message = update.message.text

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT telegram_id FROM users")
    users = cur.fetchall()
    conn.close()

    success = 0
    failed = 0

    for (user_id,) in users:
        try:
            await context.bot.send_message(chat_id=user_id, text=message)
            success += 1
        except:
            failed += 1

    keyboard = [[InlineKeyboardButton("🔙 بازگشت به پنل ادمین", callback_data="back_admin")]]
    await update.message.reply_text(
        f"📢 پیام همگانی ارسال شد!\n\n✅ موفق: {success}\n❌ ناموفق: {failed}",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return ConversationHandler.END

@admin_only
async def send_msg_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    await query.edit_message_text("👤 آیدی عددی تلگرام کاربر را وارد کنید:", reply_markup=CANCEL_KEYBOARD)
    return SEND_MSG_USER_ID

@admin_only
async def send_msg_get_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        context.user_data["target_user_id"] = int(update.message.text.strip())
        await update.message.reply_text("📝 پیام خود را بنویسید:", reply_markup=CANCEL_KEYBOARD)
        return SEND_MSG_TEXT
    except:
        await update.message.reply_text("❌ آیدی نامعتبر است. لطفاً عدد وارد کنید:", reply_markup=CANCEL_KEYBOARD)
        return SEND_MSG_USER_ID

@admin_only
async def send_msg_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    target_id = context.user_data.get("target_user_id")
    text = update.message.text

    keyboard = [[InlineKeyboardButton("🔙 بازگشت به پنل ادمین", callback_data="back_admin")]]
    try:
        await context.bot.send_message(
            chat_id=target_id,
            text=f"📨 پیام از Maze Store:\n\n{text}"
        )
        await update.message.reply_text("✅ پیام با موفقیت ارسال شد!", reply_markup=InlineKeyboardMarkup(keyboard))
    except Exception as e:
        await update.message.reply_text(f"❌ خطا در ارسال: {e}", reply_markup=InlineKeyboardMarkup(keyboard))

    return ConversationHandler.END

@admin_only
async def admin_orders(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    keyboard = [
        [InlineKeyboardButton("⏳ در انتظار تایید", callback_data="orders_pending")],
        [InlineKeyboardButton("✅ تایید شده", callback_data="orders_approved")],
        [InlineKeyboardButton("❌ رد شده", callback_data="orders_rejected")],
        [InlineKeyboardButton("📋 همه سفارشات", callback_data="orders_all")],
        [InlineKeyboardButton("🔙 بازگشت", callback_data="back_admin")]
    ]

    await query.edit_message_text(
        "📋 مدیریت سفارشات\n\nیک دسته را انتخاب کنید:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )

@admin_only
async def show_orders_filter(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    filter_type = query.data.replace("orders_", "")

    conn = get_connection()
    cur = conn.cursor()

    if filter_type == "all":
        cur.execute("""
            SELECT id, user_id, game_id, platform, status, final_price, created_at
            FROM orders ORDER BY created_at DESC LIMIT 20
        """)
    else:
        cur.execute("""
            SELECT id, user_id, game_id, platform, status, final_price, created_at
            FROM orders WHERE status = ?
            ORDER BY created_at DESC LIMIT 20
        """, (filter_type,))

    orders = cur.fetchall()
    conn.close()

    if not orders:
        await query.edit_message_text(
            "❌ سفارشی پیدا نشد.",
            reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🔙 بازگشت", callback_data="admin_orders")]])
        )
        return

    status_map = {
        "pending": "⏳ در انتظار",
        "approved": "✅ تایید شده",
        "rejected": "❌ رد شده"
    }

    text = "📋 لیست سفارشات\n"
    for order_id, user_id, game_id, platform, status, final_price, created_at in orders:
        status_text = status_map.get(status, status)
        
        # تعیین نوع سفارش و دریافت اطلاعات
        if game_id:
            # سفارش اکانت - دریافت جزئیات کامل
            conn_inner = get_connection()
            cur_inner = conn_inner.cursor()
            cur_inner.execute("SELECT content FROM games WHERE id = ?", (game_id,))
            account_result = cur_inner.fetchone()
            conn_inner.close()
            
            account_content = account_result[0] if account_result else "❌ اکانت یافت نشد"
            
            text += (
                f"🔢 سفارش #{order_id}\n"
                f"👤 کاربر: {user_id}\n"
                f"🎮 اکانت | Account\n"
                f"━━━━━━━━━━━━━━\n"
                f"{account_content}\n"
                f"━━━━━━━━━━━━━━\n"
                f"🕹 پلتفرم: {platform}\n"
                f"💰 قیمت نهایی: {final_price or '-'}\n"
                f"📊 وضعیت: {status_text}\n"
                f"📅 {created_at}\n"
                f"━━━━━━━━━━━━━━\n\n"
            )
        elif platform and platform.startswith("PLUS"):
            # سفارش پلاس
            text += (
                f"🔢 سفارش #{order_id}\n"
                f"👤 کاربر: {user_id}\n"
                f"➕ خرید پلاس | Plus Purchase\n"
                f"📋 {platform}\n"
                f"💰 قیمت نهایی: {final_price or '-'}\n"
                f"📊 وضعیت: {status_text}\n"
                f"📅 {created_at}\n"
                f"━━━━━━━━━━━━━━\n\n"
            )
        elif platform and platform.startswith("EA"):
            # سفارش EA
            text += (
                f"🔢 سفارش #{order_id}\n"
                f"👤 کاربر: {user_id}\n"
                f"🎮 خرید EA | EA Purchase\n"
                f"📋 {platform}\n"
                f"💰 قیمت نهایی: {final_price or '-'}\n"
                f"📊 وضعیت: {status_text}\n"
                f"📅 {created_at}\n"
                f"━━━━━━━━━━━━━━\n\n"
            )
        else:
            text += (
                f"🔢 سفارش #{order_id}\n"
                f"👤 کاربر: {user_id}\n"
                f"❓ نوع نامشخص\n"
                f"📋 {platform or '-'}\n"
                f"💰 قیمت نهایی: {final_price or '-'}\n"
                f"📊 وضعیت: {status_text}\n"
                f"📅 {created_at}\n"
                f"━━━━━━━━━━━━━━\n\n"
            )

    keyboard = [[InlineKeyboardButton("🔙 بازگشت", callback_data="admin_orders")]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

@admin_only
async def send_backup(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    try:
        with open(DB_NAME, "rb") as db_file:
            await context.bot.send_document(
                chat_id=query.from_user.id,
                document=InputFile(db_file, filename="maze_store_backup.db"),
                caption="💾 بکاپ دیتابیس Maze Store"
            )
        await query.answer("✅ بکاپ ارسال شد", show_alert=True)
    except Exception as e:
        await query.answer(f"❌ خطا: {e}", show_alert=True)

@admin_only
async def edit_game_list(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """نمایش لیست اکانت‌ها برای ویرایش."""
    query = update.callback_query
    await query.answer()

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, capacity, content FROM games ORDER BY capacity, created_at DESC")
    games = cur.fetchall()
    conn.close()

    if not games:
        keyboard = [[InlineKeyboardButton("🔙 بازگشت به پنل ادمین", callback_data="back_admin")]]
        await query.edit_message_text("❌ هیچ اکانتی وجود ندارد.", reply_markup=InlineKeyboardMarkup(keyboard))
        return

    keyboard = []
    for game_id, capacity, content in games:
        preview = content[:30] + "..." if len(content) > 30 else content
        cap_label = cap_name(capacity)
        keyboard.append([InlineKeyboardButton(
            f"✏️ {cap_label} | {preview}",
            callback_data=f"editgame_{game_id}"
        )])
    keyboard.append([InlineKeyboardButton("🔙 بازگشت", callback_data="back_admin")])

    await query.edit_message_text("کدام اکانت را ویرایش کنید؟", reply_markup=InlineKeyboardMarkup(keyboard))

@admin_only
async def edit_game_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """نمایش منوی ویرایش یک اکانت خاص (انتخاب فیلد)."""
    query = update.callback_query
    await query.answer()

    game_id = int(query.data.split("_")[1])
    context.user_data["edit_game_id"] = game_id

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT content, ps4_toman, ps4_dollar, ps5_toman, ps5_dollar FROM games WHERE id = ?", (game_id,))
    row = cur.fetchone()
    conn.close()

    if not row:
        keyboard = [[InlineKeyboardButton("🔙 بازگشت", callback_data="admin_edit_game")]]
        await query.edit_message_text("❌ این اکانت دیگر موجود نیست.", reply_markup=InlineKeyboardMarkup(keyboard))
        return

    content, ps4_toman, ps4_dollar, ps5_toman, ps5_dollar = row
    preview = content[:50] + "..." if content and len(content) > 50 else content

    text = (
        f"✏️ ویرایش اکانت #{game_id}\n"
        f"━━━━━━━━━━━━━━\n"
        f"📝 متن: {preview}\n"
        f"🎮 PS4: {ps4_toman:,} تومان / ${ps4_dollar}\n"
        f"🎮 PS5: {ps5_toman:,} تومان / ${ps5_dollar}\n"
        f"━━━━━━━━━━━━━━\n\n"
        f"کدام مورد را می‌خواهید تغییر دهید؟\n"
        f"(برای ناموجود کردن یک پلتفرم، قیمتش را 0 بگذارید)"
    )

    keyboard = [
        [InlineKeyboardButton("📝 متن اکانت", callback_data="editfield_content")],
        [
            InlineKeyboardButton("PS4 تومان", callback_data="editfield_ps4_toman"),
            InlineKeyboardButton("PS4 دلار", callback_data="editfield_ps4_dollar"),
        ],
        [
            InlineKeyboardButton("PS5 تومان", callback_data="editfield_ps5_toman"),
            InlineKeyboardButton("PS5 دلار", callback_data="editfield_ps5_dollar"),
        ],
        [InlineKeyboardButton("🔙 بازگشت", callback_data="admin_edit_game")],
    ]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

@admin_only
async def edit_field_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """شروع ویرایش یک فیلد خاص: مقدار جدید را می‌پرسد."""
    query = update.callback_query
    await query.answer()

    field = query.data.replace("editfield_", "")
    context.user_data["edit_field"] = field

    field_names = {
        "content": "📝 متن جدید اکانت را وارد کنید:",
        "ps4_toman": "💰 قیمت جدید PS4 به تومان را وارد کنید (0 = ناموجود):",
        "ps4_dollar": "💵 قیمت جدید PS4 به دلار را وارد کنید (0 = ناموجود):",
        "ps5_toman": "💰 قیمت جدید PS5 به تومان را وارد کنید (0 = ناموجود):",
        "ps5_dollar": "💵 قیمت جدید PS5 به دلار را وارد کنید (0 = ناموجود):",
    }
    prompt = field_names.get(field, "مقدار جدید را وارد کنید:")

    cancel_kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("❌ لغو و بازگشت به پنل", callback_data="admin_cancel")]
    ])
    await query.edit_message_text(prompt, reply_markup=cancel_kb)
    return EDIT_WAIT_VALUE

@admin_only
async def edit_field_save(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """ذخیره‌ی مقدار جدید فیلد."""
    field = context.user_data.get("edit_field")
    game_id = context.user_data.get("edit_game_id")
    value_text = update.message.text.strip()

    cancel_kb = InlineKeyboardMarkup([
        [InlineKeyboardButton("❌ لغو و بازگشت به پنل", callback_data="admin_cancel")]
    ])

    # اعتبارسنجی مقدار بر اساس نوع فیلد
    if field == "content":
        new_value = value_text
    elif field in ("ps4_toman", "ps5_toman"):
        try:
            new_value = int(value_text.replace(",", ""))
        except:
            await update.message.reply_text("❌ لطفاً یک عدد وارد کنید:", reply_markup=cancel_kb)
            return EDIT_WAIT_VALUE
    else:  # ps4_dollar / ps5_dollar
        try:
            new_value = float(value_text)
        except:
            await update.message.reply_text("❌ لطفاً یک عدد وارد کنید:", reply_markup=cancel_kb)
            return EDIT_WAIT_VALUE

    # به‌روزرسانی دیتابیس (نام ستون از مجموعه‌ی مجاز انتخاب می‌شود تا امن باشد)
    allowed = {"content", "ps4_toman", "ps4_dollar", "ps5_toman", "ps5_dollar"}
    if field not in allowed:
        await update.message.reply_text("❌ فیلد نامعتبر.")
        return ConversationHandler.END

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(f"UPDATE games SET {field} = ? WHERE id = ?", (new_value, game_id))
    conn.commit()
    conn.close()

    keyboard = [
        [InlineKeyboardButton("✏️ ویرایش بیشتر همین اکانت", callback_data=f"editgame_{game_id}")],
        [InlineKeyboardButton("🔙 بازگشت به پنل ادمین", callback_data="back_admin")],
    ]
    await update.message.reply_text(
        "✅ تغییر با موفقیت ذخیره شد!",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return ConversationHandler.END

def get_edit_game_conversation():
    return ConversationHandler(
        entry_points=[CallbackQueryHandler(edit_field_start, pattern="^editfield_")],
        states={
            EDIT_WAIT_VALUE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, edit_field_save),
                CallbackQueryHandler(admin_cancel, pattern="^admin_cancel$"),
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
        allow_reentry=True
    )

@admin_only
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [[InlineKeyboardButton("🔙 بازگشت به پنل ادمین", callback_data="back_admin")]]
    await update.message.reply_text("❌ عملیات لغو شد.", reply_markup=InlineKeyboardMarkup(keyboard))
    return ConversationHandler.END

def get_admin_conversation():
    return ConversationHandler(
        entry_points=[
            CallbackQueryHandler(add_game_cap1, pattern="^admin_add_cap1$"),
            CallbackQueryHandler(add_game_cap2, pattern="^admin_add_cap2$"),
            CallbackQueryHandler(add_game_random, pattern="^admin_add_random$"),
            CallbackQueryHandler(add_game_ea, pattern="^admin_add_ea$"),
            CallbackQueryHandler(broadcast_start, pattern="^admin_broadcast$"),
            CallbackQueryHandler(send_msg_start, pattern="^admin_send_msg$"),
        ],
        states={
            ADD_GAME_CONTENT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, save_game_content),
                CallbackQueryHandler(admin_cancel, pattern="^admin_cancel$"),
            ],
            CONFIRM_PRICES: [
                CallbackQueryHandler(confirm_prices_yes, pattern="^confirm_prices_yes$"),
                CallbackQueryHandler(confirm_prices_manual, pattern="^confirm_prices_manual$"),
                CallbackQueryHandler(admin_cancel, pattern="^admin_cancel$"),
            ],
            ADD_PS4_TOMAN: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, save_ps4_toman),
                CallbackQueryHandler(admin_cancel, pattern="^admin_cancel$"),
            ],
            ADD_PS4_DOLLAR: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, save_ps4_dollar),
                CallbackQueryHandler(admin_cancel, pattern="^admin_cancel$"),
            ],
            ADD_PS5_TOMAN: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, save_ps5_toman),
                CallbackQueryHandler(admin_cancel, pattern="^admin_cancel$"),
            ],
            ADD_PS5_DOLLAR: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, save_ps5_dollar),
                CallbackQueryHandler(admin_cancel, pattern="^admin_cancel$"),
            ],
            BROADCAST_MESSAGE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, broadcast_send),
                CallbackQueryHandler(admin_cancel, pattern="^admin_cancel$"),
            ],
            SEND_MSG_USER_ID: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, send_msg_get_id),
                CallbackQueryHandler(admin_cancel, pattern="^admin_cancel$"),
            ],
            SEND_MSG_TEXT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, send_msg_text),
                CallbackQueryHandler(admin_cancel, pattern="^admin_cancel$"),
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )