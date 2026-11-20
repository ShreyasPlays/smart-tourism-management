"""
/api/trips        - trip creation, budget, duration, agency selection
/api/itineraries  - day-wise itinerary items (add / remove / rename day)
"""
from datetime import date

from flask import Blueprint, g, jsonify, request
from sqlalchemy import text

from models.db import call_proc, execute, fetch_all, fetch_one, transaction
from services.agency_matcher import match_agencies
from services.trip_service import load_trip
from utils.auth import login_required
from utils.errors import ApiError
from utils.validators import Validator

bp = Blueprint("trips", __name__, url_prefix="/api")


@bp.get("/trips")
@login_required
def list_trips():
    rows = fetch_all("SELECT * FROM Tourist_Trip_Summary WHERE user_id = :u ORDER BY start_date DESC",
                     u=g.user["user_id"])
    today = date.today().isoformat()
    for r in rows:
        r["is_past"] = r["end_date"] < today
    return jsonify(rows)


@bp.post("/trips")
@login_required
def create_trip():
    """Create a trip (stored procedure CreateTrip makes one itinerary day per day).
    Optional `items` (e.g. from the recommendation page) are added straight away."""
    body = request.get_json(silent=True) or {}
    v = Validator(body)
    dest = v.integer("destination_id", min_value=1)
    title = v.string("title", required=False, max_len=120)
    start = v.date("start_date", future=True)
    end = v.date("end_date", future=True)
    budget = v.number("budget", min_value=500, max_value=10_000_000)
    travelers = v.integer("travelers", min_value=1, max_value=20, default=1)
    agency = v.integer("agency_id", required=False, min_value=1)
    if start and end and end < start:
        v.errors["end_date"] = "End date must be on or after the start date"
    if start and end and (end - start).days >= 30:
        v.errors["end_date"] = "A trip can be at most 30 days long"
    v.check()
    if not title:
        d = fetch_one("SELECT city FROM destination WHERE destination_id = :d", d=dest)
        title = f"Trip to {d['city']}" if d else "My trip"

    (trip_id,) = call_proc("CreateTrip", [g.user["user_id"], dest, title, start, end, budget, travelers, None], 1)

    warnings = []
    for it in body.get("items") or []:
        try:
            call_proc("AddItineraryItem", [g.user["user_id"], trip_id, int(it["day"]), it["item_type"],
                                           it.get("ref_id"), it.get("custom_title"), it.get("start_time"),
                                           it.get("estimated_cost")], 1)
        except Exception as e:  # keep the trip even if one suggested item is no longer valid
            warnings.append(f"Skipped '{it.get('name', it.get('ref_id'))}': {getattr(e, 'args', [None, e])[-1]}")
    if agency:
        try:
            _assign_agency(trip_id, agency)
        except ApiError as e:
            warnings.append(f"Agency not assigned: {e.message}")
    return jsonify({"message": "Trip created", "trip_id": trip_id, "warnings": warnings,
                    "trip": load_trip(trip_id, g.user["user_id"])}), 201


@bp.get("/trips/<int:tid>")
@login_required
def get_trip(tid):
    return jsonify(load_trip(tid, g.user["user_id"]))


