"""
Export the live MySQL relational database into a portable SQLite file:
    backend/data/smart_tourism.db

Why:
- MySQL 8 remains the live database used by the Flask app (triggers, stored
  procedures, transactions, row-locking).
- smart_tourism.db is an easy-to-browse relational snapshot you can open
  directly in VS Code (SQLite Viewer) or DB Browser during presentations
  without typing MySQL or Docker commands.

Run from backend/:
    python -m data.export_mysql_to_sqlite          # exports the 14 core tables
    python -m data.export_mysql_to_sqlite --all    # exports all 22 tables + 7 view_* tables
"""
import argparse
import datetime
import decimal
import os
import sqlite3
import sys

# Allow running directly as a script from backend/
BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from sqlalchemy import create_engine, inspect, text

from config import Config

DATA_DIR = os.path.dirname(os.path.abspath(__file__))
SQLITE_PATH = os.path.join(DATA_DIR, "smart_tourism.db")

# Default subset exported to smart_tourism.db for clean demo/manual inspection.
CORE_TABLES = (
    "users",
    "category",
    "destination",
    "attraction",
    "hotel",
    "hotel_room",
    "restaurant",
    "event",
    "travel_agency",
    "trip",
    "hotel_booking",
    "event_booking",
    "payment",
    "review",
)


def _mysql_type_to_sqlite(type_str):
    t = str(type_str).upper()
    if any(k in t for k in ("INT", "BOOL", "TINYINT", "SMALLINT", "BIGINT")):
        return "INTEGER"
    if any(k in t for k in ("DECIMAL", "NUMERIC", "FLOAT", "DOUBLE")):
        return "REAL"
    if any(k in t for k in ("BLOB", "BINARY")):
        return "BLOB"
    return "TEXT"


def _to_sqlite_value(val):
    if val is None or isinstance(val, (int, float, str, bytes)):
        return val
    if isinstance(val, bool):
        return int(val)
    if isinstance(val, decimal.Decimal):
        return float(val)
    if isinstance(val, (datetime.datetime, datetime.date, datetime.time, datetime.timedelta)):
        return str(val)
    return str(val)


def _create_table_sql(table_name, columns, pk_cols, fks, allowed_tables=None):
    col_defs = []
    for col in columns:
        col_type = _mysql_type_to_sqlite(col["type"])
        null_sql = "" if col.get("nullable", True) else " NOT NULL"
        col_defs.append(f'"{col["name"]}" {col_type}{null_sql}')

    if pk_cols:
        pk_sql = ", ".join(f'"{c}"' for c in pk_cols)
        col_defs.append(f"PRIMARY KEY ({pk_sql})")

    for fk in fks:
        ref_table = fk.get("referred_table")
        if not fk.get("constrained_columns") or not ref_table:
            continue
        if allowed_tables is not None and ref_table not in allowed_tables:
            continue
        local_cols = ", ".join(f'"{c}"' for c in fk["constrained_columns"])
        ref_cols = ", ".join(f'"{c}"' for c in fk["referred_columns"])
        col_defs.append(
            f'FOREIGN KEY ({local_cols}) REFERENCES "{ref_table}" ({ref_cols})'
        )

    return f'CREATE TABLE "{table_name}" (\n  ' + ",\n  ".join(col_defs) + "\n)"


def export_snapshot(output_path=SQLITE_PATH, tables=CORE_TABLES, include_views=False):
    """Copy selected MySQL tables (and optionally views) into a SQLite snapshot."""
    mysql_engine = create_engine(Config.database_url(), pool_pre_ping=True)
    inspector = inspect(mysql_engine)
    available_tables = sorted(inspector.get_table_names())
    if tables is None:
        table_names = available_tables
    else:
        wanted = set(tables)
        table_names = [t for t in available_tables if t in wanted]
    table_set = set(table_names)
    view_names = sorted(inspector.get_view_names()) if include_views else []

    if os.path.exists(output_path):
        os.remove(output_path)

    conn = sqlite3.connect(output_path)
    cur = conn.cursor()
    # Disable FK checks during bulk load; re-enable afterwards
    cur.execute("PRAGMA foreign_keys = OFF;")

    table_counts = {}
    with mysql_engine.connect() as mysql_conn:
        for table in table_names:
            cols = inspector.get_columns(table)
            pk = inspector.get_pk_constraint(table).get("constrained_columns") or []
            fks = inspector.get_foreign_keys(table) or []
            cur.execute(_create_table_sql(table, cols, pk, fks, allowed_tables=table_set))

            col_names = [c["name"] for c in cols]
            select_cols = ", ".join(f"`{c}`" for c in col_names)
            rows = mysql_conn.execute(text(f"SELECT {select_cols} FROM `{table}`")).fetchall()

            if rows:
                placeholders = ", ".join("?" for _ in col_names)
                insert_cols = ", ".join(f'"{c}"' for c in col_names)
                sql_insert = f'INSERT INTO "{table}" ({insert_cols}) VALUES ({placeholders})'
                cur.executemany(
                    sql_insert,
                    [tuple(_to_sqlite_value(v) for v in row) for row in rows],
                )
            table_counts[table] = len(rows)

        # Materialize MySQL views as readable snapshot tables prefixed with view_
        view_counts = {}
        for view in view_names:
            result = mysql_conn.execute(text(f"SELECT * FROM `{view}`"))
            cols = list(result.keys())
            rows = result.fetchall()
            snap_name = f"view_{view}"
            col_defs = ", ".join(f'"{c}" TEXT' for c in cols)
            cur.execute(f'CREATE TABLE "{snap_name}" ({col_defs})')
            if rows:
                placeholders = ", ".join("?" for _ in cols)
                insert_cols = ", ".join(f'"{c}"' for c in cols)
                cur.executemany(
                    f'INSERT INTO "{snap_name}" ({insert_cols}) VALUES ({placeholders})',
                    [tuple(_to_sqlite_value(v) for v in row) for row in rows],
                )
            view_counts[snap_name] = len(rows)

    cur.execute("PRAGMA foreign_keys = ON;")
    conn.commit()
    conn.close()
    mysql_engine.dispose()
    return table_counts, view_counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Export MySQL tables into SQLite smart_tourism.db")
    parser.add_argument("--all", action="store_true", help="Export all 22 tables and 7 SQL views")
    args = parser.parse_args()

    tables, views = export_snapshot(
        tables=None if args.all else CORE_TABLES,
        include_views=args.all,
    )
    print(f"Exported SQLite snapshot to: {SQLITE_PATH}")
    print(f"Tables ({len(tables)}): {sum(tables.values()):,} total rows")
    for name, count in tables.items():
        print(f"  - {name}: {count}")
    if views:
        print(f"Materialized SQL views ({len(views)}):")
        for name, count in views.items():
            print(f"  - {name}: {count}")
