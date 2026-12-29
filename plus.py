from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from config import ADMINS, PAYMENT_FA, WALLETS
from database import get_connection
from datetime import datetime

# مراحل گفتگوی خرید پلاس
PLUS_CHOOSE_PLAN, PLUS_DISCOUNT, PLUS_PAYMENT, PLUS_RECEIPT, PLUS_TX = range(50, 55)

# قیمت پلن‌ها: PLANS[platform][plan] = (toman, dollar)
PLANS = {
    "ps5": {
        "essential": (2_500_000, 15),
        "extra":     (3_000_000, 22),
        "premium":   (3_500_000, 30),
    },
    "ps4": {
        "essential": (1_000_000, 8),
        "extra":     (2_000_000, 15),
        "premium":   (2_500_000, 22),
    },
}

PLAN_NAMES = {
    "essential": "Essential",
    "extra": "Extra",
    "premium": "Premium",
}

# اطلاعات پرداخت (همان اطلاعات خرید اکانت)


def format_price(amount, lang):
    if lang == "fa":
        return f"{int(round(amount)):,} تومان"
    else:
        return f"${round(amount, 2)}"


def plus_cancel_keyboard(lang):
    label = "❌ لغو" if lang == "fa" else "❌ Cancel"
    return InlineKeyboardMarkup([[InlineKeyboardButton(label, callback_data="plus_cancel")]])


def plans_keyboard(lang):
    """کیبورد نمایش سه پلن برای PS4 و PS5 با قیمت بر اساس زبان."""
    rows = []
    for platform in ("ps5", "ps4"):
        plat_label = "PS5" if platform == "ps5" else "PS4"
        for plan_key in ("essential", "extra", "premium"):
            toman, dollar = PLANS[platform][plan_key]
            price = format_price(toman if lang == "fa" else dollar, lang)
            label = f"{plat_label} • {PLAN_NAMES[plan_key]} — {price}"
            rows.append([InlineKeyboardButton(label, callback_data=f"plusplan_{platform}_{plan_key}")])
    cancel_label = "❌ لغو" if lang == "fa" else "❌ Cancel"
    rows.append([InlineKeyboardButton("🔙 بازگشت | Back", callback_data=f"main_menu_{lang}")])
    return InlineKeyboardMarkup(rows)


async def plus_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """کاربر دکمه «خرید پلاس» را زده است؛ لیست پلن‌ها نمایش داده می‌شود."""
    query = update.callback_query
    await query.answer()
    lang = context.user_data.get("lang", "fa")

    if lang == "fa":
        text = "➕ خرید پلاس\n\nیکی از پلن‌های زیر را انتخاب کنید:"
    else:
        text = "➕ Plus Purchase\n\nChoose one of the plans below:"

    try:
        await query.message.delete()
    except Exception:
        pass
    await query.message.chat.send_message(text, reply_markup=plans_keyboard(lang))
    return PLUS_CHOOSE_PLAN


async def plus_choose_plan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """پلن و پلتفرم انتخاب شد؛ قیمت ثبت و کد تخفیف پرسیده می‌شود."""
    query = update.callback_query
    await query.answer()
    lang = context.user_data.get("lang", "fa")

    # plusplan_ps5_essential
    _, platform, plan_key = query.data.split("_")
    toman, dollar = PLANS[platform][plan_key]
    base_price = toman if lang == "fa" else dollar

    context.user_data["plus_platform"] = platform
    context.user_data["plus_plan"] = plan_key
    context.user_data["plus_base_price"] = base_price

    plat_label = "PS5" if platform == "ps5" else "PS4"
    plan_label = PLAN_NAMES[plan_key]
    price_text = format_price(base_price, lang)

    if lang == "fa":
        text = (
            f"✅ پلن انتخاب شد: {plat_label} • {plan_label}\n"
            f"💰 قیمت: {price_text}\n\n"
            f"🎟 آیا کد تخفیف دارید؟ وارد کنید یا /skip بزنید:"
        )
    else:
        text = (
            f"✅ Plan selected: {plat_label} • {plan_label}\n"
            f"💰 Price: {price_text}\n\n"
            f"🎟 Do you have a discount code? Enter it or press /skip:"
        )

    await query.edit_message_text(text, reply_markup=plus_cancel_keyboard(lang))
    return PLUS_DISCOUNT


