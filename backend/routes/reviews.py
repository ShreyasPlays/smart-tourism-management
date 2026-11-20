"""
/api/reviews - submit, edit, delete and list reviews.
Average ratings are maintained by MySQL triggers (trg_review_after_*),
so every change is reflected immediately on the reviewed item.
"""
from flask import Blueprint, g, jsonify, request

from models.db import execute, fetch_all, fetch_one
from utils.auth import login_required
from utils.errors import ApiError
from utils.validators import Validator, arg_int

bp = Blueprint("reviews", __name__, url_prefix="/api/reviews")

TARGETS = {  # target_type -> (review column, table, pk, name column)
    "DESTINATION": ("destination_id", "destination", "destination_id", "name"),
    "ATTRACTION": ("attraction_id", "attraction", "attraction_id", "name"),
    "HOTEL": ("hotel_id", "hotel", "hotel_id", "name"),
    "RESTAURANT": ("restaurant_id", "restaurant", "restaurant_id", "name"),
}

REVIEW_SELECT = """
    SELECT rv.review_id, rv.user_id, u.full_name AS reviewer, rv.rating, rv.title, rv.comment, rv.status,
           rv.created_at,
           CASE WHEN rv.destination_id IS NOT NULL THEN 'DESTINATION'
                WHEN rv.attraction_id  IS NOT NULL THEN 'ATTRACTION'
                WHEN rv.hotel_id       IS NOT NULL THEN 'HOTEL' ELSE 'RESTAURANT' END AS target_type,
           COALESCE(rv.destination_id, rv.attraction_id, rv.hotel_id, rv.restaurant_id) AS target_id,
           COALESCE(d.name, a.name, h.name, r.name) AS target_name
      FROM review rv
      JOIN users u ON u.user_id = rv.user_id
      LEFT JOIN destination d ON d.destination_id = rv.destination_id
      LEFT JOIN attraction a  ON a.attraction_id = rv.attraction_id
      LEFT JOIN hotel h       ON h.hotel_id = rv.hotel_id
      LEFT JOIN restaurant r  ON r.restaurant_id = rv.restaurant_id"""


def _target(v):
    ttype = v.choice("target_type", list(TARGETS))
    tid = v.integer("target_id", min_value=1)
    return ttype, tid


@bp.get("")
def list_reviews():
    ttype = (request.args.get("target_type") or "").upper()
    tid = arg_int(request.args, "target_id")
    if ttype not in TARGETS or not tid:
        raise ApiError(422, "target_type and target_id are required")
    col = TARGETS[ttype][0]
    rows = fetch_all(f"{REVIEW_SELECT} WHERE rv.{col} = :t AND rv.status = 'VISIBLE' ORDER BY rv.created_at DESC",
                     t=tid)
    dist = fetch_all(f"""SELECT rating, COUNT(*) AS n FROM review WHERE {col} = :t AND status = 'VISIBLE'
                          GROUP BY rating ORDER BY rating DESC""", t=tid)
    stats = fetch_one(f"SELECT ROUND(AVG(rating),2) AS average, COUNT(*) AS count FROM review "
                      f"WHERE {col} = :t AND status = 'VISIBLE'", t=tid)
    return jsonify({"items": rows, "average": stats["average"] or 0, "count": stats["count"],
                    "distribution": {str(r): next((x["n"] for x in dist if x["rating"] == r), 0) for r in range(5, 0, -1)}})


@bp.get("/mine")
@login_required
def my_reviews():
    return jsonify(fetch_all(f"{REVIEW_SELECT} WHERE rv.user_id = :u ORDER BY rv.created_at DESC", u=g.user["user_id"]))


@bp.post("")
@login_required
def create_review():
    v = Validator(request.get_json(silent=True))
    ttype, tid = _target(v)
    rating = v.integer("rating", min_value=1, max_value=5)
    title = v.string("title", required=False, max_len=120)
    comment = v.string("comment", required=False, max_len=2000)
    v.check()
    col, table, pk, _ = TARGETS[ttype]
    if not fetch_one(f"SELECT 1 FROM {table} WHERE {pk} = :t", t=tid):
        raise ApiError(404, f"{ttype.title()} not found")
    rid = execute(f"INSERT INTO review (user_id, {col}, rating, title, comment) VALUES (:u, :t, :r, :ti, :c)",
                  u=g.user["user_id"], t=tid, r=rating, ti=title, c=comment).lastrowid
    item = fetch_one(f"SELECT avg_rating, review_count FROM {table} WHERE {pk} = :t", t=tid)
    return jsonify({"message": "Thank you for your review!", "review_id": rid, "item_rating": item}), 201


@bp.put("/<int:rid>")
@login_required
def update_review(rid):
    own = fetch_one("SELECT review_id FROM review WHERE review_id = :r AND user_id = :u", r=rid, u=g.user["user_id"])
    if not own:
        raise ApiError(404, "Review not found")
    v = Validator(request.get_json(silent=True))
    rating = v.integer("rating", min_value=1, max_value=5)
    title = v.string("title", required=False, max_len=120)
    comment = v.string("comment", required=False, max_len=2000)
    v.check()
    execute("UPDATE review SET rating = :r, title = :t, comment = :c WHERE review_id = :id",
            r=rating, t=title, c=comment, id=rid)
    return jsonify({"message": "Review updated"})


@bp.delete("/<int:rid>")
@login_required
def delete_review(rid):
    res = execute("DELETE FROM review WHERE review_id = :r AND user_id = :u", r=rid, u=g.user["user_id"])
    if not res.rowcount:
        raise ApiError(404, "Review not found")
    return jsonify({"message": "Review deleted"})
