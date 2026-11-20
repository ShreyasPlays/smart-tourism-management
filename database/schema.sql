-- =====================================================================
--  Smart Tourism Management System  ::  schema.sql
--  Member 3 (Database Lead)  ::  MySQL 8.0+
--
--  Creates the database and every table, with primary keys, foreign
--  keys, UNIQUE (candidate) keys, CHECK constraints and defaults.
--  The schema is normalised to 3NF (see docs/normalization.md).
--
--  Run order (init_db.py does this for you):
--    schema.sql -> indexes.sql -> triggers.sql -> procedures.sql
--    -> views.sql -> sample_data.sql -> (security.sql, optional)
-- =====================================================================

DROP DATABASE IF EXISTS smart_tourism;
CREATE DATABASE smart_tourism
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
USE smart_tourism;

-- ---------------------------------------------------------------------
-- Lookup table: interest / place categories (Beach, Heritage, ...)
-- Used by attractions, destinations, events, user interests and
-- agency specialities, so a category name is stored exactly once.
-- ---------------------------------------------------------------------
CREATE TABLE category (
  category_id   INT AUTO_INCREMENT PRIMARY KEY,
  name          VARCHAR(40)  NOT NULL,
  icon          VARCHAR(40)  NOT NULL DEFAULT 'geo-alt',   -- Bootstrap-icon name
  CONSTRAINT uq_category_name UNIQUE (name)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 1. USER  (tourists and administrators)
--    Named `users` because USER is a MySQL keyword.
-- ---------------------------------------------------------------------
CREATE TABLE users (
  user_id        INT AUTO_INCREMENT PRIMARY KEY,
  full_name      VARCHAR(100) NOT NULL,
  email          VARCHAR(120) NOT NULL,
  password_hash  VARCHAR(255) NOT NULL,          -- never the plain password
  phone          VARCHAR(15),
  date_of_birth  DATE         NOT NULL,          -- age & age group are DERIVED
  gender         ENUM('Male','Female','Other') DEFAULT NULL,
  city           VARCHAR(60),
  role           ENUM('TOURIST','ADMIN') NOT NULL DEFAULT 'TOURIST',
  is_active      BOOLEAN      NOT NULL DEFAULT TRUE,
  created_at     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uq_users_email UNIQUE (email),                    -- candidate key
  CONSTRAINT chk_users_email CHECK (email LIKE '%_@_%._%'),
  CONSTRAINT chk_users_phone CHECK (phone IS NULL OR phone REGEXP '^[0-9+ -]{7,15}$')
) ENGINE=InnoDB;

-- M:N  users <-> category  (a tourist's interests)
CREATE TABLE user_interest (
  user_id      INT NOT NULL,
  category_id  INT NOT NULL,
  PRIMARY KEY (user_id, category_id),
  CONSTRAINT fk_ui_user     FOREIGN KEY (user_id)     REFERENCES users(user_id)       ON DELETE CASCADE,
  CONSTRAINT fk_ui_category FOREIGN KEY (category_id) REFERENCES category(category_id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 2. DESTINATION
-- ---------------------------------------------------------------------
CREATE TABLE destination (
  destination_id     INT AUTO_INCREMENT PRIMARY KEY,
  name               VARCHAR(100) NOT NULL,
  city               VARCHAR(60)  NOT NULL,
  state              VARCHAR(60)  NOT NULL,
  country            VARCHAR(60)  NOT NULL DEFAULT 'India',
  category_id        INT          NOT NULL,              -- primary theme
  description        TEXT,
  best_time_to_visit VARCHAR(80),
  avg_daily_cost     DECIMAL(10,2) NOT NULL,             -- food + local travel, per person per day
  popularity_score   TINYINT UNSIGNED NOT NULL DEFAULT 50,  -- 0..100
  avg_rating         DECIMAL(3,2) NOT NULL DEFAULT 0.00,    -- maintained by triggers
  review_count       INT          NOT NULL DEFAULT 0,       -- maintained by triggers
  is_featured        BOOLEAN      NOT NULL DEFAULT FALSE,
  created_at         DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uq_destination UNIQUE (name, state),
  CONSTRAINT fk_dest_category FOREIGN KEY (category_id) REFERENCES category(category_id),
  CONSTRAINT chk_dest_cost   CHECK (avg_daily_cost > 0),
  CONSTRAINT chk_dest_pop    CHECK (popularity_score BETWEEN 0 AND 100),
  CONSTRAINT chk_dest_rating CHECK (avg_rating BETWEEN 0 AND 5)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 3. ATTRACTION
-- ---------------------------------------------------------------------
CREATE TABLE attraction (
  attraction_id    INT AUTO_INCREMENT PRIMARY KEY,
  destination_id   INT          NOT NULL,
  name             VARCHAR(120) NOT NULL,
  category_id      INT          NOT NULL,
  description      TEXT,
  entry_fee        DECIMAL(10,2) NOT NULL DEFAULT 0,
  opening_time     TIME,
  closing_time     TIME,
  visit_hours      DECIMAL(3,1) NOT NULL DEFAULT 2.0,     -- typical time needed
  popularity_score TINYINT UNSIGNED NOT NULL DEFAULT 50,
  avg_rating       DECIMAL(3,2) NOT NULL DEFAULT 0.00,
  review_count     INT          NOT NULL DEFAULT 0,
  CONSTRAINT uq_attraction UNIQUE (destination_id, name),
  CONSTRAINT fk_attr_dest     FOREIGN KEY (destination_id) REFERENCES destination(destination_id) ON DELETE CASCADE,
  CONSTRAINT fk_attr_category FOREIGN KEY (category_id)    REFERENCES category(category_id),
  CONSTRAINT chk_attr_fee   CHECK (entry_fee >= 0),
  CONSTRAINT chk_attr_hours CHECK (visit_hours > 0 AND visit_hours <= 12),
  CONSTRAINT chk_attr_time  CHECK (opening_time IS NULL OR closing_time IS NULL OR closing_time > opening_time)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 4. HOTEL
-- ---------------------------------------------------------------------
CREATE TABLE hotel (
  hotel_id        INT AUTO_INCREMENT PRIMARY KEY,
  destination_id  INT          NOT NULL,
  name            VARCHAR(120) NOT NULL,
  address         VARCHAR(200),
  star_rating     TINYINT      NOT NULL,                -- official 1..5 stars
  description     TEXT,
  phone           VARCHAR(15),
  avg_rating      DECIMAL(3,2) NOT NULL DEFAULT 0.00,   -- guest review average
  review_count    INT          NOT NULL DEFAULT 0,
  CONSTRAINT uq_hotel UNIQUE (destination_id, name),
  CONSTRAINT fk_hotel_dest FOREIGN KEY (destination_id) REFERENCES destination(destination_id) ON DELETE CASCADE,
  CONSTRAINT chk_hotel_star CHECK (star_rating BETWEEN 1 AND 5)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 5. HOTEL_ROOM  (one row per room TYPE of a hotel = room inventory)
-- ---------------------------------------------------------------------
CREATE TABLE hotel_room (
  room_id          INT AUTO_INCREMENT PRIMARY KEY,
  hotel_id         INT          NOT NULL,
  room_type        ENUM('Standard','Deluxe','Suite','Family') NOT NULL,
  price_per_night  DECIMAL(10,2) NOT NULL,
  capacity         TINYINT      NOT NULL DEFAULT 2,      -- guests per room
  total_rooms      SMALLINT     NOT NULL,
  available_rooms  SMALLINT     NOT NULL,                -- maintained by triggers
  CONSTRAINT uq_room_type UNIQUE (hotel_id, room_type),
  CONSTRAINT fk_room_hotel FOREIGN KEY (hotel_id) REFERENCES hotel(hotel_id) ON DELETE CASCADE,
  CONSTRAINT chk_room_price CHECK (price_per_night > 0),
  CONSTRAINT chk_room_cap   CHECK (capacity BETWEEN 1 AND 10),
  -- the database itself makes over-booking impossible:
  CONSTRAINT chk_room_avail CHECK (available_rooms >= 0 AND available_rooms <= total_rooms)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 6. RESTAURANT
-- ---------------------------------------------------------------------
CREATE TABLE restaurant (
  restaurant_id    INT AUTO_INCREMENT PRIMARY KEY,
  destination_id   INT          NOT NULL,
  name             VARCHAR(120) NOT NULL,
  cuisine          VARCHAR(80)  NOT NULL,
  price_range      ENUM('Budget','Mid-range','Premium') NOT NULL,
  avg_cost_for_two DECIMAL(10,2) NOT NULL,
  is_pure_veg      BOOLEAN      NOT NULL DEFAULT FALSE,
  address          VARCHAR(200),
  opening_time     TIME,
  closing_time     TIME,
  avg_rating       DECIMAL(3,2) NOT NULL DEFAULT 0.00,
  review_count     INT          NOT NULL DEFAULT 0,
  CONSTRAINT uq_restaurant UNIQUE (destination_id, name),
  CONSTRAINT fk_rest_dest FOREIGN KEY (destination_id) REFERENCES destination(destination_id) ON DELETE CASCADE,
  CONSTRAINT chk_rest_cost CHECK (avg_cost_for_two > 0)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 7. EVENT
-- ---------------------------------------------------------------------
CREATE TABLE event (
  event_id          INT AUTO_INCREMENT PRIMARY KEY,
  destination_id    INT          NOT NULL,
  name              VARCHAR(120) NOT NULL,
  category_id       INT          NOT NULL,
  description       TEXT,
  venue             VARCHAR(150),
  start_date        DATE         NOT NULL,
  end_date          DATE         NOT NULL,
  start_time        TIME,
  ticket_price      DECIMAL(10,2) NOT NULL DEFAULT 0,
  total_tickets     INT          NOT NULL,
  tickets_available INT          NOT NULL,             -- maintained by triggers
  CONSTRAINT fk_event_dest     FOREIGN KEY (destination_id) REFERENCES destination(destination_id) ON DELETE CASCADE,
  CONSTRAINT fk_event_category FOREIGN KEY (category_id)    REFERENCES category(category_id),
  CONSTRAINT chk_event_dates   CHECK (end_date >= start_date),
  CONSTRAINT chk_event_price   CHECK (ticket_price >= 0),
  CONSTRAINT chk_event_tickets CHECK (tickets_available >= 0 AND tickets_available <= total_tickets)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 15. TRAVEL_AGENCY  (+ supporting tables for coverage & availability)
-- ---------------------------------------------------------------------
CREATE TABLE travel_agency (
  agency_id         INT AUTO_INCREMENT PRIMARY KEY,
  name              VARCHAR(120) NOT NULL,
  email             VARCHAR(120) NOT NULL,
  phone             VARCHAR(15),
  rating            DECIMAL(3,2) NOT NULL DEFAULT 0.00,
  years_experience  TINYINT      NOT NULL DEFAULT 1,
  description       TEXT,
  is_active         BOOLEAN      NOT NULL DEFAULT TRUE,
  CONSTRAINT uq_agency_name  UNIQUE (name),
  CONSTRAINT uq_agency_email UNIQUE (email),
  CONSTRAINT chk_agency_rating CHECK (rating BETWEEN 0 AND 5)
) ENGINE=InnoDB;

-- Which destinations an agency covers, its price and supported trip length
CREATE TABLE agency_service (
  agency_id      INT NOT NULL,
  destination_id INT NOT NULL,
  price_per_day  DECIMAL(10,2) NOT NULL,     -- per person, guide + transport
  min_days       TINYINT NOT NULL DEFAULT 1,
  max_days       TINYINT NOT NULL DEFAULT 10,
  PRIMARY KEY (agency_id, destination_id),
  CONSTRAINT fk_as_agency FOREIGN KEY (agency_id)      REFERENCES travel_agency(agency_id) ON DELETE CASCADE,
  CONSTRAINT fk_as_dest   FOREIGN KEY (destination_id) REFERENCES destination(destination_id) ON DELETE CASCADE,
  CONSTRAINT chk_as_price CHECK (price_per_day > 0),
  CONSTRAINT chk_as_days  CHECK (min_days >= 1 AND max_days >= min_days)
) ENGINE=InnoDB;

-- Date windows in which an agency can take new groups
CREATE TABLE agency_availability (
  availability_id INT AUTO_INCREMENT PRIMARY KEY,
  agency_id       INT  NOT NULL,
  start_date      DATE NOT NULL,
  end_date        DATE NOT NULL,
  slots_available SMALLINT NOT NULL DEFAULT 5,   -- groups it can still accept
  CONSTRAINT fk_aa_agency FOREIGN KEY (agency_id) REFERENCES travel_agency(agency_id) ON DELETE CASCADE,
  CONSTRAINT chk_aa_dates CHECK (end_date >= start_date),
  CONSTRAINT chk_aa_slots CHECK (slots_available >= 0)
) ENGINE=InnoDB;

-- M:N agency <-> category (what kind of trips an agency specialises in)
CREATE TABLE agency_specialty (
  agency_id   INT NOT NULL,
  category_id INT NOT NULL,
  PRIMARY KEY (agency_id, category_id),
  CONSTRAINT fk_asp_agency   FOREIGN KEY (agency_id)   REFERENCES travel_agency(agency_id) ON DELETE CASCADE,
  CONSTRAINT fk_asp_category FOREIGN KEY (category_id) REFERENCES category(category_id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 8. TRIP
--    duration is NOT stored (it is derivable from the dates -> 3NF)
-- ---------------------------------------------------------------------
CREATE TABLE trip (
  trip_id        INT AUTO_INCREMENT PRIMARY KEY,
  user_id        INT          NOT NULL,
  destination_id INT          NOT NULL,
  agency_id      INT          NULL,               -- chosen travel agency (optional)
  title          VARCHAR(120) NOT NULL,
  start_date     DATE         NOT NULL,
  end_date       DATE         NOT NULL,
  budget         DECIMAL(12,2) NOT NULL,
  travelers      TINYINT      NOT NULL DEFAULT 1,
  status         ENUM('PLANNED','BOOKED','COMPLETED','CANCELLED') NOT NULL DEFAULT 'PLANNED',
  created_at     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_trip_user   FOREIGN KEY (user_id)        REFERENCES users(user_id) ON DELETE CASCADE,
  CONSTRAINT fk_trip_dest   FOREIGN KEY (destination_id) REFERENCES destination(destination_id),
  CONSTRAINT fk_trip_agency FOREIGN KEY (agency_id)      REFERENCES travel_agency(agency_id) ON DELETE SET NULL,
  CONSTRAINT chk_trip_dates  CHECK (end_date >= start_date),
  CONSTRAINT chk_trip_len    CHECK (DATEDIFF(end_date, start_date) < 30),
  CONSTRAINT chk_trip_budget CHECK (budget > 0),
  CONSTRAINT chk_trip_people CHECK (travelers BETWEEN 1 AND 20)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 9. ITINERARY  (one row per day of a trip)
-- ---------------------------------------------------------------------
CREATE TABLE itinerary (
  itinerary_id INT AUTO_INCREMENT PRIMARY KEY,
  trip_id      INT          NOT NULL,
  day_number   TINYINT      NOT NULL,
  title        VARCHAR(120),
  notes        VARCHAR(255),
  CONSTRAINT uq_itinerary_day UNIQUE (trip_id, day_number),
  CONSTRAINT fk_itin_trip FOREIGN KEY (trip_id) REFERENCES trip(trip_id) ON DELETE CASCADE,
  CONSTRAINT chk_itin_day CHECK (day_number >= 1)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 10. ITINERARY_ITEM  (an attraction / event / restaurant / custom stop)
--     Exactly one of the FK columns is filled, matching item_type.
-- ---------------------------------------------------------------------
CREATE TABLE itinerary_item (
  item_id        INT AUTO_INCREMENT PRIMARY KEY,
  itinerary_id   INT NOT NULL,
  item_type      ENUM('ATTRACTION','EVENT','RESTAURANT','CUSTOM') NOT NULL,
  attraction_id  INT NULL,
  event_id       INT NULL,
  restaurant_id  INT NULL,
  custom_title   VARCHAR(120) NULL,
  start_time     TIME NULL,
  estimated_cost DECIMAL(10,2) NOT NULL DEFAULT 0,     -- per person
  CONSTRAINT fk_ii_itin  FOREIGN KEY (itinerary_id)  REFERENCES itinerary(itinerary_id) ON DELETE CASCADE,
  CONSTRAINT fk_ii_attr  FOREIGN KEY (attraction_id) REFERENCES attraction(attraction_id) ON DELETE CASCADE,
  CONSTRAINT fk_ii_event FOREIGN KEY (event_id)      REFERENCES event(event_id) ON DELETE CASCADE,
  CONSTRAINT fk_ii_rest  FOREIGN KEY (restaurant_id) REFERENCES restaurant(restaurant_id) ON DELETE CASCADE,
  CONSTRAINT chk_ii_cost CHECK (estimated_cost >= 0),
  CONSTRAINT chk_ii_type CHECK (
       (item_type = 'ATTRACTION' AND attraction_id IS NOT NULL AND event_id IS NULL AND restaurant_id IS NULL)
    OR (item_type = 'EVENT'      AND event_id IS NOT NULL AND attraction_id IS NULL AND restaurant_id IS NULL)
    OR (item_type = 'RESTAURANT' AND restaurant_id IS NOT NULL AND attraction_id IS NULL AND event_id IS NULL)
    OR (item_type = 'CUSTOM'     AND custom_title IS NOT NULL AND attraction_id IS NULL AND event_id IS NULL AND restaurant_id IS NULL)
  )
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 11. HOTEL_BOOKING
--     total_amount is stored on purpose: it is the price AGREED at
--     booking time (room prices may change later), so it is not a
--     transitive dependency on hotel_room.price_per_night.
-- ---------------------------------------------------------------------
CREATE TABLE hotel_booking (
  booking_id    INT AUTO_INCREMENT PRIMARY KEY,
  user_id       INT  NOT NULL,
  room_id       INT  NOT NULL,
  trip_id       INT  NULL,
  check_in      DATE NOT NULL,
  check_out     DATE NOT NULL,
  rooms_booked  TINYINT NOT NULL DEFAULT 1,
  guests        TINYINT NOT NULL DEFAULT 1,
  total_amount  DECIMAL(12,2) NOT NULL,
  status        ENUM('CONFIRMED','CANCELLED','COMPLETED') NOT NULL DEFAULT 'CONFIRMED',
  booked_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  cancelled_at  DATETIME NULL,
  CONSTRAINT fk_hb_user FOREIGN KEY (user_id) REFERENCES users(user_id),
  CONSTRAINT fk_hb_room FOREIGN KEY (room_id) REFERENCES hotel_room(room_id),
  CONSTRAINT fk_hb_trip FOREIGN KEY (trip_id) REFERENCES trip(trip_id) ON DELETE SET NULL,
  CONSTRAINT chk_hb_dates  CHECK (check_out > check_in),
  CONSTRAINT chk_hb_nights CHECK (DATEDIFF(check_out, check_in) <= 30),
  CONSTRAINT chk_hb_rooms  CHECK (rooms_booked BETWEEN 1 AND 10),
  CONSTRAINT chk_hb_amount CHECK (total_amount > 0)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 12. EVENT_BOOKING
-- ---------------------------------------------------------------------
CREATE TABLE event_booking (
  booking_id    INT AUTO_INCREMENT PRIMARY KEY,
  user_id       INT NOT NULL,
  event_id      INT NOT NULL,
  trip_id       INT NULL,
  tickets       SMALLINT NOT NULL,
  total_amount  DECIMAL(12,2) NOT NULL,
  status        ENUM('CONFIRMED','CANCELLED','COMPLETED') NOT NULL DEFAULT 'CONFIRMED',
  booked_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  cancelled_at  DATETIME NULL,
  CONSTRAINT fk_eb_user  FOREIGN KEY (user_id)  REFERENCES users(user_id),
  CONSTRAINT fk_eb_event FOREIGN KEY (event_id) REFERENCES event(event_id),
  CONSTRAINT fk_eb_trip  FOREIGN KEY (trip_id)  REFERENCES trip(trip_id) ON DELETE SET NULL,
  CONSTRAINT chk_eb_tickets CHECK (tickets BETWEEN 1 AND 20),
  CONSTRAINT chk_eb_amount  CHECK (total_amount >= 0)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 13. PAYMENT   (simulated - NO card numbers / CVV are ever stored)
--     A payment belongs to exactly one hotel booking OR one event booking.
-- ---------------------------------------------------------------------
CREATE TABLE payment (
  payment_id        INT AUTO_INCREMENT PRIMARY KEY,
  user_id           INT NOT NULL,
  hotel_booking_id  INT NULL,
  event_booking_id  INT NULL,
  amount            DECIMAL(12,2) NOT NULL,
  method            ENUM('UPI','CARD','NETBANKING','WALLET') NULL,
  status            ENUM('PENDING','SUCCESSFUL','FAILED','REFUNDED','CANCELLED') NOT NULL DEFAULT 'PENDING',
  transaction_ref   VARCHAR(40) NULL,
  created_at        DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  paid_at           DATETIME NULL,
  CONSTRAINT uq_payment_hb  UNIQUE (hotel_booking_id),
  CONSTRAINT uq_payment_eb  UNIQUE (event_booking_id),
  CONSTRAINT uq_payment_ref UNIQUE (transaction_ref),
  CONSTRAINT fk_pay_user FOREIGN KEY (user_id)          REFERENCES users(user_id),
  CONSTRAINT fk_pay_hb   FOREIGN KEY (hotel_booking_id) REFERENCES hotel_booking(booking_id) ON DELETE CASCADE,
  CONSTRAINT fk_pay_eb   FOREIGN KEY (event_booking_id) REFERENCES event_booking(booking_id) ON DELETE CASCADE,
  CONSTRAINT chk_pay_amount CHECK (amount >= 0),
  CONSTRAINT chk_pay_one_booking CHECK (
       (hotel_booking_id IS NOT NULL AND event_booking_id IS NULL)
    OR (hotel_booking_id IS NULL AND event_booking_id IS NOT NULL))
) ENGINE=InnoDB;

-- Every payment attempt (success or failure) is logged here
CREATE TABLE payment_transaction (
  txn_id       INT AUTO_INCREMENT PRIMARY KEY,
  payment_id   INT NOT NULL,
  attempt_no   TINYINT NOT NULL,
  method       ENUM('UPI','CARD','NETBANKING','WALLET') NOT NULL,
  outcome      ENUM('SUCCESSFUL','FAILED','REFUNDED') NOT NULL,
  message      VARCHAR(150),
  created_at   DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT uq_ptxn_attempt UNIQUE (payment_id, attempt_no),
  CONSTRAINT fk_ptxn_payment FOREIGN KEY (payment_id) REFERENCES payment(payment_id) ON DELETE CASCADE
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- 14. REVIEW  (one tourist reviews one destination / attraction /
--     hotel / restaurant). Real FKs are used instead of a generic
--     "target_id" so referential integrity is enforced by MySQL.
-- ---------------------------------------------------------------------
CREATE TABLE review (
  review_id      INT AUTO_INCREMENT PRIMARY KEY,
  user_id        INT NOT NULL,
  destination_id INT NULL,
  attraction_id  INT NULL,
  hotel_id       INT NULL,
  restaurant_id  INT NULL,
  rating         TINYINT NOT NULL,
  title          VARCHAR(120),
  comment        TEXT,
  status         ENUM('VISIBLE','HIDDEN') NOT NULL DEFAULT 'VISIBLE',   -- admin moderation
  created_at     DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
  CONSTRAINT fk_rev_user  FOREIGN KEY (user_id)        REFERENCES users(user_id) ON DELETE CASCADE,
  CONSTRAINT fk_rev_dest  FOREIGN KEY (destination_id) REFERENCES destination(destination_id) ON DELETE CASCADE,
  CONSTRAINT fk_rev_attr  FOREIGN KEY (attraction_id)  REFERENCES attraction(attraction_id) ON DELETE CASCADE,
  CONSTRAINT fk_rev_hotel FOREIGN KEY (hotel_id)       REFERENCES hotel(hotel_id) ON DELETE CASCADE,
  CONSTRAINT fk_rev_rest  FOREIGN KEY (restaurant_id)  REFERENCES restaurant(restaurant_id) ON DELETE CASCADE,
  -- one review per tourist per item
  CONSTRAINT uq_rev_dest  UNIQUE (user_id, destination_id),
  CONSTRAINT uq_rev_attr  UNIQUE (user_id, attraction_id),
  CONSTRAINT uq_rev_hotel UNIQUE (user_id, hotel_id),
  CONSTRAINT uq_rev_rest  UNIQUE (user_id, restaurant_id),
  CONSTRAINT chk_rev_rating CHECK (rating BETWEEN 1 AND 5),
  CONSTRAINT chk_rev_one_target CHECK (
      (destination_id IS NOT NULL) + (attraction_id IS NOT NULL)
    + (hotel_id IS NOT NULL) + (restaurant_id IS NOT NULL) = 1)
) ENGINE=InnoDB;

-- ---------------------------------------------------------------------
-- AUDIT_LOG  (filled automatically by triggers)
-- ---------------------------------------------------------------------
CREATE TABLE audit_log (
  audit_id    BIGINT AUTO_INCREMENT PRIMARY KEY,
  table_name  VARCHAR(40)  NOT NULL,
  record_id   INT          NOT NULL,
  action      ENUM('INSERT','UPDATE','DELETE') NOT NULL,
  details     VARCHAR(255),
  db_user     VARCHAR(80)  NOT NULL DEFAULT (CURRENT_USER()),
  changed_at  DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;
