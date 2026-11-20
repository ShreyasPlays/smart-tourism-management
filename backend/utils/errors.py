"""
Central error handling: every error leaves the API as JSON
    {"error": "<human readable message>", "details": {...optional...}}

MySQL errors are translated into friendly messages:
  * SIGNAL SQLSTATE '45000' from our stored procedures -> 400 with its text
  * duplicate key   (1062) -> 409
  * foreign key     (1451/1452) -> 409 / 400
  * CHECK violation (3819) -> 400 with a readable explanation
"""
import logging
import re

from flask import jsonify
from sqlalchemy.exc import DBAPIError
from werkzeug.exceptions import HTTPException

log = logging.getLogger("smart_tourism")


class ApiError(Exception):
    def __init__(self, status, message, details=None):
        super().__init__(message)
        self.status, self.message, self.details = status, message, details


CHECK_MESSAGES = {
    "chk_room_avail": "Not enough rooms available",
    "chk_event_tickets": "Not enough tickets available",
    "chk_rev_rating": "Rating must be between 1 and 5",
    "chk_trip_dates": "End date must be on or after the start date",
    "chk_trip_len": "A trip can be at most 30 days long",
    "chk_hb_dates": "Check-out must be after check-in",
    "chk_users_email": "Please enter a valid email address",
    "chk_users_phone": "Please enter a valid phone number",
    "chk_attr_time": "Closing time must be after opening time",
    "chk_event_dates": "Event end date must be on or after its start date",
    "chk_aa_dates": "Availability end date must be on or after the start date",
    "chk_as_days": "max_days must be greater than or equal to min_days",
}
DUPLICATE_MESSAGES = {
    "uq_users_email": "An account with this email already exists",
    "uq_rev_dest": "You have already reviewed this destination",
    "uq_rev_attr": "You have already reviewed this attraction",
    "uq_rev_hotel": "You have already reviewed this hotel",
    "uq_rev_rest": "You have already reviewed this restaurant",
    "uq_room_type": "This hotel already has that room type",
}


def mysql_error_to_api(exc):
    orig = getattr(exc, "orig", exc)
    args = getattr(orig, "args", ())
    code = args[0] if args and isinstance(args[0], int) else None
    msg = str(args[1]) if len(args) > 1 else str(orig)
    if code == 1644:                                  # SIGNAL SQLSTATE '45000'
        return ApiError(400, msg)
    if code == 1062:
        key = re.search(r"for key '(?:\w+\.)?(\w+)'", msg)
        return ApiError(409, DUPLICATE_MESSAGES.get(key.group(1) if key else "", "This record already exists"))
    if code == 1451:
        return ApiError(409, "This record is in use by other records and cannot be deleted")
    if code == 1452:
        return ApiError(400, "A referenced record does not exist")
    if code == 3819:
        name = re.search(r"Check constraint '(\w+)'", msg)
        n = name.group(1) if name else ""
        return ApiError(400, CHECK_MESSAGES.get(n, f"Invalid value (rule {n} violated)"))
    if code in (1048, 1364):
        return ApiError(400, "A required field is missing")
    if code in (1265, 1366, 1292):
        return ApiError(400, "One of the values has the wrong format")
    return None


def register_error_handlers(app):
    @app.errorhandler(ApiError)
    def _api(e):
        body = {"error": e.message}
        if e.details:
            body["details"] = e.details
        return jsonify(body), e.status

    @app.errorhandler(DBAPIError)
    def _db(e):
        api = mysql_error_to_api(e)
        if api:
            return _api(api)
        log.exception("Database error")
        return jsonify({"error": "Database error. Please try again."}), 500

    @app.errorhandler(HTTPException)
    def _http(e):
        return jsonify({"error": e.description or e.name}), e.code

    @app.errorhandler(Exception)
    def _any(e):
        import pymysql
        if isinstance(e, pymysql.err.MySQLError):
            api = mysql_error_to_api(e)
            if api:
                return _api(api)
        log.exception("Unhandled error")
        return jsonify({"error": "Something went wrong on the server"}), 500
