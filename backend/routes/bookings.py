"""
/api/bookings  - hotel-room and event-ticket bookings, cancellation, history
/api/payments  - simulated payments (NO card numbers are stored)

The critical work is done inside MySQL stored procedures (BookHotel,
BookEvent, CancelBooking, MakePayment), each running in a transaction with
row locks, so double-booking is impossible even under concurrent requests.
"""
from flask import Blueprint, g, jsonify, request

from models.db import call_proc, fetch_all, fetch_one
from utils.auth import login_required
from utils.errors import ApiError
from utils.formatters import format_inr
from utils.validators import Validator

bp = Blueprint("bookings", __name__, url_prefix="/api")

METHODS = ["UPI", "CARD", "NETBANKING", "WALLET"]


def _booking_detail(btype, bid, user_id=None):
    if btype == "HOTEL":
        b = fetch_one("""
            SELECT hb.*, DATEDIFF(hb.check_out, hb.check_in) AS nights, r.room_type, r.price_per_night,
                   h.hotel_id, h.name AS hotel_name, h.address, h.phone, d.name AS destination, d.city,
                   p.payment_id, p.status AS payment_status, p.method, p.transaction_ref, p.paid_at
              FROM hotel_booking hb JOIN hotel_room r ON r.room_id = hb.room_id
              JOIN hotel h ON h.hotel_id = r.hotel_id JOIN destination d ON d.destination_id = h.destination_id
              LEFT JOIN payment p ON p.hotel_booking_id = hb.booking_id
             WHERE hb.booking_id = :b""", b=bid)
    elif btype == "EVENT":
        b = fetch_one("""
            SELECT eb.*, e.event_id, e.name AS event_name, e.venue, e.start_date, e.end_date, e.start_time,
                   e.ticket_price, d.name AS destination, d.city,
                   p.payment_id, p.status AS payment_status, p.method, p.transaction_ref, p.paid_at
              FROM event_booking eb JOIN event e ON e.event_id = eb.event_id
              JOIN destination d ON d.destination_id = e.destination_id
              LEFT JOIN payment p ON p.event_booking_id = eb.booking_id
             WHERE eb.booking_id = :b""", b=bid)
    else:
        raise ApiError(400, "Booking type must be HOTEL or EVENT")
    if not b or (user_id is not None and b["user_id"] != user_id):
        raise ApiError(404, "Booking not found")
    b["booking_type"] = btype
    return b


@bp.post("/bookings/hotel")
@login_required
def book_hotel():
    v = Validator(request.get_json(silent=True))
    room_id = v.integer("room_id", min_value=1)
    check_in = v.date("check_in", future=True)
    check_out = v.date("check_out")
    rooms = v.integer("rooms", min_value=1, max_value=10, default=1)
    guests = v.integer("guests", min_value=1, max_value=40, default=1)
    trip_id = v.integer("trip_id", required=False, min_value=1)
    if check_in and check_out and check_out <= check_in:
        v.errors["check_out"] = "Check-out must be after check-in"
    v.check()
    booking_id, payment_id, amount = call_proc(
        "BookHotel", [g.user["user_id"], room_id, check_in, check_out, rooms, guests, trip_id], 3)
    return jsonify({"message": "Room reserved - complete the payment to finish", "booking_id": booking_id,
                    "payment_id": payment_id, "amount": amount,
                    "booking": _booking_detail("HOTEL", booking_id)}), 201


@bp.post("/bookings/event")
@login_required
def book_event():
    v = Validator(request.get_json(silent=True))
    event_id = v.integer("event_id", min_value=1)
    tickets = v.integer("tickets", min_value=1, max_value=20, default=1)
    trip_id = v.integer("trip_id", required=False, min_value=1)
    v.check()
    booking_id, payment_id, amount = call_proc("BookEvent", [g.user["user_id"], event_id, tickets, trip_id], 3)
    return jsonify({"message": "Tickets reserved - complete the payment to finish", "booking_id": booking_id,
                    "payment_id": payment_id, "amount": amount,
                    "booking": _booking_detail("EVENT", booking_id)}), 201