@bp.put("/trips/<int:tid>")
@login_required
def update_trip(tid):
    trip = load_trip(tid, g.user["user_id"])
    v = Validator(request.get_json(silent=True))
    title = v.string("title", max_len=120, default=trip["title"], required=False) or trip["title"]
    budget = v.number("budget", required=False, min_value=500, default=trip["budget"])
    travelers = v.integer("travelers", required=False, min_value=1, max_value=20, default=trip["travelers"])
    start = v.date("start_date", required=False, default=date.fromisoformat(trip["start_date"]))
    end = v.date("end_date", required=False, default=date.fromisoformat(trip["end_date"]))
    status = v.choice("status", ["PLANNED", "BOOKED", "COMPLETED", "CANCELLED"], required=False, default=trip["status"])
    if start and end and end < start:
        v.errors["end_date"] = "End date must be on or after the start date"
    if start and end and (end - start).days >= 30:
        v.errors["end_date"] = "A trip can be at most 30 days long"
    v.check()
    new_days = (end - start).days + 1
    with transaction() as conn:
        # removing days that still have items would silently lose plans -> refuse
        busy = conn.execute(text("""SELECT COUNT(*) FROM itinerary_item ii JOIN itinerary i ON i.itinerary_id = ii.itinerary_id
                                     WHERE i.trip_id = :t AND i.day_number > :n"""), {"t": tid, "n": new_days}).scalar()
        if busy:
            raise ApiError(400, "Remove the items planned on the days you are cutting before shortening the trip")
        conn.execute(text("DELETE FROM itinerary WHERE trip_id = :t AND day_number > :n"), {"t": tid, "n": new_days})
        for day in range(1, new_days + 1):
            conn.execute(text("INSERT IGNORE INTO itinerary (trip_id, day_number, title) VALUES (:t, :d, :title)"),
                         {"t": tid, "d": day, "title": f"Day {day}"})
        conn.execute(text("""UPDATE trip SET title = :ti, budget = :b, travelers = :tr, start_date = :s, end_date = :e,
                                    status = :st WHERE trip_id = :t"""),
                     {"ti": title, "b": budget, "tr": travelers, "s": start, "e": end, "st": status, "t": tid})
    return jsonify({"message": "Trip updated", "trip": load_trip(tid, g.user["user_id"])})


@bp.delete("/trips/<int:tid>")
@login_required
def delete_trip(tid):
    trip = load_trip(tid, g.user["user_id"])
    active = fetch_one("""SELECT (SELECT COUNT(*) FROM hotel_booking WHERE trip_id = :t AND status = 'CONFIRMED')
                               + (SELECT COUNT(*) FROM event_booking WHERE trip_id = :t AND status = 'CONFIRMED') AS n""",
                       t=tid)["n"]
    if active:
        raise ApiError(400, "Cancel the confirmed bookings of this trip first")
    with transaction() as conn:
        _release_agency_slot(conn, trip)
        conn.execute(text("DELETE FROM trip WHERE trip_id = :t"), {"t": tid})
    return jsonify({"message": "Trip deleted"})


# ------------------------------------------------------- agency selection
@bp.get("/trips/<int:tid>/agencies")
@login_required
def trip_agencies(tid):
    trip = load_trip(tid, g.user["user_id"])
    themes = _trip_themes(trip)
    return jsonify(match_agencies(trip["destination_id"], date.fromisoformat(trip["start_date"]),
                                  date.fromisoformat(trip["end_date"]), trip["travelers"], trip["budget"], themes))


@bp.post("/trips/<int:tid>/agency")
@login_required
def choose_agency(tid):
    load_trip(tid, g.user["user_id"])
    v = Validator(request.get_json(silent=True))
    agency_id = v.integer("agency_id", min_value=1)
    v.check()
    _assign_agency(tid, agency_id)
    return jsonify({"message": "Travel agency assigned", "trip": load_trip(tid, g.user["user_id"])})


def _trip_themes(trip):
    rows = fetch_all("""SELECT c.name FROM user_interest ui JOIN category c ON c.category_id = ui.category_id
                         WHERE ui.user_id = :u
                        UNION
                        SELECT c.name FROM destination d JOIN category c ON c.category_id = d.category_id
                         WHERE d.destination_id = :d""", u=trip["user_id"], d=trip["destination_id"])
    return [r["name"] for r in rows]


def _release_agency_slot(conn, trip):
    if trip.get("agency_id"):
        conn.execute(text("""UPDATE agency_availability SET slots_available = slots_available + 1
                              WHERE agency_id = :a AND start_date <= :s AND end_date >= :e
                              ORDER BY start_date LIMIT 1"""),
                     {"a": trip["agency_id"], "s": trip["start_date"], "e": trip["end_date"]})


