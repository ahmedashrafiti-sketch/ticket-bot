"""
👤 User Handlers — Professional English
=========================================
Full flow:
  /start → Browse → Book → Pay (Paymob) → PDF Ticket sent automatically
"""

import os
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from database import (
    get_all_events, get_event,
    create_pending_booking, confirm_booking_payment,
    get_user_bookings, cancel_booking,
)
from ticket_generator import generate_ticket_pdf
from paymob import create_payment_url


# ════════════════════════════════════════
#   /start
# ════════════════════════════════════════

async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = [
        [InlineKeyboardButton("🎪  Browse Events",    callback_data="show_events")],
        [InlineKeyboardButton("🎟️  My Bookings",      callback_data="my_bookings")],
        [InlineKeyboardButton("ℹ️  How It Works",     callback_data="how_it_works")],
    ]
    text = (
        "🎟️ *Welcome to TicketFlow!*\n\n"
        "The fastest way to book event tickets\n"
        "— secure payment, instant e-ticket. ✨\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🔸 Browse & book in seconds\n"
        "🔸 Pay securely via card or Vodafone Cash\n"
        "🔸 Receive your PDF ticket instantly\n"
        "🔸 Manage & cancel anytime\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
        "What would you like to do? 👇"
    )
    if update.message:
        await update.message.reply_text(text, parse_mode="Markdown",
                                        reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        await update.callback_query.edit_message_text(text, parse_mode="Markdown",
                                                       reply_markup=InlineKeyboardMarkup(keyboard))


async def how_it_works(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    text = (
        "ℹ️ *How It Works*\n\n"
        "1️⃣ *Browse* available events\n"
        "2️⃣ *Select* your event and tap Book\n"
        "3️⃣ *Pay* securely via Paymob\n"
        "   (Credit Card • Vodafone Cash • InstaPay)\n"
        "4️⃣ *Receive* your PDF e-ticket instantly ✅\n\n"
        "━━━━━━━━━━━━━━━━━━━━━━━━\n"
        "🔒 *Payments are 100% secure*\n"
        "Processed by Paymob — Egypt's #1 payment gateway.\n"
        "We never store your card details."
    )
    keyboard = [[InlineKeyboardButton("🎪 Browse Events", callback_data="show_events"),
                 InlineKeyboardButton("◀️ Back",          callback_data="start_menu")]]
    await query.edit_message_text(text, parse_mode="Markdown",
                                  reply_markup=InlineKeyboardMarkup(keyboard))


# ════════════════════════════════════════
#   Browse Events
# ════════════════════════════════════════

async def show_events(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    if query:
        await query.answer()

    events = get_all_events()

    if not events:
        text = (
            "📭 *No Upcoming Events*\n\n"
            "There are no events available right now.\n"
            "Check back soon — something exciting is coming! 🔔"
        )
        keyboard = [
            [InlineKeyboardButton("🔄 Refresh",       callback_data="show_events")],
            [InlineKeyboardButton("◀️ Back to Menu",  callback_data="start_menu")],
        ]
        if query:
            await query.edit_message_text(text, parse_mode="Markdown",
                                          reply_markup=InlineKeyboardMarkup(keyboard))
        else:
            await update.message.reply_text(text, parse_mode="Markdown")
        return

    keyboard = []
    for e in events:
        remaining   = e["capacity"] - e["booked"]
        price_label = "FREE" if e["price"] == 0 else f"EGP {e['price']:.0f}"
        seats_icon  = "🔴" if remaining <= 5 else "🟡" if remaining <= 20 else "🟢"
        keyboard.append([InlineKeyboardButton(
            f"🎪 {e['name']}   {price_label}   {seats_icon} {remaining} left",
            callback_data=f"event_{e['id']}"
        )])
    keyboard.append([InlineKeyboardButton("🎟️ My Bookings", callback_data="my_bookings")])
    keyboard.append([InlineKeyboardButton("◀️ Menu",        callback_data="start_menu")])

    text = (
        f"🎪 *Events Available Now*\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"*{len(events)}* upcoming event{'s' if len(events) != 1 else ''} found.\n\n"
        f"🟢 = plenty of seats   🟡 = filling up   🔴 = almost sold out\n\n"
        "Tap an event to see details and book:"
    )
    if query:
        await query.edit_message_text(text, parse_mode="Markdown",
                                      reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        await update.message.reply_text(text, parse_mode="Markdown",
                                        reply_markup=InlineKeyboardMarkup(keyboard))


# ════════════════════════════════════════
#   Event Details
# ════════════════════════════════════════

async def select_event(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    event_id = int(query.data.split("_")[1])
    event    = get_event(event_id)
    if not event:
        await query.edit_message_text("❌ This event is no longer available.")
        return

    remaining   = event["capacity"] - event["booked"]
    booked_pct  = int((event["booked"] / event["capacity"]) * 100) if event["capacity"] else 0
    price_text  = f"EGP {event['price']:.0f}" if event["price"] > 0 else "🆓 FREE"

    # Seat availability bar
    filled = min(10, int(booked_pct / 10))
    bar    = "🟥" * filled + "⬜" * (10 - filled)

    # Urgency message
    if remaining == 0:
        urgency = "⛔ *Sold Out*"
    elif remaining <= 5:
        urgency = f"🔥 *Only {remaining} seat{'s' if remaining != 1 else ''} left!*"
    elif remaining <= 20:
        urgency = f"⚡ *{remaining} seats remaining — filling up fast!*"
    else:
        urgency = f"✅ *{remaining} seats available*"

    text = (
        f"🎪 *{event['name']}*\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"📅  *Date & Time:*\n"
        f"     {event['date']}\n\n"
        f"📍  *Venue:*\n"
        f"     {event['venue']}\n\n"
        f"💰  *Price:*   {price_text}\n\n"
        f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
        f"🪑  *Seat Availability*\n"
        f"{bar}  {booked_pct}% booked\n"
        f"{urgency}\n"
    )

    keyboard = []
    if remaining > 0:
        keyboard.append([InlineKeyboardButton("🎟️ Book Now — Secure Your Seat",
                                              callback_data=f"book_{event_id}")])
    keyboard.append([InlineKeyboardButton("◀️ Back to Events", callback_data="show_events")])

    await query.edit_message_text(text, parse_mode="Markdown",
                                  reply_markup=InlineKeyboardMarkup(keyboard))


# ════════════════════════════════════════
#   Book → Create Pending → Send Payment Link
# ════════════════════════════════════════

async def initiate_booking(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query    = update.callback_query
    await query.answer("Preparing your booking...")

    event_id = int(query.data.split("_")[1])
    user     = query.from_user
    username = user.username or user.first_name
    event    = get_event(event_id)

    if not event:
        await query.edit_message_text("❌ Event not found.")
        return

    # Create pending booking first (reserve the seat)
    success, result = create_pending_booking(user.id, username, event_id)

    if not success:
        if result == "already_booked":
            msg = (
                "⚠️ *Already Booked!*\n\n"
                "You already have an active booking for this event.\n"
                "Tap *My Bookings* to view your ticket."
            )
        elif result == "no_seats":
            msg = (
                "😔 *Sold Out!*\n\n"
                "The last seat was just taken.\n"
                "Check our other available events."
            )
        else:
            msg = "❌ Something went wrong. Please try again."
        await query.edit_message_text(msg, parse_mode="Markdown",
                                      reply_markup=InlineKeyboardMarkup([[
                                          InlineKeyboardButton("🎪 Browse Events",
                                                               callback_data="show_events")
                                      ]]))
        return

    booking_id = result

    # FREE event → confirm immediately, send ticket
    if event["price"] == 0:
        confirm_booking_payment(booking_id)
        await query.edit_message_text(
            "✅ *Booking Confirmed!*\n\nGenerating your free ticket...",
            parse_mode="Markdown"
        )
        await _send_ticket(context, user, event, booking_id)
        return

    # PAID event → generate Paymob payment URL
    await query.edit_message_text(
        "⏳ *Preparing secure payment...*\n\n_This will only take a second._",
        parse_mode="Markdown"
    )

    try:
        pay_url = await create_payment_url(
            amount     = event["price"],
            booking_id = booking_id,
            user_name  = user.first_name,
        )

        text = (
            f"💳 *Complete Your Payment*\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━\n"
            f"🎪 *Event:*      {event['name']}\n"
            f"💰 *Amount:*    EGP {event['price']:.0f}\n"
            f"🔖 *Booking:*   #{booking_id:04d}\n"
            f"━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
            f"Tap the button below to pay securely.\n"
            f"Accepts: 💳 Card  •  📱 Vodafone Cash  •  💸 InstaPay\n\n"
            f"⚡ Your ticket will be sent *automatically* once payment is confirmed."
        )
        keyboard = [
            [InlineKeyboardButton("💳 Pay Now — EGP {:.0f}".format(event["price"]),
                                  url=pay_url)],
            [InlineKeyboardButton("❌ Cancel Booking", callback_data=f"cancel_{booking_id}")],
        ]
        await query.edit_message_text(text, parse_mode="Markdown",
                                      reply_markup=InlineKeyboardMarkup(keyboard))

    except Exception as e:
        import logging
        logging.error(f"[Paymob ERROR] {type(e).__name__}: {e}", exc_info=True)
        # Paymob failed — cancel the pending booking and notify
        cancel_booking(booking_id, user.id)
        await query.edit_message_text(
            "❌ *Payment system temporarily unavailable.*\n\n"
            "Please try again in a few minutes.\n"
            "Your seat reservation has been released.",
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup([[
                InlineKeyboardButton("🔄 Try Again", callback_data=f"book_{event_id}")
            ]])
        )


# ════════════════════════════════════════
#   My Bookings
# ════════════════════════════════════════

async def my_bookings(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query   = update.callback_query
    user_id = query.from_user.id if query else update.message.from_user.id

    if query:
        await query.answer()

    bookings = get_user_bookings(user_id)

    if not bookings:
        text = (
            "📭 *No Bookings Found*\n\n"
            "You haven't booked any events yet.\n"
            "Discover what's on and grab your seat! 🎉"
        )
        keyboard = [
            [InlineKeyboardButton("🎪 Browse Events", callback_data="show_events")],
            [InlineKeyboardButton("◀️ Menu",          callback_data="start_menu")],
        ]
        if query:
            await query.edit_message_text(text, parse_mode="Markdown",
                                          reply_markup=InlineKeyboardMarkup(keyboard))
        else:
            await update.message.reply_text(text, parse_mode="Markdown",
                                            reply_markup=InlineKeyboardMarkup(keyboard))
        return

    text     = "🎟️ *My Bookings*\n━━━━━━━━━━━━━━━━━━━━━━━━\n\n"
    keyboard = []

    status_map = {
        "confirmed": ("✅", "Confirmed"),
        "pending":   ("⏳", "Awaiting Payment"),
        "cancelled": ("❌", "Cancelled"),
    }

    for b in bookings:
        icon, label = status_map.get(b["status"], ("❓", b["status"].title()))
        text += (
            f"{icon} *{b['name']}*\n"
            f"   📅 {b['date']}\n"
            f"   📍 {b['venue']}\n"
            f"   🔖 ID: `#{b['id']:04d}`   _Status: {label}_\n\n"
        )
        if b["status"] in ("confirmed", "pending"):
            keyboard.append([InlineKeyboardButton(
                f"❌ Cancel  {b['name'][:22]}",
                callback_data=f"cancel_{b['id']}"
            )])

    keyboard.append([InlineKeyboardButton("🎪 Browse Events", callback_data="show_events"),
                     InlineKeyboardButton("◀️ Menu",          callback_data="start_menu")])

    if query:
        await query.edit_message_text(text, parse_mode="Markdown",
                                      reply_markup=InlineKeyboardMarkup(keyboard))
    else:
        await update.message.reply_text(text, parse_mode="Markdown",
                                        reply_markup=InlineKeyboardMarkup(keyboard))


# ════════════════════════════════════════
#   Cancel Booking
# ════════════════════════════════════════

async def cancel_booking_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query      = update.callback_query
    await query.answer()

    booking_id = int(query.data.split("_")[1])
    success    = cancel_booking(booking_id, query.from_user.id)

    if success:
        text = (
            "✅ *Booking Cancelled*\n\n"
            "Your booking has been cancelled successfully.\n"
            "Any reserved seat has been released.\n\n"
            "_We hope to see you at a future event! 👋_"
        )
    else:
        text = "❌ *Unable to cancel.*\nThis booking may already be cancelled or doesn't belong to you."

    keyboard = [
        [InlineKeyboardButton("🎪 Browse Events", callback_data="show_events")],
        [InlineKeyboardButton("📋 My Bookings",   callback_data="my_bookings")],
    ]
    await query.edit_message_text(text, parse_mode="Markdown",
                                  reply_markup=InlineKeyboardMarkup(keyboard))


# ════════════════════════════════════════
#   Helper: Send Confirmed Ticket PDF
# ════════════════════════════════════════

async def _send_ticket(context, user, event, booking_id: int):
    """Send PDF ticket to user after payment confirmed"""
    try:
        event_dict = {
            "name":  event["name"],
            "date":  event["date"],
            "venue": event["venue"],
            "price": event["price"],
        }
        pdf_path = generate_ticket_pdf(booking_id, user.first_name, event_dict)

        caption = (
            f"🎟️ *Your E-Ticket is Ready!*\n\n"
            f"🎪 {event['name']}\n"
            f"📅 {event['date']}\n"
            f"🔖 Booking ID: `#{booking_id:04d}`\n\n"
            f"Please present this ticket at the entrance.\n"
            f"_See you there — enjoy the event! 🎉_"
        )
        with open(pdf_path, "rb") as f:
            await context.bot.send_document(
                chat_id=user.id,
                document=f,
                filename=f"TicketFlow_{booking_id:04d}.pdf",
                caption=caption,
                parse_mode="Markdown"
            )
        os.remove(pdf_path)

    except Exception:
        # Fallback text ticket
        price_text = f"EGP {event['price']:.0f}" if event["price"] > 0 else "FREE"
        await context.bot.send_message(
            chat_id=user.id,
            parse_mode="Markdown",
            text=(
                "━━━━━━━━━━━━━━━━━━━━━━━━\n"
                "🎟️  *YOUR E-TICKET*\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━\n"
                f"🔖  Booking ID:   `#{booking_id:04d}`\n"
                f"👤  Attendee:      {user.first_name}\n"
                f"🎪  Event:          {event['name']}\n"
                f"📅  Date:            {event['date']}\n"
                f"📍  Venue:          {event['venue']}\n"
                f"💰  Price:           {price_text}\n"
                "━━━━━━━━━━━━━━━━━━━━━━━━\n"
                "✅  *Status: CONFIRMED*\n"
                "_Present this message at the entrance._"
            )
        )

    keyboard = [
        [InlineKeyboardButton("📋 My Bookings",   callback_data="my_bookings")],
        [InlineKeyboardButton("🎪 More Events",   callback_data="show_events")],
    ]
    await context.bot.send_message(
        chat_id=user.id,
        text="What would you like to do next?",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )