"""API + database integration tests (Flask test client against real MySQL)."""
import threading
from datetime import date, timedelta

from models.db import fetch_one


def future(days):
    return (date.today() + timedelta(days=days)).isoformat()


# ----------------------------------------------------------------- auth
def test_register_login_profile(client):
    r = client.post("/api/auth/register", json={
        "full_name": "Test User", "email": "test.user@example.com", "password": "Secret123",
        "date_of_birth": "2000-06-15", "interests": [1, 3]})
    assert r.status_code == 201, r.get_json()
    body = r.get_json()
    assert body["user"]["age_group"] in ("Young Adult", "Adult")
    assert len(body["user"]["interests"]) == 2
    # password is stored hashed
    row = fetch_one("SELECT password_hash FROM users WHERE email = 'test.user@example.com'")
    assert row["password_hash"].startswith("pbkdf2:sha256") and "Secret123" not in row["password_hash"]
    # duplicate email
    r = client.post("/api/auth/register", json={
        "full_name": "Again", "email": "test.user@example.com", "password": "Secret123", "date_of_birth": "2000-01-01"})
    assert r.status_code == 409


def test_register_validation(client):
    r = client.post("/api/auth/register", json={"full_name": "A", "email": "bad", "password": "short",
                                                "date_of_birth": "2999-01-01"})
    assert r.status_code == 422
    assert set(r.get_json()["details"]) >= {"full_name", "email", "password", "date_of_birth"}


def test_login_wrong_password(client):
    r = client.post("/api/auth/login", json={"email": "tourist@smarttourism.com", "password": "nope12345"})
    assert r.status_code == 401


def test_protected_and_role_based_access(client, tourist):
    assert client.get("/api/trips").status_code == 401
    assert client.get("/api/admin/analytics", headers=tourist).status_code == 403


# ------------------------------------------------------------ exploration
def test_destination_search_filters_pagination(client):
    r = client.get("/api/destinations?state=Rajasthan&sort=rating")
    data = r.get_json()
    assert r.status_code == 200 and data["total"] >= 2
    assert all(d["state"] == "Rajasthan" for d in data["items"])
    r = client.get("/api/destinations?per_page=5&page=2").get_json()
    assert r["page"] == 2 and len(r["items"]) == 5
    assert client.get("/api/destinations?q=zzzznothing").get_json()["total"] == 0


def test_hotels_restaurants_events(client):
    h = client.get("/api/hotels?destination_id=2&sort=price").get_json()["items"]
    assert h and h == sorted(h, key=lambda x: x["min_price"])
    detail = client.get(f"/api/hotels/{h[0]['hotel_id']}").get_json()
    assert detail["rooms"]
    assert client.get("/api/restaurants?veg=1").get_json()["items"]
    events = client.get("/api/events").get_json()["items"]
    assert all(e["end_date"] >= date.today().isoformat() for e in events)


# ------------------------------------------------------------------ trips
def test_trip_itinerary_and_cost(client, tourist):
    r = client.post("/api/trips", headers=tourist, json={
        "destination_id": 2, "start_date": future(20), "end_date": future(22), "budget": 40000, "travelers": 2})
    assert r.status_code == 201, r.get_json()
    trip = r.get_json()["trip"]
    assert trip["duration_days"] == 3 and len(trip["itinerary"]) == 3
    attraction = client.get("/api/attractions?destination_id=2").get_json()["items"][0]
    r = client.post("/api/itineraries", headers=tourist, json={
        "trip_id": trip["trip_id"], "day": 1, "item_type": "ATTRACTION", "ref_id": attraction["attraction_id"]})
    assert r.status_code == 201
    trip = r.get_json()["trip"]
    assert trip["estimate"]["breakdown"][0]["amount"] == attraction["entry_fee"] * 2
    # duplicate attraction rejected by stored procedure
    r = client.post("/api/itineraries", headers=tourist, json={
        "trip_id": trip["trip_id"], "day": 2, "item_type": "ATTRACTION", "ref_id": attraction["attraction_id"]})
    assert r.status_code == 400 and "already" in r.get_json()["error"]
    # attraction from another destination rejected
    other = client.get("/api/attractions?destination_id=1").get_json()["items"][0]
    r = client.post("/api/itineraries", headers=tourist, json={
        "trip_id": trip["trip_id"], "day": 2, "item_type": "ATTRACTION", "ref_id": other["attraction_id"]})
    assert r.status_code == 400
    item_id = trip["itinerary"][0]["items"][0]["item_id"]
    assert client.delete(f"/api/itineraries/items/{item_id}", headers=tourist).status_code == 200