@bp.post("/bookings/cancel")
@login_required
def cancel_booking():
    v = Validator(request.get_json(silent=True))
    btype = v.choice("booking_type", ["HOTEL", "EVENT"])
    bid = v.integer("booking_id", min_value=1)
    v.check()
    (refund,) = call_proc("CancelBooking", [btype, bid, g.user["user_id"]], 1)
    return jsonify({"message": "Booking cancelled" + (f" - {format_inr(refund, decimals=2)} will be refunded" if refund else ""),
                    "refund": refund, "booking": _booking_detail(btype, bid)})


@bp.get("/bookings")
@login_required
def booking_history():
    """Unified history from the All_Bookings view (UNION of hotel + event bookings)."""
    status = request.args.get("status")
    btype = request.args.get("type")
    where, p = ["b.user_id = :u"], {"u": g.user["user_id"]}
    if status in ("CONFIRMED", "CANCELLED", "COMPLETED"):
        where.append("b.booking_status = :s")
        p["s"] = status
    if btype in ("HOTEL", "EVENT"):
        where.append("b.booking_type = :t")
        p["t"] = btype
    rows = fetch_all(f"""SELECT b.*, d.name AS destination, d.city FROM All_Bookings b
                           JOIN destination d ON d.destination_id = b.destination_id
                          WHERE {' AND '.join(where)} ORDER BY b.booked_at DESC""", **p)
    totals = fetch_one("""SELECT COUNT(*) AS bookings,
                                 IFNULL(SUM(CASE WHEN payment_status='SUCCESSFUL' THEN total_amount END),0) AS spent,
                                 SUM(booking_status='CONFIRMED') AS upcoming,
                                 SUM(payment_status='PENDING') AS unpaid
                            FROM All_Bookings WHERE user_id = :u""", u=g.user["user_id"])
    return jsonify({"items": rows, "summary": totals})


@bp.get("/bookings/<btype>/<int:bid>")
@login_required
def booking_detail(btype, bid):
    b = _booking_detail(btype.upper(), bid, g.user["user_id"])
    if b.get("payment_id"):
        b["transactions"] = fetch_all("SELECT * FROM payment_transaction WHERE payment_id = :p ORDER BY attempt_no",
                                      p=b["payment_id"])
    return jsonify(b)


# ---------------------------------------------------------------- payments
@bp.post("/payments")
@login_required
def make_payment():
    """Simulated payment. `simulate_failure: true` lets you demo a declined payment.
    Only the method name is stored - never card numbers or CVV."""
    v = Validator(request.get_json(silent=True))
    payment_id = v.integer("payment_id", min_value=1)
    method = v.choice("method", METHODS)
    fail = v.boolean("simulate_failure")
    v.check()
    status, ref = call_proc("MakePayment", [payment_id, g.user["user_id"], method, not fail], 2)
    pay = fetch_one("SELECT * FROM payment WHERE payment_id = :p", p=payment_id)
    pay["transactions"] = fetch_all("SELECT * FROM payment_transaction WHERE payment_id = :p ORDER BY attempt_no",
                                    p=payment_id)
    ok = status == "SUCCESSFUL"
    return jsonify({"message": "Payment successful" if ok else "Payment failed - please try again",
                    "status": status, "transaction_ref": ref, "payment": pay})


@bp.get("/payments")
@login_required
def my_payments():
    return jsonify(fetch_all("""
        SELECT p.*, b.booking_type, b.item_name, b.booking_status, b.service_date
          FROM payment p
          JOIN All_Bookings b ON b.payment_id = p.payment_id
         WHERE p.user_id = :u ORDER BY p.created_at DESC""", u=g.user["user_id"]))


@bp.get("/payments/<int:pid>")
@login_required
def payment_detail(pid):
    p = fetch_one("""SELECT p.*, b.booking_type, b.booking_id, b.item_name, b.booking_status, b.service_date
                       FROM payment p JOIN All_Bookings b ON b.payment_id = p.payment_id
                      WHERE p.payment_id = :p AND p.user_id = :u""", p=pid, u=g.user["user_id"])
    if not p:
        raise ApiError(404, "Payment not found")
    p["transactions"] = fetch_all("SELECT * FROM payment_transaction WHERE payment_id = :p ORDER BY attempt_no", p=pid)
    return jsonify(p)
