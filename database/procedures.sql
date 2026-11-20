-- =====================================================================
--  procedures.sql  ::  stored functions & procedures
--
--   fn_age(dob), fn_age_group(dob)        -- derived attributes
--   sp_refresh_rating(...)                -- used by review triggers
--   CreateTrip(...)        AddItineraryItem(...)
--   BookHotel(...)         BookEvent(...)
--   CancelBooking(...)     MakePayment(...)
--
--  All booking/payment procedures run inside a transaction with an
--  EXIT HANDLER: on any error -> ROLLBACK and re-raise (Atomicity).
--  Rows that are being reserved are locked with SELECT ... FOR UPDATE,
--  so two tourists can never take the last room at the same time.
--  Business-rule errors are raised as SQLSTATE '45000' with a readable
--  MESSAGE_TEXT, which the Flask backend shows to the user.
-- =====================================================================
USE smart_tourism;

DROP FUNCTION  IF EXISTS fn_age;
DROP FUNCTION  IF EXISTS fn_age_group;
DROP PROCEDURE IF EXISTS sp_refresh_rating;
DROP PROCEDURE IF EXISTS CreateTrip;
DROP PROCEDURE IF EXISTS AddItineraryItem;
DROP PROCEDURE IF EXISTS BookHotel;
DROP PROCEDURE IF EXISTS BookEvent;
DROP PROCEDURE IF EXISTS CancelBooking;
DROP PROCEDURE IF EXISTS MakePayment;

DELIMITER $$

-- ---------------------------------------------------------------
-- Age is derived from date_of_birth (never stored -> no update anomaly)
-- ---------------------------------------------------------------
CREATE FUNCTION fn_age(p_dob DATE) RETURNS INT
NOT DETERMINISTIC NO SQL
BEGIN
  RETURN TIMESTAMPDIFF(YEAR, p_dob, CURDATE());
END$$

-- Same boundaries as backend/services/recommendation.py::AGE_GROUPS
CREATE FUNCTION fn_age_group(p_dob DATE) RETURNS VARCHAR(20)
NOT DETERMINISTIC NO SQL
BEGIN
  DECLARE a INT DEFAULT TIMESTAMPDIFF(YEAR, p_dob, CURDATE());
  RETURN CASE
    WHEN a < 13 THEN 'Child'
    WHEN a < 18 THEN 'Teen'
    WHEN a < 26 THEN 'Young Adult'
    WHEN a < 41 THEN 'Adult'
    WHEN a < 60 THEN 'Middle-aged'
    ELSE 'Senior'
  END;
END$$

-- ---------------------------------------------------------------
-- Recalculate avg_rating / review_count of whichever item a review
-- belongs to. Hidden (moderated) reviews are not counted.
-- ---------------------------------------------------------------
CREATE PROCEDURE sp_refresh_rating(IN p_dest INT, IN p_attr INT, IN p_hotel INT, IN p_rest INT)
BEGIN
  IF p_dest IS NOT NULL THEN
    UPDATE destination d
       SET d.avg_rating   = (SELECT IFNULL(ROUND(AVG(rating),2),0) FROM review WHERE destination_id = p_dest AND status='VISIBLE'),
           d.review_count = (SELECT COUNT(*) FROM review WHERE destination_id = p_dest AND status='VISIBLE')
     WHERE d.destination_id = p_dest;
  END IF;
  IF p_attr IS NOT NULL THEN
    UPDATE attraction a
       SET a.avg_rating   = (SELECT IFNULL(ROUND(AVG(rating),2),0) FROM review WHERE attraction_id = p_attr AND status='VISIBLE'),
           a.review_count = (SELECT COUNT(*) FROM review WHERE attraction_id = p_attr AND status='VISIBLE')
     WHERE a.attraction_id = p_attr;
  END IF;
  IF p_hotel IS NOT NULL THEN
    UPDATE hotel h
       SET h.avg_rating   = (SELECT IFNULL(ROUND(AVG(rating),2),0) FROM review WHERE hotel_id = p_hotel AND status='VISIBLE'),
           h.review_count = (SELECT COUNT(*) FROM review WHERE hotel_id = p_hotel AND status='VISIBLE')
     WHERE h.hotel_id = p_hotel;
  END IF;
  IF p_rest IS NOT NULL THEN
    UPDATE restaurant r
       SET r.avg_rating   = (SELECT IFNULL(ROUND(AVG(rating),2),0) FROM review WHERE restaurant_id = p_rest AND status='VISIBLE'),
           r.review_count = (SELECT COUNT(*) FROM review WHERE restaurant_id = p_rest AND status='VISIBLE')
     WHERE r.restaurant_id = p_rest;
  END IF;
