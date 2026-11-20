# Database Design (Member 3)

MySQL 8 · InnoDB · `utf8mb4`. Scripts live in [`database/`](../database). ER diagram: [ER_diagram.png](ER_diagram.png) (generated from the live schema by `database/scripts/generate_er_diagram.py`).

## 1. Entities

The 15 tables required by the work distribution, plus 7 supporting tables:

| # | Table | Purpose |
|---|---|---|
| 1 | `users` (USER) | Tourists and administrators (`USER` is a MySQL keyword, hence the plural) |
| 2 | `destination` | Places to visit |
| 3 | `attraction` | Sights at a destination (fee, timings, category) |
| 4 | `hotel` | Hotels at a destination |
| 5 | `hotel_room` | One row per **room type** of a hotel = room inventory |
| 6 | `restaurant` | Restaurants at a destination |
| 7 | `event` | Festivals / shows with ticket inventory |
| 8 | `trip` | A tourist's planned trip (budget, dates, travellers, agency) |
| 9 | `itinerary` | One row per day of a trip |
| 10 | `itinerary_item` | An attraction / event / restaurant / custom stop on a day |
| 11 | `hotel_booking` | Room reservations |
| 12 | `event_booking` | Ticket reservations |
| 13 | `payment` | One payment per booking (simulated) |
| 14 | `review` | Ratings of destinations / attractions / hotels / restaurants |
| 15 | `travel_agency` | Travel agencies |
| + | `category` | Lookup of themes (Beach, Heritage, …) |
| + | `user_interest` | M:N tourist ↔ category |
| + | `agency_service` | M:N agency ↔ destination with price and package length (**agency services**) |
| + | `agency_availability` | Date windows with free slots (**agency availability**) |
| + | `agency_specialty` | M:N agency ↔ category |
| + | `payment_transaction` | Every payment attempt (**payment transaction tracking**) |
| + | `audit_log` | Written only by triggers (**audit records**) |

## 2. Relationships and cardinalities

| Relationship | Cardinality | Implemented by |
|---|---|---|
| category – destination / attraction / event | 1 : N | `category_id` FK |
| users – category (interests) | M : N | `user_interest` |
| destination – attraction / hotel / restaurant / event | 1 : N | `destination_id` FK, `ON DELETE CASCADE` |
| hotel – hotel_room | 1 : N | `hotel_id` FK |
| users – trip | 1 : N | `trip.user_id` |
| destination – trip | 1 : N | `trip.destination_id` |
| travel_agency – trip | 1 : N (optional) | `trip.agency_id NULL`, `ON DELETE SET NULL` |
| trip – itinerary (days) | 1 : N | `UNIQUE(trip_id, day_number)` |
| itinerary – itinerary_item | 1 : N | `itinerary_id` FK |
| itinerary_item – attraction / event / restaurant | N : 1 (exactly one, by type) | three nullable FKs + `chk_ii_type` |
| users – hotel_booking – hotel_room | 1 : N : 1 | FKs |
| users – event_booking – event | 1 : N : 1 | FKs |
| hotel_booking / event_booking – payment | **1 : 1** | `UNIQUE(hotel_booking_id)`, `UNIQUE(event_booking_id)` + `chk_pay_one_booking` |
| payment – payment_transaction | 1 : N | `UNIQUE(payment_id, attempt_no)` |
| travel_agency – destination | M : N | `agency_service` (attributes: price, min/max days) |
| travel_agency – agency_availability | 1 : N | `agency_id` FK |
| travel_agency – category | M : N | `agency_specialty` |
| users – review – (destination \| attraction \| hotel \| restaurant) | 1 : N : 1 | four nullable FKs + `chk_rev_one_target` |

*Design note – reviews:* instead of a generic `target_type/target_id` pair (which MySQL cannot protect with a foreign key), each reviewable entity has its own nullable FK column and a CHECK guarantees exactly one is filled. Referential integrity is therefore enforced by the database. The same technique is used for `itinerary_item` and `payment`.

## 3. Relational schema (keys)

<u>PK</u> underlined, *FK* in italics, UQ = candidate key.

