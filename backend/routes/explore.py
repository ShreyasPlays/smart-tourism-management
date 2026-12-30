"""
Exploration APIs (public, no login needed):
  /api/home  /api/categories  /api/states
  /api/destinations  /api/attractions  /api/hotels  /api/restaurants  /api/events
All list endpoints support filters, sorting and pagination:
  ?page=1&per_page=12&sort=rating|price|popularity|name
"""
from datetime import date

from flask import Blueprint, jsonify, request

from models.db import fetch_all, fetch_one, paginate
from services.agency_profiles import get_trust_profile
from services.online_places import online_places
from utils.errors import ApiError
from utils.validators import arg_float, arg_int

bp = Blueprint("explore", __name__, url_prefix="/api")


def _page_args():
    return arg_int(request.args, "page", 1, 1), arg_int(request.args, "per_page", 12, 1, 100)


def _sort(options, default):
    """Map a whitelisted ?sort= value to an ORDER BY clause (prevents SQL injection)."""
    return options.get(request.args.get("sort", default), options[default])


# ------------------------------------------------------------------ meta
@bp.get("/health")
def health():
    return jsonify({"status": "ok", "database": fetch_one("SELECT DATABASE() AS db, VERSION() AS version")})


@bp.get("/categories")
def categories():
    return jsonify(fetch_all("SELECT category_id, name, icon FROM category ORDER BY name"))


@bp.get("/states")
def states():
    return jsonify([r["state"] for r in fetch_all("SELECT DISTINCT state FROM destination ORDER BY state")])


@bp.get("/home")
def home():
    return jsonify({
        "featured": fetch_all("""SELECT d.destination_id, d.name, d.city, d.state, d.description, d.avg_rating,
                                        d.review_count, d.avg_daily_cost, c.name AS category, c.icon
                                   FROM destination d JOIN category c ON c.category_id = d.category_id
                                  WHERE d.is_featured ORDER BY d.popularity_score DESC LIMIT 6"""),
        "popular_attractions": fetch_all("""
            SELECT a.attraction_id, a.name, a.entry_fee, a.avg_rating, d.name AS destination, d.city,
                   c.name AS category, c.icon
              FROM attraction a JOIN destination d ON d.destination_id = a.destination_id
              JOIN category c ON c.category_id = a.category_id
             ORDER BY a.popularity_score DESC, a.avg_rating DESC LIMIT 8"""),
        "upcoming_events": fetch_all("""
            SELECT e.event_id, e.name, e.start_date, e.end_date, e.ticket_price, e.tickets_available,
                   d.name AS destination, d.city, c.name AS category, c.icon
              FROM event e JOIN destination d ON d.destination_id = e.destination_id
              JOIN category c ON c.category_id = e.category_id
             WHERE e.end_date >= CURDATE() ORDER BY e.start_date LIMIT 6"""),
        "stats": fetch_one("""SELECT (SELECT COUNT(*) FROM destination) AS destinations,
                                     (SELECT COUNT(*) FROM attraction) AS attractions,
                                     (SELECT COUNT(*) FROM hotel) AS hotels,
                                     (SELECT COUNT(*) FROM users WHERE role='TOURIST') AS tourists"""),
    })


# ------------------------------------------------------------ destinations
@bp.get("/destinations")
def destinations():
    a = request.args
    where, p = ["1=1"], {}
    if a.get("q"):
        where.append("(d.name LIKE :q OR d.city LIKE :q OR d.state LIKE :q OR d.description LIKE :q)")
        p["q"] = f"%{a['q'].strip()}%"
    if a.get("state"):
        where.append("d.state = :state")
        p["state"] = a["state"]
    if a.get("city"):
        where.append("d.city LIKE :city")
        p["city"] = f"%{a['city'].strip()}%"
    if a.get("category"):
        where.append("(d.category_id = :cat OR EXISTS (SELECT 1 FROM attraction x WHERE x.destination_id = "
                     "d.destination_id AND x.category_id = :cat))")
        p["cat"] = arg_int(a, "category")
    if arg_float(a, "max_budget") is not None:
        where.append("d.avg_daily_cost <= :mb")
        p["mb"] = arg_float(a, "max_budget")
    if arg_float(a, "min_rating") is not None:
        where.append("d.avg_rating >= :mr")
        p["mr"] = arg_float(a, "min_rating")
    sql = f"""SELECT d.destination_id, d.name, d.city, d.state, d.description, d.best_time_to_visit,
                     d.avg_daily_cost, d.popularity_score, d.avg_rating, d.review_count, d.is_featured,
                     c.name AS category, c.icon,
                     (SELECT COUNT(*) FROM attraction x WHERE x.destination_id = d.destination_id) AS attractions,
                     (SELECT COUNT(*) FROM hotel h WHERE h.destination_id = d.destination_id) AS hotels
                FROM destination d JOIN category c ON c.category_id = d.category_id
               WHERE {' AND '.join(where)}"""
    order = _sort({"popularity": "popularity_score DESC", "rating": "avg_rating DESC, review_count DESC",
                   "price": "avg_daily_cost ASC", "price_desc": "avg_daily_cost DESC", "name": "name ASC"},
                  "popularity")
    return jsonify(paginate(sql, p, *_page_args(), order))


