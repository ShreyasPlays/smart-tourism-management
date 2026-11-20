-- =====================================================================
--  views.sql  ::  the five required views (+ two helper views)
-- =====================================================================
USE smart_tourism;

-- ---------------------------------------------------------------
-- 1. Tourist_Trip_Summary : one row per trip with derived duration,
--    planned items, itinerary cost and money already committed.
-- ---------------------------------------------------------------
CREATE OR REPLACE VIEW Tourist_Trip_Summary AS
SELECT t.trip_id,
       t.user_id,
       u.full_name                              AS tourist_name,
       fn_age_group(u.date_of_birth)            AS age_group,
       t.title,
       d.destination_id,
       d.name                                   AS destination,
       d.state,
       t.start_date,
       t.end_date,
       DATEDIFF(t.end_date, t.start_date) + 1   AS duration_days,
       t.travelers,
       t.budget,
       t.status,
       ta.name                                  AS agency_name,
       (SELECT COUNT(*) FROM itinerary_item ii JOIN itinerary i ON i.itinerary_id = ii.itinerary_id
         WHERE i.trip_id = t.trip_id)                                            AS planned_items,
       (SELECT IFNULL(SUM(ii.estimated_cost),0) * t.travelers
          FROM itinerary_item ii JOIN itinerary i ON i.itinerary_id = ii.itinerary_id
         WHERE i.trip_id = t.trip_id)                                            AS itinerary_cost,
       (SELECT IFNULL(SUM(hb.total_amount),0) FROM hotel_booking hb
         WHERE hb.trip_id = t.trip_id AND hb.status <> 'CANCELLED')
     + (SELECT IFNULL(SUM(eb.total_amount),0) FROM event_booking eb
         WHERE eb.trip_id = t.trip_id AND eb.status <> 'CANCELLED')              AS booked_amount
  FROM trip t
  JOIN users u        ON u.user_id = t.user_id
  JOIN destination d  ON d.destination_id = t.destination_id
  LEFT JOIN travel_agency ta ON ta.agency_id = t.agency_id;

-- ---------------------------------------------------------------
-- 2. Hotel_Availability : live room inventory per hotel / room type
-- ---------------------------------------------------------------
CREATE OR REPLACE VIEW Hotel_Availability AS
SELECT h.hotel_id,
       h.name            AS hotel_name,
       h.star_rating,
       h.avg_rating,
       d.destination_id,
       d.name            AS destination,
       d.city,
       r.room_id,
       r.room_type,
       r.price_per_night,
       r.capacity,
       r.total_rooms,
       r.available_rooms,
       r.total_rooms - r.available_rooms                             AS rooms_booked,
       ROUND(100 * (r.total_rooms - r.available_rooms) / r.total_rooms, 1) AS occupancy_pct,
       CASE WHEN r.available_rooms = 0 THEN 'Sold out'
            WHEN r.available_rooms <= 2 THEN 'Few left'
            ELSE 'Available' END                                     AS availability_status
  FROM hotel h
  JOIN hotel_room r   ON r.hotel_id = h.hotel_id
  JOIN destination d  ON d.destination_id = h.destination_id;

-- ---------------------------------------------------------------
-- 3. Popular_Destinations : ranks destinations by real activity
--    (trips planned + bookings + reviews) combined with rating.
-- ---------------------------------------------------------------
CREATE OR REPLACE VIEW Popular_Destinations AS
SELECT d.destination_id,
       d.name,
       d.city,
       d.state,
       c.name                                   AS category,
       d.avg_rating,
       d.review_count,
       d.popularity_score,
       IFNULL(tr.trips, 0)                      AS trips_planned,
       IFNULL(bk.bookings, 0)                   AS hotel_bookings,
       IFNULL(bk.revenue, 0)                    AS hotel_revenue,
       ROUND(  0.4 * d.popularity_score
             + 0.3 * d.avg_rating * 20
             + 0.3 * LEAST(100, (IFNULL(tr.trips,0) + IFNULL(bk.bookings,0)) * 5), 2) AS popularity_index
  FROM destination d
  JOIN category c ON c.category_id = d.category_id
  LEFT JOIN (SELECT destination_id, COUNT(*) AS trips
               FROM trip WHERE status <> 'CANCELLED' GROUP BY destination_id) tr
         ON tr.destination_id = d.destination_id
  LEFT JOIN (SELECT h.destination_id, COUNT(*) AS bookings, SUM(hb.total_amount) AS revenue
               FROM hotel_booking hb
               JOIN hotel_room r ON r.room_id = hb.room_id
               JOIN hotel h      ON h.hotel_id = r.hotel_id
              WHERE hb.status <> 'CANCELLED'
              GROUP BY h.destination_id) bk
         ON bk.destination_id = d.destination_id;

