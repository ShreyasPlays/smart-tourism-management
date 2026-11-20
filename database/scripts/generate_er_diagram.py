"""
Generates docs/ER_diagram.png / .svg / .dot straight from the live MySQL
schema (information_schema), so the diagram can never drift from the code.

    cd backend
    python ../database/scripts/generate_er_diagram.py      # needs Graphviz `dot` on PATH

Crow's-foot style: each FK edge is drawn child -> parent and labelled N:1
(or 1:1 when the FK column is also UNIQUE, e.g. payment -> hotel_booking).
"""
import os
import subprocess
import sys

import pymysql

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))
from config import Config  # noqa: E402

DOCS = os.path.join(os.path.dirname(__file__), "..", "..", "docs")
GROUPS = {  # colour tables by module
    "#DDEFEF": ["users", "user_interest", "category"],
    "#FFF1D1": ["destination", "attraction", "hotel", "hotel_room", "restaurant", "event"],
    "#E6E8F2": ["trip", "itinerary", "itinerary_item"],
    "#F8E1EA": ["hotel_booking", "event_booking", "payment", "payment_transaction"],
    "#E3F1E3": ["travel_agency", "agency_service", "agency_availability", "agency_specialty"],
    "#EEEEEE": ["review", "audit_log"],
}


def main():
    conn = pymysql.connect(host=Config.DB_HOST, port=Config.DB_PORT, user=Config.DB_ADMIN_USER,
                           password=Config.DB_ADMIN_PASSWORD, database="information_schema")
    cur = conn.cursor()
    db = Config.DB_NAME
    cur.execute("""SELECT TABLE_NAME, COLUMN_NAME, COLUMN_TYPE, COLUMN_KEY, IS_NULLABLE FROM COLUMNS
                    WHERE TABLE_SCHEMA=%s AND TABLE_NAME IN (SELECT TABLE_NAME FROM TABLES
                          WHERE TABLE_SCHEMA=%s AND TABLE_TYPE='BASE TABLE') ORDER BY TABLE_NAME, ORDINAL_POSITION""", (db, db))
    cols = {}
    for t, c, typ, key, nul in cur.fetchall():
        cols.setdefault(t, []).append((c, typ, key, nul))
    cur.execute("""SELECT TABLE_NAME, COLUMN_NAME, REFERENCED_TABLE_NAME, REFERENCED_COLUMN_NAME FROM KEY_COLUMN_USAGE
                    WHERE TABLE_SCHEMA=%s AND REFERENCED_TABLE_NAME IS NOT NULL""", (db,))
    fks = cur.fetchall()
    cur.execute("""SELECT s.TABLE_NAME, s.COLUMN_NAME FROM STATISTICS s WHERE s.TABLE_SCHEMA=%s AND s.NON_UNIQUE=0
                    GROUP BY s.TABLE_NAME, s.INDEX_NAME, s.COLUMN_NAME HAVING COUNT(*) = 1""", (db,))
    unique_cols = set(cur.fetchall())
    cur.execute("""SELECT TABLE_NAME, INDEX_NAME, COUNT(*) FROM STATISTICS WHERE TABLE_SCHEMA=%s AND NON_UNIQUE=0
                    GROUP BY TABLE_NAME, INDEX_NAME HAVING COUNT(*) = 1""", (db,))
    single_unique = {(t, i) for t, i, _ in cur.fetchall()}
    cur.execute("""SELECT TABLE_NAME, INDEX_NAME, COLUMN_NAME FROM STATISTICS WHERE TABLE_SCHEMA=%s AND NON_UNIQUE=0""", (db,))
    unique_cols = {(t, c) for t, i, c in cur.fetchall() if (t, i) in single_unique}
    fk_cols = {(t, c) for t, c, _, _ in fks}
    conn.close()

    color = {t: c for c, ts in GROUPS.items() for t in ts}
    out = ['digraph ER {', '  graph [rankdir=LR, splines=spline, nodesep=0.5, ranksep=1.1, fontname="Helvetica", bgcolor="white",',
           '         label="Smart Tourism Management System - ER diagram (generated from MySQL)", labelloc=t, fontsize=22];',
           '  node [shape=plaintext, fontname="Helvetica", fontsize=10];', '  edge [color="#4A4E72", arrowhead=none, fontsize=9, fontname="Helvetica"];']
    for t, cs in cols.items():
        rows = []
        for c, typ, key, nul in cs:
            tags = []
            if key == "PRI":
                tags.append("PK")
            if (t, c) in fk_cols:
                tags.append("FK")
            if (t, c) in unique_cols and key != "PRI":
                tags.append("UQ")
            name = f"<B>{c}</B>" if key == "PRI" else (f"<I>{c}</I>" if (t, c) in fk_cols else c)
            rows.append(f'<TR><TD ALIGN="LEFT" PORT="{c}">{name}</TD><TD ALIGN="LEFT"><FONT COLOR="#4A4E72">{typ.split("(")[0] if typ.startswith("enum") else typ}</FONT></TD>'
                        + (f'<TD><FONT COLOR="#B4235A">{" ".join(tags)}</FONT></TD></TR>' if tags else '<TD> </TD></TR>'))
        out.append(f'  {t} [label=<<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="3" COLOR="#1E2148">'
                   f'<TR><TD COLSPAN="3" BGCOLOR="{color.get(t, "#FFFFFF")}"><B>{t.upper()}</B></TD></TR>{"".join(rows)}</TABLE>>];')
    for t, c, rt, rc in fks:
        one_to_one = (t, c) in unique_cols
        out.append(f'  {t}:{c} -> {rt}:{rc} [arrowtail={"teetee" if one_to_one else "crowodot"}, arrowhead=teetee, dir=both, '
                   f'xlabel="{"1:1" if one_to_one else "N:1"}"];')
    out.append("}")
    os.makedirs(DOCS, exist_ok=True)
    dot_path = os.path.join(DOCS, "ER_diagram.dot")
    with open(dot_path, "w") as f:
        f.write("\n".join(out))
    for fmt in ("png", "svg"):
        subprocess.run(["dot", f"-T{fmt}", "-Gdpi=110", dot_path, "-o", os.path.join(DOCS, f"ER_diagram.{fmt}")], check=True)
    print(f"ER diagram: {len(cols)} tables, {len(fks)} relationships -> docs/ER_diagram.png/.svg")


if __name__ == "__main__":
    main()
