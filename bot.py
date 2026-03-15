"""
🤖 TicketFlow Bot — Main Entry Point
======================================
Run: python bot.py
"""

import logging
import json
from aiohttp import web
from telegram import Update
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, filters, ConversationHandler
)
from config import BOT_TOKEN
from database import get_event
from paymob import verify_hmac, is_payment_successful
from database import confirm_booking_payment
from handlers.user_handlers import (
    start, show_events, select_event, initiate_booking,
    my_bookings, cancel_booking_handler, how_it_works,
    _send_ticket,
)
from handlers.admin_handlers import (
    admin_panel, add_event_start, add_event_name, add_event_date,
    add_event_venue, add_event_capacity, add_event_price, add_event_confirm,
    view_all_bookings, delete_event_handler, cancel_add_event,
    view_pending_payments, approve_payment, reject_payment,
)

logging.basicConfig(
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    level=logging.INFO
)
logging.getLogger("httpx").setLevel(logging.WARNING)

(EVENT_NAME, EVENT_DATE, EVENT_VENUE, EVENT_CAPACITY, EVENT_PRICE, EVENT_CONFIRM) = range(6)


def build_app() -> Application:
    app = Application.builder().token(BOT_TOKEN).build()

    # ── User commands ────────────────────────────────────────
    app.add_handler(CommandHandler("start",      start))
    app.add_handler(CommandHandler("events",     show_events))
    app.add_handler(CommandHandler("mybookings", my_bookings))

    # ── User inline buttons ──────────────────────────────────
    app.add_handler(CallbackQueryHandler(start,                   pattern="^start_menu$"))
    app.add_handler(CallbackQueryHandler(show_events,             pattern="^show_events$"))
    app.add_handler(CallbackQueryHandler(how_it_works,            pattern="^how_it_works$"))
    app.add_handler(CallbackQueryHandler(select_event,            pattern="^event_\\d+$"))
    app.add_handler(CallbackQueryHandler(initiate_booking,        pattern="^book_\\d+$"))
    app.add_handler(CallbackQueryHandler(my_bookings,             pattern="^my_bookings$"))
    app.add_handler(CallbackQueryHandler(cancel_booking_handler,  pattern="^cancel_\\d+$"))

    # ── Admin commands ───────────────────────────────────────
    app.add_handler(CommandHandler("admin", admin_panel))
    app.add_handler(CallbackQueryHandler(admin_panel,             pattern="^admin_panel$"))
    app.add_handler(CallbackQueryHandler(view_all_bookings,       pattern="^admin_bookings$"))
    app.add_handler(CallbackQueryHandler(view_pending_payments,   pattern="^admin_pending$"))
    app.add_handler(CallbackQueryHandler(approve_payment,         pattern="^approve_\\d+$"))
    app.add_handler(CallbackQueryHandler(reject_payment,          pattern="^reject_\\d+$"))
    app.add_handler(CallbackQueryHandler(delete_event_handler,    pattern="^(admin_delete_menu|del_event_\\d+)$"))

    # ── Add Event conversation ───────────────────────────────
    add_event_conv = ConversationHandler(
        entry_points=[CallbackQueryHandler(add_event_start, pattern="^admin_add_event$")],
        states={
            EVENT_NAME:     [MessageHandler(filters.TEXT & ~filters.COMMAND, add_event_name)],
            EVENT_DATE:     [MessageHandler(filters.TEXT & ~filters.COMMAND, add_event_date)],
            EVENT_VENUE:    [MessageHandler(filters.TEXT & ~filters.COMMAND, add_event_venue)],
            EVENT_CAPACITY: [MessageHandler(filters.TEXT & ~filters.COMMAND, add_event_capacity)],
            EVENT_PRICE:    [MessageHandler(filters.TEXT & ~filters.COMMAND, add_event_price)],
            EVENT_CONFIRM:  [CallbackQueryHandler(add_event_confirm,
                                                   pattern="^(confirm_add|cancel_add)$")],
        },
        fallbacks=[CommandHandler("cancel", cancel_add_event)],
        per_message=False,
    )
    app.add_handler(add_event_conv)

    return app


# ════════════════════════════════════════
#   Paymob Webhook Handler
# ════════════════════════════════════════

async def paymob_webhook(request: web.Request) -> web.Response:
    """
    Paymob sends a POST to this endpoint when a payment is completed.
    Set this URL in Paymob Dashboard → Settings → Notifications:
      http://YOUR_SERVER_IP:8080/paymob/webhook
    """
    try:
        data = await request.json()
    except Exception:
        return web.Response(status=400, text="Invalid JSON")

    # Verify signature
    if not verify_hmac(data):
        logging.warning("Paymob webhook: HMAC verification failed")
        return web.Response(status=403, text="Invalid signature")

    success, booking_id = is_payment_successful(data)

    if success and booking_id:
        logging.info(f"✅ Payment confirmed for booking #{booking_id}")

        # Confirm in DB
        confirm_booking_payment(booking_id)

        # Get booking details and send ticket
        from database import get_payment_by_booking
        payment = get_payment_by_booking(booking_id)
        if payment:
            event = get_event(payment["event_id"])
            if event:
                app = request.app["bot_app"]
                class _User:
                    id         = payment["user_id"]
                    first_name = payment["username"] or "Attendee"
                    username   = payment["username"]
                await _send_ticket(app.bot._application, _User(), event, booking_id)
    else:
        logging.info(f"❌ Payment failed/declined for booking #{booking_id}")

    return web.Response(status=200, text="OK")


# ════════════════════════════════════════
#   Entry Point
# ════════════════════════════════════════

if __name__ == "__main__":
    import asyncio

    print("🚀 Starting TicketFlow Bot...")
    bot_app = build_app()

    # Simple polling mode (no webhook server needed for local dev)
    print("✅ Bot is running... Press Ctrl+C to stop.")
    bot_app.run_polling(allowed_updates=["message", "callback_query"])
