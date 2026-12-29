from security import admin_only
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from config import ADMINS
from database import get_connection
from datetime import datetime

# state ها: اول نوع کد انتخاب می‌شود، سپس بقیه مراحل
CHOOSE_TYPE, ADD_CODE, ADD_PERCENT, ADD_MAX_USAGE, ADD_EXPIRE = range(5)

# دکمه‌ی لغو و بازگشت که در تمام مراحل افزودن کد تخفیف نمایش داده می‌شود
CANCEL_KEYBOARD = InlineKeyboardMarkup([
    [InlineKeyboardButton("❌ لغو و بازگشت به پنل", callback_data="discount_cancel")]
])

# نمایش فارسی نوع کد
TYPE_LABEL = {
    "account": "اکانت",
    "plus": "خرید پلاس",
}


@admin_only
async def discount_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, code, percent, max_usage, used_count, expire_date, discount_type FROM discounts")
    discounts = cur.fetchall()
    conn.close()

    text = "🎟 مدیریت کدهای تخفیف\n━━━━━━━━━━━━━━\n\n"
    if not discounts:
        text += "هیچ کد تخفیفی وجود ندارد.\n\n"
    else:
        for d_id, code, percent, max_usage, used_count, expire_date, dtype in discounts:
            type_label = TYPE_LABEL.get(dtype, dtype or "اکانت")
            text += f"🏷 کد: {code}\n"
            text += f"📂 نوع: {type_label}\n"
            text += f"💰 تخفیف: {percent}%\n"
            text += f"🔢 استفاده: {used_count}/{max_usage}\n"
            text += f"📅 انقضا: {expire_date or 'نامحدود'}\n"
            text += "━━━━━━━━━━━━━━\n"

    keyboard = [
        [InlineKeyboardButton("➕ افزودن کد تخفیف", callback_data="discount_add")],
        [InlineKeyboardButton("🗑 حذف کد تخفیف", callback_data="discount_delete")],
        [InlineKeyboardButton("🔙 بازگشت", callback_data="back_admin")],
    ]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))

