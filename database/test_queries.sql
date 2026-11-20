-- =====================================================================
--  test_queries.sql  ::  SQL demonstration queries (Member 3 - section D)
--  Run any block in MySQL Workbench against smart_tourism.
--   1. INSERT / UPDATE / DELETE
--   2. SELECT & filtering
--   3. Joins (INNER, LEFT, RIGHT, SELF, CROSS)
--   4. GROUP BY / HAVING & aggregates
--   5. Nested & correlated subqueries
--   6. Set operations (UNION, UNION ALL, INTERSECT/EXCEPT emulation)
--   7. Window functions & analytics used by the dashboard
-- =====================================================================
USE smart_tourism;

-- =========================== 1. DML =================================
-- INSERT a new restaurant
INSERT INTO restaurant (destination_id, name, cuisine, price_range, avg_cost_for_two, is_pure_veg, opening_time, closing_time)
VALUES (1, 'Demo Fish Thali House', 'Goan Seafood', 'Budget', 600, FALSE, '11:00', '22:00');

-- UPDATE: 10% monsoon discount on Standard rooms in Goa hotels (UPDATE with JOIN)
UPDATE hotel_room r
  JOIN hotel h ON h.hotel_id = r.hotel_id
   SET r.price_per_night = ROUND(r.price_per_night * 0.90, -1)
 WHERE h.destination_id = 1 AND r.room_type = 'Standard';

-- DELETE the demo row again
DELETE FROM restaurant WHERE name = 'Demo Fish Thali House';

-- Constraint demo: each of these FAILS on purpose
-- INSERT INTO review (user_id, hotel_id, rating) VALUES (2, 1, 7);                 -- chk_rev_rating
-- INSERT INTO review (user_id, hotel_id, destination_id, rating) VALUES (2,1,1,4); -- chk_rev_one_target
-- INSERT INTO users (full_name,email,password_hash,date_of_birth) VALUES ('X','tourist@smarttourism.com','x','2000-01-01'); -- uq_users_email
-- DELETE FROM users WHERE user_id = 2;  -- fk_hb_user: tourist has bookings (referential integrity)

-- ====================== 2. SELECT & filtering =======================
-- Destinations in Rajasthan or Kerala, cheaper than Rs 2500/day, best first
SELECT name, city, state, avg_daily_cost, avg_rating
  FROM destination
 WHERE state IN ('Rajasthan', 'Kerala') AND avg_daily_cost < 2500
 ORDER BY avg_rating DESC, avg_daily_cost;

-- Pattern matching + range + NULL handling
SELECT name, entry_fee, opening_time
  FROM attraction
 WHERE name LIKE '%Fort%' OR (entry_fee BETWEEN 100 AND 500 AND opening_time IS NOT NULL)
 ORDER BY entry_fee DESC
 LIMIT 10;

-- Full-text search (uses ftx_destination_text)
SELECT name, city, MATCH(name, city, state, description) AGAINST ('lake palace') AS relevance
  FROM destination
 WHERE MATCH(name, city, state, description) AGAINST ('lake palace')
 ORDER BY relevance DESC;

-- Upcoming events in the next 60 days with tickets left
SELECT e.name, d.city, e.start_date, e.ticket_price, e.tickets_available
  FROM event e JOIN destination d ON d.destination_id = e.destination_id
 WHERE e.start_date BETWEEN CURDATE() AND CURDATE() + INTERVAL 60 DAY
   AND e.tickets_available > 0
 ORDER BY e.start_date;

-- ============================ 3. JOINS ==============================
-- INNER JOIN: booking history of one tourist (5 tables)
SELECT hb.booking_id, d.name AS destination, h.name AS hotel, r.room_type,
       hb.check_in, hb.check_out, hb.total_amount, hb.status, p.status AS payment
  FROM hotel_booking hb
  JOIN hotel_room  r ON r.room_id = hb.room_id
  JOIN hotel       h ON h.hotel_id = r.hotel_id
  JOIN destination d ON d.destination_id = h.destination_id
  JOIN payment     p ON p.hotel_booking_id = hb.booking_id
 WHERE hb.user_id = 2
 ORDER BY hb.check_in DESC;

-- LEFT JOIN: every hotel, even those that were never booked
SELECT h.name, COUNT(hb.booking_id) AS bookings
  FROM hotel h
  LEFT JOIN hotel_room r     ON r.hotel_id = h.hotel_id
  LEFT JOIN hotel_booking hb ON hb.room_id = r.room_id AND hb.status <> 'CANCELLED'
 GROUP BY h.hotel_id, h.name
 ORDER BY bookings;

