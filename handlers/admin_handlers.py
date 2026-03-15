"""
👑 Admin Handlers — Professional English
==========================================
Full admin panel:
  - Dashboard with stats
  - Add / Delete events
  - View all bookings
  - Manual ticket resend
"""

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes, ConversationHandler
from config import ADMIN_IDS
from database import (
    add_event, get_all_events, delete_event,
    get_all_bookings, get_event,
    confirm_booking_payment, reject_booking_payment,
)


(EVENT_NAME, EVENT_DATE, EVENT_VENUE, EVENT_CAPACITY, EVENT_PRICE, EVENT_CONFIRM) = range(6)


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


def _admin_blocked():
    return "⛔ *Access Denied*\n\nYou are not authorized to use admin commands."


# ════════════════════════════════════════
#   Dashboard
# ════════════════════════════════════════

async def admin_panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    if not is_admin(user_id):
        if update.message:
            await update.message.reply_text(_admin_blocked(), parse_mode="Markdown")
        return

    # Quick stats
    events   = get_all_events()
    bookings = get_all_bookings()
    confirmed = sum(1 for b in bookings if b["status"] == "confirmed")
    pending   = sum(1 for b in bookings if b["status"] == "pending")

    keyboard = [
        [InlineKeyboardButton("➕ Add New Event",       callback_data="admin_add_event")],
        [InlineKeyboardButton("📊 All Bookings",        callback_data="admin_bookings"),
         InlineKeyboardButton("🗑️ Delete Event",        callback_data="admin_delete_menu")],
        [InlineKeyboardButton("⏳ Pending Payments",    callback_data="admin_pending")],
    ]

    text = (
        "👑 *Admin Dashboard*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"📅 *Active Events:*    {len(events)}\n"
        f"✅ *Confirmed:*          {confirmed}\n"
        f"⏳ *Pending Payment:* {pending}\n"
        f"📋 *Total Bookings:*   {len(bookings)}\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Select an action below:"
    )

    if update.callback_query:
        await update.callback_query.answer()
        await update.callback_query.edit_message_text(
            text, parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
    else:
        await update.message.reply_text(
            text, parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )


# ════════════════════════════════════════
#   Add Event — ConversationHandler
# ════════════════════════════════════════

async def add_event_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if not is_admin(query.from_user.id):
        await query.edit_message_text(_admin_blocked(), parse_mode="Markdown")
        return ConversationHandler.END

    context.user_data["new_event"] = {}
    await query.edit_message_text(
        "➕ *Add New Event*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "Step *1 of 5* — Event Name\n\n"
        "Enter the name of the event:",
        parse_mode="Markdown"
    )
    return EVENT_NAME


async def add_event_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["new_event"]["name"] = update.message.text.strip()
    await update.message.reply_text(
        "Step *2 of 5* — Date & Time\n\n"
        "Enter the event date and time:\n"
        "_Example: Saturday, April 26, 2025 — 7:00 PM_",
        parse_mode="Markdown"
    )
    return EVENT_DATE


async def add_event_date(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["new_event"]["date"] = update.message.text.strip()
    await update.message.reply_text(
        "Step *3 of 5* — Venue\n\n"
        "Enter the event venue / location:",
        parse_mode="Markdown"
    )
    return EVENT_VENUE


async def add_event_venue(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["new_event"]["venue"] = update.message.text.strip()
    await update.message.reply_text(
        "Step *4 of 5* — Capacity\n\n"
        "Enter the total number of available seats:",
        parse_mode="Markdown"
    )
    return EVENT_CAPACITY


async def add_event_capacity(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        capacity = int(update.message.text.strip())
        if capacity <= 0:
            raise ValueError
    except ValueError:
        await update.message.reply_text("⚠️ Please enter a valid number greater than 0:")
        return EVENT_CAPACITY
    context.user_data["new_event"]["capacity"] = capacity
    await update.message.reply_text(
        "Step *5 of 5* — Ticket Price\n\n"
        "Enter the ticket price in EGP.\n"
        "_Enter `0` for a free event._",
        parse_mode="Markdown"
    )
    return EVENT_PRICE


async def add_event_price(update: Update, context: ContextTypes.DEFAULT_TYPE):
    try:
        price = float(update.message.text.strip())
        if price < 0:
            raise ValueError
    except ValueError:
        await update.message.reply_text("⚠️ Please enter a valid price (e.g. `150` or `0` for free):")
        return EVENT_PRICE

    context.user_data["new_event"]["price"] = price
    e          = context.user_data["new_event"]
    price_text = f"EGP {price:.0f}" if price > 0 else "FREE"

    summary = (
        "📋 *Review New Event*\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        f"🎪 *Name:*       {e['name']}\n"
        f"📅 *Date:*       {e['date']}\n"
        f"📍 *Venue:*      {e['venue']}\n"
        f"🪑 *Capacity:*  {e['capacity']} seats\n"
        f"💰 *Price:*      {price_text}\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "Confirm to publish this event?"
    )
    keyboard = [[
        InlineKeyboardButton("✅ Publish Event", callback_data="confirm_add"),
        InlineKeyboardButton("❌ Cancel",        callback_data="cancel_add"),
    ]]
    await update.message.reply_text(summary, parse_mode="Markdown",
                                    reply_markup=InlineKeyboardMarkup(keyboard))
    return EVENT_CONFIRM


async def add_event_confirm(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if query.data == "confirm_add":
        e = context.user_data["new_event"]
        add_event(e["name"], e["date"], e["venue"], e["capacity"], e["price"])
        text = (
            f"✅ *Event Published Successfully!*\n\n"
            f"🎪 *{e['name']}* is now live and accepting bookings."
        )
    else:
        text = "❌ *Event creation cancelled.*"

    context.user_data.pop("new_event", None)
    keyboard = [[InlineKeyboardButton("◀️ Back to Dashboard", callback_data="admin_panel")]]
    await query.edit_message_text(text, parse_mode="Markdown",
                                  reply_markup=InlineKeyboardMarkup(keyboard))
    return ConversationHandler.END


async def cancel_add_event(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data.pop("new_event", None)
    await update.message.reply_text("❌ Event creation cancelled.")
    return ConversationHandler.END


# ════════════════════════════════════════
#   View All Bookings
# ════════════════════════════════════════

async def view_all_bookings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if not is_admin(query.from_user.id):
        await query.edit_message_text(_admin_blocked(), parse_mode="Markdown")
        return

    bookings = get_all_bookings()
    if not bookings:
        text = "📊 *No bookings yet.*"
    else:
        status_icons = {"confirmed": "✅", "pending": "⏳", "cancelled": "❌"}
        text = f"📊 *All Bookings* (latest {len(bookings)})\n━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        for b in bookings:
            icon  = status_icons.get(b["status"], "❓")
            uname = f"@{b['username']}" if b["username"] else f"ID:{b['user_id']}"
            text += f"{icon} `#{b['id']:04d}` {uname}\n     ↳ {b['event_name']}\n\n"

    keyboard = [[InlineKeyboardButton("◀️ Dashboard", callback_data="admin_panel")]]
    await query.edit_message_text(text, parse_mode="Markdown",
                                  reply_markup=InlineKeyboardMarkup(keyboard))


# ════════════════════════════════════════
#   Pending Payments
# ════════════════════════════════════════

async def view_pending_payments(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if not is_admin(query.from_user.id):
        return

    from database import get_pending_payments
    payments = get_pending_payments()

    if not payments:
        text = "⏳ *No pending payments.*\n\nAll bookings are up to date! ✅"
        keyboard = [[InlineKeyboardButton("◀️ Dashboard", callback_data="admin_panel")]]
        await query.edit_message_text(text, parse_mode="Markdown",
                                      reply_markup=InlineKeyboardMarkup(keyboard))
        return

    text = f"⏳ *Pending Payments* ({len(payments)})\n━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
    keyboard = []
    for p in payments:
        uname = f"@{p['username']}" if p["username"] else f"ID:{p['user_id']}"
        text += (
            f"🔖 Booking `#{p['booking_id']:04d}`\n"
            f"   👤 {uname}\n"
            f"   🎪 {p['event_name']}\n"
            f"   💰 EGP {p['amount']:.0f}  •  {p['method'] or 'N/A'}\n\n"
        )
        keyboard.append([
            InlineKeyboardButton(f"✅ Approve #{p['booking_id']:04d}",
                                 callback_data=f"approve_{p['booking_id']}"),
            InlineKeyboardButton(f"❌ Reject",
                                 callback_data=f"reject_{p['booking_id']}"),
        ])

    keyboard.append([InlineKeyboardButton("◀️ Dashboard", callback_data="admin_panel")])
    await query.edit_message_text(text, parse_mode="Markdown",
                                  reply_markup=InlineKeyboardMarkup(keyboard))


async def approve_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin manually approves a payment"""
    query      = update.callback_query
    await query.answer()
    booking_id = int(query.data.split("_")[1])

    from database import get_payment_by_booking
    payment = get_payment_by_booking(booking_id)
    confirm_booking_payment(booking_id)

    # Notify user
    if payment:
        event = get_event(payment["event_id"])
        if event:
            from handlers.user_handlers import _send_ticket
            class FakeUser:
                id         = payment["user_id"]
                first_name = payment["username"] or "Attendee"
                username   = payment["username"]
            await _send_ticket(context, FakeUser(), event, booking_id)

    await query.edit_message_text(
        f"✅ *Payment approved for Booking #{booking_id:04d}*\n\nTicket sent to the user.",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("◀️ Dashboard", callback_data="admin_panel")
        ]])
    )


async def reject_payment(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Admin rejects a payment"""
    query      = update.callback_query
    await query.answer()
    booking_id = int(query.data.split("_")[1])

    from database import get_payment_by_booking
    payment = get_payment_by_booking(booking_id)
    reject_booking_payment(booking_id)

    # Notify user
    if payment:
        await context.bot.send_message(
            chat_id=payment["user_id"],
            text=(
                f"❌ *Payment Rejected — Booking #{booking_id:04d}*\n\n"
                "Unfortunately, your payment could not be verified.\n"
                "Your seat reservation has been released.\n\n"
                "Please try booking again or contact support."
            ),
            parse_mode="Markdown"
        )

    await query.edit_message_text(
        f"❌ *Booking #{booking_id:04d} rejected and cancelled.*",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("◀️ Dashboard", callback_data="admin_panel")
        ]])
    )


# ════════════════════════════════════════
#   Delete Event
# ════════════════════════════════════════

async def delete_event_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    if not is_admin(query.from_user.id):
        return

    if query.data == "admin_delete_menu":
        events = get_all_events()
        if not events:
            await query.edit_message_text(
                "No active events to delete.",
                reply_markup=InlineKeyboardMarkup([[
                    InlineKeyboardButton("◀️ Dashboard", callback_data="admin_panel")
                ]])
            )
            return
        keyboard = [
            [InlineKeyboardButton(f"🗑️ {e['name']} ({e['booked']}/{e['capacity']} booked)",
                                  callback_data=f"del_event_{e['id']}")]
            for e in events
        ]
        keyboard.append([InlineKeyboardButton("◀️ Dashboard", callback_data="admin_panel")])
        await query.edit_message_text(
            "🗑️ *Delete Event*\n\nSelect the event to delete:\n"
            "_⚠️ This will also remove all associated bookings._",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        return

    event_id = int(query.data.split("_")[2])
    event    = get_event(event_id)
    name     = event["name"] if event else "Unknown"
    delete_event(event_id)

    await query.edit_message_text(
        f"✅ *Event Deleted*\n\n*{name}* and all its bookings have been removed.",
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup([[
            InlineKeyboardButton("◀️ Dashboard", callback_data="admin_panel")
        ]])
    )