END$$

-- ---------------------------------------------------------------
-- CreateTrip: inserts the trip AND one empty itinerary day per day
-- of the trip, atomically.
-- ---------------------------------------------------------------
CREATE PROCEDURE CreateTrip(
  IN  p_user_id INT, IN p_destination_id INT, IN p_title VARCHAR(120),
  IN  p_start DATE,  IN p_end DATE, IN p_budget DECIMAL(12,2), IN p_travelers INT,
  IN  p_agency_id INT,
  OUT p_trip_id INT)
BEGIN
  DECLARE v_days INT;
  DECLARE i INT DEFAULT 1;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;

  IF p_start < CURDATE() THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Trip start date cannot be in the past';
  END IF;
  IF p_end < p_start THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Trip end date must be on or after the start date';
  END IF;
  SET v_days = DATEDIFF(p_end, p_start) + 1;
  IF v_days > 30 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'A trip can be at most 30 days long';
  END IF;
  IF NOT EXISTS (SELECT 1 FROM destination WHERE destination_id = p_destination_id) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Destination not found';
  END IF;

  START TRANSACTION;
    INSERT INTO trip (user_id, destination_id, agency_id, title, start_date, end_date, budget, travelers)
    VALUES (p_user_id, p_destination_id, p_agency_id, p_title, p_start, p_end, p_budget, p_travelers);
    SET p_trip_id = LAST_INSERT_ID();

    WHILE i <= v_days DO
      INSERT INTO itinerary (trip_id, day_number, title)
      VALUES (p_trip_id, i, CONCAT('Day ', i, ' - ', DATE_FORMAT(DATE_ADD(p_start, INTERVAL i-1 DAY), '%a %d %b')));
      SET i = i + 1;
    END WHILE;
  COMMIT;
END$$

-- ---------------------------------------------------------------
-- AddItineraryItem: validates that the item belongs to the trip's
-- destination, that an event actually runs on that day, and that
-- the same attraction is not added twice to one trip.
-- p_type: ATTRACTION | EVENT | RESTAURANT | CUSTOM
-- ---------------------------------------------------------------
CREATE PROCEDURE AddItineraryItem(
  IN  p_user_id INT, IN p_trip_id INT, IN p_day INT,
  IN  p_type VARCHAR(12), IN p_ref_id INT, IN p_custom_title VARCHAR(120),
  IN  p_start_time TIME, IN p_custom_cost DECIMAL(10,2),
  OUT p_item_id INT)
BEGIN
  DECLARE v_dest INT;  DECLARE v_start DATE;  DECLARE v_end DATE;
  DECLARE v_itin INT;  DECLARE v_cost DECIMAL(10,2) DEFAULT 0;
  DECLARE v_day_date DATE;  DECLARE v_ok INT DEFAULT 0;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;

  START TRANSACTION;
  SELECT destination_id, start_date, end_date INTO v_dest, v_start, v_end
    FROM trip WHERE trip_id = p_trip_id AND user_id = p_user_id FOR UPDATE;
  IF v_dest IS NULL THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Trip not found';
  END IF;
  IF p_day < 1 OR p_day > DATEDIFF(v_end, v_start) + 1 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Day number is outside the trip duration';
  END IF;
  SET v_day_date = DATE_ADD(v_start, INTERVAL p_day - 1 DAY);

  SELECT itinerary_id INTO v_itin FROM itinerary WHERE trip_id = p_trip_id AND day_number = p_day;
  IF v_itin IS NULL THEN                         -- trip dates were extended
    INSERT INTO itinerary (trip_id, day_number, title) VALUES (p_trip_id, p_day, CONCAT('Day ', p_day));
    SET v_itin = LAST_INSERT_ID();
  END IF;

  CASE p_type
    WHEN 'ATTRACTION' THEN
      SELECT COUNT(*), IFNULL(MAX(entry_fee),0) INTO v_ok, v_cost
        FROM attraction WHERE attraction_id = p_ref_id AND destination_id = v_dest;
      IF v_ok = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Attraction does not belong to this trip''s destination';
      END IF;
      IF EXISTS (SELECT 1 FROM itinerary_item ii JOIN itinerary i ON i.itinerary_id = ii.itinerary_id
                  WHERE i.trip_id = p_trip_id AND ii.attraction_id = p_ref_id) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'This attraction is already in your itinerary';
      END IF;
      INSERT INTO itinerary_item (itinerary_id, item_type, attraction_id, start_time, estimated_cost)
      VALUES (v_itin, 'ATTRACTION', p_ref_id, p_start_time, v_cost);

    WHEN 'EVENT' THEN
      SELECT COUNT(*), IFNULL(MAX(ticket_price),0) INTO v_ok, v_cost
        FROM event WHERE event_id = p_ref_id AND destination_id = v_dest
         AND v_day_date BETWEEN start_date AND end_date;
      IF v_ok = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'This event is not held at the destination on that day';
      END IF;
      INSERT INTO itinerary_item (itinerary_id, item_type, event_id, start_time, estimated_cost)
      VALUES (v_itin, 'EVENT', p_ref_id, p_start_time, v_cost);

    WHEN 'RESTAURANT' THEN
      SELECT COUNT(*), IFNULL(MAX(avg_cost_for_two)/2,0) INTO v_ok, v_cost
        FROM restaurant WHERE restaurant_id = p_ref_id AND destination_id = v_dest;
      IF v_ok = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Restaurant does not belong to this trip''s destination';
      END IF;
      INSERT INTO itinerary_item (itinerary_id, item_type, restaurant_id, start_time, estimated_cost)
      VALUES (v_itin, 'RESTAURANT', p_ref_id, p_start_time, v_cost);

    WHEN 'CUSTOM' THEN
      IF p_custom_title IS NULL OR TRIM(p_custom_title) = '' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'A custom itinerary item needs a title';
      END IF;
      INSERT INTO itinerary_item (itinerary_id, item_type, custom_title, start_time, estimated_cost)
      VALUES (v_itin, 'CUSTOM', p_custom_title, p_start_time, IFNULL(p_custom_cost,0));

    ELSE
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Unknown itinerary item type';
  END CASE;

  SET p_item_id = LAST_INSERT_ID();
  COMMIT;
