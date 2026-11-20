# Smart Tourism Management System

**Final-year engineering project report** · Database Management Systems
Frontend + Backend + Database · Flask · MySQL 8 · Bootstrap 5 · Chart.js

---

## Abstract

The Smart Tourism Management System is an integrated, database-driven web application for planning and booking
trips across India. Tourists search destinations, attractions, hotels, restaurants and events; receive explainable
recommendations based on their age group, interests, budget and dates; build day-wise itineraries; book hotel rooms
and event tickets; make (simulated) payments; and review places. Administrators manage all data and monitor the
business through an analytics dashboard. The emphasis is on a correctly designed relational database (3NF,
22 tables, keys and constraints) and on advanced DBMS features — views, stored procedures, triggers, transactions,
concurrency control, indexing, authorization and backup — integrated into a working three-tier application.

## 1. Introduction

Typical tourism websites let users search and book, but rarely explain *why* a place is suggested, and student
projects often ignore what happens when two people book the last room at the same moment. This project addresses
both: an explainable weighted-scoring recommender, and a booking workflow whose correctness is guaranteed by the
database itself (row locking, CHECK constraints, atomic stored procedures).

### 1.1 Objectives

1. A professional, responsive frontend for tourists and administrators.
2. A modular REST backend with authentication, role-based access, validation and error handling.
3. A normalised relational database with advanced DBMS features.
4. Intelligent, explainable recommendation and travel-agency matching algorithms.
5. Complete tourist and administrator workflows, with testing, security, documentation and deployment steps.

### 1.2 Scope

In scope: registration/login, profiles, age-group classification, exploration with filters/sorting/pagination,
trip planning and itineraries, recommendations, best-agency matching, hotel and event bookings, simulated payments,
reviews, analytics, administration, and the DBMS features listed in the work distribution. A real payment gateway and
trained ML models are explicitly out of scope (as agreed in the scope decisions).

## 2. System architecture

| Layer | Technology | Responsibility |
|---|---|---|
| Presentation | HTML, CSS, JavaScript, Bootstrap 5, Chart.js | 20 tourist pages, 7 admin pages, reusable components |
| Application | Python 3, Flask, SQLAlchemy Core, PyJWT | 60 REST endpoints, auth, validation, recommendation, booking workflows, analytics |
| Data | MySQL 8 (InnoDB) | 22 tables, 7 views, 9 procedures/functions, 15 triggers, 19 indexes, roles |

Communication is JSON over HTTP. The backend sends every query with bound parameters and calls stored procedures
for all critical, multi-step operations, so business rules live next to the data and hold even if another client
uses the database.

## 3. Work distribution

| Member | Role | Main deliverables |
|---|---|---|
| Member 1 | Frontend Lead | Tourist portal, admin console, UI component library, Chart.js dashboard, API integration |
| Member 2 | Backend Lead | Flask application, REST API, authentication, recommendation and agency-matching engines, booking/payment logic, tests, Postman collection |
| Member 3 | Database Lead | ER model, schema, normalisation, sample data, SQL queries, views, procedures, triggers, ACID and concurrency demos, indexing report, security and backup |

## 4. Database design

![ER diagram](ER_diagram.png)

The full design — entities, cardinalities, relational schema, constraints and the normalisation argument — is in
`docs/database_design.md`. Key decisions:

- **Exactly-one foreign key pattern** for reviews, itinerary items and payments instead of a generic
  `target_id`, so MySQL enforces referential integrity.
- **3NF:** age, trip duration, a hotel's city and category names are not stored redundantly; they are derived or joined.
- **Deliberate denormalisation**, always maintained by triggers: cached average ratings and inventory counters;
  plus the historical booking price.
- **Inventory as a constraint:** `CHECK (available_rooms BETWEEN 0 AND total_rooms)` makes over-booking impossible at
  the storage level.

### 4.1 Advanced DBMS implementation

