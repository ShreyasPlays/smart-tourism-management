-- =====================================================================
--  concurrency_demo.sql  ::  two tourists try to reserve the FINAL room
--
--  Sample data makes room_id = 1 ("Panaji Comfort Inn - Standard") have
--  exactly ONE room. Open TWO connections (two MySQL Workbench tabs or
--  two terminals) and run the steps in the numbered order.
--
--  Automated version:  python database/scripts/concurrency_test.py
-- =====================================================================
USE smart_tourism;

-- Reset the demo room (run once, in any session)
UPDATE hotel_booking SET status = 'CANCELLED' WHERE room_id = 1 AND status = 'CONFIRMED';
SELECT room_id, total_rooms, available_rooms FROM hotel_room WHERE room_id = 1;   -- 1 / 1

-- =====================================================================
-- PART 1 - the PROBLEM: read-then-write without a lock (lost update)
-- =====================================================================
-- [Step 1 | Session A]  START TRANSACTION;
--                       SELECT available_rooms FROM hotel_room WHERE room_id = 1;    -- sees 1
-- [Step 2 | Session B]  START TRANSACTION;
--                       SELECT available_rooms FROM hotel_room WHERE room_id = 1;    -- ALSO sees 1
--   Both apps now believe the room is free and both would insert a booking
--   -> double booking. (In our schema the CHECK constraint still stops the
--   second decrement, but the second tourist gets an ugly error AFTER being
--   told the room was free.)
-- [Step 3 | both]       ROLLBACK;

-- =====================================================================
-- PART 2 - the SOLUTION #1: pessimistic row lock (SELECT ... FOR UPDATE)
-- This is what procedure BookHotel() does.
-- =====================================================================
-- [Step 1 | Session A]  START TRANSACTION;
--                       SELECT available_rooms FROM hotel_room WHERE room_id = 1 FOR UPDATE;   -- 1, row LOCKED
-- [Step 2 | Session B]  START TRANSACTION;
--                       SELECT available_rooms FROM hotel_room WHERE room_id = 1 FOR UPDATE;
--                       -- ... B WAITS here (blocked by A's lock) ...
-- [Step 3 | Session A]  INSERT INTO hotel_booking (user_id, room_id, check_in, check_out, rooms_booked, guests, total_amount)
--                       VALUES (2, 1, CURDATE()+INTERVAL 3 DAY, CURDATE()+INTERVAL 4 DAY, 1, 1, 3500);
--                       COMMIT;                                           -- trigger set available_rooms = 0
-- [Step 4 | Session B]  -- B is released and now reads 0 -> application refuses to book
--                       ROLLBACK;
--
-- While B is waiting you can watch the lock from a third session:
--   SELECT * FROM performance_schema.data_lock_waits;
--   SELECT ENGINE_TRANSACTION_ID, OBJECT_NAME, LOCK_TYPE, LOCK_MODE, LOCK_STATUS
--     FROM performance_schema.data_locks WHERE OBJECT_NAME = 'hotel_room';

-- Using the procedure in both sessions gives the same result automatically:
-- [Session A]  CALL BookHotel(2, 1, CURDATE()+INTERVAL 3 DAY, CURDATE()+INTERVAL 4 DAY, 1, 1, NULL, @b, @p, @a);  -- OK
-- [Session B]  CALL BookHotel(3, 1, CURDATE()+INTERVAL 3 DAY, CURDATE()+INTERVAL 4 DAY, 1, 1, NULL, @b, @p, @a);
--              -> ERROR 1644 (45000): Sorry, not enough rooms of this type are available

-- =====================================================================
-- PART 3 - SOLUTION #2: optimistic conditional update (no explicit lock)
-- The WHERE clause re-checks availability atomically; only one UPDATE
-- can change the row from 1 to 0.
-- =====================================================================
-- [Session A]  UPDATE hotel_room SET available_rooms = available_rooms - 1
--               WHERE room_id = 1 AND available_rooms >= 1;     -- 1 row affected  -> book
-- [Session B]  UPDATE hotel_room SET available_rooms = available_rooms - 1
--               WHERE room_id = 1 AND available_rooms >= 1;     -- 0 rows affected -> "sold out"
--  (ROW_COUNT() tells the application which case happened.)

-- Clean up after the demo
-- UPDATE hotel_booking SET status = 'CANCELLED' WHERE room_id = 1 AND status = 'CONFIRMED';
-- UPDATE hotel_room SET available_rooms = total_rooms WHERE room_id = 1;
