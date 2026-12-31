# Feature Checklist – 52 / 52 core + 8 enhancements complete

Every item from section 3 of the work-distribution document, plus enhancements added in the latest update.
✅ = implemented and covered by automated tests (`backend/tests`) or the live browser walkthrough.

## 1. Tourist management
| # | Feature | Lead | Where |
|---|---|---|---|
| 1 | ✅ Tourist registration and login | M1 M2 M3 | `register.html`, `login.html` · `routes/auth.py` · `users` table, `uq_users_email` |
| 2 | ✅ Profile management | M1 M2 | `profile.html` · `PUT /api/auth/profile`, `/password` |
| 3 | ✅ Age-group derivation | M2 | `services/recommendation.py::age_group` + SQL `fn_age_group()` |
| 4 | ✅ Tourist booking history | M1 M2 M3 | `bookings.html` · `GET /api/bookings` · view `All_Bookings` |

## 2. Tourism exploration
| # | Feature | Lead | Where |
|---|---|---|---|
| 5 | ✅ Destination search and filters | M1 M2 | `destinations.html` · `GET /api/destinations` (q, state, city, category, budget, rating, sort, pagination) |
| 6 | ✅ Attraction exploration | M1 M2 | `attractions.html`, `attraction.html` |
| 7 | ✅ Hotel and room search | M1 M2 M3 | `hotels.html`, `hotel.html` · view `Hotel_Availability` |
| 8 | ✅ Restaurant exploration | M1 M2 | `restaurants.html`, `restaurant.html` (cuisine, budget, veg, location) |
| 9 | ✅ Upcoming event search | M1 M2 | `events.html`, `event.html` (date range, type, destination) |

## 3. Trip management
| # | Feature | Lead | Where |
|---|---|---|---|
| 10 | ✅ Trip creation and budget setting | M1 M2 M3 | `trip-planner.html` · `POST /api/trips` · procedure `CreateTrip` |
| 11 | ✅ Duration management | M2 | derived from dates; `PUT /api/trips/{id}` adds/removes days safely |
| 12 | ✅ Day-wise itinerary creation | M1 M2 M3 | `trip.html` · `itinerary` (one row per day) |
| 13 | ✅ Add/remove attractions and events | M1 M2 M3 | `POST /api/itineraries` → `AddItineraryItem` (validates destination, event date, duplicates) |
| 14 | ✅ Estimated trip cost | M2 | `services/trip_service.py::estimate_cost` · view `Tourist_Trip_Summary` |

## 4. Smart recommendations
| # | Feature | Lead | Where |
|---|---|---|---|
| 15 | ✅ Destination recommendation scoring | M2 | `recommend_destinations()` – 5 LR-calibrated factors |
| 16 | ✅ Attraction recommendation | M2 | `recommend_attractions()` – 4 LR-calibrated factors |
| 17 | ✅ Age-group classification | M2 | used as a scoring factor (`AGE_AFFINITY`); clean profile card shows avatar, name, age, city, email |
| 18 | ✅ Best available travel agency matching | M2 M3 | `services/agency_matcher.py` + `services/agency_profiles.py` · clickable trust-profile popup |
| 19 | ✅ Recommendation explanation and ranking | M1 M2 | `recommendations.html` – score rings, factor bars, reasons, excluded agencies (clutter-free UI) |

## 5. Bookings and payments
| # | Feature | Lead | Where |
|---|---|---|---|
| 20 | ✅ Hotel-room booking | M1 M2 M3 | `hotel.html` · `POST /api/bookings/hotel` · `BookHotel` |
| 21 | ✅ Event/ticket booking | M1 M2 M3 | `event.html` · `BookEvent` |
| 22 | ✅ Room availability checking | M2 M3 | `GET /api/hotels/{id}/availability` · `Hotel_Availability` |
| 23 | ✅ Booking confirmation and cancellation | M1 M2 M3 | `payments.html`, `bookings.html` · `CancelBooking` + restore trigger |
| 24 | ✅ Payment record management | M2 M3 | `payment`, `payment_transaction` · `MakePayment` (simulated, retries, refunds) |
| 25 | ✅ Transaction handling and double-booking prevention | M2 M3 | `FOR UPDATE` row lock + CHECK constraint · `concurrency_test.py`, `test_concurrent_last_room_no_double_booking` |

## 6. Reviews and analytics
| # | Feature | Lead | Where |
|---|---|---|---|
| 26 | ✅ Reviews and ratings | M1 M2 M3 | review widget on detail pages, `reviews.html` · `routes/reviews.py` |
| 27 | ✅ Average ratings | M2 M3 | triggers → `sp_refresh_rating()` |
| 28 | ✅ Most popular destinations | M2 M3 | view `Popular_Destinations` · admin dashboard |
| 29 | ✅ Top-rated hotels and attractions | M2 M3 | `analytics.top_hotels/top_attractions` |
| 30 | ✅ Monthly booking trends | M1 M2 M3 | view `Admin_Booking_Summary` + recursive CTE · Chart.js combo chart |
| 31 | ✅ Revenue by destination | M1 M2 M3 | `analytics.revenue_by_destination` · bar chart |
| 32 | ✅ Tourist spending statistics | M1 M2 M3 | view `Tourist_Spending` · age-group chart, top spenders |

