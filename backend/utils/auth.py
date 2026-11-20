"""
Authentication & authorization.

* Passwords are hashed with PBKDF2-SHA256 + random salt (werkzeug) -
  the plain password is never stored or logged.
* Login returns a signed JWT (HS256) that the frontend sends as
  `Authorization: Bearer <token>`.
* @login_required / @admin_required protect routes (role-based access).
"""
from datetime import datetime, timedelta, timezone
from functools import wraps

import jwt
from flask import g, request
from werkzeug.security import check_password_hash, generate_password_hash

from config import Config
from models.db import fetch_one

from .errors import ApiError


def hash_password(plain):
    return generate_password_hash(plain, method="pbkdf2:sha256", salt_length=16)


def verify_password(hashed, plain):
    try:
        return check_password_hash(hashed, plain)
    except ValueError:
        return False


def create_token(user):
    now = datetime.now(timezone.utc)
    payload = {"sub": str(user["user_id"]), "role": user["role"], "iat": now,
               "exp": now + timedelta(hours=Config.TOKEN_HOURS)}
    return jwt.encode(payload, Config.SECRET_KEY, algorithm="HS256")


def _current_user():
    header = request.headers.get("Authorization", "")
    if not header.startswith("Bearer "):
        raise ApiError(401, "Please log in to continue")
    try:
        payload = jwt.decode(header[7:], Config.SECRET_KEY, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise ApiError(401, "Your session has expired, please log in again")
    except jwt.InvalidTokenError:
        raise ApiError(401, "Invalid session, please log in again")
    user = fetch_one("SELECT user_id, full_name, email, role, is_active, date_of_birth "
                     "FROM users WHERE user_id = :id", id=int(payload["sub"]))
    if not user or not user["is_active"]:
        raise ApiError(401, "Account not found or disabled")
    return user


def login_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        g.user = _current_user()
        return fn(*a, **kw)
    return wrapper


def admin_required(fn):
    @wraps(fn)
    def wrapper(*a, **kw):
        g.user = _current_user()
        if g.user["role"] != "ADMIN":
            raise ApiError(403, "Administrator access required")
        return fn(*a, **kw)
    return wrapper


def optional_user():
    """Return the logged-in user if a valid token is present, else None."""
    try:
        return _current_user()
    except ApiError:
        return None