END$$

-- ---------------------------------------------------------------
-- BookHotel: transaction-safe booking with row locking.
--   1. validate dates and guests
--   2. lock the room-type row  (SELECT ... FOR UPDATE)
--   3. check availability, compute amount
--   4. insert booking (trigger decrements availability) + PENDING payment
--   5. COMMIT   -- any error -> ROLLBACK
-- ---------------------------------------------------------------
CREATE PROCEDURE BookHotel(
  IN  p_user_id INT, IN p_room_id INT, IN p_check_in DATE, IN p_check_out DATE,
  IN  p_rooms INT,   IN p_guests INT,  IN p_trip_id INT,
  OUT p_booking_id INT, OUT p_payment_id INT, OUT p_amount DECIMAL(12,2))
BEGIN
  DECLARE v_avail INT;  DECLARE v_price DECIMAL(10,2);  DECLARE v_cap INT;
  DECLARE v_nights INT;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;

  IF p_check_in < CURDATE() THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Check-in date cannot be in the past';
  END IF;
  IF p_check_out <= p_check_in THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Check-out must be after check-in';
  END IF;
  SET v_nights = DATEDIFF(p_check_out, p_check_in);
  IF v_nights > 30 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Maximum stay is 30 nights';
  END IF;
  IF p_rooms < 1 OR p_rooms > 10 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'You can book between 1 and 10 rooms';
  END IF;
  IF p_trip_id IS NOT NULL AND NOT EXISTS
     (SELECT 1 FROM trip WHERE trip_id = p_trip_id AND user_id = p_user_id) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Trip not found for this user';
  END IF;
  IF p_trip_id IS NOT NULL AND NOT EXISTS
     (SELECT 1 FROM trip t JOIN hotel h ON h.destination_id = t.destination_id
        JOIN hotel_room r ON r.hotel_id = h.hotel_id
       WHERE t.trip_id = p_trip_id AND r.room_id = p_room_id) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'This hotel is not at the destination of the selected trip';
  END IF;

  START TRANSACTION;
    -- *** row lock: a second tourist booking the same room type waits here ***
    SELECT available_rooms, price_per_night, capacity
      INTO v_avail, v_price, v_cap
      FROM hotel_room WHERE room_id = p_room_id
       FOR UPDATE;

    IF v_price IS NULL THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Room not found';
    END IF;
    IF v_avail < p_rooms THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Sorry, not enough rooms of this type are available';
    END IF;
    IF p_guests > v_cap * p_rooms THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Too many guests for the selected number of rooms';
    END IF;

    SET p_amount = v_price * v_nights * p_rooms;

    INSERT INTO hotel_booking (user_id, room_id, trip_id, check_in, check_out, rooms_booked, guests, total_amount, status)
    VALUES (p_user_id, p_room_id, p_trip_id, p_check_in, p_check_out, p_rooms, p_guests, p_amount, 'CONFIRMED');
    SET p_booking_id = LAST_INSERT_ID();

    INSERT INTO payment (user_id, hotel_booking_id, amount, status)
    VALUES (p_user_id, p_booking_id, p_amount, 'PENDING');
    SET p_payment_id = LAST_INSERT_ID();
  COMMIT;