async def plus_get_discount(update: Update, context: ContextTypes.DEFAULT_TYPE):
    code = update.message.text.strip()
    lang = context.user_data.get("lang", "fa")

    # فقط کدهای تخفیف از نوع «plus» اینجا معتبرند
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, percent FROM discounts
        WHERE code = ? AND discount_type = 'plus'
          AND used_count < max_usage AND (expire_date IS NULL OR expire_date >= ?)
    """, (code, datetime.now().strftime("%Y-%m-%d")))
    discount = cur.fetchone()
    conn.close()

    if discount:
        context.user_data["plus_discount_id"] = discount[0]
        context.user_data["plus_discount_percent"] = discount[1]
        msg = (f"✅ کد تخفیف {discount[1]}% اعمال شد!\n\n" if lang == "fa"
               else f"✅ Discount code applied! {discount[1]}% off!\n\n")
    else:
        context.user_data["plus_discount_percent"] = 0
        msg = ("❌ کد تخفیف نامعتبر است.\n\n" if lang == "fa"
               else "❌ Invalid discount code.\n\n")

    await update.message.reply_text(msg)
    await plus_show_final_price(update, context)
    return await plus_send_payment_info(update, context)


async def plus_skip_discount(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["plus_discount_percent"] = 0
    await plus_show_final_price(update, context)
    return await plus_send_payment_info(update, context)


async def plus_show_final_price(update, context):
    lang = context.user_data.get("lang", "fa")
    base_price = context.user_data.get("plus_base_price", 0)
    discount_percent = context.user_data.get("plus_discount_percent", 0)

    final_price = base_price * (1 - discount_percent / 100)
    context.user_data["plus_final_price_text"] = format_price(final_price, lang)

    base_text = format_price(base_price, lang)
    final_text = format_price(final_price, lang)

    if discount_percent > 0:
        if lang == "fa":
            msg = (f"🧾 قیمت اصلی: {base_text}\n🎟 تخفیف: {discount_percent}%\n💰 قیمت نهایی: {final_text}")
        else:
            msg = (f"🧾 Original price: {base_text}\n🎟 Discount: {discount_percent}%\n💰 Final price: {final_text}")
    else:
        msg = (f"💰 مبلغ قابل پرداخت: {final_text}" if lang == "fa" else f"💰 Amount to pay: {final_text}")

    await update.message.reply_text(msg)


async def plus_send_payment_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = context.user_data.get("lang", "fa")

    if lang == "fa":
        await update.message.reply_text(PAYMENT_FA, reply_markup=plus_cancel_keyboard(lang))
        return PLUS_RECEIPT
    else:
        keyboard = [
            [InlineKeyboardButton("💵 USDT TRC20", callback_data="pluswallet_usdt_trc20")],
            [InlineKeyboardButton("💵 USDT BEP20", callback_data="pluswallet_usdt_bep20")],
            [InlineKeyboardButton("🪙 LTC", callback_data="pluswallet_ltc")],
            [InlineKeyboardButton("₿ BTC", callback_data="pluswallet_btc")],
            [InlineKeyboardButton("⚡ TRX", callback_data="pluswallet_trx")],
            [InlineKeyboardButton("❌ Cancel", callback_data="plus_cancel")],
        ]
        await update.message.reply_text("💳 Choose your payment method:", reply_markup=InlineKeyboardMarkup(keyboard))
        return PLUS_PAYMENT


async def plus_choose_wallet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    wallet_key = query.data.split("_", 1)[1]  # pluswallet_<key>
    wallet_name, wallet_address = WALLETS[wallet_key]

    await query.edit_message_text(
        f"💳 Payment Method: {wallet_name}\n\n"
        f"📋 Address:\n{wallet_address}\n\n"
        f"After sending, please send your receipt photo 👇",
        reply_markup=plus_cancel_keyboard("en")
    )
    return PLUS_RECEIPT


async def plus_get_receipt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = context.user_data.get("lang", "fa")

    if not update.message.photo:
        msg = ("❌ لطفاً عکس فیش را ارسال کنید:" if lang == "fa" else "❌ Please send a photo of your receipt:")
        await update.message.reply_text(msg, reply_markup=plus_cancel_keyboard(lang))
        return PLUS_RECEIPT

    context.user_data["plus_receipt_photo"] = update.message.photo[-1].file_id

    if lang == "fa":
        return await plus_save_order(update, context)
    else:
        await update.message.reply_text(
            "🔗 Now please send your transaction link:\n(e.g. https://tronscan.org/#/transaction/...)",
            reply_markup=plus_cancel_keyboard("en")
        )
        return PLUS_TX


async def plus_get_tx(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["plus_tx_link"] = update.message.text.strip()
    return await plus_save_order(update, context)


async def plus_save_order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = context.user_data.get("lang", "fa")
    photo_id = context.user_data.get("plus_receipt_photo")
    tx_link = context.user_data.get("plus_tx_link", "-")
    user = update.message.from_user
    platform = context.user_data.get("plus_platform", "-")
    plan_key = context.user_data.get("plus_plan", "-")
    discount_percent = context.user_data.get("plus_discount_percent", 0)
    final_price_text = context.user_data.get("plus_final_price_text", "-")
    plan_label = PLAN_NAMES.get(plan_key, plan_key)
    plat_label = "PS5" if platform == "ps5" else "PS4"

    # ثبت سفارش در جدول orders. game_id را None می‌گذاریم و پلتفرم را با نام پلن ترکیب می‌کنیم.
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO orders (user_id, game_id, platform, status, discount_percent, final_price, receipt_file, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        user.id, None, f"PLUS-{plat_label}-{plan_label}", "pending",
        discount_percent, final_price_text, photo_id,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))
    order_id = cur.lastrowid

    if discount_percent > 0 and context.user_data.get("plus_discount_id"):
        cur.execute("UPDATE discounts SET used_count = used_count + 1 WHERE id = ?", (context.user_data["plus_discount_id"],))

    conn.commit()
    conn.close()

    if lang == "fa":
        await update.message.reply_text("✅ فیش شما دریافت شد. منتظر تایید ادمین باشید.")
    else:
        await update.message.reply_text("✅ Receipt received. Please wait for admin approval.")

    username = f"@{user.username}" if user.username else user.full_name
    admin_text = f"""
