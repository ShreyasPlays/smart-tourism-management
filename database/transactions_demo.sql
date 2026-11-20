-- =====================================================================
--  transactions_demo.sql  ::  ACID, COMMIT and ROLLBACK demonstration
--  Run block by block in MySQL Workbench (or the mysql client).
-- =====================================================================
USE smart_tourism;

-- ---------------------------------------------------------------
-- A = ATOMICITY : all statements succeed together or none do.
-- We try to book a room AND create its payment. The payment insert
-- fails (negative amount violates chk_pay_amount), so ROLLBACK
-- undoes the booking too - and the trigger's room decrement with it.
-- ---------------------------------------------------------------
SELECT room_id, available_rooms FROM hotel_room WHERE room_id = 5;          -- note the value

START TRANSACTION;
  INSERT INTO hotel_booking (user_id, room_id, check_in, check_out, rooms_booked, guests, total_amount)
  VALUES (2, 5, CURDATE() + INTERVAL 20 DAY, CURDATE() + INTERVAL 22 DAY, 1, 2, 5000);
  SET @bid = LAST_INSERT_ID();
  SELECT available_rooms AS inside_txn FROM hotel_room WHERE room_id = 5;   -- decreased by trigger
  -- this INSERT fails -> we decide to ROLLBACK
  -- INSERT INTO payment (user_id, hotel_booking_id, amount) VALUES (2, @bid, -10);
ROLLBACK;

SELECT room_id, available_rooms FROM hotel_room WHERE room_id = 5;          -- back to original
SELECT COUNT(*) AS booking_exists FROM hotel_booking WHERE booking_id = @bid; -- 0

-- The stored procedure BookHotel does exactly this automatically:
-- its EXIT HANDLER issues ROLLBACK on any error.
-- CALL BookHotel(2, 5, CURDATE() - INTERVAL 1 DAY, CURDATE(), 1, 2, NULL, @b, @p, @a);
--   -> ERROR 45000 'Check-in date cannot be in the past', nothing is written.

-- ---------------------------------------------------------------
-- COMMIT : make a change permanent
-- ---------------------------------------------------------------
START TRANSACTION;
  UPDATE travel_agency SET rating = 4.75 WHERE agency_id = 1;
  INSERT INTO audit_log (table_name, record_id, action, details) VALUES ('travel_agency', 1, 'UPDATE', 'rating -> 4.75 (demo)');
COMMIT;

-- SAVEPOINT : roll back only part of a transaction
START TRANSACTION;
  UPDATE travel_agency SET years_experience = years_experience + 1 WHERE agency_id = 1;
  SAVEPOINT after_experience;
  UPDATE travel_agency SET rating = 1.00 WHERE agency_id = 1;               -- mistake
  ROLLBACK TO SAVEPOINT after_experience;                                    -- undo only the mistake
COMMIT;
SELECT agency_id, rating, years_experience FROM travel_agency WHERE agency_id = 1;

-- ---------------------------------------------------------------
-- C = CONSISTENCY : constraints keep the database valid. Each of
-- these statements is rejected and the data stays consistent.
-- ---------------------------------------------------------------
-- UPDATE hotel_room SET available_rooms = -1 WHERE room_id = 5;            -- chk_room_avail
-- UPDATE hotel_room SET available_rooms = total_rooms + 1 WHERE room_id = 5;  -- chk_room_avail
-- INSERT INTO hotel_booking (user_id, room_id, check_in, check_out, total_amount)
--   VALUES (2, 5, '2030-01-05', '2030-01-01', 100);                        -- chk_hb_dates
-- INSERT INTO hotel_booking (user_id, room_id, check_in, check_out, total_amount)
--   VALUES (999, 5, '2030-01-01', '2030-01-05', 100);                      -- fk_hb_user

-- ---------------------------------------------------------------
-- I = ISOLATION : see concurrency_demo.sql (two sessions, last room).
-- Default InnoDB level is REPEATABLE READ:
-- ---------------------------------------------------------------
SELECT @@transaction_isolation;
-- Session A:  START TRANSACTION; SELECT available_rooms FROM hotel_room WHERE room_id=5;  -- e.g. 8
-- Session B:  UPDATE hotel_room SET price_per_night = price_per_night + 1 WHERE room_id=5; COMMIT;
-- Session A:  SELECT price_per_night FROM hotel_room WHERE room_id=5;  -- still the OLD value (consistent snapshot)
-- Session A:  COMMIT;  SELECT ...  -- now sees the new value

-- ---------------------------------------------------------------
-- D = DURABILITY : after COMMIT the change survives a crash/restart.
-- InnoDB writes the redo log to disk on every commit when:
-- ---------------------------------------------------------------
SHOW VARIABLES LIKE 'innodb_flush_log_at_trx_commit';   -- 1 = flush on every COMMIT (fully durable)
SHOW VARIABLES LIKE 'autocommit';
-- Demo: COMMIT a change above, restart the MySQL service, re-run the SELECT: the change is still there.