- **category**(<u>category_id</u>, name UQ, icon)
- **users**(<u>user_id</u>, full_name, email UQ, password_hash, phone, date_of_birth, gender, city, role, is_active, created_at)
- **user_interest**(<u>*user_id*, *category_id*</u>)
- **destination**(<u>destination_id</u>, name, city, state, country, *category_id*, description, best_time_to_visit, avg_daily_cost, popularity_score, avg_rating, review_count, is_featured, created_at) · UQ(name, state)
- **attraction**(<u>attraction_id</u>, *destination_id*, name, *category_id*, description, entry_fee, opening_time, closing_time, visit_hours, popularity_score, avg_rating, review_count) · UQ(destination_id, name)
- **hotel**(<u>hotel_id</u>, *destination_id*, name, address, star_rating, description, phone, avg_rating, review_count) · UQ(destination_id, name)
- **hotel_room**(<u>room_id</u>, *hotel_id*, room_type, price_per_night, capacity, total_rooms, available_rooms) · UQ(hotel_id, room_type)
- **restaurant**(<u>restaurant_id</u>, *destination_id*, name, cuisine, price_range, avg_cost_for_two, is_pure_veg, address, opening_time, closing_time, avg_rating, review_count) · UQ(destination_id, name)
- **event**(<u>event_id</u>, *destination_id*, name, *category_id*, description, venue, start_date, end_date, start_time, ticket_price, total_tickets, tickets_available)
- **travel_agency**(<u>agency_id</u>, name UQ, email UQ, phone, rating, years_experience, description, is_active)
- **agency_service**(<u>*agency_id*, *destination_id*</u>, price_per_day, min_days, max_days)
- **agency_availability**(<u>availability_id</u>, *agency_id*, start_date, end_date, slots_available)
- **agency_specialty**(<u>*agency_id*, *category_id*</u>)
- **trip**(<u>trip_id</u>, *user_id*, *destination_id*, *agency_id*, title, start_date, end_date, budget, travelers, status, created_at)
- **itinerary**(<u>itinerary_id</u>, *trip_id*, day_number, title, notes) · UQ(trip_id, day_number)
- **itinerary_item**(<u>item_id</u>, *itinerary_id*, item_type, *attraction_id*, *event_id*, *restaurant_id*, custom_title, start_time, estimated_cost)
- **hotel_booking**(<u>booking_id</u>, *user_id*, *room_id*, *trip_id*, check_in, check_out, rooms_booked, guests, total_amount, status, booked_at, cancelled_at)
- **event_booking**(<u>booking_id</u>, *user_id*, *event_id*, *trip_id*, tickets, total_amount, status, booked_at, cancelled_at)
- **payment**(<u>payment_id</u>, *user_id*, *hotel_booking_id* UQ, *event_booking_id* UQ, amount, method, status, transaction_ref UQ, created_at, paid_at)
- **payment_transaction**(<u>txn_id</u>, *payment_id*, attempt_no, method, outcome, message, created_at) · UQ(payment_id, attempt_no)
- **review**(<u>review_id</u>, *user_id*, *destination_id*, *attraction_id*, *hotel_id*, *restaurant_id*, rating, title, comment, status, created_at) · UQ(user_id, X_id) for each target
- **audit_log**(<u>audit_id</u>, table_name, record_id, action, details, db_user, changed_at)

## 4. Constraints

- **Domain / CHECK:** ratings 1–5, prices > 0, `available_rooms BETWEEN 0 AND total_rooms` (makes over-booking impossible at the storage level), `check_out > check_in`, trip ≤ 30 days, `closing_time > opening_time`, email/phone format, exactly-one-target rules.
- **ENUM** for closed value sets (status, role, room type, payment method).
- **Referential actions:** `CASCADE` for owned children (a hotel's rooms), `SET NULL` for optional links (a trip's agency), and the default `RESTRICT` for history (a tourist with bookings cannot be deleted, so financial records stay intact).

## 5. Normalisation (up to 3NF)

**1NF – atomic values, no repeating groups.**
A first draft stored `destination.attractions` as a comma-separated list and `users.interests` as `"Beach,Food"`. Both violate 1NF. They became the `attraction` table and the `user_interest` junction table. Room types were moved out of `hotel` (`deluxe_price`, `suite_price`, …) into one `hotel_room` row per type.

**2NF – no partial dependency on part of a composite key.**
In `agency_service(agency_id, destination_id, price_per_day, …)` every non-key attribute depends on the *whole* key (the price is specific to that agency **at** that destination). Agency facts (`rating`, `phone`) depend only on `agency_id`, so they live in `travel_agency`, not in `agency_service`. Same reasoning for `user_interest` and `agency_specialty` (key-only tables).

**3NF – no transitive dependency (non-key → non-key).**

| Removed / avoided | Why |
|---|---|
| `users.age`, `users.age_group` | `user_id → date_of_birth → age`; derived on demand (`fn_age_group`) |
| `trip.duration_days` | `trip_id → (start_date, end_date) → duration`; computed in views |
| `hotel.city`, `attraction.state` | `hotel_id → destination_id → city`; obtained by JOIN |
| category names on destinations/events | stored once in `category`, referenced by id |
| `payment.booking_type` | implied by which FK column is filled |