-- ---------------------------------------------------------------
-- Helper: every booking (hotel + event) in one shape  -> UNION ALL
-- ---------------------------------------------------------------
CREATE OR REPLACE VIEW All_Bookings AS
SELECT 'HOTEL'            AS booking_type,
       hb.booking_id,
       hb.user_id,
       h.destination_id,
       CONCAT(h.name, ' - ', r.room_type) AS item_name,
       hb.check_in        AS service_date,
       hb.total_amount,
       hb.status          AS booking_status,
       hb.booked_at,
       p.payment_id,
       p.status           AS payment_status,
       p.method           AS payment_method,
       p.paid_at
  FROM hotel_booking hb
  JOIN hotel_room r ON r.room_id = hb.room_id
  JOIN hotel h      ON h.hotel_id = r.hotel_id
  LEFT JOIN payment p ON p.hotel_booking_id = hb.booking_id
UNION ALL
SELECT 'EVENT',
       eb.booking_id,
       eb.user_id,
       e.destination_id,
       e.name,
       e.start_date,
       eb.total_amount,
       eb.status,
       eb.booked_at,
       p.payment_id,
       p.status,
       p.method,
       p.paid_at
  FROM event_booking eb
  JOIN event e ON e.event_id = eb.event_id
  LEFT JOIN payment p ON p.event_booking_id = eb.booking_id;

-- ---------------------------------------------------------------
-- 4. Admin_Booking_Summary : monthly bookings & revenue by type
-- ---------------------------------------------------------------
CREATE OR REPLACE VIEW Admin_Booking_Summary AS
SELECT DATE_FORMAT(b.booked_at, '%Y-%m')                                AS month,
       b.booking_type,
       COUNT(*)                                                         AS total_bookings,
       SUM(b.booking_status = 'CONFIRMED')                              AS confirmed,
       SUM(b.booking_status = 'COMPLETED')                              AS completed,
       SUM(b.booking_status = 'CANCELLED')                              AS cancelled,
       SUM(CASE WHEN b.payment_status = 'SUCCESSFUL' THEN b.total_amount ELSE 0 END) AS revenue,
       SUM(CASE WHEN b.payment_status = 'PENDING'    THEN b.total_amount ELSE 0 END) AS pending_amount,
       SUM(CASE WHEN b.payment_status = 'REFUNDED'   THEN b.total_amount ELSE 0 END) AS refunded_amount
  FROM All_Bookings b
 GROUP BY DATE_FORMAT(b.booked_at, '%Y-%m'), b.booking_type;

-- ---------------------------------------------------------------
-- 5. Travel_Agency_Ranking : static quality ranking of agencies
--    (the trip-specific "best available agency" is computed by the
--     backend; this view is the general leaderboard).
-- ---------------------------------------------------------------
CREATE OR REPLACE VIEW Travel_Agency_Ranking AS
SELECT ta.agency_id,
       ta.name,
       ta.rating,
       ta.years_experience,
       ta.is_active,
       COUNT(DISTINCT s.destination_id)        AS destinations_covered,
       ROUND(AVG(s.price_per_day), 2)          AS avg_price_per_day,
       IFNULL(av.slots_available, 0)           AS upcoming_slots,
       (SELECT COUNT(*) FROM trip t WHERE t.agency_id = ta.agency_id) AS trips_handled,
       ROUND(  0.50 * ta.rating / 5
             + 0.20 * LEAST(ta.years_experience, 20) / 20
             + 0.30 * LEAST(COUNT(DISTINCT s.destination_id), 10) / 10, 4) AS ranking_score,
       RANK() OVER (ORDER BY
               0.50 * ta.rating / 5
             + 0.20 * LEAST(ta.years_experience, 20) / 20
             + 0.30 * LEAST(COUNT(DISTINCT s.destination_id), 10) / 10 DESC) AS agency_rank
  FROM travel_agency ta
  LEFT JOIN agency_service s ON s.agency_id = ta.agency_id
  LEFT JOIN (SELECT agency_id, SUM(slots_available) AS slots_available
               FROM agency_availability WHERE end_date >= CURDATE()
              GROUP BY agency_id) av ON av.agency_id = ta.agency_id
 WHERE ta.is_active = TRUE
 GROUP BY ta.agency_id, ta.name, ta.rating, ta.years_experience, ta.is_active, av.slots_available;

-- ---------------------------------------------------------------
-- Helper: tourist spending statistics (for analytics dashboard)
-- ---------------------------------------------------------------
CREATE OR REPLACE VIEW Tourist_Spending AS
SELECT u.user_id,
       u.full_name,
       u.city,
       fn_age_group(u.date_of_birth)                                     AS age_group,
       COUNT(b.booking_id)                                               AS bookings,
       IFNULL(SUM(CASE WHEN b.payment_status='SUCCESSFUL' THEN b.total_amount END), 0) AS total_spent,
       IFNULL(ROUND(AVG(CASE WHEN b.payment_status='SUCCESSFUL' THEN b.total_amount END), 2), 0) AS avg_booking_value
  FROM users u
  LEFT JOIN All_Bookings b ON b.user_id = u.user_id
 WHERE u.role = 'TOURIST'
 GROUP BY u.user_id, u.full_name, u.city, u.date_of_birth;
