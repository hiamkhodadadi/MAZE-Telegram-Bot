from security import admin_only
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from config import ADMINS
from database import get_connection
from datetime import datetime

# مراحل گفتگوی ثبت نظر
REVIEW_STARS, REVIEW_COMMENT = range(200, 202)


def stars_text(n):
    """ستاره‌ی پر و خالی بر اساس تعداد."""
    n = max(0, min(5, int(n)))
    return "⭐" * n + "☆" * (5 - n)


async def review_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """کاربر دکمه «ثبت نظر» را زد؛ از او خواسته می‌شود ستاره بدهد."""
    query = update.callback_query
    await query.answer()
    lang = context.user_data.get("lang", "fa")

    if lang == "fa":
        text = "⭐ به تجربه‌ی خرید خود چند ستاره می‌دهید؟"
    else:
        text = "⭐ How many stars for your purchase experience?"

    keyboard = [
        [InlineKeyboardButton("⭐", callback_data="revstar_1"),
         InlineKeyboardButton("⭐⭐", callback_data="revstar_2"),
         InlineKeyboardButton("⭐⭐⭐", callback_data="revstar_3")],
        [InlineKeyboardButton("⭐⭐⭐⭐", callback_data="revstar_4"),
         InlineKeyboardButton("⭐⭐⭐⭐⭐", callback_data="revstar_5")],
        [InlineKeyboardButton("❌ لغو | Cancel", callback_data="review_cancel")],
    ]
    try:
        await query.message.chat.send_message(text, reply_markup=InlineKeyboardMarkup(keyboard))
    except Exception:
        pass
    return REVIEW_STARS


