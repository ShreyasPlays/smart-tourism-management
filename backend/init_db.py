"""
One-command database installer.

    python init_db.py                 # create smart_tourism with sample data
    python init_db.py --no-sample     # schema + logic only, empty tables
    python init_db.py --security      # also create the least-privilege MySQL users
    python init_db.py --db smart_tourism_test   # install under another name (tests)

Runs the SQL files in database/ in the correct order. It understands the
mysql-client `DELIMITER` command, so it works on Windows/macOS/Linux
without needing the `mysql` command-line tool on your PATH.
"""
import argparse
import os
import re
import sys

import pymysql

from config import Config

ORDER = ["schema.sql", "indexes.sql", "triggers.sql", "procedures.sql", "views.sql"]


def split_sql(text):
    """Split a .sql file into statements, honouring DELIMITER changes."""
    statements, buf, delim = [], [], ";"
    for line in text.splitlines():
        stripped = line.strip()
        m = re.match(r"^DELIMITER\s+(\S+)\s*$", stripped, re.IGNORECASE)
        if m:
            delim = m.group(1)
            continue
        if not buf and (stripped.startswith("--") or stripped == ""):
            continue
        buf.append(line)
        if stripped.endswith(delim):
            stmt = "\n".join(buf).rstrip()
            stmt = stmt[: -len(delim)].strip()
            if stmt:
                statements.append(stmt)
            buf = []
    tail = "\n".join(buf).strip()
    if tail:
        statements.append(tail)
    return statements


def run_file(cur, path, db_name):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    if db_name != "smart_tourism":
        text = re.sub(r"\bsmart_tourism\b", db_name, text)
    count = 0
    for stmt in split_sql(text):
        cur.execute(stmt)
        count += 1
    return count


def install(db_name="smart_tourism", sample=True, security=False, quiet=False):
    files = list(ORDER)
    if sample:
        files.extend(["sample_data.sql", "island_destination.sql"])
    if security:
        files.append("security.sql")
    conn = pymysql.connect(host=Config.DB_HOST, port=Config.DB_PORT, user=Config.DB_ADMIN_USER,
                           password=Config.DB_ADMIN_PASSWORD, autocommit=True, charset="utf8mb4")
    try:
        with conn.cursor() as cur:
            # needed so stored functions can be created when binary logging is on
            try:
                cur.execute("SET GLOBAL log_bin_trust_function_creators = 1")
            except pymysql.err.MySQLError:
                pass
            for name in files:
                n = run_file(cur, os.path.join(Config.DATABASE_DIR, name), db_name)
                if not quiet:
                    print(f"  [ok] {name:<18} {n:>4} statements")
    finally:
        conn.close()


def main():
    p = argparse.ArgumentParser(description="Install the Smart Tourism MySQL database")
    p.add_argument("--no-sample", action="store_true", help="skip sample data")
    p.add_argument("--security", action="store_true", help="create MySQL users & privileges")
    p.add_argument("--db", default="smart_tourism", help="database name (default smart_tourism)")
    a = p.parse_args()
    print(f"Installing database '{a.db}' on {Config.DB_HOST}:{Config.DB_PORT} as {Config.DB_ADMIN_USER} ...")
    try:
        install(a.db, sample=not a.no_sample, security=a.security)
    except pymysql.err.OperationalError as e:
        print(f"\nCould not connect to MySQL: {e}\n"
              "Check DB_HOST / DB_ADMIN_USER / DB_ADMIN_PASSWORD in backend/.env")
        sys.exit(1)
    print("Done. Demo logins:  admin@smarttourism.com / Admin@123   |   tourist@smarttourism.com / Tourist@123")


if __name__ == "__main__":
    main()
