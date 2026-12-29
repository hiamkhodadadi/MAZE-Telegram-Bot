from security import admin_only
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler, CommandHandler, CallbackQueryHandler, MessageHandler, filters
from config import ADMINS
from database import get_connection
from datetime import datetime, timedelta

LIFETIME_LIMIT = 1

ADD_GAMES_LIST = 300
ADD_ACCOUNT_TEXT = 301


async def free_games_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT g.id, g.name, COUNT(a.id)
        FROM free_games g
        LEFT JOIN free_accounts a ON a.game_id = g.id AND a.is_used = 0
        GROUP BY g.id, g.name
        ORDER BY g.created_at ASC
    """)
    games = cur.fetchall()
    conn.close()

    try:
        await query.message.delete()
    except Exception:
        pass

    if not games:
        keyboard = [[InlineKeyboardButton("🔙 Back", callback_data="main_menu_en")]]
        await query.message.chat.send_message(
            "🎁 Free Account\n━━━━━━━━━━━━━━\n\nNo free games available right now. Check back later!",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return

    user_id = query.from_user.id
    used, remaining = get_usage(user_id)

    text = (
        "🎁 Free Account\n"
        "━━━━━━━━━━━━━━\n"
        "Each user can claim 1 free account (one time only).\n"
        f"Remaining: {remaining}/{LIFETIME_LIMIT}\n"
        "━━━━━━━━━━━━━━\n\n"
        "Choose a game 👇"
    )

    keyboard = []
    for game_id, name, stock in games:
        if stock > 0:
            label = f"🎮 {name} ({stock} left)"
        else:
            label = f"🎮 {name} (Out of stock)"
        keyboard.append([InlineKeyboardButton(label, callback_data=f"freeget_{game_id}")])
    keyboard.append([InlineKeyboardButton("🔙 Back", callback_data="main_menu_en")])

    await query.message.chat.send_message(text, reply_markup=InlineKeyboardMarkup(keyboard))


def get_usage(user_id):
    """در کل چند بار برداشت کرده و آیا هنوز می‌تواند (هر کاربر فقط یک بار در کل)."""
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM free_claims WHERE user_id = ?", (user_id,))
    used = cur.fetchone()[0]
    conn.close()
    return used, max(0, LIFETIME_LIMIT - used)


async def free_game_get(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    user = query.from_user
    user_id = user.id
    game_id = int(query.data.split("_")[1])

    used, remaining = get_usage(user_id)
    if remaining <= 0:
        msg = (
            "⛔ You've already claimed your free account.\n\n"
            "Each user can claim only 1 free account (one time only)."
        )
        keyboard = [[InlineKeyboardButton("🔙 Back", callback_data="main_menu_en")]]
        try:
            await query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup(keyboard))
        except Exception:
            await query.message.chat.send_message(msg, reply_markup=InlineKeyboardMarkup(keyboard))
        return

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT name FROM free_games WHERE id = ?", (game_id,))
    grow = cur.fetchone()
    if not grow:
        conn.close()
        keyboard = [[InlineKeyboardButton("🔙 Back", callback_data="free_games")]]
        await query.edit_message_text("❌ This game is no longer available.", reply_markup=InlineKeyboardMarkup(keyboard))
        return
    game_name = grow[0]

    cur.execute("SELECT id, account_text FROM free_accounts WHERE game_id = ? AND is_used = 0 ORDER BY id ASC LIMIT 1", (game_id,))
    acc = cur.fetchone()

    if not acc:
        conn.close()
        msg = (
            f"⛔ {game_name} is out of stock.\n\n"
            "Please wait until it's restocked, or choose another game."
        )
        keyboard = [[InlineKeyboardButton("🔙 Back to games", callback_data="free_games")]]
        try:
            await query.edit_message_text(msg, reply_markup=InlineKeyboardMarkup(keyboard))
        except Exception:
            await query.message.chat.send_message(msg, reply_markup=InlineKeyboardMarkup(keyboard))
        return

    account_id, account_text = acc

    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur.execute("UPDATE free_accounts SET is_used = 1, used_by = ?, used_at = ? WHERE id = ?", (user_id, now, account_id))
    cur.execute("INSERT INTO free_claims (user_id, game_id, claimed_at) VALUES (?, ?, ?)", (user_id, game_id, now))
    conn.commit()
    conn.close()

    text = (
        f"🎮 {game_name}\n"
        "━━━━━━━━━━━━━━\n\n"
        f"{account_text}\n\n"
        "━━━━━━━━━━━━━━\n"
        "✅ Enjoy your free account!"
    )
    keyboard = [[InlineKeyboardButton("🔙 Back", callback_data="main_menu_en")]]
    try:
        await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))
    except Exception:
        await query.message.chat.send_message(text, reply_markup=InlineKeyboardMarkup(keyboard))

    uname = f"@{user.username}" if user.username else (user.full_name or "—")
    admin_text = (
        "🎁 برداشت اکانت رایگان\n"
        "━━━━━━━━━━━━━━\n"
        f"👤 نام: {uname}\n"
        f"🆔 آیدی عددی: {user_id}\n"
        f"🎮 بازی: {game_name}\n"
        f"🕐 زمان: {now}\n"
        "━━━━━━━━━━━━━━\n"
        "📋 اکانت برداشت‌شده (این را از لیست خود پاک کنید):\n"
        f"{account_text}\n"
        "━━━━━━━━━━━━━━"
    )
    for admin_id in ADMINS:
        try:
            await context.bot.send_message(chat_id=admin_id, text=admin_text)
        except Exception as e:
            print(f"Error notifying admin {admin_id} about free claim: {e}")


@admin_only
async def free_admin_menu(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT id, name FROM free_games ORDER BY created_at ASC")
    games = cur.fetchall()

    text = "🎁 مدیریت بازی‌های رایگان\n━━━━━━━━━━━━━━\n\n"
    keyboard = [[InlineKeyboardButton("➕ افزودن بازی (لیست)", callback_data="freeadmin_addgames")]]

    if not games:
        text += "هیچ بازی‌ای ثبت نشده است.\n\nبرای شروع، «افزودن بازی» را بزنید و لیست بازی‌ها را بفرستید."
    else:
        text += "روی هر بازی بزنید تا اکانت اضافه کنید یا موجودی را ببینید:\n\n"
        for gid, name in games:
            cur.execute("SELECT COUNT(*) FROM free_accounts WHERE game_id = ? AND is_used = 0", (gid,))
            stock = cur.fetchone()[0]
            keyboard.append([InlineKeyboardButton(f"🎮 {name}  (موجودی: {stock})", callback_data=f"freegame_{gid}")])
    conn.close()

    keyboard.append([InlineKeyboardButton("🔙 بازگشت", callback_data="back_admin")])
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))


@admin_only
async def free_game_manage(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    game_id = int(query.data.split("_")[1])
    context.user_data["fg_manage_id"] = game_id

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT name FROM free_games WHERE id = ?", (game_id,))
    row = cur.fetchone()
    if not row:
        conn.close()
        keyboard = [[InlineKeyboardButton("🔙 بازگشت", callback_data="admin_free_games")]]
        await query.edit_message_text("❌ این بازی یافت نشد.", reply_markup=InlineKeyboardMarkup(keyboard))
        return
    name = row[0]
    cur.execute("SELECT COUNT(*) FROM free_accounts WHERE game_id = ? AND is_used = 0", (game_id,))
    stock = cur.fetchone()[0]
    cur.execute("SELECT COUNT(*) FROM free_accounts WHERE game_id = ? AND is_used = 1", (game_id,))
    used = cur.fetchone()[0]
    conn.close()

    text = (
        f"🎮 {name}\n"
        "━━━━━━━━━━━━━━\n"
        f"📦 موجودی (استفاده‌نشده): {stock}\n"
        f"✅ استفاده‌شده: {used}\n"
        "━━━━━━━━━━━━━━\n\n"
        "برای افزودن اکانت، دکمه‌ی زیر را بزنید."
    )
    keyboard = [
        [InlineKeyboardButton("➕ افزودن اکانت", callback_data=f"freeaddacc_{game_id}")],
        [InlineKeyboardButton("🗑 حذف این بازی", callback_data=f"freedelgame_{game_id}")],
        [InlineKeyboardButton("🔙 بازگشت", callback_data="admin_free_games")],
    ]
    await query.edit_message_text(text, reply_markup=InlineKeyboardMarkup(keyboard))


@admin_only
async def free_delete_game(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    game_id = int(query.data.split("_")[1])

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("DELETE FROM free_accounts WHERE game_id = ?", (game_id,))
    cur.execute("DELETE FROM free_games WHERE id = ?", (game_id,))
    conn.commit()
    conn.close()

    keyboard = [[InlineKeyboardButton("🔙 بازگشت", callback_data="admin_free_games")]]
    await query.edit_message_text("✅ بازی و همه‌ی اکانت‌هایش حذف شد.", reply_markup=InlineKeyboardMarkup(keyboard))


@admin_only
async def add_games_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    cancel_kb = InlineKeyboardMarkup([[InlineKeyboardButton("❌ لغو", callback_data="freeadmin_cancel")]])
    await query.edit_message_text(
        "📝 لیست بازی‌ها را بفرستید (هر بازی در یک خط):\n\n"
        "مثال:\n"
        "Minecraft\n"
        "Red Dead Redemption 2\n"
        "Far Cry 5",
        reply_markup=cancel_kb
    )
    return ADD_GAMES_LIST


@admin_only
async def add_games_save(update: Update, context: ContextTypes.DEFAULT_TYPE):
    lines = [ln.strip() for ln in update.message.text.split("\n") if ln.strip()]
    if not lines:
        cancel_kb = InlineKeyboardMarkup([[InlineKeyboardButton("❌ لغو", callback_data="freeadmin_cancel")]])
        await update.message.reply_text("❌ لیست خالی بود. دوباره بفرستید:", reply_markup=cancel_kb)
        return ADD_GAMES_LIST

    conn = get_connection()
    cur = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    added = 0
    for name in lines:
        cur.execute("INSERT INTO free_games (name, created_at) VALUES (?, ?)", (name, now))
        added += 1
    conn.commit()
    conn.close()

    keyboard = [[InlineKeyboardButton("🔙 بازگشت به بازی‌های رایگان", callback_data="admin_free_games")]]
    await update.message.reply_text(
        f"✅ {added} بازی اضافه شد!\n\nحالا روی هر بازی بزنید تا برایش اکانت اضافه کنید.",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return ConversationHandler.END


@admin_only
async def add_account_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    game_id = int(query.data.split("_")[1])
    context.user_data["fg_add_acc_game"] = game_id

    conn = get_connection()
    cur = conn.cursor()
    cur.execute("SELECT name FROM free_games WHERE id = ?", (game_id,))
    row = cur.fetchone()
    conn.close()
    name = row[0] if row else "?"

    cancel_kb = InlineKeyboardMarkup([[InlineKeyboardButton("❌ لغو", callback_data="freeadmin_cancel")]])
    await query.edit_message_text(
        f"🎮 {name}\n\n"
        "📝 متن اکانت را بفرستید (همان چیزی که به کاربر داده می‌شود):\n\n"
        "مثال:\n"
        "email:password\n"
        "123456\n"
        "654321",
        reply_markup=cancel_kb
    )
    return ADD_ACCOUNT_TEXT


@admin_only
async def add_account_save(update: Update, context: ContextTypes.DEFAULT_TYPE):
    game_id = context.user_data.get("fg_add_acc_game")
    account_text = update.message.text.strip()

    conn = get_connection()
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO free_accounts (game_id, account_text, is_used, created_at) VALUES (?, ?, 0, ?)",
        (game_id, account_text, datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    )
    cur.execute("SELECT COUNT(*) FROM free_accounts WHERE game_id = ? AND is_used = 0", (game_id,))
    stock = cur.fetchone()[0]
    cur.execute("SELECT name FROM free_games WHERE id = ?", (game_id,))
    row = cur.fetchone()
    conn.commit()
    conn.close()
    name = row[0] if row else "?"

    keyboard = [
        [InlineKeyboardButton("➕ افزودن اکانت دیگر", callback_data=f"freeaddacc_{game_id}")],
        [InlineKeyboardButton("🔙 بازگشت", callback_data="admin_free_games")],
    ]
    await update.message.reply_text(
        f"✅ اکانت به «{name}» اضافه شد.\n📦 موجودی فعلی: {stock}",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
    return ConversationHandler.END


@admin_only
async def free_admin_cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    keyboard = [[InlineKeyboardButton("🔙 بازگشت", callback_data="admin_free_games")]]
    await query.edit_message_text("❌ لغو شد.", reply_markup=InlineKeyboardMarkup(keyboard))
    return ConversationHandler.END


def get_free_games_conversation():
    return ConversationHandler(
        entry_points=[
            CallbackQueryHandler(add_games_start, pattern="^freeadmin_addgames$"),
            CallbackQueryHandler(add_account_start, pattern="^freeaddacc_"),
        ],
        states={
            ADD_GAMES_LIST: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, add_games_save),
                CallbackQueryHandler(free_admin_cancel, pattern="^freeadmin_cancel$"),
            ],
            ADD_ACCOUNT_TEXT: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, add_account_save),
                CallbackQueryHandler(free_admin_cancel, pattern="^freeadmin_cancel$"),
            ],
        },
        fallbacks=[CommandHandler("cancel", lambda u, c: ConversationHandler.END)],
        allow_reentry=True
    )