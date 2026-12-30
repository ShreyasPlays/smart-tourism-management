"""
Best available travel agency - explainable, rule-based matching.

STEP 1  Eligibility (hard rules - an agency failing any rule is excluded):
        E1  agency is active
        E2  agency covers the trip destination        (agency_service)
        E3  agency has an availability window that fully covers the
            trip dates with at least one free slot    (agency_availability)

STEP 2  Weighted score of each eligible agency (every factor in 0..1):
        price compatibility      0.30   agency cost as share of trip budget:
                                        <=30% -> 1.0, >=70% -> 0.0, linear between
        rating                   0.25   rating / 5
        itinerary compatibility  0.25   0.6 * duration fit (trip length within the
                                        agency's min/max days) + 0.4 * share of the
                                        trip's themes the agency specialises in
        availability             0.10   min(free slots, 5) / 5
        experience               0.10   min(years, 20) / 20
                                 ----
                                 1.00

STEP 3  Tie-breaking (applied in order when scores are equal to 4 d.p.):
        lower total agency cost -> higher rating -> lower agency_id

So an agency is never picked just because it has the highest rating: a
cheaper, available, better-fitting agency can (and often does) win.
"""
from model.model_loader import get_weights
from models.db import fetch_all
from utils.formatters import format_inr, plural

DEFAULT_WEIGHTS = {"price": 0.30, "rating": 0.25, "itinerary": 0.25, "availability": 0.10, "experience": 0.10}
WEIGHTS = get_weights("agencies", DEFAULT_WEIGHTS)
PRICE_FULL, PRICE_ZERO = 0.30, 0.70


def _price_score(share):
    if share <= PRICE_FULL:
        return 1.0
    if share >= PRICE_ZERO:
        return 0.0
    return 1 - (share - PRICE_FULL) / (PRICE_ZERO - PRICE_FULL)


def _duration_fit(days, mn, mx):
    if mn <= days <= mx:
        return 1.0
    gap = mn - days if days < mn else days - mx
    return max(0.0, 1 - gap / max(mx, 1))


def match_agencies(destination_id, start_date, end_date, travelers, budget, theme_categories):
    """theme_categories: list of category NAMES (tourist interests + destination theme)."""
    days = (end_date - start_date).days + 1
    rows = fetch_all("""
        SELECT ta.agency_id, ta.name, ta.rating, ta.years_experience, ta.is_active, ta.description,
               ta.phone, ta.email,
               s.price_per_day, s.min_days, s.max_days,
               (SELECT MAX(av.slots_available) FROM agency_availability av
                 WHERE av.agency_id = ta.agency_id AND av.start_date <= :s AND av.end_date >= :e) AS slots,
               (SELECT GROUP_CONCAT(c.name ORDER BY c.name) FROM agency_specialty sp
                  JOIN category c ON c.category_id = sp.category_id
                 WHERE sp.agency_id = ta.agency_id) AS specialties
          FROM travel_agency ta
          LEFT JOIN agency_service s ON s.agency_id = ta.agency_id AND s.destination_id = :d""",
                      d=destination_id, s=start_date, e=end_date)

    eligible, ineligible = [], []
    themes = set(theme_categories)
    for a in rows:
        specs = set((a["specialties"] or "").split(",")) - {""}
        reasons_out = []
        if not a["is_active"]:
            reasons_out.append("agency is currently inactive")
        if a["price_per_day"] is None:
            reasons_out.append("does not cover this destination")
        if a["price_per_day"] is not None and not a["slots"]:
            reasons_out.append("no free slot for your travel dates")
        if reasons_out:
            if a["price_per_day"] is not None or not a["is_active"]:   # only list relevant agencies
                ineligible.append({"agency_id": a["agency_id"], "name": a["name"], "rating": a["rating"],
                                   "reasons": reasons_out})
            continue

        cost = a["price_per_day"] * days * travelers
        share = cost / budget if budget else 1
        dur = _duration_fit(days, a["min_days"], a["max_days"])
        overlap = len(themes & specs) / len(themes) if themes else 0.5
        parts = {
            "price": _price_score(share),
            "rating": a["rating"] / 5,
            "itinerary": 0.6 * dur + 0.4 * overlap,
            "availability": min(a["slots"], 5) / 5,
            "experience": min(a["years_experience"], 20) / 20,
        }
        total = round(sum(WEIGHTS[k] * v for k, v in parts.items()), 4)
        matched_specs = sorted(themes & specs)
        explanation = {
            "price": f"Agency cost {format_inr(cost)} = {share * 100:.0f}% of your budget",
            "rating": f"Rated {a['rating']:.1f}/5",
            "itinerary": (f"{days}-day trip {'fits' if dur == 1 else 'is outside'} their "
                          f"{a['min_days']}-{a['max_days']} day packages; "
                          + (f"specialises in {', '.join(matched_specs)}" if matched_specs
                             else "no matching specialities")),
            "availability": f"{plural(a['slots'], 'slot')} free for your dates",
            "experience": f"{plural(a['years_experience'], 'year')} of experience",
        }
        eligible.append({
            "agency_id": a["agency_id"], "name": a["name"], "rating": a["rating"],
            "years_experience": a["years_experience"], "description": a["description"],
            "phone": a["phone"], "email": a["email"],
            "price_per_day": a["price_per_day"], "estimated_cost": round(cost, 2),
            "min_days": a["min_days"], "max_days": a["max_days"], "slots": a["slots"],
            "specialties": sorted(specs), "score": total, "score_pct": round(total * 100, 1),
            "breakdown": {k: {"score": round(v, 3), "weight": WEIGHTS[k],
                              "contribution": round(WEIGHTS[k] * v, 4), "reason": explanation[k]}
                          for k, v in parts.items()},
        })

    eligible.sort(key=lambda x: (-x["score"], x["estimated_cost"], -x["rating"], x["agency_id"]))
    for i, a in enumerate(eligible, 1):
        a["rank"] = i

    best = eligible[0] if eligible else None
    summary = None
    if best:
        top_factors = sorted(best["breakdown"].items(), key=lambda kv: -kv[1]["contribution"])[:2]
        summary = (f"{best['name']} is the best available agency with a match score of {best['score_pct']}%. "
                   f"Its strongest factors are {top_factors[0][0]} ({top_factors[0][1]['reason']}) and "
                   f"{top_factors[1][0]} ({top_factors[1][1]['reason']}).")
        highest_rated = max(eligible, key=lambda x: x["rating"])
        if highest_rated["agency_id"] != best["agency_id"]:
            summary += (f" {highest_rated['name']} has a higher rating ({highest_rated['rating']}) but scores "
                        f"lower overall ({highest_rated['score_pct']}%) on price/fit/availability.")
        if len(eligible) > 1 and eligible[1]["score"] == best["score"]:
            summary += " (Tie broken by lower cost.)"
    return {"best": best, "ranking": eligible, "ineligible": ineligible, "summary": summary,
            "trip_days": days, "weights": WEIGHTS,
            "rules": {"eligibility": ["Agency is active", "Covers the destination",
                                      "Has a free slot covering all trip dates"],
                      "tie_break": ["Lower total cost", "Higher rating", "Lower agency id"]}}
