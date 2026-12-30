"""
POST /api/recommendations  - the smart trip recommendation.

Request (all optional except budget/dates):
  { "budget": 60000, "start_date": "2026-12-20", "days": 4, "travelers": 2,
    "interests": [2, 7], "destination_id": null, "state": null }

Response: tourist age group, ranked destinations (with score breakdown),
and for the chosen/top destination: recommended attractions, suggested
day-wise itinerary, estimated budget, recommended hotel and the best
available travel agency with its matching score and explanation.
"""
from datetime import timedelta

from flask import Blueprint, g, jsonify, request

from models.db import fetch_all, fetch_one
from services import recommendation as rec
from services.agency_matcher import match_agencies
from utils.auth import login_required
from utils.errors import ApiError
from utils.validators import Validator

bp = Blueprint("recommendations", __name__, url_prefix="/api/recommendations")


@bp.get("/model")
def recommender_model_info():
    """Expose trained Linear Regression weights, metrics, and synthetic-data disclosure."""
    return jsonify(rec.model_info())


@bp.post("")
@login_required
def recommend():
    body = request.get_json(silent=True) or {}
    v = Validator(body)
    budget = v.number("budget", min_value=1000, max_value=10_000_000)
    start = v.date("start_date", future=True)
    days = v.integer("days", min_value=1, max_value=30, default=3)
    travelers = v.integer("travelers", min_value=1, max_value=20, default=1)
    interest_ids = v.int_list("interests")
    dest_id = v.integer("destination_id", required=False, min_value=1)
    state = v.string("state", required=False, max_len=60)
    v.check()
    end = start + timedelta(days=days - 1)

    user = fetch_one("SELECT user_id, full_name, date_of_birth FROM users WHERE user_id = :u", u=g.user["user_id"])
    group = rec.age_group(user["date_of_birth"])
    if not interest_ids:      # fall back to the interests saved in the profile
        interest_ids = [r["category_id"] for r in
                        fetch_all("SELECT category_id FROM user_interest WHERE user_id = :u", u=user["user_id"])]
    interests = [r["name"] for r in fetch_all(
        "SELECT name FROM category WHERE category_id IN :ids", ids=tuple(interest_ids))] if interest_ids else []

    ranked = rec.recommend_destinations(interests, group, budget, days, travelers, limit=5, state=state)
    if dest_id:   # tourist already knows where to go -> still score it and plan it
        rows = rec.load_destinations(destination_id=dest_id)
        if not rows:
            raise ApiError(404, "Destination not found")
        chosen = rec.score_destination(rows[0], interests, group, budget, days, travelers)
        chosen["rank"] = next((d["rank"] for d in ranked if d["destination_id"] == dest_id), None)
    else:
        if not ranked:
            raise ApiError(404, "No destinations match your filters")
        chosen = ranked[0]

    did = chosen["destination_id"]
    attractions = rec.recommend_attractions(did, interests, group, budget, days, travelers)
    events = rec.events_during(did, start, end)
    restaurants = rec.top_restaurants(did, budget, days, travelers)
    itinerary = rec.suggest_itinerary(attractions, events, start, days, restaurants)
    hotel = rec.recommend_hotel(did, budget, days, travelers)

    themes = sorted(set(interests) | {chosen["category"]})
    agency = match_agencies(did, start, end, travelers, budget, themes)

    planned = [it for d in itinerary for it in d["items"]]
    sightseeing = sum(i["estimated_cost"] for i in planned) * travelers
    stay = hotel["stay_cost"] if hotel else chosen["estimated_cost"]["stay"]
    food = chosen["estimated_cost"]["food_and_local"]
    agency_cost = agency["best"]["estimated_cost"] if agency["best"] else 0
    core_total = sightseeing + stay + food          # what the trip itself costs
    total = core_total + agency_cost                # if the tourist also hires the agency

    return jsonify({
        "tourist": {"name": user["full_name"], "age": rec.age_of(user["date_of_birth"]), "age_group": group,
                    "interests": interests},
        "request": {"budget": budget, "start_date": start.isoformat(), "end_date": end.isoformat(),
                    "days": days, "travelers": travelers},
        "weights": rec.DEST_WEIGHTS,
        "model_info": {
            "algorithm": rec.model_info().get("algorithm"),
            "dataset_type": rec.model_info().get("dataset_type"),
            "total_samples": rec.model_info().get("total_samples"),
        },
        "destinations": ranked,
        "recommended_destination": chosen,
        "recommended_attractions": attractions[: max(days * 2, 4)],
        "events": events,
        "recommended_restaurants": restaurants,
        "suggested_itinerary": itinerary,
        "recommended_hotel": hotel,
        "agency": agency,
        "estimated_budget": {
            "breakdown": [
                {"label": "Accommodation", "amount": round(stay)},
                {"label": "Food & local travel", "amount": round(food)},
                {"label": "Sightseeing, events & meals", "amount": round(sightseeing)},
            ],
            "core_total": round(core_total), "agency_cost": round(agency_cost), "total": round(total),
            "budget": budget, "remaining": round(budget - core_total),
            "within_budget": core_total <= budget, "within_budget_with_agency": total <= budget,
        },
    })


@bp.post("/agencies")
@login_required
def agencies_only():
    """Agency matching for arbitrary trip details (used by the trip planner)."""
    v = Validator(request.get_json(silent=True))
    did = v.integer("destination_id", min_value=1)
    start = v.date("start_date")
    end = v.date("end_date")
    travelers = v.integer("travelers", min_value=1, max_value=20, default=1)
    budget = v.number("budget", min_value=500)
    interest_ids = v.int_list("interests")
    v.check()
    names = [r["name"] for r in fetch_all("SELECT name FROM category WHERE category_id IN :ids",
                                          ids=tuple(interest_ids))] if interest_ids else []
    dest = fetch_one("SELECT c.name FROM destination d JOIN category c ON c.category_id = d.category_id "
                     "WHERE d.destination_id = :d", d=did)
    if not dest:
        raise ApiError(404, "Destination not found")
    return jsonify(match_agencies(did, start, end, travelers, budget, sorted(set(names) | {dest["name"]})))