END$$

-- ---------------------------------------------------------------
-- BookEvent: same pattern for event tickets
-- ---------------------------------------------------------------
CREATE PROCEDURE BookEvent(
  IN  p_user_id INT, IN p_event_id INT, IN p_tickets INT, IN p_trip_id INT,
  OUT p_booking_id INT, OUT p_payment_id INT, OUT p_amount DECIMAL(12,2))
BEGIN
  DECLARE v_avail INT;  DECLARE v_price DECIMAL(10,2);  DECLARE v_end DATE;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;

  IF p_tickets < 1 OR p_tickets > 20 THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'You can book between 1 and 20 tickets';
  END IF;
  IF p_trip_id IS NOT NULL AND NOT EXISTS
     (SELECT 1 FROM trip t JOIN event e ON e.destination_id = t.destination_id
       WHERE t.trip_id = p_trip_id AND t.user_id = p_user_id AND e.event_id = p_event_id) THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'This event is not at the destination of the selected trip';
  END IF;

  START TRANSACTION;
    SELECT tickets_available, ticket_price, end_date INTO v_avail, v_price, v_end
      FROM event WHERE event_id = p_event_id
       FOR UPDATE;

    IF v_price IS NULL THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Event not found';
    END IF;
    IF v_end < CURDATE() THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'This event has already ended';
    END IF;
    IF v_avail < p_tickets THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Sorry, not enough tickets are left for this event';
    END IF;

    SET p_amount = v_price * p_tickets;
    INSERT INTO event_booking (user_id, event_id, trip_id, tickets, total_amount, status)
    VALUES (p_user_id, p_event_id, p_trip_id, p_tickets, p_amount, 'CONFIRMED');
    SET p_booking_id = LAST_INSERT_ID();

    INSERT INTO payment (user_id, event_booking_id, amount, status)
    VALUES (p_user_id, p_booking_id, p_amount, 'PENDING');
    SET p_payment_id = LAST_INSERT_ID();
  COMMIT;
END$$

-- ---------------------------------------------------------------
-- CancelBooking: p_type = 'HOTEL' | 'EVENT'.
--   p_user_id = NULL means an admin is cancelling (no ownership check).
--   Paid bookings are refunded; unpaid ones have their payment cancelled.
--   Availability is restored by the AFTER UPDATE trigger.
-- ---------------------------------------------------------------
CREATE PROCEDURE CancelBooking(
  IN p_type VARCHAR(5), IN p_booking_id INT, IN p_user_id INT,
  OUT p_refund DECIMAL(12,2))
BEGIN
  DECLARE v_status VARCHAR(10);  DECLARE v_owner INT;  DECLARE v_start DATE;
  DECLARE v_pay_id INT;  DECLARE v_pay_status VARCHAR(10);  DECLARE v_amount DECIMAL(12,2);
  DECLARE v_method VARCHAR(12);  DECLARE v_attempt INT;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;

  SET p_refund = 0;
  START TRANSACTION;
    IF p_type = 'HOTEL' THEN
      SELECT status, user_id, check_in INTO v_status, v_owner, v_start
        FROM hotel_booking WHERE booking_id = p_booking_id FOR UPDATE;
      SELECT payment_id, status, amount, method INTO v_pay_id, v_pay_status, v_amount, v_method
        FROM payment WHERE hotel_booking_id = p_booking_id FOR UPDATE;
    ELSEIF p_type = 'EVENT' THEN
      SELECT b.status, b.user_id, e.start_date INTO v_status, v_owner, v_start
        FROM event_booking b JOIN event e ON e.event_id = b.event_id
       WHERE b.booking_id = p_booking_id FOR UPDATE;
      SELECT payment_id, status, amount, method INTO v_pay_id, v_pay_status, v_amount, v_method
        FROM payment WHERE event_booking_id = p_booking_id FOR UPDATE;
    ELSE
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Booking type must be HOTEL or EVENT';
    END IF;

    IF v_status IS NULL OR (p_user_id IS NOT NULL AND v_owner <> p_user_id) THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Booking not found';
    END IF;
    IF v_status <> 'CONFIRMED' THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Only confirmed bookings can be cancelled';
    END IF;
    IF p_user_id IS NOT NULL AND v_start < CURDATE() THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Bookings that have already started cannot be cancelled';
    END IF;

    IF p_type = 'HOTEL' THEN
      UPDATE hotel_booking SET status = 'CANCELLED' WHERE booking_id = p_booking_id;
    ELSE
      UPDATE event_booking SET status = 'CANCELLED' WHERE booking_id = p_booking_id;
    END IF;

    IF v_pay_status = 'SUCCESSFUL' THEN
      UPDATE payment SET status = 'REFUNDED' WHERE payment_id = v_pay_id;
      SELECT IFNULL(MAX(attempt_no),0) + 1 INTO v_attempt FROM payment_transaction WHERE payment_id = v_pay_id;
      INSERT INTO payment_transaction (payment_id, attempt_no, method, outcome, message)
      VALUES (v_pay_id, v_attempt, IFNULL(v_method,'UPI'), 'REFUNDED', 'Full refund on cancellation');
      SET p_refund = v_amount;
    ELSEIF v_pay_status IN ('PENDING','FAILED') THEN
      UPDATE payment SET status = 'CANCELLED' WHERE payment_id = v_pay_id;
    END IF;
  COMMIT;