@admin_only
async def discount_add_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """اولین قدم: انتخاب نوع کد تخفیف (اکانت یا خرید پلاس)."""
    query = update.callback_query
    await query.answer()
    context.user_data["discount"] = {}
    keyboard = [
        [InlineKeyboardButton("🎮 کد برای اکانت", callback_data="dtype_account")],
        [InlineKeyboardButton("➕ کد برای خرید پلاس", callback_data="dtype_plus")],
        [InlineKeyboardButton("❌ لغو و بازگشت به پنل", callback_data="discount_cancel")],
    ]
    await query.edit_message_text(
        "📂 این کد تخفیف برای کدام بخش است؟",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return CHOOSE_TYPE

@admin_only
async def choose_type(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """نوع کد ثبت می‌شود و سپس کد تخفیف پرسیده می‌شود."""
    query = update.callback_query
    await query.answer()

    dtype = query.data.split("_")[1]  # dtype_account / dtype_plus
    context.user_data["discount"]["discount_type"] = dtype

    label = TYPE_LABEL.get(dtype, dtype)
    await query.edit_message_text(
        f"📂 نوع کد: {label}\n\n🏷 کد تخفیف را وارد کنید (مثلاً MAZE20):",
        reply_markup=CANCEL_KEYBOARD
    )
    return ADD_CODE

@admin_only
async def get_code(update: Update, context: ContextTypes.DEFAULT_TYPE):
    code = update.message.text.strip().upper()

    # بررسی تکراری بودن کد تخفیف
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id FROM discounts WHERE code = ?", (code,))
    existing = cur.fetchone()
    conn.close()

    if existing:
        await update.message.reply_text(
            f"❌ کد تخفیف «{code}» قبلاً ثبت شده است.\n"
            "لطفاً یک کد دیگر وارد کنید:",
            reply_markup=CANCEL_KEYBOARD
        )
        return ADD_CODE

    context.user_data["discount"]["code"] = code
    await update.message.reply_text(
        "💰 درصد تخفیف را وارد کنید (مثلاً 20):",
        reply_markup=CANCEL_KEYBOARD
    )
    return ADD_PERCENT

@admin_only
async def get_percent(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        context.user_data["discount"]["percent"] = int(update.message.text)
        await update.message.reply_text(
            "🔢 حداکثر تعداد استفاده را وارد کنید:",
            reply_markup=CANCEL_KEYBOARD
        )
        return ADD_MAX_USAGE
    except:
        await update.message.reply_text("❌ لطفاً عدد وارد کنید:", reply_markup=CANCEL_KEYBOARD)
        return ADD_PERCENT

@admin_only
async def get_max_usage(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        context.user_data["discount"]["max_usage"] = int(update.message.text)
        await update.message.reply_text(
            "📅 تاریخ انقضا را وارد کنید (مثلاً 2025-12-31) یا /skip برای نامحدود:",
            reply_markup=CANCEL_KEYBOARD
        )
        return ADD_EXPIRE
    except:
        await update.message.reply_text("❌ لطفاً عدد وارد کنید:", reply_markup=CANCEL_KEYBOARD)
        return ADD_MAX_USAGE

@admin_only
async def get_expire(update: Update, context: ContextTypes.DEFAULT_TYPE):
    date_text = update.message.text.strip()

    # بررسی صحت فرمت تاریخ
    try:
        entered_date = datetime.strptime(date_text, "%Y-%m-%d").date()
    except ValueError:
        await update.message.reply_text(
            "❌ فرمت تاریخ نادرست است.\n"
            "لطفاً به شکل YYYY-MM-DD وارد کنید (مثلاً 2025-12-31):",
            reply_markup=CANCEL_KEYBOARD
        )
        return ADD_EXPIRE

    # بررسی اینکه تاریخ از امروز به بعد باشد
    today = datetime.now().date()
    if entered_date < today:
        await update.message.reply_text(
            "❌ تاریخ انقضا نمی‌تواند قبل از امروز باشد.\n"
            f"📅 امروز: {today}\n"
            "لطفاً تاریخی از امروز به بعد وارد کنید:",
            reply_markup=CANCEL_KEYBOARD
        )
        return ADD_EXPIRE

    context.user_data["discount"]["expire_date"] = date_text
    await save_discount(update, context)
    return ConversationHandler.END

@admin_only
async def skip_expire(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["discount"]["expire_date"] = None
    await save_discount(update, context)
    return ConversationHandler.END

@admin_only
async def save_discount(update, context):
    d = context.user_data["discount"]
    dtype = d.get("discount_type", "account")
    try:
        conn = get_connection()
        cur = conn.cursor()
        cur.execute("""
            INSERT INTO discounts (code, percent, max_usage, used_count, expire_date, discount_type)
            VALUES (?, ?, ?, 0, ?, ?)
        """, (d["code"], d["percent"], d["max_usage"], d["expire_date"], dtype))
        conn.commit()
        conn.close()
        label = TYPE_LABEL.get(dtype, dtype)
        keyboard = [[InlineKeyboardButton("🔙 بازگشت", callback_data="admin_discounts")]]
        await update.message.reply_text(
            f"✅ کد تخفیف «{d['code']}» برای بخش «{label}» با موفقیت اضافه شد!",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    except Exception as e:
        await update.message.reply_text(f"❌ خطا: {e}")

@admin_only
async def discount_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """دکمه‌ی لغو در میانه‌ی افزودن کد تخفیف: مکالمه را می‌بندد و به پنل ادمین برمی‌گردد."""
    query = update.callback_query
    await query.answer()

    keyboard = [
        [InlineKeyboardButton("➕ افزودن اکانت ظرفیت ۱", callback_data="admin_add_cap1")],
        [InlineKeyboardButton("➕ افزودن اکانت ظرفیت ۲", callback_data="admin_add_cap2")],
        [InlineKeyboardButton("🗑 حذف اکانت", callback_data="admin_delete_game")],
        [InlineKeyboardButton("🎟 مدیریت کدهای تخفیف", callback_data="admin_discounts")],
        [InlineKeyboardButton("📋 مشاهده سفارشات", callback_data="admin_orders")],
        [InlineKeyboardButton("📊 آمار", callback_data="admin_stats")],
        [InlineKeyboardButton("📢 پیام همگانی", callback_data="admin_broadcast")],
        [InlineKeyboardButton("📨 ارسال پیام به کاربر", callback_data="admin_send_msg")],
        [InlineKeyboardButton("💾 دریافت بکاپ", callback_data="admin_backup")],
    ]
    await query.edit_message_text(
        "❌ عملیات لغو شد.\n\n👑 پنل ادمین Maze Store:",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return ConversationHandler.END

@admin_only
async def discount_delete(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, code, percent, discount_type FROM discounts")
    discounts = cur.fetchall()
    conn.close()

    if not discounts:
        keyboard = [[InlineKeyboardButton("🔙 بازگشت", callback_data="admin_discounts")]]
        await query.edit_message_text("❌ هیچ کد تخفیفی وجود ندارد.", reply_markup=InlineKeyboardMarkup(keyboard))
        return

    keyboard = []
    for d_id, code, percent, dtype in discounts:
        label = TYPE_LABEL.get(dtype, dtype or "اکانت")
        keyboard.append([InlineKeyboardButton(
            f"🗑 {code} - {percent}% ({label})",
            callback_data=f"del_discount_{d_id}"
        )])
    keyboard.append([InlineKeyboardButton("🔙 بازگشت", callback_data="admin_discounts")])
    await query.edit_message_text("کدام کد تخفیف را حذف کنید؟", reply_markup=InlineKeyboardMarkup(keyboard))

@admin_only
async def confirm_delete_discount(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    d_id = int(query.data.split("_")[2])
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM discounts WHERE id = ?", (d_id,))
    conn.commit()
    conn.close()

    keyboard = [[InlineKeyboardButton("🔙 بازگشت", callback_data="admin_discounts")]]
    await query.edit_message_text("✅ کد تخفیف با موفقیت حذف شد!", reply_markup=InlineKeyboardMarkup(keyboard))

@admin_only
async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("❌ عملیات لغو شد.")
    return ConversationHandler.END

def get_discount_conversation():
    return ConversationHandler(
        entry_points=[CallbackQueryHandler(discount_add_start, pattern="^discount_add$")],
        states={
            CHOOSE_TYPE: [
                CallbackQueryHandler(choose_type, pattern="^dtype_"),
                CallbackQueryHandler(discount_cancel, pattern="^discount_cancel$"),
            ],
            ADD_CODE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, get_code),
                CallbackQueryHandler(discount_cancel, pattern="^discount_cancel$"),
            ],
            ADD_PERCENT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, get_percent),
                CallbackQueryHandler(discount_cancel, pattern="^discount_cancel$"),
            ],
            ADD_MAX_USAGE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, get_max_usage),
                CallbackQueryHandler(discount_cancel, pattern="^discount_cancel$"),
            ],
            ADD_EXPIRE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, get_expire),
                CommandHandler("skip", skip_expire),
                CallbackQueryHandler(discount_cancel, pattern="^discount_cancel$"),
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )