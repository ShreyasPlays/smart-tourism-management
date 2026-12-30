"""
Explainable recommendation engine backed by scikit-learn Linear Regression weights.

Weights are learned via positive-constrained Linear Regression trained on clearly
labeled synthetic preference datasets (backend/data/synthetic/, 2,400 records per task)
and auto-loaded from backend/model/recommender_model.joblib with safe fallback defaults.

1. Age-group classification     : from date of birth
2. Destination recommendation   : rating, popularity, interest match,
                                  budget compatibility, age suitability
3. Attraction recommendation    : interest match, rating, popularity, budget
4. Hotel recommendation         : rating, star rating, budget fit, availability
5. Suggested itinerary          : greedy day-wise schedule of top attractions
                                  + events that run during the trip
6. Best travel agency           : see agency_matcher.py

Every score is in [0, 1] and every factor comes with a plain-English reason,
so the frontend can show WHY something was recommended.
"""
import math
from datetime import date, timedelta

from model.model_loader import get_model_info, get_weights
from models.db import fetch_all
from utils.formatters import format_inr

# --------------------------------------------------------------- age groups
AGE_GROUPS = [  # (upper bound exclusive, name) - same as SQL fn_age_group()
    (13, "Child"), (18, "Teen"), (26, "Young Adult"), (41, "Adult"), (60, "Middle-aged"), (200, "Senior"),
]

# How well each category suits each age group (0..1). Unlisted -> 0.6
AGE_AFFINITY = {
    "Child":       {"Beach": 1, "Wildlife": 1, "Nature": .9, "Culture": .7, "Food": .7, "Heritage": .6,
                    "Shopping": .6, "Adventure": .5, "Spiritual": .4, "Wellness": .3, "Nightlife": 0},
    "Teen":        {"Adventure": 1, "Beach": .9, "Wildlife": .8, "Nature": .8, "Food": .8, "Shopping": .8,
                    "Culture": .7, "Heritage": .5, "Nightlife": .3, "Spiritual": .3, "Wellness": .3},
    "Young Adult": {"Adventure": 1, "Nightlife": 1, "Beach": 1, "Food": .9, "Nature": .8, "Culture": .8,
                    "Shopping": .7, "Wildlife": .7, "Heritage": .6, "Wellness": .5, "Spiritual": .4},
    "Adult":       {"Beach": .9, "Nature": .9, "Food": .9, "Heritage": .8, "Culture": .8, "Adventure": .8,
                    "Wildlife": .8, "Nightlife": .7, "Shopping": .7, "Wellness": .7, "Spiritual": .6},
    "Middle-aged": {"Heritage": 1, "Nature": 1, "Culture": .9, "Wellness": .9, "Food": .9, "Spiritual": .8,
                    "Wildlife": .8, "Beach": .7, "Shopping": .7, "Adventure": .5, "Nightlife": .3},
    "Senior":      {"Spiritual": 1, "Heritage": 1, "Wellness": 1, "Nature": .9, "Culture": .9, "Food": .7,
                    "Wildlife": .6, "Beach": .5, "Shopping": .5, "Adventure": .2, "Nightlife": .1},
}

DEFAULT_DEST_WEIGHTS = {"interest": 0.30, "rating": 0.25, "budget": 0.20, "popularity": 0.15, "age": 0.10}
DEFAULT_ATTR_WEIGHTS = {"interest": 0.40, "rating": 0.25, "popularity": 0.20, "budget": 0.15}
DEFAULT_HOTEL_WEIGHTS = {"rating": 0.36, "stars": 0.22, "budget": 0.28, "availability": 0.14}

DEST_WEIGHTS = get_weights("destinations", DEFAULT_DEST_WEIGHTS)
ATTR_WEIGHTS = get_weights("attractions", DEFAULT_ATTR_WEIGHTS)
HOTEL_WEIGHTS = get_weights("hotels", DEFAULT_HOTEL_WEIGHTS)
DAY_HOURS = 8          # sightseeing hours planned per day
DAY_START = 9          # first activity at 09:00


def model_info():
    return get_model_info()


def age_of(dob, today=None):
    today = today or date.today()
    if isinstance(dob, str):
        dob = date.fromisoformat(dob[:10])
    return today.year - dob.year - ((today.month, today.day) < (dob.month, dob.day))


def age_group(dob):
    a = age_of(dob)
    return next(name for limit, name in AGE_GROUPS if a < limit)


def affinity(group, category):
    return AGE_AFFINITY.get(group, {}).get(category, 0.6)


def rupees(x):
    return format_inr(x)


# ------------------------------------------------------------ cost estimate
def estimate_destination_cost(dest, days, travelers):
    """Rough total cost for a destination: stay + food/local + sightseeing."""
    nights = max(days - 1, 1)
    rooms_needed = math.ceil(travelers / 2)
    stay = (dest["cheapest_room"] or 2500) * nights * rooms_needed
    daily = dest["avg_daily_cost"] * days * travelers
    sights = (dest["avg_fee"] or 0) * min(dest["attraction_count"] or 0, days * 2) * travelers
    return {"stay": round(stay), "food_and_local": round(daily), "sightseeing": round(sights),
            "total": round(stay + daily + sights)}


def budget_fit(cost, budget):
    if budget <= 0:
        return 0.0
    if cost <= budget:
        return 1.0
    return max(0.0, 1 - (cost - budget) / budget)


# ----------------------------------------------------- destination scoring
def load_destinations(destination_id=None, state=None):
    where, params = [], {}
    if destination_id:
        where.append("d.destination_id = :did")
        params["did"] = destination_id
    if state:
        where.append("d.state = :state")
        params["state"] = state
    sql = f"""
        SELECT d.destination_id, d.name, d.city, d.state, d.description, d.best_time_to_visit,
               d.avg_daily_cost, d.popularity_score, d.avg_rating, d.review_count,
               c.name AS category,
               (SELECT MIN(r.price_per_night) FROM hotel h JOIN hotel_room r ON r.hotel_id = h.hotel_id
                 WHERE h.destination_id = d.destination_id)                   AS cheapest_room,
               (SELECT AVG(a.entry_fee) FROM attraction a WHERE a.destination_id = d.destination_id) AS avg_fee,
               (SELECT COUNT(*) FROM attraction a WHERE a.destination_id = d.destination_id)         AS attraction_count,
               (SELECT GROUP_CONCAT(DISTINCT c2.name) FROM attraction a JOIN category c2 ON c2.category_id = a.category_id
                 WHERE a.destination_id = d.destination_id)                   AS attraction_categories
          FROM destination d JOIN category c ON c.category_id = d.category_id
         {"WHERE " + " AND ".join(where) if where else ""}"""
    return fetch_all(sql, **params)


def score_destination(dest, interests, group, budget, days, travelers):
    tags = {dest["category"]} | set(filter(None, (dest["attraction_categories"] or "").split(",")))
    reasons = {}

    # interest match
    if interests:
        matched = sorted(set(interests) & tags)
        overlap = len(matched) / len(interests)
        primary = 1.0 if dest["category"] in interests else 0.0
        s_interest = 0.7 * overlap + 0.3 * primary
        reasons["interest"] = (f"Matches {len(matched)} of your {len(interests)} interests"
                               + (f" ({', '.join(matched)})" if matched else ""))
    else:
        s_interest, matched = 0.5, []
        reasons["interest"] = "No interests selected - neutral score"

    # rating
    if dest["review_count"]:
        s_rating = dest["avg_rating"] / 5
        reasons["rating"] = f"Rated {dest['avg_rating']:.1f}/5 from {dest['review_count']} reviews"
    else:
        s_rating = 0.6
        reasons["rating"] = "No reviews yet - neutral score"

    # popularity
    s_pop = dest["popularity_score"] / 100
    reasons["popularity"] = f"Popularity {dest['popularity_score']}/100"

    # budget
    cost = estimate_destination_cost(dest, days, travelers)
    s_budget = budget_fit(cost["total"], budget)
    reasons["budget"] = (f"Estimated {rupees(cost['total'])} fits your {rupees(budget)} budget"
                         if cost["total"] <= budget else
                         f"Estimated {rupees(cost['total'])} is {rupees(cost['total'] - budget)} over budget")

    # age suitability
    s_age = 0.5 * affinity(group, dest["category"]) + 0.5 * (sum(affinity(group, t) for t in tags) / len(tags))
    reasons["age"] = (f"{'Well' if s_age >= 0.75 else 'Fairly' if s_age >= 0.5 else 'Less'} suited "
                      f"to {group} travellers")

    parts = {"interest": s_interest, "rating": s_rating, "popularity": s_pop, "budget": s_budget, "age": s_age}
    total = sum(DEST_WEIGHTS[k] * v for k, v in parts.items())
    return {
        "destination_id": dest["destination_id"], "name": dest["name"], "city": dest["city"],
        "state": dest["state"], "category": dest["category"], "description": dest["description"],
        "best_time_to_visit": dest["best_time_to_visit"], "avg_rating": dest["avg_rating"],
        "review_count": dest["review_count"], "popularity_score": dest["popularity_score"],
        "score": round(total, 4), "score_pct": round(total * 100, 1),
        "breakdown": {k: {"score": round(v, 3), "weight": DEST_WEIGHTS[k],
                          "contribution": round(DEST_WEIGHTS[k] * v, 4), "reason": reasons[k]}
                      for k, v in parts.items()},
        "matched_interests": matched, "estimated_cost": cost, "within_budget": cost["total"] <= budget,
    }


def recommend_destinations(interests, group, budget, days, travelers, limit=5, state=None):
    scored = [score_destination(d, interests, group, budget, days, travelers)
              for d in load_destinations(state=state)]
    # tie-break: score, then rating, then popularity, then lower cost
    scored.sort(key=lambda s: (-s["score"], -s["avg_rating"], -s["popularity_score"], s["estimated_cost"]["total"]))
    for i, s in enumerate(scored, 1):
        s["rank"] = i
    return scored[:limit]


# ------------------------------------------------------ attraction scoring
def recommend_attractions(destination_id, interests, group, budget, days, travelers, limit=None):
    rows = fetch_all("""
        SELECT a.attraction_id, a.name, a.description, a.entry_fee, a.opening_time, a.closing_time,
               a.visit_hours, a.popularity_score, a.avg_rating, a.review_count, c.name AS category
          FROM attraction a JOIN category c ON c.category_id = a.category_id
         WHERE a.destination_id = :d""", d=destination_id)
    daily_pp = budget / max(days * travelers, 1)
    fee_allowance = 0.3 * daily_pp            # up to 30% of a person's daily budget on one ticket
    out = []
    for a in rows:
        if a["category"] in interests:
            s_int, r_int = 1.0, f"Matches your interest in {a['category']}"
        else:
            s_int = 0.5 * affinity(group, a["category"])
            r_int = f"{a['category']} - not in your interests"
        s_rate = a["avg_rating"] / 5 if a["review_count"] else 0.6
        s_pop = a["popularity_score"] / 100
        fee = a["entry_fee"]
        s_bud = 1.0 if fee <= fee_allowance else max(0.0, 1 - (fee - fee_allowance) / max(daily_pp, 1))
        parts = {"interest": s_int, "rating": s_rate, "popularity": s_pop, "budget": s_bud}
        total = sum(ATTR_WEIGHTS[k] * v for k, v in parts.items())
        reasons = [r_int,
                   f"Rated {a['avg_rating']:.1f}/5" if a["review_count"] else "Not yet rated",
                   "Free entry" if fee == 0 else f"Entry {rupees(fee)} per person"]
        out.append({**a, "score": round(total, 4), "score_pct": round(total * 100, 1),
                    "breakdown": {k: round(v, 3) for k, v in parts.items()}, "reasons": reasons})
    out.sort(key=lambda x: (-x["score"], -x["avg_rating"], x["entry_fee"]))
    return out[:limit] if limit else out


# ---------------------------------------------------- suggested itinerary
def _fmt_time(hours_float):
    h = int(hours_float)
    m = int(round((hours_float - h) * 60))
    return f"{h:02d}:{m:02d}"


