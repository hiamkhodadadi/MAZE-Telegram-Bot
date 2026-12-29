from functools import wraps
from telegram.ext import ConversationHandler
from config import ADMINS


def admin_only(handler):
    @wraps(handler)
    async def guarded(update, context, *args, **kwargs):
        user = update.effective_user
        if user is None or user.id not in ADMINS:
            if update.callback_query:
                await update.callback_query.answer("Access denied", show_alert=True)
            elif update.effective_message:
                await update.effective_message.reply_text("Access denied")
            return ConversationHandler.END
        return await handler(update, context, *args, **kwargs)
    return guarded
