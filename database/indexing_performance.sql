-- =====================================================================
--  indexing_performance.sql  ::  compare execution plans before/after
--  indexing on the real tables (run in MySQL Workbench; use the
--  "Execution Plan" tab or read the EXPLAIN output).
--
--  For timings on 200,000-row tables run:
--      python database/scripts/index_benchmark.py
--  which writes docs/indexing_report.md.
-- =====================================================================
USE smart_tourism;

-- 1) Destination search by city --------------------------------------
DROP INDEX idx_destination_city ON destination;
EXPLAIN SELECT * FROM destination WHERE city = 'Jaipur';           -- type=ALL (full scan)
CREATE INDEX idx_destination_city ON destination (city);
EXPLAIN SELECT * FROM destination WHERE city = 'Jaipur';           -- type=ref, key=idx_destination_city

-- 2) Hotels by destination (the FK index) ------------------------------
EXPLAIN SELECT h.name, r.room_type, r.price_per_night
          FROM hotel h JOIN hotel_room r ON r.hotel_id = h.hotel_id
         WHERE h.destination_id = 2;                               -- both tables use ref lookups

-- 3) Reviews by rating -------------------------------------------------
DROP INDEX idx_review_rating ON review;
EXPLAIN SELECT COUNT(*) FROM review WHERE rating = 5;              -- type=ALL
CREATE INDEX idx_review_rating ON review (rating);
EXPLAIN SELECT COUNT(*) FROM review WHERE rating = 5;              -- type=ref, Extra=Using index (covering)

-- 4) Booking history (composite index serves WHERE + ORDER BY) --------
-- idx_hotel_booking_user also backs the user_id foreign key, so it cannot be
-- dropped; IGNORE INDEX shows the plan MySQL would use without it.
EXPLAIN SELECT booking_id, total_amount FROM hotel_booking IGNORE INDEX (idx_hotel_booking_user)
         WHERE user_id = 2 ORDER BY booked_at DESC;                -- type=ALL + Using filesort
EXPLAIN SELECT booking_id, total_amount FROM hotel_booking
         WHERE user_id = 2 ORDER BY booked_at DESC;                -- ref on (user_id, booked_at), no filesort

-- 5) Login: users.email is UNIQUE -> const lookup ----------------------
EXPLAIN SELECT user_id, password_hash FROM users WHERE email = 'tourist@smarttourism.com';  -- type=const

-- 6) EXPLAIN ANALYZE shows real execution time (MySQL 8.0.18+) ------------
EXPLAIN ANALYZE
SELECT d.name, SUM(p.amount) AS revenue
  FROM payment p
  JOIN hotel_booking hb ON hb.booking_id = p.hotel_booking_id
  JOIN hotel_room r     ON r.room_id = hb.room_id
  JOIN hotel h          ON h.hotel_id = r.hotel_id
  JOIN destination d    ON d.destination_id = h.destination_id
 WHERE p.status = 'SUCCESSFUL'
 GROUP BY d.destination_id, d.name;

-- 7) A query that CANNOT use an index (function on the column) -----------
EXPLAIN SELECT * FROM destination WHERE UPPER(city) = 'JAIPUR';     -- type=ALL: avoid functions on indexed columns
EXPLAIN SELECT * FROM destination WHERE city LIKE 'Jai%';           -- range: prefix LIKE can use the index
EXPLAIN SELECT * FROM destination WHERE city LIKE '%pur';           -- ALL: leading wildcard cannot

-- List every index in the schema
SELECT TABLE_NAME, INDEX_NAME, GROUP_CONCAT(COLUMN_NAME ORDER BY SEQ_IN_INDEX) AS columns, NON_UNIQUE
  FROM information_schema.STATISTICS
 WHERE TABLE_SCHEMA = 'smart_tourism'
 GROUP BY TABLE_NAME, INDEX_NAME, NON_UNIQUE
 ORDER BY TABLE_NAME, INDEX_NAME;
