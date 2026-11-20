"""
Concurrency demonstration: N tourists try to book the LAST room at the same
instant. Each runs in its own thread with its own MySQL connection and calls
the BookHotel() stored procedure, which locks the room row with
SELECT ... FOR UPDATE.

Expected result: exactly ONE booking succeeds, all others are refused, and
available_rooms never goes below 0.

    cd backend
    python ../database/scripts/concurrency_test.py            # 5 tourists
    python ../database/scripts/concurrency_test.py --users 10
"""
import argparse
import os
import sys
import threading
import time

import pymysql

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))
from config import Config  # noqa: E402

ROOM_ID = 1  # sample data gives this room type exactly 1 room


def connect():
    return pymysql.connect(host=Config.DB_HOST, port=Config.DB_PORT, user=Config.DB_USER,
                           password=Config.DB_PASSWORD, database=Config.DB_NAME, autocommit=True)


def reset():
    c = connect()
    with c.cursor() as cur:
        cur.execute("UPDATE hotel_booking SET status='CANCELLED' WHERE room_id=%s AND status='CONFIRMED'", (ROOM_ID,))
        cur.execute("SELECT total_rooms, available_rooms FROM hotel_room WHERE room_id=%s", (ROOM_ID,))
        total, avail = cur.fetchone()
    c.close()
    return total, avail


def tourist(user_id, barrier, results):
    conn = connect()
    try:
        with conn.cursor() as cur:
            barrier.wait()                       # everybody fires at the same moment
            t0 = time.perf_counter()
            try:
                cur.execute("CALL BookHotel(%s, %s, CURDATE() + INTERVAL 10 DAY, CURDATE() + INTERVAL 12 DAY,"
                            " 1, 1, NULL, @b, @p, @a)", (user_id, ROOM_ID))
                cur.execute("SELECT @b, @a")
                bid, amount = cur.fetchone()
                results.append((user_id, "BOOKED", f"booking #{bid}, Rs.{amount}", time.perf_counter() - t0))
            except pymysql.err.MySQLError as e:
                results.append((user_id, "REFUSED", e.args[1], time.perf_counter() - t0))
    finally:
        conn.close()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--users", type=int, default=5)
    n = ap.parse_args().users
    total, avail = reset()
    print(f"Room {ROOM_ID}: total_rooms={total}, available_rooms={avail}")
    print(f"Launching {n} simultaneous booking attempts for the last room...\n")

    barrier, results = threading.Barrier(n), []
    threads = [threading.Thread(target=tourist, args=(uid, barrier, results)) for uid in range(2, 2 + n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    for uid, status, msg, secs in sorted(results, key=lambda r: r[3]):
        print(f"  tourist {uid:>2}  {status:<8} {secs * 1000:7.1f} ms   {msg}")

    c = connect()
    with c.cursor() as cur:
        cur.execute("SELECT available_rooms FROM hotel_room WHERE room_id=%s", (ROOM_ID,))
        left = cur.fetchone()[0]
    c.close()
    ok = sum(1 for r in results if r[1] == "BOOKED")
    print(f"\nSuccessful bookings: {ok}   available_rooms now: {left}")
    print("PASS - no double booking" if ok == 1 and left == 0 else "FAIL")
    reset()  # leave the demo room free again
    return 0 if ok == 1 and left == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
