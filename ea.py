from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from config import ADMINS, PAYMENT_FA, WALLETS
from database import get_connection
from datetime import datetime

# مراحل گفتگوی خرید EA
EA_CHOOSE_PLAN, EA_DISCOUNT, EA_PAYMENT, EA_RECEIPT, EA_TX = range(100, 105)

# قیمت پلن‌های EA: PLANS[platform][duration] = (toman, dollar)
PLANS = {
    "ps4": {
        "12month": (500_000, 5),
    },
    "ps5": {
        "12month": (1_200_000, 15),
    },
}

PLAN_NAMES = {
    "12month": "۱۲ ماه | 12 Months",
}

# اطلاعات پرداخت (همان اطلاعات خرید اکانت)


def format_price(amount, lang):
    if lang == "fa":
        return f"{int(round(amount)):,} تومان"
    else:
        return f"${round(amount, 2)}"


def ea_cancel_keyboard(lang):
    label = "❌ لغو" if lang == "fa" else "❌ Cancel"
    return InlineKeyboardMarkup([[InlineKeyboardButton(label, callback_data="ea_cancel")]])


def plans_keyboard(lang):
    """کیبورد نمایش پلن‌های EA برای PS4 و PS5 فقط 12 ماه."""
    rows = []
    for platform in ("ps4", "ps5"):
        plat_label = "PS5" if platform == "ps5" else "PS4"
        plan_key = "12month"
        toman, dollar = PLANS[platform][plan_key]
        price = format_price(toman if lang == "fa" else dollar, lang)
        plan_label = PLAN_NAMES[plan_key]
        label = f"{plat_label} • {plan_label} — {price}"
        rows.append([InlineKeyboardButton(label, callback_data=f"eaplan_{platform}_{plan_key}")])
    rows.append([InlineKeyboardButton("🔙 بازگشت | Back", callback_data=f"main_menu_{lang}")])
    return InlineKeyboardMarkup(rows)


async def ea_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """کاربر دکمه «خرید EA» را زده است؛ لیست پلن‌ها نمایش داده می‌شود."""
    query = update.callback_query
    await query.answer()
    lang = context.user_data.get("lang", "fa")

    if lang == "fa":
        text = "🎮 خرید EA\n\nیکی از پلن‌های زیر را انتخاب کنید:"
    else:
        text = "🎮 Buy EA\n\nChoose one of the plans below:"

    try:
        await query.message.delete()
    except Exception:
        pass
    await query.message.chat.send_message(text, reply_markup=plans_keyboard(lang))
    return EA_CHOOSE_PLAN


