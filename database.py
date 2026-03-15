"""
🗄️ Database
=============
Tables:
  - events   → الفعاليات
  - bookings → الحجوزات (pending → confirmed)
  - payments → طلبات الدفع + screenshots
"""

import sqlite3
from config import DB_NAME


def get_connection():
    conn = sqlite3.connect(DB_NAME)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    cur  = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS events (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            name        TEXT    NOT NULL,
            date        TEXT    NOT NULL,
            venue       TEXT    NOT NULL,
            capacity    INTEGER NOT NULL,
            booked      INTEGER DEFAULT 0,
            price       REAL    DEFAULT 0,
            created_at  TEXT    DEFAULT (datetime('now'))
        )
    """)

    # status: pending → confirmed / cancelled
    cur.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id     INTEGER NOT NULL,
            username    TEXT,
            event_id    INTEGER NOT NULL,
            status      TEXT    DEFAULT 'pending',
            booked_at   TEXT    DEFAULT (datetime('now')),
            FOREIGN KEY (event_id) REFERENCES events(id)
        )
    """)

    # screenshot_id = file_id بتاع تيليجرام
    cur.execute("""
        CREATE TABLE IF NOT EXISTS payments (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            booking_id    INTEGER NOT NULL,
            user_id       INTEGER NOT NULL,
            username      TEXT,
            event_id      INTEGER NOT NULL,
            amount        REAL,
            method        TEXT,
            screenshot_id TEXT,
            status        TEXT    DEFAULT 'pending',
            created_at    TEXT    DEFAULT (datetime('now')),
            FOREIGN KEY (booking_id) REFERENCES bookings(id)
        )
    """)

    conn.commit()
    conn.close()
    print("✅ قاعدة البيانات جاهزة")


# ════════════════════════════════════
#   Events
# ════════════════════════════════════

def get_all_events():
    conn   = get_connection()
    events = conn.execute(
        "SELECT * FROM events WHERE capacity > booked ORDER BY date"
    ).fetchall()
    conn.close()
    return events


def get_event(event_id: int):
    conn  = get_connection()
    event = conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
    conn.close()
    return event


def add_event(name, date, venue, capacity, price):
    conn = get_connection()
    conn.execute(
        "INSERT INTO events (name, date, venue, capacity, price) VALUES (?,?,?,?,?)",
        (name, date, venue, capacity, price)
    )
    conn.commit()
    conn.close()


def delete_event(event_id: int):
    conn = get_connection()
    conn.execute("DELETE FROM events WHERE id = ?", (event_id,))
    conn.execute("DELETE FROM bookings WHERE event_id = ?", (event_id,))
    conn.execute("DELETE FROM payments WHERE event_id = ?", (event_id,))
    conn.commit()
    conn.close()


# ════════════════════════════════════
#   Bookings
# ════════════════════════════════════

def create_pending_booking(user_id: int, username: str, event_id: int):
    """
    ينشئ حجز بحالة pending (قبل الدفع)
    يرجع (True, booking_id) أو (False, reason)
    """
    conn = get_connection()

    # هل عنده حجز pending أو confirmed قبل كده؟
    existing = conn.execute(
        "SELECT id FROM bookings WHERE user_id=? AND event_id=? AND status IN ('pending','confirmed')",
        (user_id, event_id)
    ).fetchone()
    if existing:
        conn.close()
        return False, "already_booked"

    event = conn.execute("SELECT capacity, booked FROM events WHERE id=?", (event_id,)).fetchone()
    if not event or event["booked"] >= event["capacity"]:
        conn.close()
        return False, "no_seats"

    cur = conn.execute(
        "INSERT INTO bookings (user_id, username, event_id, status) VALUES (?,?,?,'pending')",
        (user_id, username, event_id)
    )
    # نحجز المقعد مبدئياً عشان محدش ياخده
    conn.execute("UPDATE events SET booked = booked + 1 WHERE id=?", (event_id,))
    conn.commit()
    booking_id = cur.lastrowid
    conn.close()
    return True, booking_id


def confirm_booking_payment(booking_id: int):
    """تأكيد الحجز بعد موافقة الأدمن على الدفع"""
    conn = get_connection()
    conn.execute("UPDATE bookings SET status='confirmed' WHERE id=?", (booking_id,))
    conn.execute("UPDATE payments SET status='approved' WHERE booking_id=?", (booking_id,))
    conn.commit()
    conn.close()


def reject_booking_payment(booking_id: int):
    """رفض الدفع وإلغاء الحجز وإرجاع المقعد"""
    conn     = get_connection()
    booking  = conn.execute("SELECT event_id FROM bookings WHERE id=?", (booking_id,)).fetchone()
    if booking:
        conn.execute("UPDATE bookings SET status='cancelled' WHERE id=?", (booking_id,))
        conn.execute("UPDATE payments SET status='rejected' WHERE booking_id=?", (booking_id,))
        conn.execute("UPDATE events SET booked = booked - 1 WHERE id=?", (booking["event_id"],))
    conn.commit()
    conn.close()


def get_user_bookings(user_id: int):
    conn     = get_connection()
    bookings = conn.execute("""
        SELECT b.id, b.status, b.booked_at,
               e.name, e.date, e.venue, e.price
        FROM bookings b
        JOIN events e ON b.event_id = e.id
        WHERE b.user_id = ?
        ORDER BY b.booked_at DESC
    """, (user_id,)).fetchall()
    conn.close()
    return bookings


def cancel_booking(booking_id: int, user_id: int):
    conn    = get_connection()
    booking = conn.execute(
        "SELECT event_id FROM bookings WHERE id=? AND user_id=? AND status IN ('pending','confirmed')",
        (booking_id, user_id)
    ).fetchone()
    if not booking:
        conn.close()
        return False
    conn.execute("UPDATE bookings SET status='cancelled' WHERE id=?", (booking_id,))
    conn.execute("UPDATE events SET booked = booked - 1 WHERE id=?", (booking["event_id"],))
    conn.commit()
    conn.close()
    return True


def get_all_bookings():
    conn     = get_connection()
    bookings = conn.execute("""
        SELECT b.id, b.user_id, b.username, b.status, b.booked_at,
               e.name as event_name
        FROM bookings b
        JOIN events e ON b.event_id = e.id
        ORDER BY b.booked_at DESC
        LIMIT 50
    """).fetchall()
    conn.close()
    return bookings


# ════════════════════════════════════
#   Payments
# ════════════════════════════════════

def create_payment(booking_id, user_id, username, event_id, amount, method, screenshot_id):
    conn = get_connection()
    conn.execute("""
        INSERT INTO payments (booking_id, user_id, username, event_id, amount, method, screenshot_id)
        VALUES (?,?,?,?,?,?,?)
    """, (booking_id, user_id, username, event_id, amount, method, screenshot_id))
    conn.commit()
    conn.close()


def get_pending_payments():
    """كل طلبات الدفع اللي محتاجة موافقة الأدمن"""
    conn     = get_connection()
    payments = conn.execute("""
        SELECT p.*, e.name as event_name, e.price,
               b.status as booking_status
        FROM payments p
        JOIN events e ON p.event_id = e.id
        JOIN bookings b ON p.booking_id = b.id
        WHERE p.status = 'pending'
        ORDER BY p.created_at DESC
    """).fetchall()
    conn.close()
    return payments


def get_payment_by_booking(booking_id: int):
    conn    = get_connection()
    payment = conn.execute(
        "SELECT * FROM payments WHERE booking_id=?", (booking_id,)
    ).fetchone()
    conn.close()
    return payment


init_db()