-- LEFT JOIN ... IS NULL (anti-join): tourists who have never booked anything
SELECT u.user_id, u.full_name
  FROM users u
  LEFT JOIN hotel_booking hb ON hb.user_id = u.user_id
  LEFT JOIN event_booking eb ON eb.user_id = u.user_id
 WHERE u.role = 'TOURIST' AND hb.booking_id IS NULL AND eb.booking_id IS NULL;

-- RIGHT JOIN: categories and how many attractions use each
SELECT c.name AS category, COUNT(a.attraction_id) AS attractions
  FROM attraction a
 RIGHT JOIN category c ON c.category_id = a.category_id
 GROUP BY c.category_id, c.name;

-- SELF JOIN: pairs of destinations in the same state
SELECT d1.name AS destination, d2.name AS also_in_same_state, d1.state
  FROM destination d1
  JOIN destination d2 ON d1.state = d2.state AND d1.destination_id < d2.destination_id;

-- CROSS JOIN (bounded): every room type x number of nights price grid for hotel 2
SELECT r.room_type, n.nights, r.price_per_night * n.nights AS total
  FROM hotel_room r
 CROSS JOIN (SELECT 1 AS nights UNION SELECT 2 UNION SELECT 3 UNION SELECT 5 UNION SELECT 7) n
 WHERE r.hotel_id = 2
 ORDER BY r.room_type, n.nights;

-- ================ 4. GROUP BY / HAVING / aggregates ================
-- Average, min, max hotel price per destination; only where avg > 4000
SELECT d.name, COUNT(DISTINCT h.hotel_id) AS hotels,
       MIN(r.price_per_night) AS cheapest, MAX(r.price_per_night) AS costliest,
       ROUND(AVG(r.price_per_night), 0) AS avg_price
  FROM destination d
  JOIN hotel h      ON h.destination_id = d.destination_id
  JOIN hotel_room r ON r.hotel_id = h.hotel_id
 GROUP BY d.destination_id, d.name
HAVING AVG(r.price_per_night) > 4000
 ORDER BY avg_price DESC;

-- Revenue by destination (successful payments only)
SELECT d.name AS destination, SUM(p.amount) AS revenue, COUNT(*) AS paid_bookings
  FROM payment p
  JOIN hotel_booking hb ON hb.booking_id = p.hotel_booking_id
  JOIN hotel_room r     ON r.room_id = hb.room_id
  JOIN hotel h          ON h.hotel_id = r.hotel_id
  JOIN destination d    ON d.destination_id = h.destination_id
 WHERE p.status = 'SUCCESSFUL'
 GROUP BY d.destination_id, d.name
 ORDER BY revenue DESC;

-- Rating distribution and share of 5-star reviews
SELECT rating, COUNT(*) AS reviews,
       ROUND(100 * COUNT(*) / (SELECT COUNT(*) FROM review), 1) AS pct
  FROM review
 GROUP BY rating WITH ROLLUP;

-- Monthly booking trend for the last 12 months
SELECT DATE_FORMAT(booked_at, '%Y-%m') AS month, COUNT(*) AS bookings, SUM(total_amount) AS value
  FROM hotel_booking
 WHERE booked_at >= CURDATE() - INTERVAL 12 MONTH
 GROUP BY month
 ORDER BY month;

-- Payment method popularity among successful payments, only methods used 10+ times
SELECT method, COUNT(*) AS uses, SUM(amount) AS total
  FROM payment WHERE status = 'SUCCESSFUL'
 GROUP BY method HAVING COUNT(*) >= 10;

-- ================== 5. Nested & correlated subqueries ===============
-- Nested: attractions whose fee is above the overall average fee
SELECT name, entry_fee FROM attraction
 WHERE entry_fee > (SELECT AVG(entry_fee) FROM attraction)
 ORDER BY entry_fee DESC;

-- Nested with IN: destinations that have at least one 5-star hotel
SELECT name FROM destination
 WHERE destination_id IN (SELECT destination_id FROM hotel WHERE star_rating = 5);

-- Correlated: the most expensive attraction in EACH destination
SELECT d.name AS destination, a.name AS attraction, a.entry_fee
  FROM attraction a JOIN destination d ON d.destination_id = a.destination_id
 WHERE a.entry_fee = (SELECT MAX(a2.entry_fee) FROM attraction a2
                       WHERE a2.destination_id = a.destination_id)
 ORDER BY a.entry_fee DESC;

-- Correlated: hotels rated above the average of their own destination
SELECT h.name, h.avg_rating, h.destination_id
  FROM hotel h
 WHERE h.avg_rating > (SELECT AVG(h2.avg_rating) FROM hotel h2 WHERE h2.destination_id = h.destination_id);