async def ea_choose_plan(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """پلن و پلتفرم انتخاب شد؛ قیمت ثبت و کد تخفیف پرسیده می‌شود."""
    query = update.callback_query
    await query.answer()
    lang = context.user_data.get("lang", "fa")

    # eaplan_ps5_1month
    _, platform, plan_key = query.data.split("_")
    toman, dollar = PLANS[platform][plan_key]
    base_price = toman if lang == "fa" else dollar

    context.user_data["ea_platform"] = platform
    context.user_data["ea_plan"] = plan_key
    context.user_data["ea_base_price"] = base_price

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

    await query.edit_message_text(text, reply_markup=ea_cancel_keyboard(lang))
    return EA_DISCOUNT


async def ea_get_discount(update: Update, context: ContextTypes.DEFAULT_TYPE):
    code = update.message.text.strip()
    lang = context.user_data.get("lang", "fa")

    # فقط کدهای تخفیف از نوع «ea» اینجا معتبرند
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, percent FROM discounts
        WHERE code = ? AND discount_type = 'ea'
          AND used_count < max_usage AND (expire_date IS NULL OR expire_date >= ?)
    """, (code, datetime.now().strftime("%Y-%m-%d")))
    discount = cur.fetchone()
    conn.close()

    if discount:
        context.user_data["ea_discount_id"] = discount[0]
        context.user_data["ea_discount_percent"] = discount[1]
        msg = (f"✅ کد تخفیف {discount[1]}% اعمال شد!\n\n" if lang == "fa"
               else f"✅ Discount code applied! {discount[1]}% off!\n\n")
    else:
        context.user_data["ea_discount_percent"] = 0
        msg = ("❌ کد تخفیف نامعتبر است.\n\n" if lang == "fa"
               else "❌ Invalid discount code.\n\n")

    await update.message.reply_text(msg)
    await ea_show_final_price(update, context)
    return await ea_send_payment_info(update, context)


async def ea_skip_discount(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["ea_discount_percent"] = 0
    await ea_show_final_price(update, context)
    return await ea_send_payment_info(update, context)


async def ea_show_final_price(update, context):
    lang = context.user_data.get("lang", "fa")
    base_price = context.user_data.get("ea_base_price", 0)
    discount_percent = context.user_data.get("ea_discount_percent", 0)

    final_price = base_price * (1 - discount_percent / 100)
    context.user_data["ea_final_price_text"] = format_price(final_price, lang)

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


async def ea_send_payment_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = context.user_data.get("lang", "fa")

    if lang == "fa":
        await update.message.reply_text(PAYMENT_FA, reply_markup=ea_cancel_keyboard(lang))
        return EA_RECEIPT
    else:
        keyboard = [
            [InlineKeyboardButton("💵 USDT TRC20", callback_data="eawallet_usdt_trc20")],
            [InlineKeyboardButton("💵 USDT BEP20", callback_data="eawallet_usdt_bep20")],
            [InlineKeyboardButton("🪙 LTC", callback_data="eawallet_ltc")],
            [InlineKeyboardButton("₿ BTC", callback_data="eawallet_btc")],
            [InlineKeyboardButton("⚡ TRX", callback_data="eawallet_trx")],
            [InlineKeyboardButton("❌ Cancel", callback_data="ea_cancel")],
        ]
        await update.message.reply_text("💳 Choose your payment method:", reply_markup=InlineKeyboardMarkup(keyboard))
        return EA_PAYMENT


async def ea_choose_wallet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    wallet_key = query.data.split("_", 1)[1]  # eawallet_<key>
    wallet_name, wallet_address = WALLETS[wallet_key]

    await query.edit_message_text(
        f"💳 Payment Method: {wallet_name}\n\n"
        f"📋 Address:\n{wallet_address}\n\n"
        f"After sending, please send your receipt photo 👇",
        reply_markup=ea_cancel_keyboard("en")
    )
    return EA_RECEIPT


async def ea_get_receipt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = context.user_data.get("lang", "fa")

    if not update.message.photo:
        msg = ("❌ لطفاً عکس فیش را ارسال کنید:" if lang == "fa" else "❌ Please send a photo of your receipt:")
        await update.message.reply_text(msg, reply_markup=ea_cancel_keyboard(lang))
        return EA_RECEIPT

    context.user_data["ea_receipt_photo"] = update.message.photo[-1].file_id

    if lang == "fa":
        return await ea_save_order(update, context)
    else:
        await update.message.reply_text(
            "🔗 Now please send your transaction link:\n(e.g. https://tronscan.org/#/transaction/...)",
            reply_markup=ea_cancel_keyboard("en")
        )
        return EA_TX


async def ea_get_tx(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["ea_tx_link"] = update.message.text.strip()
    return await ea_save_order(update, context)


async def ea_save_order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = context.user_data.get("lang", "fa")
    photo_id = context.user_data.get("ea_receipt_photo")
    tx_link = context.user_data.get("ea_tx_link", "-")
    user = update.message.from_user
    platform = context.user_data.get("ea_platform", "-")
    plan_key = context.user_data.get("ea_plan", "-")
    discount_percent = context.user_data.get("ea_discount_percent", 0)
    final_price_text = context.user_data.get("ea_final_price_text", "-")
    plan_label = PLAN_NAMES.get(plan_key, plan_key)
    plat_label = "PS5" if platform == "ps5" else "PS4"

    # ثبت سفارش در جدول orders. game_id را None می‌گذاریم و پلتفرم را با نام پلن ترکیب می‌کنیم.
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO orders (user_id, game_id, platform, status, discount_percent, final_price, receipt_file, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        user.id, None, f"EA-{plat_label}-{plan_label}", "pending",
        discount_percent, final_price_text, photo_id,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))
    order_id = cur.lastrowid

    if discount_percent > 0 and context.user_data.get("ea_discount_id"):
        cur.execute("UPDATE discounts SET used_count = used_count + 1 WHERE id = ?", (context.user_data["ea_discount_id"],))

    conn.commit()
    conn.close()

    if lang == "fa":
        await update.message.reply_text("✅ فیش شما دریافت شد. منتظر تایید ادمین باشید.")
    else:
        await update.message.reply_text("✅ Receipt received. Please wait for admin approval.")

    username = f"@{user.username}" if user.username else user.full_name
    admin_text = f"""
🎮 سفارش جدید EA Play | New EA Play Order
━━━━━━━━━━━━━━
👤 کاربر | User: {username}
🆔 آیدی | ID: {user.id}
🎮 پلن | Plan: {plat_label} • {plan_label}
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
            print(f"Error sending EA order to admin {admin_id}: {e}")

    return ConversationHandler.END


async def ea_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """لغو خرید EA و بازگشت به منوی اصلی."""
    query = update.callback_query
    await query.answer()
    lang = context.user_data.get("lang", "fa")

    text = "❌ خرید EA لغو شد." if lang == "fa" else "❌ EA purchase cancelled."
    keyboard = [[InlineKeyboardButton("🔙 بازگشت | Back", callback_data=f"main_menu_{lang}")]]
    try:
        await query.message.delete()
    except Exception:
        pass
    await query.message.chat.send_message(text, reply_markup=InlineKeyboardMarkup(keyboard))
    return ConversationHandler.END


def get_ea_conversation():
    return ConversationHandler(
        entry_points=[CallbackQueryHandler(ea_start, pattern="^ea_buy$")],
        states={
            EA_CHOOSE_PLAN: [
                CallbackQueryHandler(ea_choose_plan, pattern="^eaplan_"),
                CallbackQueryHandler(ea_cancel, pattern="^ea_cancel$"),
            ],
            EA_DISCOUNT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, ea_get_discount),
                CommandHandler("skip", ea_skip_discount),
                CallbackQueryHandler(ea_cancel, pattern="^ea_cancel$"),
            ],
            EA_PAYMENT: [
                CallbackQueryHandler(ea_choose_wallet, pattern="^eawallet_"),
                CallbackQueryHandler(ea_cancel, pattern="^ea_cancel$"),
            ],
            EA_RECEIPT: [
                MessageHandler(filters.PHOTO, ea_get_receipt),
                CallbackQueryHandler(ea_cancel, pattern="^ea_cancel$"),
            ],
            EA_TX: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, ea_get_tx),
                CallbackQueryHandler(ea_cancel, pattern="^ea_cancel$"),
            ],
        },
        fallbacks=[CommandHandler("cancel", lambda u, c: ConversationHandler.END)],
        allow_reentry=True
    )