@bp.get("/destinations/<int:did>")
def destination_detail(did):
    d = fetch_one("""SELECT d.*, c.name AS category, c.icon FROM destination d
                       JOIN category c ON c.category_id = d.category_id WHERE d.destination_id = :id""", id=did)
    if not d:
        raise ApiError(404, "Destination not found")
    d["attractions"] = fetch_all("""SELECT a.*, c.name AS category, c.icon FROM attraction a
                                      JOIN category c ON c.category_id = a.category_id
                                     WHERE a.destination_id = :id ORDER BY a.popularity_score DESC""", id=did)
    d["hotels"] = fetch_all("""SELECT h.hotel_id, h.name, h.star_rating, h.avg_rating, h.review_count,
                                      MIN(r.price_per_night) AS min_price, SUM(r.available_rooms) AS rooms_free
                                 FROM hotel h JOIN hotel_room r ON r.hotel_id = h.hotel_id
                                WHERE h.destination_id = :id GROUP BY h.hotel_id ORDER BY h.avg_rating DESC""", id=did)
    d["restaurants"] = fetch_all("SELECT * FROM restaurant WHERE destination_id = :id ORDER BY avg_rating DESC", id=did)
    d["events"] = fetch_all("""SELECT e.*, c.name AS category FROM event e JOIN category c ON c.category_id = e.category_id
                                WHERE e.destination_id = :id AND e.end_date >= CURDATE() ORDER BY e.start_date""", id=did)
    d["agencies"] = fetch_all("""SELECT ta.agency_id, ta.name, ta.rating, s.price_per_day, s.min_days, s.max_days
                                   FROM agency_service s JOIN travel_agency ta ON ta.agency_id = s.agency_id
                                  WHERE s.destination_id = :id AND ta.is_active ORDER BY ta.rating DESC""", id=did)
    return jsonify(d)


@bp.get("/agencies/<int:aid>")
def agency_detail(aid):
    a = fetch_one(
        """SELECT agency_id, name, email, phone, rating, years_experience, description, is_active
             FROM travel_agency WHERE agency_id = :id""",
        id=aid,
    )
    if not a:
        raise ApiError(404, "Travel agency not found")
    a["specialties"] = fetch_all(
        """SELECT c.category_id, c.name, c.icon
             FROM agency_specialty sp JOIN category c ON c.category_id = sp.category_id
            WHERE sp.agency_id = :id ORDER BY c.name""",
        id=aid,
    )
    a["coverage"] = fetch_all(
        """SELECT d.destination_id, d.name, d.city, d.state, s.price_per_day, s.min_days, s.max_days
             FROM agency_service s JOIN destination d ON d.destination_id = s.destination_id
            WHERE s.agency_id = :id ORDER BY d.name""",
        id=aid,
    )
    a["availability"] = fetch_all(
        """SELECT start_date, end_date, slots_available
             FROM agency_availability
            WHERE agency_id = :id AND end_date >= CURDATE() AND slots_available > 0
            ORDER BY start_date LIMIT 6""",
        id=aid,
    )
    trips_row = fetch_one("SELECT COUNT(*) AS cnt FROM trip WHERE agency_id = :id", id=aid)
    a["trips_planned"] = int(trips_row["cnt"]) if trips_row else 0
    a["trust_profile"] = get_trust_profile(a["name"])
    return jsonify(a)


# ------------------------------------------------------------- attractions
@bp.get("/destinations/<int:did>/online/<any(agencies,reviews):kind>")
def destination_online(did, kind):
    place = fetch_one("SELECT city, state, country FROM destination WHERE destination_id = :id", id=did)
    if not place:
        raise ApiError(404, "Destination not found")
    return jsonify(online_places(place, kind))