## 7. Admin management
| # | Feature | Lead | Where |
|---|---|---|---|
| 33 | ✅ Manage users | M1 M2 | `admin/manage.html?entity=users` |
| 34 | ✅ Manage destinations and attractions | M1 M2 | `entity=destinations`, `entity=attractions` |
| 35 | ✅ Manage hotels and rooms | M1 M2 | `entity=hotels`, `entity=rooms` |
| 36 | ✅ Manage restaurants and events | M1 M2 | `entity=restaurants`, `entity=events` |
| 37 | ✅ Manage travel agencies | M1 M2 | `entity=agencies`, `agency_services`, `agency_availability` |
| 38 | ✅ Manage bookings and payments | M1 M2 | `admin/bookings.html` (cancel/complete), `admin/payments.html` |
| 39 | ✅ Monitor reviews | M1 M2 | `admin/reviews.html` (hide/show/delete) |
| 40 | ✅ Admin dashboard | M1 M2 | `admin/index.html` – 6 KPIs, 5 charts (Payment methods pie chart removed), 5 compact tables, no axis clipping |

## 8. Advanced DBMS
| # | Feature | Lead | Where |
|---|---|---|---|
| 41 | ✅ ER model and relational model | M3 | `docs/ER_diagram.png`, `docs/database_design.md` §1–3 |
| 42 | ✅ Normalization up to 3NF | M3 | `docs/database_design.md` §5 |
| 43 | ✅ Keys and constraints | M3 | `schema.sql` – PK, FK, UNIQUE, CHECK, ENUM, referential actions |
| 44 | ✅ Joins and subqueries | M3 | `test_queries.sql` §3, §5 |
| 45 | ✅ Aggregate functions | M3 | `test_queries.sql` §4, views, analytics |
| 46 | ✅ Views | M3 | `views.sql` (all 5 required) · `admin/views.html` |
| 47 | ✅ Stored procedures | M3 | `procedures.sql` (all 5 required + `BookEvent`, `sp_refresh_rating`, 2 functions) |
| 48 | ✅ Triggers | M3 | `triggers.sql` (15) · `admin/audit.html` |
| 49 | ✅ Transactions and ACID | M3 | `transactions_demo.sql` |
| 50 | ✅ Concurrency control | M3 | `concurrency_demo.sql`, `scripts/concurrency_test.py` |
| 51 | ✅ Indexing and query optimization | M3 | `indexes.sql`, `indexing_performance.sql`, `docs/indexing_report.md` |
| 52 | ✅ Authorization and backup | M3 | `security.sql`, `database/backup/` |

## 9. Latest Enhancements (AI/ML, Trust, UX & Modularity)
| # | Feature | Lead | Where |
|---|---|---|---|
| 53 | ✅ Linear Regression weight calibration | M2 | `backend/data/generate_synthetic_data.py`, `backend/model/train_recommender.py`, `model_loader.py`, `GET /api/recommendations/model` |
| 54 | ✅ Context-aware Hybrid AI Chatbot (User & Admin) | M1 M2 | `routes/chatbot.py`, `services/chatbot.py`, `backend/model/train_chatbot.py`, `ui.js` (Markdown, expand toggle, mobile sheet) |
| 55 | ✅ Travel agency trust-profile modal | M1 M2 | `GET /api/agencies/{id}`, `services/agency_profiles.py`, `UI.openAgencyModal()` across Recommendations, Destinations & Trips |
| 56 | ✅ Simultaneous Admin & Tourist tabs + cross-tab sync | M1 M2 | `api.js` (`st_admin_token` / `st_user_token`, `st_data_sync`), `app.py` (`Cache-Control: no-store`), `ui.js` refresh toast |
| 57 | ✅ Category icons beside name (icon column hidden) | M1 M2 | `backend/models/entities.py`, `frontend/js/admin/manage.js` |
| 58 | ✅ Offline SVG profile avatars & clean profile cards | M1 | `ui.js` (`UI.pickAvatar`), `recommendations.js`, `profile.js` |
| 59 | ✅ System-wide Indian INR & natural plural formatters + modal focus fix | M1 M2 | `backend/utils/formatters.py`, `ui.js` (`UI.plural`, global `hide.bs.modal` blur) |
| 60 | ✅ Portable SQLite relational snapshot | M2 M3 | `backend/data/export_mysql_to_sqlite.py` → `backend/data/smart_tourism.db` (22 base tables + 7 `view_*`) |
