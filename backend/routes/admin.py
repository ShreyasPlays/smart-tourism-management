"""
/api/admin  (administrators only)

  GET  /api/admin/analytics                  dashboard statistics & chart data
  GET  /api/admin/meta                       entity definitions for the admin UI
  GET  /api/admin/options/<entity>           id/label pairs for dropdowns
  GET|POST        /api/admin/<entity>        list (search, filter, paginate) / create
  PUT|DELETE      /api/admin/<entity>/<id>   update / delete
  GET  /api/admin/bookings                   all bookings  (+ cancel / complete)
  GET  /api/admin/payments                   all payments
  GET  /api/admin/reviews                    review monitoring (+ hide / show / delete)
  GET  /api/admin/audit                      audit log written by triggers
  GET  /api/admin/views/<name>               raw rows of a database VIEW
"""
from flask import Blueprint, g, jsonify, request

from models.db import call_proc, execute, fetch_all, fetch_one, paginate
from models.entities import ENTITIES, OPTION_LABEL
from services import analytics
from utils.auth import admin_required, hash_password
from utils.errors import ApiError
from utils.formatters import format_inr
from utils.validators import Validator, arg_int

bp = Blueprint("admin", __name__, url_prefix="/api/admin")

VIEWS = ["Tourist_Trip_Summary", "Hotel_Availability", "Popular_Destinations", "Admin_Booking_Summary",
         "Travel_Agency_Ranking", "Tourist_Spending", "All_Bookings"]


def _entity(name):
    if name not in ENTITIES:
        raise ApiError(404, "Unknown entity")
    return ENTITIES[name]


def _validate(ent, data, creating):
    v = Validator(data)
    values = {}
    for f in ent["fields"]:
        n, t = f["name"], f["type"]
        if f.get("readonly"):
            continue
        req = f.get("required", False)
        if not creating and n not in data:        # partial update: only touch sent fields
            continue
        if t == "password":
            if creating and ent["table"] == "users":
                pw = v.password(n, required=True)
                if pw:
                    values["password_hash"] = hash_password(pw)
            elif data.get(n):
                pw = v.password(n)
                if pw:
                    values["password_hash"] = hash_password(pw)
            continue
        if t in ("text", "textarea"):
            values[n] = v.string(n, required=req, max_len=5000 if t == "textarea" else 255)
        elif t == "email":
            values[n] = v.email(n, required=req)
        elif t == "int":
            values[n] = v.integer(n, required=req, min_value=f.get("min"), max_value=f.get("max"))
        elif t == "number":
            values[n] = v.number(n, required=req, min_value=f.get("min"), max_value=f.get("max"))
        elif t == "ref":
            values[n] = v.integer(n, required=req, min_value=1)
        elif t == "date":
            values[n] = v.date(n, required=req)
        elif t == "time":
            values[n] = v.time(n, required=req)
        elif t == "bool":
            values[n] = v.boolean(n, default=True if creating else False)
        elif t == "select":
            values[n] = v.choice(n, f["options"], required=req)
    v.check()
    # NOT NULL columns with DB defaults: let MySQL apply the default instead of NULL
    return {k: val for k, val in values.items() if not (val is None and creating)}


def _pk_where(ent, raw_id):
    pk = ent["pk"]
    if isinstance(pk, list):
        parts = str(raw_id).split("-")
        if len(parts) != len(pk):
            raise ApiError(400, "Invalid id")
        return " AND ".join(f"{c} = :pk{i}" for i, c in enumerate(pk)), {f"pk{i}": int(p) for i, p in enumerate(parts)}
    return f"{pk} = :pk0", {"pk0": int(raw_id)}


# ---------------------------------------------------------------- analytics
@bp.get("/analytics")
@admin_required
def dashboard():
    return jsonify(analytics.full_dashboard())


@bp.get("/meta")
@admin_required
def meta():
    return jsonify({k: {kk: vv for kk, vv in e.items() if kk not in ("list_sql", "search", "table")}
                    for k, e in ENTITIES.items()})


@bp.get("/options/<name>")
@admin_required
def options(name):
    if name not in OPTION_LABEL:
        raise ApiError(404, "Unknown option list")
    pk, label, table = OPTION_LABEL[name]
    return jsonify(fetch_all(f"SELECT {pk} AS id, {label} AS label FROM {table} ORDER BY label"))