@bp.get("/attractions")
def attractions():
    a = request.args
    where, p = ["1=1"], {}
    if a.get("q"):
        where.append("(a.name LIKE :q OR d.name LIKE :q OR d.city LIKE :q)")
        p["q"] = f"%{a['q'].strip()}%"
    if a.get("destination_id"):
        where.append("a.destination_id = :d")
        p["d"] = arg_int(a, "destination_id")
    if a.get("category"):
        where.append("a.category_id = :c")
        p["c"] = arg_int(a, "category")
    if arg_float(a, "max_fee") is not None:
        where.append("a.entry_fee <= :mf")
        p["mf"] = arg_float(a, "max_fee")
    if arg_float(a, "min_rating") is not None:
        where.append("a.avg_rating >= :mr")
        p["mr"] = arg_float(a, "min_rating")
    if a.get("free") in ("1", "true"):
        where.append("a.entry_fee = 0")
    sql = f"""SELECT a.attraction_id, a.name, a.description, a.entry_fee, a.opening_time, a.closing_time,
                     a.visit_hours, a.popularity_score, a.avg_rating, a.review_count,
                     c.name AS category, c.icon, d.destination_id, d.name AS destination, d.city
                FROM attraction a JOIN category c ON c.category_id = a.category_id
                JOIN destination d ON d.destination_id = a.destination_id
               WHERE {' AND '.join(where)}"""
    order = _sort({"popularity": "popularity_score DESC", "rating": "avg_rating DESC",
                   "price": "entry_fee ASC", "name": "name ASC"}, "popularity")
    return jsonify(paginate(sql, p, *_page_args(), order))


@bp.get("/attractions/<int:aid>")
def attraction_detail(aid):
    a = fetch_one("""SELECT a.*, c.name AS category, c.icon, d.name AS destination, d.city, d.state
                       FROM attraction a JOIN category c ON c.category_id = a.category_id
                       JOIN destination d ON d.destination_id = a.destination_id
                      WHERE a.attraction_id = :id""", id=aid)
    if not a:
        raise ApiError(404, "Attraction not found")
    a["nearby"] = fetch_all("""SELECT attraction_id, name, entry_fee, avg_rating FROM attraction
                                WHERE destination_id = :d AND attraction_id <> :id
                                ORDER BY popularity_score DESC LIMIT 4""", d=a["destination_id"], id=aid)
    return jsonify(a)


# ------------------------------------------------------------------ hotels
@bp.get("/hotels")
def hotels():
    a = request.args
    where, having, p = ["1=1"], [], {}
    if a.get("q"):
        where.append("(h.name LIKE :q OR d.name LIKE :q OR d.city LIKE :q)")
        p["q"] = f"%{a['q'].strip()}%"
    if a.get("destination_id"):
        where.append("h.destination_id = :d")
        p["d"] = arg_int(a, "destination_id")
    if a.get("city"):
        where.append("d.city LIKE :city")
        p["city"] = f"%{a['city'].strip()}%"
    if a.get("stars"):
        where.append("h.star_rating >= :st")
        p["st"] = arg_int(a, "stars")
    if arg_float(a, "min_rating") is not None:
        where.append("h.avg_rating >= :mr")
        p["mr"] = arg_float(a, "min_rating")
    if arg_float(a, "max_price") is not None:
        having.append("MIN(r.price_per_night) <= :mp")
        p["mp"] = arg_float(a, "max_price")
    if a.get("available") in ("1", "true"):
        having.append("SUM(r.available_rooms) > 0")
    sql = f"""SELECT h.hotel_id, h.name, h.address, h.star_rating, h.avg_rating, h.review_count,
                     d.destination_id, d.name AS destination, d.city, d.state,
                     MIN(r.price_per_night) AS min_price, MAX(r.price_per_night) AS max_price,
                     SUM(r.available_rooms) AS rooms_free, GROUP_CONCAT(r.room_type ORDER BY r.price_per_night) AS room_types
                FROM hotel h JOIN destination d ON d.destination_id = h.destination_id
                JOIN hotel_room r ON r.hotel_id = h.hotel_id
               WHERE {' AND '.join(where)}
               GROUP BY h.hotel_id, h.name, h.address, h.star_rating, h.avg_rating, h.review_count,
                        d.destination_id, d.name, d.city, d.state
               {'HAVING ' + ' AND '.join(having) if having else ''}"""
    order = _sort({"rating": "avg_rating DESC, review_count DESC", "price": "min_price ASC",
                   "price_desc": "min_price DESC", "stars": "star_rating DESC", "name": "name ASC"}, "rating")
    return jsonify(paginate(sql, p, *_page_args(), order))


@bp.get("/hotels/<int:hid>")
def hotel_detail(hid):
    h = fetch_one("""SELECT h.*, d.name AS destination, d.city, d.state FROM hotel h
                       JOIN destination d ON d.destination_id = h.destination_id WHERE h.hotel_id = :id""", id=hid)
    if not h:
        raise ApiError(404, "Hotel not found")
    h["rooms"] = fetch_all("SELECT * FROM Hotel_Availability WHERE hotel_id = :id ORDER BY price_per_night", id=hid)
    return jsonify(h)