| Requirement | Implementation |
|---|---|
| Views | Tourist_Trip_Summary, Hotel_Availability, Popular_Destinations, Admin_Booking_Summary, Travel_Agency_Ranking (+ All_Bookings, Tourist_Spending) |
| Procedures | BookHotel, CancelBooking, CreateTrip, AddItineraryItem, MakePayment (+ BookEvent, sp_refresh_rating, fn_age, fn_age_group) |
| Triggers | decrease/restore room availability, ticket inventory, rating statistics, audit records, inventory adjustments |
| ACID | `transactions_demo.sql`: rollback of a booking restores the trigger-changed room count; SAVEPOINT; constraint violations; isolation; durability settings |
| Concurrency | `SELECT … FOR UPDATE` in BookHotel; 8-thread test: exactly 1 of 8 simultaneous bookings for the last room succeeds |
| Indexing | 18 B-tree + 1 FULLTEXT index; on 200k rows lookups became 95–280× faster (6× for the low-selectivity `rating`) |
| Security | Roles `st_role_admin / app / report`; the app account has no DDL and cannot change the audit log |
| Backup | `mysqldump --single-transaction --routines --triggers` with rotation; restore scripts |

## 5. Algorithms

Details and worked examples: `docs/algorithms.md`.

- **Age group** from date of birth: Child, Teen, Young Adult, Adult, Middle-aged, Senior.
- **Destination score** = 0.30 interest + 0.25 rating + 0.20 budget fit + 0.15 popularity + 0.10 age suitability.
- **Attraction score** = 0.40 interest + 0.25 rating + 0.20 popularity + 0.15 budget fit.
- **Itinerary:** greedy and balanced across days (≤ 8 h/day, opening hours, events on their dates, dinner suggestions).
- **Best travel agency:** hard eligibility (active, covers the destination, free slot for all dates) → weighted
  score (0.30 price, 0.25 rating, 0.25 itinerary compatibility, 0.10 availability, 0.10 experience) → tie-break
  (cost, rating, id). The explanation states when a higher-rated agency lost and why.

## 6. Implementation highlights

| | |
|---|---|
| ![Recommendations](screenshots/05_recommendations.jpg) | ![Trip](screenshots/06_trip_itinerary.jpg) |
| Recommendation results with score breakdown | Day-wise itinerary, cost estimate, agency matching |
| ![Hotel](screenshots/04_hotel_booking.jpg) | ![Payment](screenshots/07_payment.jpg) |
| Hotel rooms and live price quote | Simulated payment with a failed attempt and a retry |
| ![Dashboard](screenshots/09_admin_dashboard.jpg) | ![Audit](screenshots/12_audit_log.jpg) |
| Admin analytics (SQL-generated) | Audit log written by triggers |

## 7. Security

Salted PBKDF2-SHA256 password hashes; JWT tokens with expiry; role checks on every protected route; uniform
validation errors; parameterised SQL with whitelisted sort and entity names; secrets only in `.env`;
least-privilege database accounts; no card data collected or stored; one error message for unknown user and wrong
password (no account enumeration).

## 8. Testing

| Type | Tool | Result |
|---|---|---|
| API + database integration | pytest, 16 tests on a separate `smart_tourism_test` DB (auth, validation, search, trips, itinerary rules, recommendations, agency rules, booking → payment → cancel with trigger checks, concurrency, reviews/triggers, admin CRUD and referential integrity) | all pass |
| API contract | Postman collection, 45 requests incl. negative cases | all return the expected status |
| Concurrency | `concurrency_test.py`, 8 threads | 1 booked, 7 refused, `available_rooms` = 0 |
| End-to-end UI | headless Chrome walkthrough of every page and the main flows (tourist + admin, desktop + mobile) | no console or API errors |
| Query performance | `index_benchmark.py` | see `indexing_report.md` |

## 9. Conclusion and future scope

The system meets all 52 items of the feature checklist (`docs/feature_checklist.md`) with the three layers fully
integrated. Possible extensions: a real payment gateway (Razorpay/Stripe sandbox), date-wise room inventory
(availability per night instead of per active booking), learning recommendation weights from booking history,
maps for itineraries, email confirmations, and deployment on a cloud VM with a managed MySQL instance.

## Appendix – how to run

```bash
cd backend
pip install -r requirements.txt
cp .env.example .env        # set the MySQL password
python init_db.py
python app.py               # http://localhost:5000
```

Demo logins: `tourist@smarttourism.com / Tourist@123`, `admin@smarttourism.com / Admin@123`.