async def review_stars(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    lang = context.user_data.get("lang", "fa")

    stars = int(query.data.split("_")[1])
    context.user_data["review_stars"] = stars

    if lang == "fa":
        text = (
            f"شما {stars_text(stars)} دادید.\n\n"
            "✍️ حالا نظرتان را بنویسید (یا /skip برای رد کردن):"
        )
    else:
        text = (
            f"You rated {stars_text(stars)}.\n\n"
            "✍️ Now write your comment (or /skip to skip):"
        )

    keyboard = [[InlineKeyboardButton("❌ لغو | Cancel", callback_data="review_cancel")]]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
    return REVIEW_COMMENT


async def review_comment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    comment = update.message.text.strip()
    return await save_review(update, context, comment)


async def review_skip_comment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    return await save_review(update, context, "")


async def save_review(update, context, comment):
    lang = context.user_data.get("lang", "fa")
    user = update.message.from_user
    stars = context.user_data.get("review_stars", 5)
    username = f"@{user.username}" if user.username else (user.full_name or str(user.id))

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO reviews (user_id, username, stars, comment, status, created_at)
        VALUES (?, ?, ?, ?, 'pending', ?)
    """, (user.id, username, stars, comment, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
    review_id = cur.lastrowid
    conn.commit()
    conn.close()

    if lang == "fa":
        await update.message.reply_text("✅ نظر شما ثبت شد و پس از تایید نمایش داده می‌شود. ممنون! 🙏")
    else:
        await update.message.reply_text("✅ Your review was submitted and will be shown after approval. Thanks! 🙏")

    # اطلاع به ادمین با دکمه‌های تایید/رد نمایش
    comment_line = comment if comment else "—"
    admin_text = (
        "📝 نظر جدید مشتری\n"
        "━━━━━━━━━━━━━━\n"
        f"👤 کاربر: {username}\n"
        f"🆔 آیدی: {user.id}\n"
        f"{stars_text(stars)}  ({stars}/5)\n"
        f"💬 نظر: {comment_line}\n"
        f"🔢 شماره نظر: #{review_id}\n"
        "━━━━━━━━━━━━━━\n"
        "آیا این نظر در بخش «نظرات مشتریان» نمایش داده شود؟"
    )
    keyboard = InlineKeyboardMarkup([
        [InlineKeyboardButton("✅ تایید نمایش", callback_data=f"revapprove_{review_id}"),
         InlineKeyboardButton("❌ رد", callback_data=f"revreject_{review_id}")]
    ])
    for admin_id in ADMINS:
        try:
            await context.bot.send_message(chat_id=admin_id, text=admin_text, reply_markup=keyboard)
        except Exception as e:
            print(f"Error sending review to admin {admin_id}: {e}")

    return ConversationHandler.END


async def review_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    lang = context.user_data.get("lang", "fa")
    text = "❌ ثبت نظر لغو شد." if lang == "fa" else "❌ Review cancelled."
    try:
        await query.edit_message_text(text)
    except Exception:
        pass
    return ConversationHandler.END


@admin_only
async def review_approve(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """ادمین نظر را برای نمایش عمومی تایید می‌کند."""
    query = update.callback_query
    await query.answer()
    review_id = int(query.data.split("_")[1])

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE reviews SET status = 'approved' WHERE id = ?", (review_id,))
    conn.commit()
    conn.close()

    try:
        await query.edit_message_text(query.message.text + "\n\n✅ تایید شد و نمایش داده می‌شود.")
    except Exception:
        pass


@admin_only
async def review_reject(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """ادمین نظر را رد می‌کند (نمایش داده نمی‌شود)."""
    query = update.callback_query
    await query.answer()
    review_id = int(query.data.split("_")[1])

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("UPDATE reviews SET status = 'rejected' WHERE id = ?", (review_id,))
    conn.commit()
    conn.close()

    try:
        await query.edit_message_text(query.message.text + "\n\n❌ رد شد (نمایش داده نمی‌شود).")
    except Exception:
        pass


async def show_reviews(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """نمایش نظرات تاییدشده به کاربران."""
    query = update.callback_query
    await query.answer()
    lang = context.user_data.get("lang", "fa")

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT username, stars, comment, created_at FROM reviews
        WHERE status = 'approved'
        ORDER BY created_at DESC
        LIMIT 15
    """)
    reviews = cur.fetchall()
    # میانگین امتیاز
    cur.execute("SELECT AVG(stars), COUNT(*) FROM reviews WHERE status = 'approved'")
    avg_row = cur.fetchone()
    conn.close()

    from handlers import safe_replace  # استفاده از همان تابع کمکی

    if not reviews:
        if lang == "fa":
            text = "⭐ هنوز نظری ثبت نشده است.\nشما اولین نفر باشید!"
        else:
            text = "⭐ No reviews yet.\nBe the first one!"
        keyboard = [[InlineKeyboardButton("🔙 بازگشت | Back", callback_data=f"main_menu_{lang}")]]
        await safe_replace(query, text, reply_markup=InlineKeyboardMarkup(keyboard))
        return

    avg = avg_row[0] or 0
    count = avg_row[1] or 0

    if lang == "fa":
        text = "⭐ نظرات مشتریان\n"
        text += f"میانگین امتیاز: {avg:.1f}/5 از {count} نظر\n"
        text += "━━━━━━━━━━━━━━\n\n"
    else:
        text = "⭐ Customer Reviews\n"
        text += f"Average: {avg:.1f}/5 from {count} reviews\n"
        text += "━━━━━━━━━━━━━━\n\n"

    for username, stars, comment, created_at in reviews:
        # نام کاربری را برای حریم خصوصی کوتاه نگه می‌داریم
        display_name = username if username else "کاربر"
        text += f"{stars_text(stars)}\n"
        if comment:
            text += f"💬 {comment}\n"
        text += f"👤 {display_name}\n"
        text += "━━━━━━━━━━━━━━\n"

    keyboard = [[InlineKeyboardButton("🔙 بازگشت | Back", callback_data=f"main_menu_{lang}")]]
    await safe_replace(query, text, reply_markup=InlineKeyboardMarkup(keyboard))


def get_review_conversation():
    return ConversationHandler(
        entry_points=[CallbackQueryHandler(review_start, pattern="^review_start$")],
        states={
            REVIEW_STARS: [
                CallbackQueryHandler(review_stars, pattern="^revstar_"),
                CallbackQueryHandler(review_cancel, pattern="^review_cancel$"),
            ],
            REVIEW_COMMENT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, review_comment),
                CommandHandler("skip", review_skip_comment),
                CallbackQueryHandler(review_cancel, pattern="^review_cancel$"),
            ],
        },
        fallbacks=[CommandHandler("cancel", lambda u, c: ConversationHandler.END)],
        allow_reentry=True
    )