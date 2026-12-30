"""Trip helpers: loading a full trip and estimating its total cost."""
import math

from models.db import fetch_all, fetch_one
from utils.formatters import format_inr, plural
from utils.errors import ApiError


def load_trip(trip_id, user_id=None):
    trip = fetch_one("""
        SELECT t.*, DATEDIFF(t.end_date, t.start_date) + 1 AS duration_days,
               d.name AS destination, d.city, d.state, d.avg_daily_cost,
               ta.name AS agency_name
          FROM trip t
          JOIN destination d ON d.destination_id = t.destination_id
          LEFT JOIN travel_agency ta ON ta.agency_id = t.agency_id
         WHERE t.trip_id = :t""", t=trip_id)
    if not trip or (user_id is not None and trip["user_id"] != user_id):
        raise ApiError(404, "Trip not found")
    days = fetch_all("""
        SELECT i.itinerary_id, i.day_number, i.title, i.notes,
               DATE_ADD(t.start_date, INTERVAL i.day_number - 1 DAY) AS plan_date
          FROM itinerary i JOIN trip t ON t.trip_id = i.trip_id
         WHERE i.trip_id = :t ORDER BY i.day_number""", t=trip_id)
    items = fetch_all("""
        SELECT ii.item_id, ii.itinerary_id, ii.item_type, ii.attraction_id, ii.event_id, ii.restaurant_id,
               ii.start_time, ii.estimated_cost,
               COALESCE(a.name, e.name, r.name, ii.custom_title) AS name,
               COALESCE(ca.name, ce.name, r.cuisine)             AS subtitle
          FROM itinerary_item ii
          JOIN itinerary i       ON i.itinerary_id = ii.itinerary_id
          LEFT JOIN attraction a ON a.attraction_id = ii.attraction_id
          LEFT JOIN category ca  ON ca.category_id = a.category_id
          LEFT JOIN event e      ON e.event_id = ii.event_id
          LEFT JOIN category ce  ON ce.category_id = e.category_id
          LEFT JOIN restaurant r ON r.restaurant_id = ii.restaurant_id
         WHERE i.trip_id = :t
         ORDER BY i.day_number, ii.start_time IS NULL, ii.start_time""", t=trip_id)
    for d in days:
        d["items"] = [it for it in items if it["itinerary_id"] == d["itinerary_id"]]
    trip["itinerary"] = days
    trip["estimate"] = estimate_cost(trip, items)
    trip["bookings"] = fetch_all("""
        SELECT * FROM All_Bookings b
         WHERE (b.booking_type = 'HOTEL' AND b.booking_id IN (SELECT booking_id FROM hotel_booking WHERE trip_id = :t))
            OR (b.booking_type = 'EVENT' AND b.booking_id IN (SELECT booking_id FROM event_booking WHERE trip_id = :t))
         ORDER BY b.service_date""", t=trip_id)
    return trip


def estimate_cost(trip, items):
    """Estimated trip cost: itinerary + stay + food/local + agency."""
    days, travelers = trip["duration_days"], trip["travelers"]
    nights = max(days - 1, 1)

    itinerary_cost = sum(i["estimated_cost"] for i in items) * travelers

    booked_stay = fetch_one("""SELECT IFNULL(SUM(total_amount),0) AS amt, COUNT(*) AS n FROM hotel_booking
                                WHERE trip_id = :t AND status <> 'CANCELLED'""", t=trip["trip_id"])
    if booked_stay["n"]:
        stay, stay_note = booked_stay["amt"], "from your hotel bookings"
    else:
        cheapest = fetch_one("""SELECT MIN(r.price_per_night) AS p FROM hotel h JOIN hotel_room r ON r.hotel_id = h.hotel_id
                                 WHERE h.destination_id = :d""", d=trip["destination_id"])["p"] or 2500
        rooms_needed = math.ceil(travelers / 2)
        stay = cheapest * nights * rooms_needed
        stay_note = f"estimate: cheapest room × {plural(nights, 'night')} × {plural(rooms_needed, 'room')}"

    food_local = trip["avg_daily_cost"] * days * travelers

    agency = 0
    if trip.get("agency_id"):
        s = fetch_one("SELECT price_per_day FROM agency_service WHERE agency_id = :a AND destination_id = :d",
                      a=trip["agency_id"], d=trip["destination_id"])
        agency = (s["price_per_day"] if s else 0) * days * travelers

    total = itinerary_cost + stay + food_local + agency
    budget = trip["budget"]
    return {
        "breakdown": [
            {"label": "Itinerary, transport & extras", "amount": round(itinerary_cost, 2), "note": "planned costs per person × travellers"},
            {"label": "Accommodation", "amount": round(stay, 2), "note": stay_note},
            {"label": "Food & local travel", "amount": round(food_local, 2),
             "note": f"{format_inr(trip['avg_daily_cost'])}/person/day"},
            {"label": "Travel agency", "amount": round(agency, 2),
             "note": trip.get("agency_name") or "no agency selected"},
        ],
        "total": round(total, 2), "budget": budget, "remaining": round(budget - total, 2),
        "within_budget": total <= budget, "used_pct": round(100 * total / budget, 1) if budget else None,
    }
