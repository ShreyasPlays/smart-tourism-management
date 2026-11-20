-- =====================================================================
--  indexes.sql  ::  secondary indexes on frequently searched columns
--  (PRIMARY KEY and UNIQUE constraints already create their own indexes,
--   e.g. users.email is indexed by uq_users_email.)
--  See indexing_performance.sql for the before/after EXPLAIN comparison.
-- =====================================================================
USE smart_tourism;

-- Destination search: "search by city / state", filter by category & rating
CREATE INDEX idx_destination_city      ON destination (city);
CREATE INDEX idx_destination_state     ON destination (state);
CREATE INDEX idx_destination_cat_rate  ON destination (category_id, avg_rating);
CREATE FULLTEXT INDEX ftx_destination_text ON destination (name, city, state, description);

-- Hotels by destination, rooms by hotel, cheapest room lookups
CREATE INDEX idx_hotel_destination     ON hotel (destination_id);
CREATE INDEX idx_hotel_room_hotel      ON hotel_room (hotel_id);
CREATE INDEX idx_hotel_room_price      ON hotel_room (price_per_night);

-- Attractions / restaurants / events by destination
CREATE INDEX idx_attraction_dest_cat   ON attraction (destination_id, category_id);
CREATE INDEX idx_restaurant_dest_price ON restaurant (destination_id, price_range);
CREATE INDEX idx_event_dates           ON event (start_date, end_date);

-- Reviews: rating filters and "reviews of X" lookups
CREATE INDEX idx_review_rating         ON review (rating);
CREATE INDEX idx_review_created        ON review (created_at);

-- Booking history per user and monthly analytics
CREATE INDEX idx_hotel_booking_user    ON hotel_booking (user_id, booked_at);
CREATE INDEX idx_hotel_booking_status  ON hotel_booking (status, check_in);
CREATE INDEX idx_event_booking_user    ON event_booking (user_id, booked_at);
CREATE INDEX idx_payment_status_date   ON payment (status, paid_at);

-- Trips per user, agency availability window lookups
CREATE INDEX idx_trip_user             ON trip (user_id, start_date);
CREATE INDEX idx_agency_avail_window   ON agency_availability (agency_id, start_date, end_date);
CREATE INDEX idx_audit_table_time      ON audit_log (table_name, changed_at);
