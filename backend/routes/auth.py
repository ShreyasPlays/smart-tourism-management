"""/api/auth  -  registration, login, logout, profile."""
from flask import Blueprint, g, jsonify, request

from models.db import execute, fetch_all, fetch_one, transaction
from services.recommendation import age_group, age_of
from sqlalchemy import text
from utils.auth import create_token, hash_password, login_required, verify_password
from utils.errors import ApiError
from utils.validators import Validator

bp = Blueprint("auth", __name__, url_prefix="/api/auth")


def _profile(user_id):
    u = fetch_one("""SELECT user_id, full_name, email, phone, date_of_birth, gender, city, role, created_at
                       FROM users WHERE user_id = :id""", id=user_id)
    u["age"] = age_of(u["date_of_birth"])
    u["age_group"] = age_group(u["date_of_birth"])
    u["interests"] = fetch_all("""SELECT c.category_id, c.name FROM user_interest ui
                                   JOIN category c ON c.category_id = ui.category_id
                                  WHERE ui.user_id = :id ORDER BY c.name""", id=user_id)
    return u


def _save_interests(conn, user_id, ids):
    conn.execute(text("DELETE FROM user_interest WHERE user_id = :u"), {"u": user_id})
    for cid in set(ids):
        conn.execute(text("INSERT INTO user_interest (user_id, category_id) VALUES (:u, :c)"), {"u": user_id, "c": cid})


@bp.post("/register")
def register():
    v = Validator(request.get_json(silent=True))
    name = v.string("full_name", min_len=2, max_len=100)
    email = v.email("email")
    password = v.password("password")
    dob = v.date("date_of_birth", past=True)
    phone = v.string("phone", required=False, max_len=15)
    gender = v.choice("gender", ["Male", "Female", "Other"], required=False)
    city = v.string("city", required=False, max_len=60)
    interests = v.int_list("interests")
    if dob and age_of(dob) > 110:
        v.errors["date_of_birth"] = "Please enter a realistic date of birth"
    v.check()

    if fetch_one("SELECT 1 FROM users WHERE email = :e", e=email):
        raise ApiError(409, "An account with this email already exists")
    with transaction() as conn:
        uid = conn.execute(text("""INSERT INTO users (full_name, email, password_hash, phone, date_of_birth, gender, city)
                                   VALUES (:n, :e, :p, :ph, :dob, :g, :c)"""),
                           {"n": name, "e": email, "p": hash_password(password), "ph": phone, "dob": dob,
                            "g": gender, "c": city}).lastrowid
        _save_interests(conn, uid, interests)
    user = _profile(uid)
    return jsonify({"message": "Registration successful", "token": create_token(user), "user": user}), 201


@bp.post("/login")
def login():
    v = Validator(request.get_json(silent=True))
    email = v.email("email")
    password = v.string("password", max_len=128)
    v.check()
    row = fetch_one("SELECT user_id, password_hash, role, is_active FROM users WHERE email = :e", e=email)
    # same message for "no such user" and "wrong password" (no account enumeration)
    if not row or not verify_password(row["password_hash"], password):
        raise ApiError(401, "Invalid email or password")
    if not row["is_active"]:
        raise ApiError(403, "This account has been disabled. Contact the administrator.")
    user = _profile(row["user_id"])
    return jsonify({"message": "Login successful", "token": create_token(user), "user": user})


@bp.post("/logout")
@login_required
def logout():
    # JWTs are stateless: the client deletes its token. Endpoint kept for a clean API contract.
    return jsonify({"message": "Logged out"})


@bp.get("/me")
@login_required
def me():
    return jsonify(_profile(g.user["user_id"]))


@bp.put("/profile")
@login_required
def update_profile():
    v = Validator(request.get_json(silent=True))
    name = v.string("full_name", min_len=2, max_len=100)
    dob = v.date("date_of_birth", past=True)
    phone = v.string("phone", required=False, max_len=15)
    gender = v.choice("gender", ["Male", "Female", "Other"], required=False)
    city = v.string("city", required=False, max_len=60)
    interests = v.int_list("interests")
    v.check()
    with transaction() as conn:
        conn.execute(text("""UPDATE users SET full_name = :n, date_of_birth = :dob, phone = :ph, gender = :g, city = :c
                              WHERE user_id = :id"""),
                     {"n": name, "dob": dob, "ph": phone, "g": gender, "c": city, "id": g.user["user_id"]})
        if "interests" in (request.get_json(silent=True) or {}):
            _save_interests(conn, g.user["user_id"], interests)
    return jsonify({"message": "Profile updated", "user": _profile(g.user["user_id"])})


@bp.put("/password")
@login_required
def change_password():
    v = Validator(request.get_json(silent=True))
    current = v.string("current_password", max_len=128)
    new = v.password("new_password")
    v.check()
    row = fetch_one("SELECT password_hash FROM users WHERE user_id = :id", id=g.user["user_id"])
    if not verify_password(row["password_hash"], current):
        raise ApiError(400, "Current password is incorrect", {"current_password": "Incorrect password"})
    execute("UPDATE users SET password_hash = :p WHERE user_id = :id", p=hash_password(new), id=g.user["user_id"])
    return jsonify({"message": "Password changed"})
