-- =====================================================================
--  triggers.sql
--   * room availability   : decrease on confirmed booking, restore on
--                           cancellation / check-out
--   * event tickets       : same idea for event bookings
--   * rating statistics   : avg_rating & review_count kept up to date
--   * audit records       : bookings, payments, user role changes
-- =====================================================================
USE smart_tourism;

DROP TRIGGER IF EXISTS trg_room_before_insert;
DROP TRIGGER IF EXISTS trg_room_before_update;
DROP TRIGGER IF EXISTS trg_event_before_insert;
DROP TRIGGER IF EXISTS trg_event_before_update;
DROP TRIGGER IF EXISTS trg_hotel_booking_after_insert;
DROP TRIGGER IF EXISTS trg_hotel_booking_before_update;
DROP TRIGGER IF EXISTS trg_hotel_booking_after_update;
DROP TRIGGER IF EXISTS trg_event_booking_after_insert;
DROP TRIGGER IF EXISTS trg_event_booking_before_update;
DROP TRIGGER IF EXISTS trg_event_booking_after_update;
DROP TRIGGER IF EXISTS trg_review_after_insert;
DROP TRIGGER IF EXISTS trg_review_after_update;
DROP TRIGGER IF EXISTS trg_review_after_delete;
DROP TRIGGER IF EXISTS trg_payment_after_update;
DROP TRIGGER IF EXISTS trg_users_after_update;

DELIMITER $$

-- ---------------------------------------------------------------
-- Inventory housekeeping: a new room type starts fully available,
-- and if an admin changes total_rooms the free count moves with it.
-- ---------------------------------------------------------------
CREATE TRIGGER trg_room_before_insert
BEFORE INSERT ON hotel_room FOR EACH ROW
BEGIN
  IF NEW.available_rooms IS NULL OR NEW.available_rooms > NEW.total_rooms THEN
    SET NEW.available_rooms = NEW.total_rooms;
  END IF;
END$$

CREATE TRIGGER trg_room_before_update
BEFORE UPDATE ON hotel_room FOR EACH ROW
BEGIN
  IF NEW.total_rooms <> OLD.total_rooms THEN
    SET NEW.available_rooms = OLD.available_rooms + (NEW.total_rooms - OLD.total_rooms);
    IF NEW.available_rooms < 0 THEN
      SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Cannot reduce total rooms below the number currently booked';
    END IF;
  END IF;
END$$

CREATE TRIGGER trg_event_before_insert
BEFORE INSERT ON event FOR EACH ROW
BEGIN
  IF NEW.tickets_available IS NULL OR NEW.tickets_available > NEW.total_tickets THEN
    SET NEW.tickets_available = NEW.total_tickets;
  END IF;
END$$

CREATE TRIGGER trg_event_before_update
BEFORE UPDATE ON event FOR EACH ROW
BEGIN
  IF NEW.total_tickets <> OLD.total_tickets THEN
    SET NEW.tickets_available = OLD.tickets_available + (NEW.total_tickets - OLD.total_tickets);
    IF NEW.tickets_available < 0 THEN
      SIGNAL SQLSTATE '45000'
        SET MESSAGE_TEXT = 'Cannot reduce total tickets below the number already sold';
    END IF;
  END IF;
END$$

-- ---------------------------------------------------------------
-- HOTEL BOOKING: decrease availability after a confirmed booking.
-- If not enough rooms are left, chk_room_avail (CHECK >= 0) fails
-- and the whole INSERT is rolled back -> no over-booking possible.
-- ---------------------------------------------------------------
CREATE TRIGGER trg_hotel_booking_after_insert
AFTER INSERT ON hotel_booking FOR EACH ROW
BEGIN
  IF NEW.status = 'CONFIRMED' THEN
    UPDATE hotel_room
       SET available_rooms = available_rooms - NEW.rooms_booked
     WHERE room_id = NEW.room_id;
  END IF;

  INSERT INTO audit_log (table_name, record_id, action, details, db_user)
  VALUES ('hotel_booking', NEW.booking_id, 'INSERT',
          CONCAT('user ', NEW.user_id, ' booked room ', NEW.room_id, ' x', NEW.rooms_booked,
                 ' (', NEW.check_in, ' -> ', NEW.check_out, ') Rs.', NEW.total_amount),
          CURRENT_USER());
END$$

CREATE TRIGGER trg_hotel_booking_before_update
BEFORE UPDATE ON hotel_booking FOR EACH ROW
BEGIN
  IF NEW.status = 'CANCELLED' AND OLD.status <> 'CANCELLED' THEN
    SET NEW.cancelled_at = NOW();
  END IF;
END$$

-- Restore availability after cancellation (or check-out / completion)
CREATE TRIGGER trg_hotel_booking_after_update
AFTER UPDATE ON hotel_booking FOR EACH ROW
BEGIN
  IF OLD.status = 'CONFIRMED' AND NEW.status IN ('CANCELLED','COMPLETED') THEN
    UPDATE hotel_room
       SET available_rooms = available_rooms + OLD.rooms_booked
     WHERE room_id = OLD.room_id;
  ELSEIF OLD.status = 'CANCELLED' AND NEW.status = 'CONFIRMED' THEN
    UPDATE hotel_room
       SET available_rooms = available_rooms - NEW.rooms_booked
     WHERE room_id = NEW.room_id;
  END IF;

  IF OLD.status <> NEW.status THEN
    INSERT INTO audit_log (table_name, record_id, action, details, db_user)
    VALUES ('hotel_booking', NEW.booking_id, 'UPDATE',
            CONCAT('status ', OLD.status, ' -> ', NEW.status), CURRENT_USER());
  END IF;
