"""
Database access layer (SQLAlchemy Core + PyMySQL).

We deliberately write SQL ourselves (with bound parameters, never string
formatting) so every query is visible and explainable in a DBMS viva.
SQLAlchemy provides the connection pool, parameter binding and transactions.

    rows = fetch_all("SELECT * FROM hotel WHERE destination_id = :d", d=3)
    row  = fetch_one("SELECT * FROM users WHERE email = :e", e=email)
    new_id = execute("INSERT INTO ...", **values).lastrowid
    outs = call_proc("BookHotel", [user, room, ...], out_count=3)

    with transaction() as conn:          # several statements, one COMMIT
        conn.execute(text("..."), {...})
"""
from contextlib import contextmanager
from datetime import date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import create_engine, text

from config import Config

_engine = None


def init_engine(url=None):
    global _engine
    _engine = create_engine(url or Config.database_url(), pool_size=10, max_overflow=20,
                            pool_pre_ping=True, pool_recycle=1800, future=True)
    return _engine


def engine():
    if _engine is None:
        init_engine()
    return _engine


# ------------------------------------------------------------------ helpers
def _plain(v):
    """Convert MySQL driver types into JSON-friendly Python values."""
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, datetime):
        return v.isoformat(sep=" ", timespec="seconds")
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, timedelta):            # PyMySQL returns TIME columns as timedelta
        secs = int(v.total_seconds())
        return f"{secs // 3600:02d}:{(secs % 3600) // 60:02d}"
    if isinstance(v, time):
        return v.strftime("%H:%M")
    if isinstance(v, (bytes, bytearray)):
        return v.decode()
    return v


def row_to_dict(row):
    return {k: _plain(v) for k, v in row._mapping.items()}


def fetch_all(sql, **params):
    with engine().connect() as conn:
        return [row_to_dict(r) for r in conn.execute(text(sql), params)]


def fetch_one(sql, **params):
    with engine().connect() as conn:
        r = conn.execute(text(sql), params).first()
        return row_to_dict(r) if r else None


def fetch_value(sql, **params):
    with engine().connect() as conn:
        return _plain(conn.execute(text(sql), params).scalar())


def execute(sql, **params):
    """Run one INSERT/UPDATE/DELETE in its own transaction."""
    with engine().begin() as conn:
        return conn.execute(text(sql), params)


@contextmanager
def transaction():
    """Several statements committed together (rolled back on any exception)."""
    with engine().begin() as conn:
        yield conn


def call_proc(name, args, out_count=0):
    """
    CALL a stored procedure that has `out_count` OUT parameters at the end.
    Uses one raw DB-API connection so the @session variables survive
    between the CALL and the SELECT that reads them.
    """
    raw = engine().raw_connection()
    try:
        cur = raw.cursor()
        outs = [f"@o{i}" for i in range(out_count)]
        placeholders = ", ".join(["%s"] * len(args) + outs)
        cur.execute(f"CALL {name}({placeholders})", args)
        while cur.nextset():        # drain any result sets the procedure produced
            pass
        result = []
        if out_count:
            cur.execute("SELECT " + ", ".join(outs))
            result = [_plain(v) for v in cur.fetchone()]
        raw.commit()
        cur.close()
        return result
    except Exception:
        raw.rollback()
        raise
    finally:
        raw.close()


def paginate(base_sql, params, page, per_page, order_by):
    """Run a SELECT with LIMIT/OFFSET and a matching COUNT(*)."""
    page = max(1, page)
    per_page = max(1, min(per_page, 100))
    total = fetch_value(f"SELECT COUNT(*) FROM ({base_sql}) AS counted", **params)
    items = fetch_all(f"{base_sql} ORDER BY {order_by} LIMIT :_limit OFFSET :_offset",
                      **params, _limit=per_page, _offset=(page - 1) * per_page)
    return {"items": items, "page": page, "per_page": per_page, "total": total,
            "pages": (total + per_page - 1) // per_page}