🧾 سفارش جدید خرید پلاس | New Plus Order
━━━━━━━━━━━━━━
👤 کاربر | User: {username}
🆔 آیدی | ID: {user.id}
➕ پلن | Plan: {plat_label} • {plan_label}
🎟 تخفیف | Discount: {discount_percent}%
💰 قیمت نهایی | Final Price: {final_price_text}
🔢 شماره سفارش | Order: #{order_id}
🔗 TX Link: {tx_link}
━━━━━━━━━━━━━━
"""
    keyboard = [
        [
            InlineKeyboardButton("✅ تایید | Approve", callback_data=f"approve_{order_id}_{user.id}"),
            InlineKeyboardButton("❌ رد | Reject", callback_data=f"reject_{order_id}_{user.id}")
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)

    for admin_id in ADMINS:
        try:
            await context.bot.send_photo(chat_id=admin_id, photo=photo_id, caption=admin_text, reply_markup=reply_markup)
        except Exception as e:
            print(f"Error sending plus order to admin {admin_id}: {e}")

    return ConversationHandler.END


async def plus_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """لغو خرید پلاس و بازگشت به منوی اصلی."""
    query = update.callback_query
    await query.answer()
    lang = context.user_data.get("lang", "fa")

    text = "❌ خرید پلاس لغو شد." if lang == "fa" else "❌ Plus purchase cancelled."
    keyboard = [[InlineKeyboardButton("🔙 بازگشت | Back", callback_data=f"main_menu_{lang}")]]
    try:
        await query.message.delete()
    except Exception:
        pass
    await query.message.chat.send_message(text, reply_markup=InlineKeyboardMarkup(keyboard))
    return ConversationHandler.END


def get_plus_conversation():
    return ConversationHandler(
        entry_points=[CallbackQueryHandler(plus_start, pattern="^plus_buy$")],
        states={
            PLUS_CHOOSE_PLAN: [
                CallbackQueryHandler(plus_choose_plan, pattern="^plusplan_"),
                CallbackQueryHandler(plus_cancel, pattern="^plus_cancel$"),
            ],
            PLUS_DISCOUNT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, plus_get_discount),
                CommandHandler("skip", plus_skip_discount),
                CallbackQueryHandler(plus_cancel, pattern="^plus_cancel$"),
            ],
            PLUS_PAYMENT: [
                CallbackQueryHandler(plus_choose_wallet, pattern="^pluswallet_"),
                CallbackQueryHandler(plus_cancel, pattern="^plus_cancel$"),
            ],
            PLUS_RECEIPT: [
                MessageHandler(filters.PHOTO, plus_get_receipt),
                CallbackQueryHandler(plus_cancel, pattern="^plus_cancel$"),
            ],
            PLUS_TX: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, plus_get_tx),
                CallbackQueryHandler(plus_cancel, pattern="^plus_cancel$"),
            ],
        },
        fallbacks=[CommandHandler("cancel", lambda u, c: ConversationHandler.END)],
        allow_reentry=True
    )