END$$

-- ---------------------------------------------------------------
-- MakePayment: SIMULATED payment. p_success decides the outcome
-- (the backend sets it; a real gateway would answer here instead).
-- Every attempt is written to payment_transaction.
-- ---------------------------------------------------------------
CREATE PROCEDURE MakePayment(
  IN  p_payment_id INT, IN p_user_id INT, IN p_method VARCHAR(12), IN p_success BOOLEAN,
  OUT p_status VARCHAR(12), OUT p_reference VARCHAR(40))
BEGIN
  DECLARE v_status VARCHAR(12);  DECLARE v_owner INT;
  DECLARE v_hb INT;  DECLARE v_eb INT;  DECLARE v_booking_status VARCHAR(10);
  DECLARE v_attempt INT;
  DECLARE EXIT HANDLER FOR SQLEXCEPTION BEGIN ROLLBACK; RESIGNAL; END;

  IF p_method NOT IN ('UPI','CARD','NETBANKING','WALLET') THEN
    SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Unsupported payment method';
  END IF;

  START TRANSACTION;
    SELECT status, user_id, hotel_booking_id, event_booking_id
      INTO v_status, v_owner, v_hb, v_eb
      FROM payment WHERE payment_id = p_payment_id FOR UPDATE;

    IF v_status IS NULL OR v_owner <> p_user_id THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Payment not found';
    END IF;
    IF v_status NOT IN ('PENDING','FAILED') THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'This payment is already completed or closed';
    END IF;

    IF v_hb IS NOT NULL THEN
      SELECT status INTO v_booking_status FROM hotel_booking WHERE booking_id = v_hb;
    ELSE
      SELECT status INTO v_booking_status FROM event_booking WHERE booking_id = v_eb;
    END IF;
    IF v_booking_status <> 'CONFIRMED' THEN
      SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'The booking for this payment is no longer active';
    END IF;

    SELECT IFNULL(MAX(attempt_no),0) + 1 INTO v_attempt
      FROM payment_transaction WHERE payment_id = p_payment_id;

    IF p_success THEN
      SET p_status = 'SUCCESSFUL';
      SET p_reference = CONCAT('TXN', DATE_FORMAT(NOW(), '%Y%m%d'), LPAD(p_payment_id, 6, '0'), v_attempt);
      UPDATE payment SET status = 'SUCCESSFUL', method = p_method, transaction_ref = p_reference, paid_at = NOW()
       WHERE payment_id = p_payment_id;
      INSERT INTO payment_transaction (payment_id, attempt_no, method, outcome, message)
      VALUES (p_payment_id, v_attempt, p_method, 'SUCCESSFUL', 'Payment approved (simulated)');
    ELSE
      SET p_status = 'FAILED';
      SET p_reference = NULL;
      UPDATE payment SET status = 'FAILED', method = p_method WHERE payment_id = p_payment_id;
      INSERT INTO payment_transaction (payment_id, attempt_no, method, outcome, message)
      VALUES (p_payment_id, v_attempt, p_method, 'FAILED', 'Payment declined (simulated)');
    END IF;
  COMMIT;
END$$

DELIMITER ;