-- EXISTS: tourists who reviewed a destination they actually booked a hotel in
SELECT DISTINCT u.full_name
  FROM users u JOIN review rv ON rv.user_id = u.user_id AND rv.destination_id IS NOT NULL
 WHERE EXISTS (SELECT 1 FROM hotel_booking hb
                 JOIN hotel_room r ON r.room_id = hb.room_id
                 JOIN hotel h ON h.hotel_id = r.hotel_id
                WHERE hb.user_id = u.user_id AND h.destination_id = rv.destination_id);

-- NOT EXISTS: destinations with no upcoming event
SELECT d.name FROM destination d
 WHERE NOT EXISTS (SELECT 1 FROM event e WHERE e.destination_id = d.destination_id AND e.end_date >= CURDATE());

-- ALL / ANY
SELECT name, price_per_day FROM agency_service s JOIN travel_agency t USING (agency_id)
 WHERE s.destination_id = 2
   AND price_per_day <= ALL (SELECT price_per_day FROM agency_service WHERE destination_id = 2);

-- Derived table: tourists whose total spend is above the average spend
SELECT * FROM (
  SELECT user_id, SUM(amount) AS spent FROM payment WHERE status = 'SUCCESSFUL' GROUP BY user_id
) s
WHERE s.spent > (SELECT AVG(t.spent) FROM (SELECT SUM(amount) AS spent FROM payment
                                           WHERE status = 'SUCCESSFUL' GROUP BY user_id) t);

-- ======================== 6. Set operations =========================
-- UNION: one list of "things to do" in Jaipur (attractions + events)
SELECT 'Attraction' AS type, name, entry_fee AS price FROM attraction WHERE destination_id = 2
UNION
SELECT 'Event', name, ticket_price FROM event WHERE destination_id = 2
ORDER BY price;

-- UNION ALL: total booking value from both booking tables
SELECT 'Hotel' AS source, SUM(total_amount) FROM hotel_booking WHERE status <> 'CANCELLED'
UNION ALL
SELECT 'Event', SUM(total_amount) FROM event_booking WHERE status <> 'CANCELLED';

-- INTERSECT (MySQL 8.0.31+): users who booked BOTH a hotel and an event
SELECT user_id FROM hotel_booking
INTERSECT
SELECT user_id FROM event_booking;

-- EXCEPT (MySQL 8.0.31+): users who booked hotels but never events
SELECT user_id FROM hotel_booking
EXCEPT
SELECT user_id FROM event_booking;

-- Same as INTERSECT for older MySQL versions
SELECT DISTINCT hb.user_id FROM hotel_booking hb
 WHERE hb.user_id IN (SELECT user_id FROM event_booking);

-- ================== 7. Window functions & analytics =================
-- Rank hotels inside each destination by guest rating
SELECT d.name AS destination, h.name AS hotel, h.avg_rating,
       RANK() OVER (PARTITION BY h.destination_id ORDER BY h.avg_rating DESC) AS rank_in_destination
  FROM hotel h JOIN destination d ON d.destination_id = h.destination_id;

-- Running total of monthly revenue
SELECT month, revenue,
       SUM(revenue) OVER (ORDER BY month) AS running_total
  FROM (SELECT DATE_FORMAT(paid_at, '%Y-%m') AS month, SUM(amount) AS revenue
          FROM payment WHERE status = 'SUCCESSFUL' GROUP BY month) m
 ORDER BY month;

-- Top 3 attractions per category (CTE + ROW_NUMBER)
WITH ranked AS (
  SELECT c.name AS category, a.name, a.avg_rating,
         ROW_NUMBER() OVER (PARTITION BY a.category_id ORDER BY a.avg_rating DESC, a.popularity_score DESC) AS rn
    FROM attraction a JOIN category c ON c.category_id = a.category_id)
SELECT category, name, avg_rating FROM ranked WHERE rn <= 3;

-- Age-group wise spending (stored function inside GROUP BY)
SELECT fn_age_group(u.date_of_birth) AS age_group, COUNT(DISTINCT u.user_id) AS tourists,
       IFNULL(SUM(p.amount), 0) AS spent
  FROM users u LEFT JOIN payment p ON p.user_id = u.user_id AND p.status = 'SUCCESSFUL'
 WHERE u.role = 'TOURIST'
 GROUP BY age_group
 ORDER BY spent DESC;

-- Using the views
SELECT * FROM Popular_Destinations ORDER BY popularity_index DESC LIMIT 5;
SELECT * FROM Hotel_Availability WHERE availability_status <> 'Available';
SELECT * FROM Admin_Booking_Summary ORDER BY month DESC LIMIT 6;
SELECT * FROM Travel_Agency_Ranking ORDER BY agency_rank;
SELECT * FROM Tourist_Trip_Summary WHERE user_id = 2;
