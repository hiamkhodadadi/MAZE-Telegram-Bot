from security import admin_only
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    ContextTypes, ConversationHandler, CommandHandler,
    CallbackQueryHandler, MessageHandler, filters
)
from config import SUPPORT_ADMIN

# state ها
WAIT_USER_MESSAGE = 100   # منتظر متن پیام کاربر
WAIT_ADMIN_REPLY = 101    # منتظر متن پاسخ ادمین


# ---------------- سمت کاربر: ارسال پیام به پشتیبانی ----------------

async def support_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """کاربر دکمه «ارسال پیام به پشتیبانی» را زده است."""
    query = update.callback_query
    await query.answer()

    lang = context.user_data.get("lang", "fa")

    if lang == "fa":
        text = "✉️ پیام خود را بنویسید تا برای پشتیبانی ارسال شود:"
    else:
        text = "✉️ Please type your message to send to support:"

    cancel_label = "❌ انصراف" if lang == "fa" else "❌ Cancel"
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton(cancel_label, callback_data=f"support_cancel_{lang}")]
    ])

    try:
        await query.message.delete()
    except Exception:
        pass
    await query.message.chat.send_message(text, reply_markup=keyboard)
    return WAIT_USER_MESSAGE


async def support_receive_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """متن پیام کاربر دریافت شد؛ برای ادمین پشتیبانی ارسال می‌شود."""
    lang = context.user_data.get("lang", "fa")
    user = update.message.from_user
    user_text = update.message.text

    username = f"@{user.username}" if user.username else "ندارد"
    full_name = user.full_name or "-"

    admin_text = (
        "✉️ پیام جدید از کاربر\n"
        "━━━━━━━━━━━━━━\n"
        f"👤 نام: {full_name}\n"
        f"🆔 یوزرنیم: {username}\n"
        f"🔢 آیدی عددی: {user.id}\n"
        "━━━━━━━━━━━━━━\n"
        "📝 متن پیام:\n"
        f"{user_text}"
    )

    reply_keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("✏️ پاسخ به کاربر", callback_data=f"support_reply_{user.id}")]
    ])

    try:
        await context.bot.send_message(
            chat_id=SUPPORT_ADMIN,
            text=admin_text,
            reply_markup=reply_keyboard
        )
        if lang == "fa":
            await update.message.reply_text("✅ پیام شما برای پشتیبانی ارسال شد. به‌زودی پاسخ داده می‌شود.")
        else:
            await update.message.reply_text("✅ Your message has been sent to support. We'll reply soon.")
    except Exception as e:
        if lang == "fa":
            await update.message.reply_text("❌ ارسال پیام با خطا مواجه شد. لطفاً بعداً دوباره تلاش کنید.")
        else:
            await update.message.reply_text("❌ Failed to send message. Please try again later.")
        print(f"Error sending support message to admin: {e}")

    return ConversationHandler.END


async def support_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """کاربر ارسال پیام را لغو کرد."""
    query = update.callback_query
    await query.answer()
    lang = query.data.split("_")[2] if len(query.data.split("_")) > 2 else "fa"

    if lang == "fa":
        text = "❌ ارسال پیام لغو شد."
    else:
        text = "❌ Message cancelled."

    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("🔙 بازگشت | Back", callback_data=f"main_menu_{lang}")]
    ])
    try:
        await query.message.delete()
    except Exception:
        pass
    await query.message.chat.send_message(text, reply_markup=keyboard)
    return ConversationHandler.END


# ---------------- سمت ادمین: پاسخ به کاربر ----------------

@admin_only
async def admin_reply_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """ادمین دکمه «پاسخ به کاربر» را زده است."""
    query = update.callback_query
    await query.answer()

    target_user_id = int(query.data.split("_")[2])
    context.user_data["support_reply_to"] = target_user_id

    await query.message.reply_text(
        f"✏️ پاسخ خود را برای کاربر {target_user_id} بنویسید:",
        reply_markup=InlineKeyboardMarkup([
            [InlineKeyboardButton("❌ انصراف", callback_data="support_reply_cancel")]
        ])
    )
    return WAIT_ADMIN_REPLY


@admin_only
async def admin_reply_send(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """متن پاسخ ادمین دریافت شد؛ برای کاربر ارسال می‌شود."""
    target_user_id = context.user_data.get("support_reply_to")
    reply_text = update.message.text

    if not target_user_id:
        await update.message.reply_text("❌ خطا: کاربر مقصد مشخص نیست.")
        return ConversationHandler.END

    try:
        await context.bot.send_message(
            chat_id=target_user_id,
            text=(
                "📨 پاسخ پشتیبانی:\n"
                "━━━━━━━━━━━━━━\n"
                f"{reply_text}"
            )
        )
        await update.message.reply_text("✅ پاسخ شما برای کاربر ارسال شد.")
    except Exception as e:
        await update.message.reply_text(f"❌ ارسال پاسخ با خطا مواجه شد: {e}")
        print(f"Error sending admin reply to user: {e}")

    return ConversationHandler.END


@admin_only
async def admin_reply_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """ادمین پاسخ‌دادن را لغو کرد."""
    query = update.callback_query
    await query.answer()
    await query.message.reply_text("❌ پاسخ لغو شد.")
    return ConversationHandler.END


# ---------------- ConversationHandler ها ----------------

def get_support_user_conversation():
    """مکالمه سمت کاربر: از زدن دکمه پشتیبانی تا ارسال پیام."""
    return ConversationHandler(
        entry_points=[CallbackQueryHandler(support_start, pattern="^support_msg$")],
        states={
            WAIT_USER_MESSAGE: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, support_receive_message),
                CallbackQueryHandler(support_cancel, pattern="^support_cancel_"),
            ],
        },
        fallbacks=[CommandHandler("cancel", support_cancel)],
        allow_reentry=True,
    )


def get_support_admin_conversation():
    """مکالمه سمت ادمین: از زدن دکمه پاسخ تا ارسال پاسخ."""
    return ConversationHandler(
        entry_points=[CallbackQueryHandler(admin_reply_start, pattern=r"^support_reply_\d+$")],
        states={
            WAIT_ADMIN_REPLY: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, admin_reply_send),
                CallbackQueryHandler(admin_reply_cancel, pattern="^support_reply_cancel$"),
            ],
        },
        fallbacks=[CommandHandler("cancel", admin_reply_cancel)],
        allow_reentry=True,
    )