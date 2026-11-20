"""
Small, dependency-free input validator.

    v = Validator(request.get_json(silent=True))
    email = v.email("email")
    dob   = v.date("date_of_birth", past=True)
    rooms = v.integer("rooms", min_value=1, max_value=10, default=1)
    v.check()          # raises ApiError(422) listing every invalid field
"""
import re
from datetime import date, datetime

from .errors import ApiError

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class Validator:
    def __init__(self, data):
        self.data = data if isinstance(data, dict) else {}
        self.errors = {}

    # ----- internal -----
    def _get(self, name, required, default):
        v = self.data.get(name)
        if isinstance(v, str):
            v = v.strip()
        if v in (None, ""):
            if required:
                self.errors[name] = "This field is required"
            return None, True
        return v, False

    def _fail(self, name, msg):
        self.errors.setdefault(name, msg)
        return None

    # ----- field types -----
    def string(self, name, required=True, min_len=1, max_len=255, default=None):
        v, missing = self._get(name, required, default)
        if missing:
            return default
        v = str(v)
        if len(v) < min_len:
            return self._fail(name, f"Must be at least {min_len} characters")
        if len(v) > max_len:
            return self._fail(name, f"Must be at most {max_len} characters")
        return v

    def email(self, name, required=True):
        v = self.string(name, required, max_len=120)
        if v and not EMAIL_RE.match(v):
            return self._fail(name, "Enter a valid email address")
        return v.lower() if v else v

    def password(self, name, required=True):
        v, missing = self._get(name, required, None)
        if missing:
            return None
        v = str(v)
        if len(v) < 8 or not re.search(r"[A-Za-z]", v) or not re.search(r"\d", v):
            return self._fail(name, "Password needs 8+ characters with letters and numbers")
        return v

    def integer(self, name, required=True, min_value=None, max_value=None, default=None):
        v, missing = self._get(name, required, default)
        if missing:
            return default
        try:
            v = int(v)
        except (TypeError, ValueError):
            return self._fail(name, "Must be a whole number")
        if min_value is not None and v < min_value:
            return self._fail(name, f"Must be at least {min_value}")
        if max_value is not None and v > max_value:
            return self._fail(name, f"Must be at most {max_value}")
        return v

    def number(self, name, required=True, min_value=None, max_value=None, default=None):
        v, missing = self._get(name, required, default)
        if missing:
            return default
        try:
            v = float(v)
        except (TypeError, ValueError):
            return self._fail(name, "Must be a number")
        if min_value is not None and v < min_value:
            return self._fail(name, f"Must be at least {min_value}")
        if max_value is not None and v > max_value:
            return self._fail(name, f"Must be at most {max_value}")
        return v

    def date(self, name, required=True, past=False, future=False, default=None):
        v, missing = self._get(name, required, default)
        if missing:
            return default
        try:
            d = datetime.strptime(str(v)[:10], "%Y-%m-%d").date()
        except ValueError:
            return self._fail(name, "Use the format YYYY-MM-DD")
        if past and d >= date.today():
            return self._fail(name, "Must be a date in the past")
        if future and d < date.today():
            return self._fail(name, "Cannot be in the past")
        return d

    def time(self, name, required=False):
        v, missing = self._get(name, required, None)
        if missing:
            return None
        if not re.match(r"^\d{1,2}:\d{2}(:\d{2})?$", str(v)):
            return self._fail(name, "Use the format HH:MM")
        return str(v)[:5]

    def choice(self, name, options, required=True, default=None):
        v, missing = self._get(name, required, default)
        if missing:
            return default
        if isinstance(v, str):
            match = next((o for o in options if o.lower() == v.lower()), None)
            if match:
                return match
        if v in options:
            return v
        return self._fail(name, f"Must be one of: {', '.join(map(str, options))}")

    def boolean(self, name, default=False):
        v = self.data.get(name, default)
        if isinstance(v, str):
            return v.lower() in ("1", "true", "yes", "on")
        return bool(v)

    def int_list(self, name, required=False):
        v = self.data.get(name)
        if v in (None, ""):
            if required:
                self.errors[name] = "This field is required"
            return []
        if not isinstance(v, list):
            return self._fail(name, "Must be a list") or []
        try:
            return [int(x) for x in v]
        except (TypeError, ValueError):
            return self._fail(name, "Must be a list of ids") or []

    def check(self):
        if self.errors:
            raise ApiError(422, "Please correct the highlighted fields", self.errors)


def arg_int(args, name, default=None, min_value=None, max_value=None):
    """Read an optional integer query-string argument safely."""
    try:
        v = int(args.get(name, default))
    except (TypeError, ValueError):
        return default
    if min_value is not None:
        v = max(min_value, v)
    if max_value is not None:
        v = min(max_value, v)
    return v


def arg_float(args, name):
    try:
        return float(args.get(name))
    except (TypeError, ValueError):
        return None