def test_trip_date_validation(client, tourist):
    r = client.post("/api/trips", headers=tourist, json={
        "destination_id": 2, "start_date": future(10), "end_date": future(5), "budget": 40000})
    assert r.status_code == 422


# -------------------------------------------------------- recommendations
def test_recommendations(client, tourist):
    r = client.post("/api/recommendations", headers=tourist, json={
        "budget": 60000, "start_date": future(30), "days": 4, "travelers": 2, "interests": [2, 7]})
    assert r.status_code == 200, r.get_json()
    d = r.get_json()
    assert d["tourist"]["age_group"]
    scores = [x["score"] for x in d["destinations"]]
    assert scores == sorted(scores, reverse=True)
    weights = sum(b["weight"] for b in d["destinations"][0]["breakdown"].values())
    assert abs(weights - 1.0) < 1e-9
    assert len(d["suggested_itinerary"]) == 4
    assert d["estimated_budget"]["total"] > 0


def test_agency_matching_rules(client, tourist):
    r = client.post("/api/recommendations/agencies", headers=tourist, json={
        "destination_id": 2, "start_date": future(15), "end_date": future(18), "travelers": 2, "budget": 50000})
    d = r.get_json()
    assert r.status_code == 200 and d["best"]
    # inactive agency (Closed Travels Ltd, rating 4.9) must never be chosen
    assert all(a["name"] != "Closed Travels Ltd" for a in d["ranking"])
    assert any("inactive" in " ".join(a["reasons"]) for a in d["ineligible"])
    ranks = [(a["score"], -a["estimated_cost"]) for a in d["ranking"]]
    assert ranks == sorted(ranks, reverse=True)
    assert d["summary"]


# ------------------------------------------------------ bookings/payments
def test_hotel_booking_payment_cancel_flow(client, tourist):
    room = fetch_one("SELECT room_id, available_rooms, price_per_night FROM hotel_room "
                     "WHERE available_rooms >= 3 AND room_id > 1 LIMIT 1")
    r = client.post("/api/bookings/hotel", headers=tourist, json={
        "room_id": room["room_id"], "check_in": future(10), "check_out": future(13), "rooms": 1, "guests": 2})
    assert r.status_code == 201, r.get_json()
    b = r.get_json()
    assert b["amount"] == room["price_per_night"] * 3
    after = fetch_one("SELECT available_rooms FROM hotel_room WHERE room_id = :r", r=room["room_id"])
    assert after["available_rooms"] == room["available_rooms"] - 1          # trigger decreased it

    r = client.post("/api/payments", headers=tourist, json={"payment_id": b["payment_id"], "method": "UPI",
                                                            "simulate_failure": True})
    assert r.get_json()["status"] == "FAILED"
    r = client.post("/api/payments", headers=tourist, json={"payment_id": b["payment_id"], "method": "CARD"})
    assert r.get_json()["status"] == "SUCCESSFUL" and len(r.get_json()["payment"]["transactions"]) == 2
    r = client.post("/api/payments", headers=tourist, json={"payment_id": b["payment_id"], "method": "CARD"})
    assert r.status_code == 400                                               # cannot pay twice

    r = client.post("/api/bookings/cancel", headers=tourist, json={"booking_type": "HOTEL",
                                                                   "booking_id": b["booking_id"]})
    assert r.status_code == 200 and r.get_json()["refund"] == b["amount"]
    after = fetch_one("SELECT available_rooms FROM hotel_room WHERE room_id = :r", r=room["room_id"])
    assert after["available_rooms"] == room["available_rooms"]               # trigger restored it
    hist = client.get("/api/bookings", headers=tourist).get_json()
    assert any(x["booking_id"] == b["booking_id"] and x["payment_status"] == "REFUNDED" for x in hist["items"])