@bp.get("/hotels/<int:hid>/availability")
def hotel_availability(hid):
    """Price quote + availability check for given dates (used before booking)."""
    try:
        ci = date.fromisoformat(request.args.get("check_in", ""))
        co = date.fromisoformat(request.args.get("check_out", ""))
    except ValueError:
        raise ApiError(422, "check_in and check_out must be YYYY-MM-DD")
    rooms = arg_int(request.args, "rooms", 1, 1, 10)
    if ci < date.today():
        raise ApiError(400, "Check-in date cannot be in the past")
    if co <= ci:
        raise ApiError(400, "Check-out must be after check-in")
    nights = (co - ci).days
    rows = fetch_all("SELECT * FROM Hotel_Availability WHERE hotel_id = :id ORDER BY price_per_night", id=hid)
    for r in rows:
        r["nights"] = nights
        r["can_book"] = r["available_rooms"] >= rooms
        r["quote"] = round(r["price_per_night"] * nights * rooms, 2)
    return jsonify({"hotel_id": hid, "check_in": ci.isoformat(), "check_out": co.isoformat(),
                    "nights": nights, "rooms": rooms, "options": rows})


# ------------------------------------------------------------- restaurants
@bp.get("/restaurants")
def restaurants():
    a = request.args
    where, p = ["1=1"], {}
    if a.get("q"):
        where.append("(r.name LIKE :q OR r.cuisine LIKE :q OR d.name LIKE :q OR d.city LIKE :q)")
        p["q"] = f"%{a['q'].strip()}%"
    if a.get("destination_id"):
        where.append("r.destination_id = :d")
        p["d"] = arg_int(a, "destination_id")
    if a.get("cuisine"):
        where.append("r.cuisine = :cu")
        p["cu"] = a["cuisine"]
    if a.get("price_range"):
        where.append("r.price_range = :pr")
        p["pr"] = a["price_range"]
    if a.get("veg") in ("1", "true"):
        where.append("r.is_pure_veg")
    if arg_float(a, "max_cost") is not None:
        where.append("r.avg_cost_for_two <= :mc")
        p["mc"] = arg_float(a, "max_cost")
    if arg_float(a, "min_rating") is not None:
        where.append("r.avg_rating >= :mr")
        p["mr"] = arg_float(a, "min_rating")
    sql = f"""SELECT r.*, d.name AS destination, d.city FROM restaurant r
                JOIN destination d ON d.destination_id = r.destination_id WHERE {' AND '.join(where)}"""
    order = _sort({"rating": "avg_rating DESC", "price": "avg_cost_for_two ASC",
                   "price_desc": "avg_cost_for_two DESC", "name": "name ASC"}, "rating")
    data = paginate(sql, p, *_page_args(), order)
    data["cuisines"] = [r["cuisine"] for r in fetch_all("SELECT DISTINCT cuisine FROM restaurant ORDER BY cuisine")]
    return jsonify(data)


@bp.get("/restaurants/<int:rid>")
def restaurant_detail(rid):
    r = fetch_one("""SELECT r.*, d.name AS destination, d.city, d.state FROM restaurant r
                       JOIN destination d ON d.destination_id = r.destination_id WHERE r.restaurant_id = :id""", id=rid)
    if not r:
        raise ApiError(404, "Restaurant not found")
    return jsonify(r)


# ------------------------------------------------------------------ events
@bp.get("/events")
def events():
    a = request.args
    where, p = ["1=1"], {}
    if a.get("upcoming", "1") in ("1", "true"):
        where.append("e.end_date >= CURDATE()")
    if a.get("q"):
        where.append("(e.name LIKE :q OR d.name LIKE :q OR d.city LIKE :q OR e.venue LIKE :q)")
        p["q"] = f"%{a['q'].strip()}%"
    if a.get("destination_id"):
        where.append("e.destination_id = :d")
        p["d"] = arg_int(a, "destination_id")
    if a.get("category"):
        where.append("e.category_id = :c")
        p["c"] = arg_int(a, "category")
    if a.get("from"):
        where.append("e.end_date >= :f")
        p["f"] = a["from"]
    if a.get("to"):
        where.append("e.start_date <= :t")
        p["t"] = a["to"]
    if a.get("free") in ("1", "true"):
        where.append("e.ticket_price = 0")
    sql = f"""SELECT e.*, c.name AS category, c.icon, d.name AS destination, d.city
                FROM event e JOIN destination d ON d.destination_id = e.destination_id
                JOIN category c ON c.category_id = e.category_id WHERE {' AND '.join(where)}"""
    order = _sort({"date": "start_date ASC", "price": "ticket_price ASC", "name": "name ASC"}, "date")
    return jsonify(paginate(sql, p, *_page_args(), order))


@bp.get("/events/<int:eid>")
def event_detail(eid):
    e = fetch_one("""SELECT e.*, c.name AS category, c.icon, d.name AS destination, d.city, d.state
                       FROM event e JOIN destination d ON d.destination_id = e.destination_id
                       JOIN category c ON c.category_id = e.category_id WHERE e.event_id = :id""", id=eid)
    if not e:
        raise ApiError(404, "Event not found")
    return jsonify(e)
