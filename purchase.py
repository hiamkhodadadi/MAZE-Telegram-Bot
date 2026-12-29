from security import admin_only
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from config import ADMINS, PAYMENT_FA, WALLETS, SUPPORT_CONTACT
from database import get_connection
from datetime import datetime

CHOOSE_PLATFORM, DISCOUNT_CODE, CHOOSE_PAYMENT, WAIT_RECEIPT, WAIT_TX_LINK = range(5)

# سیستم امتیاز: هر خرید تاییدشده، و مرز جایزه
POINTS_PER_PURCHASE = 10
REWARD_THRESHOLD = 100



def format_price(amount, lang):
    """قیمت را با ارز مناسب زبان قالب‌بندی می‌کند."""
    if lang == "fa":
        return f"{int(round(amount)):,} تومان"
    else:
        return f"${round(amount, 2)}"


def cancel_keyboard(lang):
    """دکمه‌ی لغو خرید که به لیست اکانت‌های همان ظرفیت برمی‌گردد."""
    if lang == "fa":
        label = "❌ لغو خرید"
    else:
        label = "❌ Cancel"
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(label, callback_data="cancel_buy")]
    ])


async def buy_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    game_id = int(query.data.split("_")[1])
    context.user_data["game_id"] = game_id
    lang = context.user_data.get("lang", "fa")

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT ps4_toman, ps4_dollar, ps5_toman, ps5_dollar, capacity FROM games WHERE id = ?", (game_id,))
    row = cur.fetchone()
    conn.close()

    if not row:
        if lang == "fa":
            await query.message.chat.send_message("❌ این اکانت دیگر موجود نیست.")
        else:
            await query.message.chat.send_message("❌ This account is no longer available.")
        return ConversationHandler.END

    # ظرفیت این اکانت را نگه می‌داریم تا در مرحله‌ی بعد بدانیم رندوم است یا نه
    context.user_data["last_capacity"] = row[4]

    if lang == "fa":
        text = "🎮 لطفاً پلتفرم را انتخاب کنید:"
    else:
        text = "🎮 Please choose your platform:"

    keyboard = [
        [
            InlineKeyboardButton("🎮 PS4", callback_data="platform_ps4"),
            InlineKeyboardButton("🎮 PS5", callback_data="platform_ps5"),
        ],
        [InlineKeyboardButton("❌ لغو خرید" if lang == "fa" else "❌ Cancel", callback_data="cancel_buy")]
    ]

    await query.message.chat.send_message(text, reply_markup=InlineKeyboardMarkup(keyboard))
    return CHOOSE_PLATFORM