def suggest_itinerary(attractions, events, start_date, days, restaurants=None):
    """Greedy, balanced plan:
      * events go on the day they happen
      * the best attractions are spread evenly over the days (max DAY_HOURS a day)
      * one well-rated restaurant is suggested for dinner each day
      * days with nothing planned get a leisure slot"""
    plan = [{"day": i + 1, "date": (start_date + timedelta(days=i)).isoformat(), "items": [], "hours": 0.0}
            for i in range(days)]
    for ev in events:
        ev_start, ev_end = date.fromisoformat(ev["start_date"]), date.fromisoformat(ev["end_date"])
        for d in plan:
            if ev_start <= date.fromisoformat(d["date"]) <= ev_end:
                d["items"].append({"item_type": "EVENT", "ref_id": ev["event_id"], "name": ev["name"],
                                   "start_time": ev["start_time"] or "18:00", "hours": 3,
                                   "estimated_cost": ev["ticket_price"], "category": ev["category"]})
                d["hours"] += 3
                break
    queue = list(attractions)
    per_day = max(1, math.ceil(len(queue) / max(days, 1)))
    for d in plan:
        clock = DAY_START
        placed = 0
        for a in list(queue):
            if placed >= per_day:
                break
            if d["hours"] + a["visit_hours"] > DAY_HOURS:
                continue
            placed += 1
            opens = int(a["opening_time"][:2]) if a["opening_time"] else 0
            clock = max(clock, opens)
            d["items"].append({"item_type": "ATTRACTION", "ref_id": a["attraction_id"], "name": a["name"],
                               "start_time": _fmt_time(clock), "hours": a["visit_hours"],
                               "estimated_cost": a["entry_fee"], "category": a["category"]})
            d["hours"] += a["visit_hours"]
            clock += a["visit_hours"] + 0.5            # 30 min travel between stops
            queue.remove(a)
        if not d["items"]:
            d["items"].append({"item_type": "CUSTOM", "ref_id": None, "name": "Leisure time - explore local markets",
                               "custom_title": "Leisure time - explore local markets", "start_time": "10:00",
                               "hours": 4, "estimated_cost": 0, "category": "Leisure"})
        if restaurants:
            r = restaurants[(d["day"] - 1) % len(restaurants)]
            d["items"].append({"item_type": "RESTAURANT", "ref_id": r["restaurant_id"], "name": f"Dinner at {r['name']}",
                               "start_time": "20:00", "hours": 1.5, "estimated_cost": r["avg_cost_for_two"] / 2,
                               "category": r["cuisine"]})
        d["items"].sort(key=lambda x: x["start_time"])
    return plan


def top_restaurants(destination_id, budget, days, travelers, limit=3):
    """Best-rated restaurants whose cost per person fits ~25% of the daily budget."""
    daily_pp = budget / max(days * travelers, 1)
    rows = fetch_all("""SELECT restaurant_id, name, cuisine, price_range, avg_cost_for_two, avg_rating
                          FROM restaurant WHERE destination_id = :d
                         ORDER BY avg_rating DESC, avg_cost_for_two""", d=destination_id)
    fitting = [r for r in rows if r["avg_cost_for_two"] / 2 <= 0.25 * daily_pp]
    return (fitting or rows)[:limit]


def events_during(destination_id, start_date, end_date):
    return fetch_all("""
        SELECT e.event_id, e.name, e.start_date, e.end_date, e.start_time, e.ticket_price,
               e.tickets_available, c.name AS category
          FROM event e JOIN category c ON c.category_id = e.category_id
         WHERE e.destination_id = :d AND e.start_date <= :e AND e.end_date >= :s AND e.tickets_available > 0
         ORDER BY e.start_date""", d=destination_id, s=start_date, e=end_date)


def recommend_hotel(destination_id, budget, days, travelers):
    """Score hotels with the LR-learned hotel weights (rating, stars, budget, availability)."""
    nights = max(days - 1, 1)
    rooms_needed = math.ceil(travelers / 2)
    rows = fetch_all("""
        SELECT h.hotel_id, h.name, h.star_rating, h.avg_rating,
               MIN(r.price_per_night) AS price_per_night,
               SUM(r.available_rooms) AS rooms_free
          FROM hotel h JOIN hotel_room r ON r.hotel_id = h.hotel_id
         WHERE h.destination_id = :d AND r.available_rooms > 0
         GROUP BY h.hotel_id, h.name, h.star_rating, h.avg_rating""", d=destination_id)
    if not rows:
        return None
    target_stay = max(0.4 * budget, 1.0)
    weights = get_weights("hotels", DEFAULT_HOTEL_WEIGHTS)
    scored = []
    for h in rows:
        stay_cost = h["price_per_night"] * nights * rooms_needed
        s_rating = float(h["avg_rating"] or 3.5) / 5.0
        s_stars = float(h["star_rating"] or 3) / 5.0
        s_budget = 1.0 if stay_cost <= target_stay else max(0.0, 1.0 - (stay_cost - target_stay) / target_stay)
        s_avail = min(float(h["rooms_free"] or 0), 10.0) / 10.0
        parts = {"rating": s_rating, "stars": s_stars, "budget": s_budget, "availability": s_avail}
        total = sum(weights[k] * v for k, v in parts.items())
        h["stay_cost"] = stay_cost
        h["nights"] = nights
        h["rooms"] = rooms_needed
        h["score"] = round(total, 4)
        h["score_pct"] = round(total * 100, 1)
        scored.append(h)
    return max(scored, key=lambda h: (h["score"], h["avg_rating"], -h["stay_cost"]))