@bp.get("/views/<name>")
@admin_required
def view_rows(name):
    view = next((v for v in VIEWS if v.lower() == name.lower()), None)
    if not view:
        raise ApiError(404, "Unknown view")
    rows = fetch_all(f"SELECT * FROM {view} LIMIT 500")
    return jsonify({"view": view, "rows": rows, "available": VIEWS})


# ------------------------------------------------------- booking management
@bp.get("/bookings")
@admin_required
def all_bookings():
    a = request.args
    where, p = ["1=1"], {}
    if a.get("type") in ("HOTEL", "EVENT"):
        where.append("b.booking_type = :t")
        p["t"] = a["type"]
    if a.get("status") in ("CONFIRMED", "CANCELLED", "COMPLETED"):
        where.append("b.booking_status = :s")
        p["s"] = a["status"]
    if a.get("payment") in ("PENDING", "SUCCESSFUL", "FAILED", "REFUNDED", "CANCELLED"):
        where.append("b.payment_status = :ps")
        p["ps"] = a["payment"]
    if a.get("q"):
        where.append("(u.full_name LIKE :q OR u.email LIKE :q OR b.item_name LIKE :q OR d.name LIKE :q)")
        p["q"] = f"%{a['q']}%"
    sql = f"""SELECT b.*, u.full_name AS tourist, u.email, d.name AS destination
                FROM All_Bookings b JOIN users u ON u.user_id = b.user_id
                JOIN destination d ON d.destination_id = b.destination_id
               WHERE {' AND '.join(where)}"""
    return jsonify(paginate(sql, p, arg_int(a, "page", 1, 1), arg_int(a, "per_page", 20, 1, 100), "booked_at DESC"))


@bp.post("/bookings/<btype>/<int:bid>/<action>")
@admin_required
def booking_action(btype, bid, action):
    btype = btype.upper()
    if btype not in ("HOTEL", "EVENT"):
        raise ApiError(400, "Booking type must be HOTEL or EVENT")
    if action == "cancel":
        (refund,) = call_proc("CancelBooking", [btype, bid, None], 1)
        return jsonify({"message": f"Booking cancelled, refund {format_inr(refund, decimals=2)}" if refund else "Booking cancelled"})
    if action == "complete":
        table = "hotel_booking" if btype == "HOTEL" else "event_booking"
        res = execute(f"UPDATE {table} SET status = 'COMPLETED' WHERE booking_id = :b AND status = 'CONFIRMED'", b=bid)
        if not res.rowcount:
            raise ApiError(400, "Only confirmed bookings can be marked completed")
        return jsonify({"message": "Booking marked as completed (rooms released)"})
    raise ApiError(404, "Unknown action")


@bp.get("/payments")
@admin_required
def all_payments():
    a = request.args
    where, p = ["1=1"], {}
    if a.get("status"):
        where.append("p.status = :s")
        p["s"] = a["status"]
    if a.get("q"):
        where.append("(u.full_name LIKE :q OR p.transaction_ref LIKE :q)")
        p["q"] = f"%{a['q']}%"
    sql = f"""SELECT p.*, u.full_name AS tourist, b.booking_type, b.item_name,
                     (SELECT COUNT(*) FROM payment_transaction t WHERE t.payment_id = p.payment_id) AS attempts
                FROM payment p JOIN users u ON u.user_id = p.user_id
                JOIN All_Bookings b ON b.payment_id = p.payment_id
               WHERE {' AND '.join(where)}"""
    data = paginate(sql, p, arg_int(a, "page", 1, 1), arg_int(a, "per_page", 20, 1, 100), "created_at DESC")
    data["totals"] = fetch_all("SELECT status, COUNT(*) AS n, SUM(amount) AS amount FROM payment GROUP BY status")
    return jsonify(data)


# -------------------------------------------------------- review monitoring
@bp.get("/reviews")
@admin_required
def all_reviews():
    from routes.reviews import REVIEW_SELECT
    a = request.args
    where, p = ["1=1"], {}
    if a.get("status") in ("VISIBLE", "HIDDEN"):
        where.append("rv.status = :s")
        p["s"] = a["status"]
    if a.get("rating"):
        where.append("rv.rating = :r")
        p["r"] = arg_int(a, "rating")
    if a.get("q"):
        where.append("(u.full_name LIKE :q OR rv.comment LIKE :q OR rv.title LIKE :q)")
        p["q"] = f"%{a['q']}%"
    sql = f"{REVIEW_SELECT} WHERE {' AND '.join(where)}"
    return jsonify(paginate(sql, p, arg_int(a, "page", 1, 1), arg_int(a, "per_page", 20, 1, 100), "created_at DESC"))