**Deliberate, documented denormalisations:**

| Column | Reason | How consistency is kept |
|---|---|---|
| `hotel_booking.total_amount`, `payment.amount` | Historical fact: the price **agreed at booking time** must not change when the hotel later changes its rate (so it is not a true transitive dependency on today's price) | Set once by `BookHotel()` |
| `avg_rating`, `review_count` on destination / attraction / hotel / restaurant | Read on every listing page; recomputing `AVG()` over reviews for each card would be expensive | Maintained only by triggers → `sp_refresh_rating()` |
| `hotel_room.available_rooms`, `event.tickets_available` | Needed for the row-lock based concurrency control | Maintained only by triggers; CHECK keeps them in range |

## 6. Advanced DBMS features → where to find them

| Feature | File | Details |
|---|---|---|
| Views (5 required + 2 helpers) | `views.sql` | `Tourist_Trip_Summary`, `Hotel_Availability`, `Popular_Destinations`, `Admin_Booking_Summary`, `Travel_Agency_Ranking`, `All_Bookings` (UNION ALL), `Tourist_Spending` |
| Stored procedures | `procedures.sql` | `BookHotel`, `BookEvent`, `CancelBooking`, `CreateTrip`, `AddItineraryItem`, `MakePayment`, `sp_refresh_rating`; functions `fn_age`, `fn_age_group` |
| Triggers (15) | `triggers.sql` | availability decrease/restore, tickets, rating statistics, audit records, inventory adjustments |
| Transactions & ACID | `transactions_demo.sql` | atomicity, COMMIT/ROLLBACK, SAVEPOINT, consistency, isolation, durability |
| Concurrency control | `concurrency_demo.sql`, `scripts/concurrency_test.py` | two sessions + 8-thread race for the last room; `SELECT … FOR UPDATE` and conditional update |
| Indexing | `indexes.sql`, `indexing_performance.sql`, [indexing_report.md](indexing_report.md) | 18 secondary indexes + 1 FULLTEXT index; EXPLAIN before/after; 95–280× faster lookups on 200k rows (6× for low-selectivity `rating`) |
| SQL queries | `test_queries.sql` | DML, filtering, INNER/LEFT/RIGHT/SELF/CROSS joins, GROUP BY/HAVING/ROLLUP, nested & correlated subqueries, EXISTS/ALL, UNION/INTERSECT/EXCEPT, window functions, CTEs |
| Security | `security.sql` | roles + three accounts (admin / app / report); app has no DDL and cannot UPDATE/DELETE the audit log |
| Backup & recovery | `backup/backup.sh`, `restore.sh`, `backup_windows.bat` | `mysqldump --single-transaction --routines --triggers`, 7-day rotation |

## 7. Transaction flow of a hotel booking

```
BookHotel(user, room, dates, rooms, guests, trip)
  validate dates / rooms / trip ownership          -- SIGNAL '45000' on failure
  START TRANSACTION
    SELECT available_rooms, price ... FOR UPDATE    -- row lock: competitors wait here
    IF available_rooms < rooms -> SIGNAL 'not enough rooms'
    INSERT hotel_booking (CONFIRMED)                -- trigger: available_rooms -= rooms, audit row
    INSERT payment (PENDING)
  COMMIT                                            -- EXIT HANDLER: ROLLBACK + RESIGNAL on any error
MakePayment(payment, method, success)  -> SUCCESSFUL | FAILED, attempt logged
CancelBooking(type, booking, user)     -> CANCELLED (trigger restores rooms), payment REFUNDED/CANCELLED
```

## 8. Security & backup

- Application connects as `st_app` (`SELECT, INSERT, EXECUTE` on the schema; `UPDATE, DELETE` on every table **except** `audit_log`; no `CREATE/ALTER/DROP`). Admin work uses `st_admin`; read-only reporting uses `st_report`, which only sees the views.
- Credentials are read from `backend/.env` (git-ignored); `.env.example` is committed instead.
- All SQL from the backend uses bound parameters (no string-built queries from user input); sort columns and admin entity/column names come from whitelists.
- Passwords: PBKDF2-SHA256 with a random salt. Payments: no card data is ever stored.
- Backups: `database/backup/backup.sh` (Linux/macOS, cron-ready) and `backup_windows.bat`; restore with `restore.sh` or `mysql < dump.sql`. `--single-transaction` produces a consistent InnoDB snapshot without locking tables, and `--routines --triggers` includes the procedures and triggers.
