from security import admin_only
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from database import get_connection
from datetime import datetime

# پلن‌های ثابت پلاس (capacity = 4)
PLUS_CAPACITY = 4
PLUS_PLANS = [
    ("premium", "👑 PS PLUS Premium"),
    ("extra", "⚡️ PS PLUS Extra"),
    ("essential", "🎯 PS PLUS Essential"),
]

# مراحل: برای هر پلن ۴ قیمت (ps4_toman, ps4_dollar, ps5_toman, ps5_dollar)
# مجموعاً ۳ پلن × ۴ = ۱۲ مرحله
PLUS_ASK = range(400, 412)

CANCEL_KB = InlineKeyboardMarkup([
    [InlineKeyboardButton("❌ لغو و بازگشت به پنل", callback_data="admin_cancel")]
])

# ترتیب سوال‌ها: (اندیس پلن، فیلد، متن سوال)
STEPS = []
for pi, (pkey, pname) in enumerate(PLUS_PLANS):
    STEPS.append((pi, "ps4_toman", f"{pname}\n💰 قیمت PS4 (تومان) — اگر موجود نیست 0:"))
    STEPS.append((pi, "ps4_dollar", f"{pname}\n💵 قیمت PS4 (دلار) — اگر موجود نیست 0:"))
    STEPS.append((pi, "ps5_toman", f"{pname}\n💰 قیمت PS5 (تومان) — اگر موجود نیست 0:"))
    STEPS.append((pi, "ps5_dollar", f"{pname}\n💵 قیمت PS5 (دلار) — اگر موجود نیست 0:"))


@admin_only
async def plus_add_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """ادمین «افزودن پلاس» را زد؛ شروع پرسیدن قیمت‌ها."""
    query = update.callback_query
    await query.answer()
    context.user_data["plus_prices"] = {i: {} for i in range(len(PLUS_PLANS))}
    context.user_data["plus_step"] = 0
    step_plan, step_field, prompt = STEPS[0]
    await query.edit_message_text(prompt, reply_markup=CANCEL_KB)
    return PLUS_ASK[0]


@admin_only
async def plus_collect(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """یک عدد دریافت می‌شود و سوال بعدی پرسیده می‌شود؛ در انتها ذخیره می‌کند."""
    step = context.user_data.get("plus_step", 0)
    step_plan, step_field, _ = STEPS[step]

    text = update.message.text.strip().replace(",", "")
    # اعتبارسنجی عدد
    try:
        if "dollar" in step_field:
            value = float(text)
        else:
            value = int(text)
    except ValueError:
        _, _, prompt = STEPS[step]
        await update.message.reply_text("❌ لطفاً یک عدد وارد کنید.\n\n" + prompt, reply_markup=CANCEL_KB)
        return PLUS_ASK[step]

    context.user_data["plus_prices"][step_plan][step_field] = value

    # مرحله‌ی بعد
    next_step = step + 1
    if next_step < len(STEPS):
        context.user_data["plus_step"] = next_step
        _, _, prompt = STEPS[next_step]
        await update.message.reply_text(prompt, reply_markup=CANCEL_KB)
        return PLUS_ASK[next_step]

    # همه‌ی قیمت‌ها گرفته شد → ذخیره
    return await plus_save(update, context)


@admin_only
async def plus_save(update, context):
    prices = context.user_data["plus_prices"]

    conn = get_connection()
    cur = conn.cursor()
    # پلن‌های پلاس قبلی را پاک کن (تا تکراری نشوند)
    cur.execute("DELETE FROM games WHERE capacity = ?", (PLUS_CAPACITY,))

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    added = 0
    for pi, (pkey, pname) in enumerate(PLUS_PLANS):
        p = prices.get(pi, {})
        ps4_t = p.get("ps4_toman", 0)
        ps4_d = p.get("ps4_dollar", 0)
        ps5_t = p.get("ps5_toman", 0)
        ps5_d = p.get("ps5_dollar", 0)
        # اگر همه‌ی قیمت‌ها صفر بود، این پلن را نساز
        if ps4_t == 0 and ps4_d == 0 and ps5_t == 0 and ps5_d == 0:
            continue
        cur.execute("""
            INSERT INTO games (capacity, content, ps4_toman, ps4_dollar, ps5_toman, ps5_dollar, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (PLUS_CAPACITY, pname, ps4_t, ps4_d, ps5_t, ps5_d, now))
        added += 1

    conn.commit()
    conn.close()

    keyboard = [[InlineKeyboardButton("🔙 بازگشت به پنل ادمین", callback_data="back_admin")]]
    await update.message.reply_text(
        f"✅ پلن‌های پلاس ذخیره شدند! ({added} پلن فعال)\n\n"
        "کاربران حالا این پلن‌ها را در «خرید پلاس» می‌بینند.",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return ConversationHandler.END


def get_plus_plans_conversation():
    states = {}
    for i, step_state in enumerate(PLUS_ASK):
        states[step_state] = [
            MessageHandler(filters.TEXT & ~filters.COMMAND, plus_collect),
            CallbackQueryHandler(_cancel, pattern="^admin_cancel$"),
        ]
    return ConversationHandler(
        entry_points=[CallbackQueryHandler(plus_add_start, pattern="^admin_add_plus$")],
        states=states,
        fallbacks=[CommandHandler("cancel", lambda u, c: ConversationHandler.END)],
        allow_reentry=True
    )


@admin_only
async def _cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    from admin import admin_menu_keyboard
    await query.edit_message_text(
        "❌ عملیات لغو شد.\n\n👑 پنل ادمین:",
        reply_markup=admin_menu_keyboard()
    )
    return ConversationHandler.END