@bp.put("/reviews/<int:rid>")
@admin_required
def moderate_review(rid):
    v = Validator(request.get_json(silent=True))
    status = v.choice("status", ["VISIBLE", "HIDDEN"])
    v.check()
    res = execute("UPDATE review SET status = :s WHERE review_id = :r", s=status, r=rid)
    if not res.rowcount and not fetch_one("SELECT 1 FROM review WHERE review_id = :r", r=rid):
        raise ApiError(404, "Review not found")
    return jsonify({"message": f"Review {'hidden' if status == 'HIDDEN' else 'made visible'}"})


@bp.delete("/reviews/<int:rid>")
@admin_required
def delete_review(rid):
    if not execute("DELETE FROM review WHERE review_id = :r", r=rid).rowcount:
        raise ApiError(404, "Review not found")
    return jsonify({"message": "Review deleted"})


@bp.get("/audit")
@admin_required
def audit():
    a = request.args
    where, p = ["1=1"], {}
    if a.get("table"):
        where.append("table_name = :t")
        p["t"] = a["table"]
    return jsonify(paginate(f"SELECT * FROM audit_log WHERE {' AND '.join(where)}", p,
                            arg_int(a, "page", 1, 1), arg_int(a, "per_page", 25, 1, 100), "audit_id DESC"))


# ---------------------------------------------------------- generic CRUD
@bp.get("/<name>")
@admin_required
def list_entity(name):
    ent = _entity(name)
    a = request.args
    where, p = [], {}
    if a.get("q"):
        where.append("(" + " OR ".join(f"{c} LIKE :q" for c in ent["search"]) + ")")
        p["q"] = f"%{a['q'].strip()}%"
    for arg, col in ent.get("filter", {}).items():
        if a.get(arg):
            where.append(f"{col} = :f_{arg}")
            p[f"f_{arg}"] = arg_int(a, arg)
    sql = ent["list_sql"] + (" WHERE " + " AND ".join(where) if where else "")
    pk = ent["pk"]
    order = "agency, destination" if isinstance(pk, list) else f"{pk} DESC"
    return jsonify(paginate(sql, p, arg_int(a, "page", 1, 1), arg_int(a, "per_page", 15, 1, 100), order))


@bp.post("/<name>")
@admin_required
def create_entity(name):
    ent = _entity(name)
    data = request.get_json(silent=True) or {}
    values = _validate(ent, data, creating=True)
    if ent["table"] == "hotel_room":
        values["available_rooms"] = values.get("total_rooms", 0)
    if ent["table"] == "event":
        values["tickets_available"] = values.get("total_tickets", 0)
    cols = ", ".join(values)
    params = ", ".join(f":{k}" for k in values)
    res = execute(f"INSERT INTO {ent['table']} ({cols}) VALUES ({params})", **values)
    return jsonify({"message": f"{ent['singular'].capitalize()} created", "id": res.lastrowid}), 201


@bp.put("/<name>/<raw_id>")
@admin_required
def update_entity(name, raw_id):
    ent = _entity(name)
    data = request.get_json(silent=True) or {}
    values = _validate(ent, data, creating=False)
    if not values:
        raise ApiError(400, "Nothing to update")
    if ent["table"] == "users" and int(raw_id) == g.user["user_id"] and \
            (values.get("role") == "TOURIST" or values.get("is_active") is False):
        raise ApiError(400, "You cannot remove your own admin access")
    where, wp = _pk_where(ent, raw_id)
    sets = ", ".join(f"{k} = :{k}" for k in values)
    res = execute(f"UPDATE {ent['table']} SET {sets} WHERE {where}", **values, **wp)
    if not res.rowcount and not fetch_one(f"SELECT 1 FROM {ent['table']} WHERE {where}", **wp):
        raise ApiError(404, "Record not found")
    return jsonify({"message": "Saved"})


@bp.delete("/<name>/<raw_id>")
@admin_required
def delete_entity(name, raw_id):
    ent = _entity(name)
    if ent["table"] == "users" and int(raw_id) == g.user["user_id"]:
        raise ApiError(400, "You cannot delete your own account")
    where, wp = _pk_where(ent, raw_id)
    if not execute(f"DELETE FROM {ent['table']} WHERE {where}", **wp).rowcount:
        raise ApiError(404, "Record not found")
    return jsonify({"message": "Deleted"})