def test_booking_validation(client, tourist):
    r = client.post("/api/bookings/hotel", headers=tourist, json={
        "room_id": 2, "check_in": future(5), "check_out": future(5)})
    assert r.status_code == 422
    r = client.post("/api/bookings/hotel", headers=tourist, json={
        "room_id": 2, "check_in": future(5), "check_out": future(6), "rooms": 1, "guests": 30})
    assert r.status_code in (400, 422)


def test_concurrent_last_room_no_double_booking(app):
    """Many threads try to book the single remaining room at once."""
    from models.db import call_proc, execute
    execute("UPDATE hotel_booking SET status = 'CANCELLED' WHERE room_id = 1 AND status = 'CONFIRMED'")
    results, barrier = [], threading.Barrier(6)

    def attempt(uid):
        barrier.wait()
        try:
            call_proc("BookHotel", [uid, 1, future(40), future(41), 1, 1, None], 3)
            results.append("ok")
        except Exception:
            results.append("refused")

    threads = [threading.Thread(target=attempt, args=(u,)) for u in range(2, 8)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert results.count("ok") == 1
    assert fetch_one("SELECT available_rooms FROM hotel_room WHERE room_id = 1")["available_rooms"] == 0


def test_event_booking(client, tourist):
    ev = fetch_one("SELECT event_id, tickets_available FROM event WHERE end_date >= CURDATE() "
                   "AND tickets_available > 10 LIMIT 1")
    r = client.post("/api/bookings/event", headers=tourist, json={"event_id": ev["event_id"], "tickets": 2})
    assert r.status_code == 201
    left = fetch_one("SELECT tickets_available FROM event WHERE event_id = :e", e=ev["event_id"])["tickets_available"]
    assert left == ev["tickets_available"] - 2


# ---------------------------------------------------------------- reviews
def test_review_updates_average_via_trigger(client, tourist):
    target = fetch_one("""SELECT h.hotel_id FROM hotel h WHERE NOT EXISTS
                          (SELECT 1 FROM review r WHERE r.hotel_id = h.hotel_id AND r.user_id = 2) LIMIT 1""")
    before = fetch_one("SELECT review_count FROM hotel WHERE hotel_id = :h", h=target["hotel_id"])
    r = client.post("/api/reviews", headers=tourist, json={"target_type": "HOTEL", "target_id": target["hotel_id"],
                                                           "rating": 5, "comment": "Great!"})
    assert r.status_code == 201
    assert r.get_json()["item_rating"]["review_count"] == before["review_count"] + 1
    r = client.post("/api/reviews", headers=tourist, json={"target_type": "HOTEL", "target_id": target["hotel_id"],
                                                           "rating": 4})
    assert r.status_code == 409                                              # one review per item
    assert client.post("/api/reviews", headers=tourist, json={"target_type": "HOTEL", "target_id": 1,
                                                              "rating": 9}).status_code == 422


# ------------------------------------------------------------------ admin
def test_admin_analytics_and_crud(client, admin):
    d = client.get("/api/admin/analytics", headers=admin).get_json()
    assert d["summary"]["revenue"] > 0 and len(d["monthly"]) == 12
    r = client.post("/api/admin/restaurants", headers=admin, json={
        "destination_id": 1, "name": "Admin Test Cafe", "cuisine": "Cafe", "price_range": "Budget",
        "avg_cost_for_two": 500})
    assert r.status_code == 201, r.get_json()
    rid = r.get_json()["id"]
    assert client.put(f"/api/admin/restaurants/{rid}", headers=admin, json={"avg_cost_for_two": 700}).status_code == 200
    assert client.delete(f"/api/admin/restaurants/{rid}", headers=admin).status_code == 200
    # referential integrity: a destination with bookings cannot be deleted silently? (cascade) -> users with bookings can't
    assert client.delete("/api/admin/users/2", headers=admin).status_code == 409
    r = client.post("/api/admin/rooms", headers=admin, json={"hotel_id": 1, "room_type": "Suite",
                                                             "price_per_night": 9000, "total_rooms": 3})
    assert r.status_code in (201, 409)
    assert client.get("/api/admin/views/Hotel_Availability", headers=admin).get_json()["rows"]
    assert client.get("/api/admin/audit", headers=admin).get_json()["total"] > 0