async def cancel_buy(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """دکمه‌ی لغو خرید: مکالمه را می‌بندد و به لیست اکانت‌های همان ظرفیت برمی‌گردد."""
    query = update.callback_query
    await query.answer()

    lang = context.user_data.get("lang", "fa")
    cap = context.user_data.get("last_capacity", 1)

    try:
        await query.message.delete()
    except Exception:
        pass

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, content FROM games WHERE capacity = ? ORDER BY created_at DESC", (cap,))
    games = cur.fetchall()
    conn.close()

    if not games:
        if lang == "fa":
            text = f"❌ در حال حاضر اکانتی برای ظرفیت {cap} موجود نیست."
        else:
            text = f"❌ No accounts available for Capacity {cap} at the moment."
        keyboard = [[InlineKeyboardButton("🔙 بازگشت | Back", callback_data=f"main_menu_{lang}")]]
        await query.message.chat.send_message(text, reply_markup=InlineKeyboardMarkup(keyboard))
        return ConversationHandler.END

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
    return ConversationHandler.END


async def choose_platform(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    platform = query.data.split("_")[1]  # ps4 یا ps5
    context.user_data["platform"] = platform
    lang = context.user_data.get("lang", "fa")
    game_id = context.user_data.get("game_id")

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT ps4_toman, ps4_dollar, ps5_toman, ps5_dollar FROM games WHERE id = ?", (game_id,))
    row = cur.fetchone()
    conn.close()

    if not row:
        if lang == "fa":
            await query.edit_message_text("❌ این اکانت دیگر موجود نیست.")
        else:
            await query.edit_message_text("❌ This account is no longer available.")
        return ConversationHandler.END

    ps4_toman, ps4_dollar, ps5_toman, ps5_dollar = row

    plat_name = "PS4" if platform == "ps4" else "PS5"

    # بررسی موجود بودن این پلتفرم
    if platform == "ps4":
        plat_toman, plat_dollar = ps4_toman, ps4_dollar
    else:
        plat_toman, plat_dollar = ps5_toman, ps5_dollar

    if not plat_toman and not plat_dollar:
        if lang == "fa":
            text = (
                f"❌ متاسفانه {plat_name} برای این اکانت موجود نیست.\n\n"
                f"لطفاً پلتفرم دیگری را انتخاب کنید:"
            )
        else:
            text = (
                f"❌ Sorry, {plat_name} is not available for this account.\n\n"
                f"Please choose another platform:"
            )
        keyboard = [
            [
                InlineKeyboardButton("🎮 PS4", callback_data="platform_ps4"),
                InlineKeyboardButton("🎮 PS5", callback_data="platform_ps5"),
            ],
            [InlineKeyboardButton("❌ لغو خرید" if lang == "fa" else "❌ Cancel", callback_data="cancel_buy")]
        ]
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
        return CHOOSE_PLATFORM

    if platform == "ps4":
        base_price = ps4_toman if lang == "fa" else ps4_dollar
    else:
        base_price = ps5_toman if lang == "fa" else ps5_dollar

    context.user_data["base_price"] = base_price
    price_text = format_price(base_price, lang)

    # اکانت رندوم (ظرفیت ۳): بدون کد تخفیف، مستقیم به مرحله‌ی پرداخت
    # ظرفیت ۳ (رندوم)، ۴ (پلاس)، ۵ (EA): بدون کد تخفیف، مستقیم به پرداخت
    is_random = context.user_data.get("last_capacity") in (3, 4, 5)
    if is_random:
        context.user_data["discount_percent"] = 0
        final_price = base_price
        context.user_data["final_price_value"] = final_price
        context.user_data["final_price_text"] = format_price(final_price, lang)

        if lang == "fa":
            await query.edit_message_text(
                f"✅ پلتفرم انتخاب شد: {plat_name}\n💰 مبلغ قابل پرداخت: {price_text}"
            )
            await query.message.chat.send_message(PAYMENT_FA, reply_markup=cancel_keyboard(lang))
            return WAIT_RECEIPT
        else:
            await query.edit_message_text(
                f"✅ Platform selected: {plat_name}\n💰 Amount to pay: {price_text}"
            )
            keyboard = [
                [InlineKeyboardButton("💵 USDT TRC20", callback_data="wallet_usdt_trc20")],
                [InlineKeyboardButton("💵 USDT BEP20", callback_data="wallet_usdt_bep20")],
                [InlineKeyboardButton("🪙 LTC", callback_data="wallet_ltc")],
                [InlineKeyboardButton("₿ BTC", callback_data="wallet_btc")],
                [InlineKeyboardButton("⚡ TRX", callback_data="wallet_trx")],
                [InlineKeyboardButton("❌ Cancel", callback_data="cancel_buy")],
            ]
            await query.message.chat.send_message(
                "💳 Choose your payment method:",
                reply_markup=InlineKeyboardMarkup(keyboard)
            )
            return CHOOSE_PAYMENT

    if lang == "fa":
        text = (
            f"✅ پلتفرم انتخاب شد: {plat_name}\n"
            f"💰 قیمت: {price_text}\n\n"
            f"🎟 آیا کد تخفیف دارید؟ وارد کنید یا /skip بزنید:"
        )
    else:
        text = (
            f"✅ Platform selected: {plat_name}\n"
            f"💰 Price: {price_text}\n\n"
            f"🎟 Do you have a discount code? Enter it or press /skip:"
        )

    await query.edit_message_text(text, reply_markup=cancel_keyboard(lang))
    return DISCOUNT_CODE


async def get_discount(update: Update, context: ContextTypes.DEFAULT_TYPE):
    code = update.message.text.strip()
    lang = context.user_data.get("lang", "fa")

    # فقط کدهای تخفیف از نوع «اکانت» اینجا معتبرند
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT id, percent FROM discounts
        WHERE code = ? AND discount_type = 'account'
          AND used_count < max_usage AND (expire_date IS NULL OR expire_date >= ?)
    """, (code, datetime.now().strftime("%Y-%m-%d")))
    discount = cur.fetchone()
    conn.close()

    if discount:
        context.user_data["discount_id"] = discount[0]
        context.user_data["discount_percent"] = discount[1]
        if lang == "fa":
            msg = f"✅ کد تخفیف {discount[1]}% اعمال شد!\n\n"
        else:
            msg = f"✅ Discount code applied! {discount[1]}% off!\n\n"
    else:
        context.user_data["discount_percent"] = 0
        if lang == "fa":
            msg = "❌ کد تخفیف نامعتبر است.\n\n"
        else:
            msg = "❌ Invalid discount code.\n\n"

    await update.message.reply_text(msg)
    await show_final_price(update, context)
    return await send_payment_info(update, context)


async def skip_discount(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["discount_percent"] = 0
    await show_final_price(update, context)
    return await send_payment_info(update, context)


async def show_final_price(update, context):
    lang = context.user_data.get("lang", "fa")
    base_price = context.user_data.get("base_price", 0)
    discount_percent = context.user_data.get("discount_percent", 0)

    final_price = base_price * (1 - discount_percent / 100)
    context.user_data["final_price_value"] = final_price
    context.user_data["final_price_text"] = format_price(final_price, lang)

    base_text = format_price(base_price, lang)
    final_text = format_price(final_price, lang)

    if discount_percent > 0:
        if lang == "fa":
            msg = (
                f"🧾 قیمت اصلی: {base_text}\n"
                f"🎟 تخفیف: {discount_percent}%\n"
                f"💰 قیمت نهایی: {final_text}"
            )
        else:
            msg = (
                f"🧾 Original price: {base_text}\n"
                f"🎟 Discount: {discount_percent}%\n"
                f"💰 Final price: {final_text}"
            )
    else:
        if lang == "fa":
            msg = f"💰 مبلغ قابل پرداخت: {final_text}"
        else:
            msg = f"💰 Amount to pay: {final_text}"

    await update.message.reply_text(msg)


async def send_payment_info(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = context.user_data.get("lang", "fa")

    if lang == "fa":
        await update.message.reply_text(PAYMENT_FA, reply_markup=cancel_keyboard(lang))
        return WAIT_RECEIPT
    else:
        keyboard = [
            [InlineKeyboardButton("💵 USDT TRC20", callback_data="wallet_usdt_trc20")],
            [InlineKeyboardButton("💵 USDT BEP20", callback_data="wallet_usdt_bep20")],
            [InlineKeyboardButton("🪙 LTC", callback_data="wallet_ltc")],
            [InlineKeyboardButton("₿ BTC", callback_data="wallet_btc")],
            [InlineKeyboardButton("⚡ TRX", callback_data="wallet_trx")],
            [InlineKeyboardButton("❌ Cancel", callback_data="cancel_buy")],
        ]
        await update.message.reply_text(
            "💳 Choose your payment method:",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return CHOOSE_PAYMENT


async def choose_wallet(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    wallet_key = query.data.split("_", 1)[1]
    wallet_name, wallet_address = WALLETS[wallet_key]

    await query.edit_message_text(
        f"💳 Payment Method: {wallet_name}\n\n"
        f"📋 Address:\n{wallet_address}\n\n"
        f"After sending, please send your receipt photo 👇",
        reply_markup=cancel_keyboard("en")
    )
    return WAIT_RECEIPT


async def get_receipt(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = context.user_data.get("lang", "fa")

    if not update.message.photo:
        if lang == "fa":
            await update.message.reply_text("❌ لطفاً عکس فیش را ارسال کنید:", reply_markup=cancel_keyboard(lang))
        else:
            await update.message.reply_text("❌ Please send a photo of your receipt:", reply_markup=cancel_keyboard(lang))
        return WAIT_RECEIPT

    context.user_data["receipt_photo"] = update.message.photo[-1].file_id

    if lang == "fa":
        return await save_order(update, context)
    else:
        await update.message.reply_text(
            "🔗 Now please send your transaction link:\n"
            "(e.g. https://tronscan.org/#/transaction/...)",
            reply_markup=cancel_keyboard("en")
        )
        return WAIT_TX_LINK


async def get_tx_link(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["tx_link"] = update.message.text.strip()
    return await save_order(update, context)


async def save_order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lang = context.user_data.get("lang", "fa")
    photo_id = context.user_data.get("receipt_photo")
    tx_link = context.user_data.get("tx_link", "-")
    user = update.message.from_user
    game_id = context.user_data.get("game_id")
    platform = context.user_data.get("platform", "-")
    discount_percent = context.user_data.get("discount_percent", 0)
    final_price_text = context.user_data.get("final_price_text", "-")

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO orders (user_id, game_id, platform, status, discount_percent, final_price, receipt_file, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        user.id, game_id, platform.upper(), "pending",
        discount_percent, final_price_text, photo_id,
        datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ))
    order_id = cur.lastrowid

    if discount_percent > 0 and context.user_data.get("discount_id"):
        cur.execute("UPDATE discounts SET used_count = used_count + 1 WHERE id = ?", (context.user_data["discount_id"],))

    # دریافت جزئیات اکانت اگر موجود باشد
    account_content = ""
    if game_id:
        cur.execute("SELECT content FROM games WHERE id = ?", (game_id,))
        account_result = cur.fetchone()
        if account_result:
            account_content = f"\n━━━━━━━━━━━━━━\n📋 تفاصیل اکانت | Account Details:\n{account_result[0]}\n━━━━━━━━━━━━━━"

    conn.commit()
    conn.close()

    if lang == "fa":
        await update.message.reply_text("✅ فیش شما دریافت شد. منتظر تایید ادمین باشید.")
    else:
        await update.message.reply_text("✅ Receipt and transaction link received. Please wait for admin approval.")

    username = f"@{user.username}" if user.username else user.full_name
    admin_text = f"""
🧾 سفارش جدید | New Order
━━━━━━━━━━━━━━
👤 کاربر | User: {username}
🆔 آیدی | ID: {user.id}
🎮 شناسه بازی | Game ID: {game_id}
🕹 پلتفرم | Platform: {platform.upper()}
🎟 تخفیف | Discount: {discount_percent}%
💰 قیمت نهایی | Final Price: {final_price_text}
🔢 شماره سفارش | Order: #{order_id}
🔗 TX Link: {tx_link}{account_content}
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
            await context.bot.send_photo(
                chat_id=admin_id,
                photo=photo_id,
                caption=admin_text,
                reply_markup=reply_markup
            )
        except Exception as e:
            print(f"Error sending to admin {admin_id}: {e}")

    return ConversationHandler.END


async def award_points_and_notify(context, user_id):
    """به کاربر امتیاز خرید می‌دهد و اگر از مرز ۱۰۰تایی جدید رد شد، به ادمین‌ها خبر می‌دهد.
    امتیاز ریست نمی‌شود؛ فقط جمع می‌شود. ستون rewarded_points نگه می‌دارد تا کدام مرز جایزه گرفته.
    """
    conn = get_connection()
    cur = conn.cursor()

    cur.execute("INSERT OR IGNORE INTO users (telegram_id, points, rewarded_points) VALUES (?, 0, 0)", (user_id,))
    cur.execute("SELECT points, rewarded_points, username, full_name FROM users WHERE telegram_id = ?", (user_id,))
    row = cur.fetchone()
    old_points = row[0] or 0
    rewarded = row[1] or 0
    username = row[2]
    full_name = row[3]

    new_points = old_points + POINTS_PER_PURCHASE
    cur.execute("UPDATE users SET points = ? WHERE telegram_id = ?", (new_points, user_id))
    conn.commit()
    conn.close()

    # آخرین مرز ۱۰۰تایی که کاربر به آن رسیده
    milestone = (new_points // REWARD_THRESHOLD) * REWARD_THRESHOLD
    # اگر مرز جدیدی رد شده که هنوز جایزه‌اش داده نشده، به ادمین خبر بده
    if milestone >= REWARD_THRESHOLD and milestone > rewarded:
        uname = f"@{username}" if username else (full_name or str(user_id))
        admin_msg = (
            "🎁 اعلان جایزه امتیاز\n"
            "━━━━━━━━━━━━━━\n"
            f"👤 کاربر: {uname}\n"
            f"🆔 آیدی: {user_id}\n"
            f"⭐ امتیاز کل: {new_points}\n"
            f"🏆 به مرز {milestone} امتیاز رسید!\n\n"
            "لطفاً یک کد تخفیف ۱۰۰٪ برای این کاربر بسازید و بدهید،\n"
            "سپس دکمه‌ی زیر را بزنید تا در سیستم ثبت شود."
        )
        keyboard = InlineKeyboardMarkup([
            [InlineKeyboardButton(f"✅ جایزه‌ی {milestone} امتیاز داده شد",
                                  callback_data=f"reward_given_{user_id}_{milestone}")]
        ])
        for admin_id in ADMINS:
            try:
                await context.bot.send_message(chat_id=admin_id, text=admin_msg, reply_markup=keyboard)
            except Exception as e:
                print(f"Error sending reward notice to admin {admin_id}: {e}")


@admin_only
async def reward_given(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """ادمین دکمه «جایزه داده شد» را زد؛ مرحله‌ی جایزه در دیتابیس ثبت می‌شود."""
    query = update.callback_query
    await query.answer()

    parts = query.data.split("_")  # reward_given_<user_id>_<milestone>
    target_user_id = int(parts[2])
    milestone = int(parts[3])

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT rewarded_points FROM users WHERE telegram_id = ?", (target_user_id,))
    row = cur.fetchone()
    current_rewarded = (row[0] or 0) if row else 0
    if milestone > current_rewarded:
        cur.execute("UPDATE users SET rewarded_points = ? WHERE telegram_id = ?", (milestone, target_user_id))
        conn.commit()
    conn.close()

    try:
        await query.edit_message_text(
            query.message.text + f"\n\n✅ ثبت شد: جایزه‌ی {milestone} امتیاز داده شد."
        )
    except Exception:
        pass


@admin_only
async def approve_order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    parts = query.data.split("_")
    order_id = parts[1]
    user_id = int(parts[2])

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE orders SET status = 'approved' WHERE id = ?", (order_id,))
    conn.commit()
    conn.close()

    await query.edit_message_caption(
        caption=query.message.caption + "\n\n✅ تایید شد | Approved",
        reply_markup=None
    )

    # ✨ امتیاز خرید به کاربر داده می‌شود و در صورت رسیدن به مرز، به ادمین خبر می‌رود
    await award_points_and_notify(context, user_id)

    try:
        review_button = InlineKeyboardMarkup([
            [InlineKeyboardButton("⭐ ثبت نظر | Leave a Review", callback_data="review_start")]
        ])
        await context.bot.send_message(
            chat_id=user_id,
            text="✅ پرداخت شما تایید شد!\n\n"
                 f"🎁 {POINTS_PER_PURCHASE} امتیاز به حساب شما اضافه شد.\n\n"
                 "برای دریافت اکانت به آیدی زیر پیام دهید 👇\n"
                 f"{SUPPORT_CONTACT}\n\n"
                 "✅ Your payment has been approved!\n\n"
                 f"🎁 {POINTS_PER_PURCHASE} points added to your account.\n\n"
                 "To receive your account, please message 👇\n"
                 f"{SUPPORT_CONTACT}",
            reply_markup=review_button
        )
    except Exception as e:
        print(f"Error sending approval to user: {e}")


@admin_only
async def reject_order(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    parts = query.data.split("_")
    order_id = parts[1]
    user_id = int(parts[2])

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE orders SET status = 'rejected' WHERE id = ?", (order_id,))
    conn.commit()
    conn.close()

    await query.edit_message_caption(
        caption=query.message.caption + "\n\n❌ رد شد | Rejected",
        reply_markup=None
    )

    try:
        await context.bot.send_message(
            chat_id=user_id,
            text="❌ پرداخت شما تایید نشد. لطفاً با پشتیبانی تماس بگیرید.\n\n"
                 f"{SUPPORT_CONTACT}\n\n"
                 "❌ Your payment was rejected. Please contact support.\n\n"
                 f"{SUPPORT_CONTACT}"
        )
    except Exception as e:
        print(f"Error sending rejection to user: {e}")


def get_purchase_conversation():
    return ConversationHandler(
        entry_points=[CallbackQueryHandler(buy_start, pattern="^buy_")],
        states={
            CHOOSE_PLATFORM: [
                CallbackQueryHandler(choose_platform, pattern="^platform_"),
                CallbackQueryHandler(cancel_buy, pattern="^cancel_buy$"),
            ],
            DISCOUNT_CODE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, get_discount),
                CommandHandler("skip", skip_discount),
                CallbackQueryHandler(cancel_buy, pattern="^cancel_buy$"),
            ],
            CHOOSE_PAYMENT: [
                CallbackQueryHandler(choose_wallet, pattern="^wallet_"),
                CallbackQueryHandler(cancel_buy, pattern="^cancel_buy$"),
            ],
            WAIT_RECEIPT: [
                MessageHandler(filters.PHOTO, get_receipt),
                CallbackQueryHandler(cancel_buy, pattern="^cancel_buy$"),
            ],
            WAIT_TX_LINK: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, get_tx_link),
                CallbackQueryHandler(cancel_buy, pattern="^cancel_buy$"),
            ],
        },
        fallbacks=[CommandHandler("cancel", lambda u, c: ConversationHandler.END)],
        allow_reentry=True
    )