END$$

-- ---------------------------------------------------------------
-- EVENT BOOKING: same pattern for tickets
-- ---------------------------------------------------------------
CREATE TRIGGER trg_event_booking_after_insert
AFTER INSERT ON event_booking FOR EACH ROW
BEGIN
  IF NEW.status = 'CONFIRMED' THEN
    UPDATE event
       SET tickets_available = tickets_available - NEW.tickets
     WHERE event_id = NEW.event_id;
  END IF;

  INSERT INTO audit_log (table_name, record_id, action, details, db_user)
  VALUES ('event_booking', NEW.booking_id, 'INSERT',
          CONCAT('user ', NEW.user_id, ' booked ', NEW.tickets, ' ticket(s) for event ',
                 NEW.event_id, ' Rs.', NEW.total_amount),
          CURRENT_USER());
END$$

CREATE TRIGGER trg_event_booking_before_update
BEFORE UPDATE ON event_booking FOR EACH ROW
BEGIN
  IF NEW.status = 'CANCELLED' AND OLD.status <> 'CANCELLED' THEN
    SET NEW.cancelled_at = NOW();
  END IF;
END$$

CREATE TRIGGER trg_event_booking_after_update
AFTER UPDATE ON event_booking FOR EACH ROW
BEGIN
  -- tickets of a COMPLETED (already held) event are not resold
  IF OLD.status = 'CONFIRMED' AND NEW.status = 'CANCELLED' THEN
    UPDATE event
       SET tickets_available = tickets_available + OLD.tickets
     WHERE event_id = OLD.event_id;
  END IF;

  IF OLD.status <> NEW.status THEN
    INSERT INTO audit_log (table_name, record_id, action, details, db_user)
    VALUES ('event_booking', NEW.booking_id, 'UPDATE',
            CONCAT('status ', OLD.status, ' -> ', NEW.status), CURRENT_USER());
  END IF;
END$$

-- ---------------------------------------------------------------
-- REVIEWS: update rating statistics after a review is added,
-- edited, hidden/unhidden by an admin, or deleted.
-- The work is done by procedure sp_refresh_rating (procedures.sql).
-- ---------------------------------------------------------------
CREATE TRIGGER trg_review_after_insert
AFTER INSERT ON review FOR EACH ROW
BEGIN
  CALL sp_refresh_rating(NEW.destination_id, NEW.attraction_id, NEW.hotel_id, NEW.restaurant_id);
END$$

CREATE TRIGGER trg_review_after_update
AFTER UPDATE ON review FOR EACH ROW
BEGIN
  CALL sp_refresh_rating(NEW.destination_id, NEW.attraction_id, NEW.hotel_id, NEW.restaurant_id);
  IF OLD.status <> NEW.status THEN
    INSERT INTO audit_log (table_name, record_id, action, details, db_user)
    VALUES ('review', NEW.review_id, 'UPDATE',
            CONCAT('moderation ', OLD.status, ' -> ', NEW.status), CURRENT_USER());
  END IF;
END$$

CREATE TRIGGER trg_review_after_delete
AFTER DELETE ON review FOR EACH ROW
BEGIN
  CALL sp_refresh_rating(OLD.destination_id, OLD.attraction_id, OLD.hotel_id, OLD.restaurant_id);
  INSERT INTO audit_log (table_name, record_id, action, details, db_user)
  VALUES ('review', OLD.review_id, 'DELETE',
          CONCAT('review by user ', OLD.user_id, ' (rating ', OLD.rating, ') deleted'), CURRENT_USER());
END$$

-- ---------------------------------------------------------------
-- AUDIT: payment status changes and user role / activation changes
-- ---------------------------------------------------------------
CREATE TRIGGER trg_payment_after_update
AFTER UPDATE ON payment FOR EACH ROW
BEGIN
  IF OLD.status <> NEW.status THEN
    INSERT INTO audit_log (table_name, record_id, action, details, db_user)
    VALUES ('payment', NEW.payment_id, 'UPDATE',
            CONCAT('status ', OLD.status, ' -> ', NEW.status, ' Rs.', NEW.amount,
                   IFNULL(CONCAT(' via ', NEW.method), '')),
            CURRENT_USER());
  END IF;
END$$

CREATE TRIGGER trg_users_after_update
AFTER UPDATE ON users FOR EACH ROW
BEGIN
  IF OLD.role <> NEW.role OR OLD.is_active <> NEW.is_active THEN
    INSERT INTO audit_log (table_name, record_id, action, details, db_user)
    VALUES ('users', NEW.user_id, 'UPDATE',
            CONCAT('role ', OLD.role, '->', NEW.role, ', active ', OLD.is_active, '->', NEW.is_active),
            CURRENT_USER());
  END IF;
END$$

DELIMITER ;
