from telegram.ext import Application, CommandHandler, CallbackQueryHandler

from config import BOT_TOKEN, validate_config
from database import init_db

from plusplans import get_plus_plans_conversation

from handlers import (
    start,
    language_callback,
    check_join_callback,
    main_menu_callback,
    show_capacity,
    my_orders,
    my_points
)

from admin import (
    admin_panel,
    get_admin_conversation,
    delete_game_list,
    confirm_delete,
    delete_all_ask,
    delete_all_confirm,
    edit_game_list,
    edit_game_menu,
    get_edit_game_conversation,
    back_admin,
    admin_stats,
    admin_orders,
    show_orders_filter,
    send_backup
)

from purchase import (
    get_purchase_conversation,
    approve_order,
    reject_order,
    reward_given
)

from reviews import (
    get_review_conversation,
    show_reviews,
    review_approve,
    review_reject
)

from freegames import (
    free_games_menu,
    free_game_get,
    free_admin_menu,
    free_game_manage,
    free_delete_game,
    get_free_games_conversation
)

from autopost import (
    autopost_menu,
    autopost_toggle,
    autopost_del_list,
    autopost_delete,
    autopost_send_now,
    get_autopost_add_conversation,
    register_autopost_job
)

from forwarder import (
    get_forwarder_handler,
    register_forwarder_jobs
)

from discount import (
    discount_menu,
    discount_delete,
    confirm_delete_discount,
    get_discount_conversation
)

from support import (
    get_support_user_conversation,
    get_support_admin_conversation
)


def main():
    validate_config()
    init_db()

    app = Application.builder().token(BOT_TOKEN).build()

    # Commands
    app.add_handler(CommandHandler("start", start))
    app.add_handler(CommandHandler("admin", admin_panel))

    # Conversations
    app.add_handler(get_plus_plans_conversation())
    app.add_handler(get_admin_conversation())
    app.add_handler(get_purchase_conversation())
    app.add_handler(get_discount_conversation())
    app.add_handler(get_edit_game_conversation())

    # Support conversations (user -> admin, admin -> user)
    app.add_handler(get_support_user_conversation())
    app.add_handler(get_support_admin_conversation())

    # Plus purchase conversation

    # EA purchase conversation

    # Language
    app.add_handler(
        CallbackQueryHandler(
            language_callback,
            pattern="^lang_"
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            check_join_callback,
            pattern="^check_join_"
        )
    )

    # Main menu (back button)
    app.add_handler(
        CallbackQueryHandler(
            main_menu_callback,
            pattern="^main_menu_"
        )
    )

    # Capacity
    app.add_handler(
        CallbackQueryHandler(
            show_capacity,
            pattern="^cap_"
        )
    )

    # User Orders
    app.add_handler(
        CallbackQueryHandler(
            my_orders,
            pattern="^my_orders$"
        )
    )

    # User Points
    app.add_handler(
        CallbackQueryHandler(
            my_points,
            pattern="^my_points$"
        )
    )

    # Reward given (admin marks a milestone reward as delivered)
    app.add_handler(
        CallbackQueryHandler(
            reward_given,
            pattern="^reward_given_"
        )
    )

    # Reviews: conversation (user leaves a review), public display, admin approve/reject
    app.add_handler(get_review_conversation())
    app.add_handler(
        CallbackQueryHandler(show_reviews, pattern="^show_reviews$")
    )
    app.add_handler(
        CallbackQueryHandler(review_approve, pattern="^revapprove_")
    )
    app.add_handler(
        CallbackQueryHandler(review_reject, pattern="^revreject_")
    )

    # Free games: admin add conversation (games list + per-game accounts)
    app.add_handler(get_free_games_conversation())
    # Free games: user menu + claim
    app.add_handler(CallbackQueryHandler(free_games_menu, pattern="^free_games$"))
    app.add_handler(CallbackQueryHandler(free_game_get, pattern="^freeget_"))
    # Free games: admin menu + manage a game + delete
    app.add_handler(CallbackQueryHandler(free_admin_menu, pattern="^admin_free_games$"))
    app.add_handler(CallbackQueryHandler(free_game_manage, pattern="^freegame_"))
    app.add_handler(CallbackQueryHandler(free_delete_game, pattern="^freedelgame_"))

    # Auto-post to channel
    app.add_handler(get_autopost_add_conversation())
    app.add_handler(CallbackQueryHandler(autopost_menu, pattern="^admin_autopost$"))
    app.add_handler(CallbackQueryHandler(autopost_toggle, pattern="^autopost_toggle$"))
    app.add_handler(CallbackQueryHandler(autopost_del_list, pattern="^autopost_del_list$"))
    app.add_handler(CallbackQueryHandler(autopost_delete, pattern="^autopost_del_all$"))
    app.add_handler(CallbackQueryHandler(autopost_delete, pattern=r"^autopost_del_\d+$"))
    app.add_handler(CallbackQueryHandler(autopost_send_now, pattern="^autopost_now$"))

    # Auto-forward: new posts from source channel -> target channels
    app.add_handler(get_forwarder_handler())

    # Admin Orders
    app.add_handler(
        CallbackQueryHandler(
            admin_orders,
            pattern="^admin_orders$"
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            show_orders_filter,
            pattern="^orders_"
        )
    )

    # Approve / Reject
    app.add_handler(
        CallbackQueryHandler(
            approve_order,
            pattern="^approve_"
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            reject_order,
            pattern="^reject_"
        )
    )

    # Games
    app.add_handler(
        CallbackQueryHandler(
            delete_game_list,
            pattern="^admin_delete_game$"
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            confirm_delete,
            pattern="^confirm_delete_"
        )
    )

    # Bulk delete (all accounts of a capacity)
    app.add_handler(
        CallbackQueryHandler(
            delete_all_ask,
            pattern=r"^delall_\d+$"
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            delete_all_confirm,
            pattern=r"^delall_yes_\d+$"
        )
    )

    # Edit game
    app.add_handler(
        CallbackQueryHandler(
            edit_game_list,
            pattern="^admin_edit_game$"
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            edit_game_menu,
            pattern=r"^editgame_\d+$"
        )
    )

    # Discounts
    app.add_handler(
        CallbackQueryHandler(
            discount_menu,
            pattern="^admin_discounts$"
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            discount_delete,
            pattern="^discount_delete$"
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            confirm_delete_discount,
            pattern=r"^del_discount_\d+$"
        )
    )

    # Admin
    app.add_handler(
        CallbackQueryHandler(
            admin_stats,
            pattern="^admin_stats$"
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            back_admin,
            pattern="^back_admin$"
        )
    )

    app.add_handler(
        CallbackQueryHandler(
            send_backup,
            pattern="^admin_backup$"
        )
    )

    # ثبت job پست خودکار
    register_autopost_job(app)
    register_forwarder_jobs(app)

    print("Maze Store Bot Started")
    app.run_polling()


if __name__ == "__main__":
    main()