def _assign_agency(tid, agency_id):
    """Reserve one slot of the agency for the trip dates - row locked so two
    trips cannot take the agency's last slot at the same time."""
    with transaction() as conn:
        trip = conn.execute(text("SELECT * FROM trip WHERE trip_id = :t FOR UPDATE"), {"t": tid}).mappings().first()
        if trip["agency_id"] == agency_id:
            return
        ok = conn.execute(text("""SELECT 1 FROM travel_agency ta JOIN agency_service s ON s.agency_id = ta.agency_id
                                   WHERE ta.agency_id = :a AND ta.is_active AND s.destination_id = :d"""),
                          {"a": agency_id, "d": trip["destination_id"]}).first()
        if not ok:
            raise ApiError(400, "This agency is not available for the trip destination")
        window = conn.execute(text("""SELECT availability_id, slots_available FROM agency_availability
                                        WHERE agency_id = :a AND start_date <= :s AND end_date >= :e
                                          AND slots_available > 0
                                        ORDER BY start_date LIMIT 1 FOR UPDATE"""),
                              {"a": agency_id, "s": trip["start_date"], "e": trip["end_date"]}).mappings().first()
        if not window:
            raise ApiError(400, "This agency has no free slot for your travel dates")
        _release_agency_slot(conn, dict(trip))
        conn.execute(text("UPDATE agency_availability SET slots_available = slots_available - 1 "
                          "WHERE availability_id = :w"), {"w": window["availability_id"]})
        conn.execute(text("UPDATE trip SET agency_id = :a WHERE trip_id = :t"), {"a": agency_id, "t": tid})


@bp.delete("/trips/<int:tid>/agency")
@login_required
def remove_agency(tid):
    trip = load_trip(tid, g.user["user_id"])
    with transaction() as conn:
        _release_agency_slot(conn, trip)
        conn.execute(text("UPDATE trip SET agency_id = NULL WHERE trip_id = :t"), {"t": tid})
    return jsonify({"message": "Agency removed", "trip": load_trip(tid, g.user["user_id"])})


# ------------------------------------------------------------ itineraries
@bp.post("/itineraries")
@login_required
def add_item():
    v = Validator(request.get_json(silent=True))
    trip_id = v.integer("trip_id", min_value=1)
    day = v.integer("day", min_value=1, max_value=30)
    item_type = v.choice("item_type", ["ATTRACTION", "EVENT", "RESTAURANT", "CUSTOM"])
    ref_id = v.integer("ref_id", required=item_type in ("ATTRACTION", "EVENT", "RESTAURANT"), min_value=1)
    custom = v.string("custom_title", required=item_type == "CUSTOM", max_len=120)
    start_time = v.time("start_time")
    cost = v.number("estimated_cost", required=False, min_value=0, default=0)
    v.check()
    (item_id,) = call_proc("AddItineraryItem", [g.user["user_id"], trip_id, day, item_type, ref_id, custom,
                                                start_time, cost], 1)
    return jsonify({"message": "Added to itinerary", "item_id": item_id,
                    "trip": load_trip(trip_id, g.user["user_id"])}), 201


@bp.delete("/itineraries/items/<int:item_id>")
@login_required
def remove_item(item_id):
    row = fetch_one("""SELECT t.trip_id FROM itinerary_item ii JOIN itinerary i ON i.itinerary_id = ii.itinerary_id
                         JOIN trip t ON t.trip_id = i.trip_id WHERE ii.item_id = :id AND t.user_id = :u""",
                    id=item_id, u=g.user["user_id"])
    if not row:
        raise ApiError(404, "Itinerary item not found")
    execute("DELETE FROM itinerary_item WHERE item_id = :id", id=item_id)
    return jsonify({"message": "Removed from itinerary", "trip": load_trip(row["trip_id"], g.user["user_id"])})


@bp.put("/itineraries/<int:itinerary_id>")
@login_required
def update_day(itinerary_id):
    row = fetch_one("""SELECT t.trip_id FROM itinerary i JOIN trip t ON t.trip_id = i.trip_id
                        WHERE i.itinerary_id = :id AND t.user_id = :u""", id=itinerary_id, u=g.user["user_id"])
    if not row:
        raise ApiError(404, "Itinerary day not found")
    v = Validator(request.get_json(silent=True))
    title = v.string("title", required=False, max_len=120)
    notes = v.string("notes", required=False, max_len=255)
    v.check()
    execute("UPDATE itinerary SET title = COALESCE(:t, title), notes = :n WHERE itinerary_id = :id",
            t=title, n=notes, id=itinerary_id)
    return jsonify({"message": "Day updated", "trip": load_trip(row["trip_id"], g.user["user_id"])})
