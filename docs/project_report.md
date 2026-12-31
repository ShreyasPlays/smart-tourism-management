# Smart Tourism Management System

**Final-year engineering project report** · Database Management Systems  
Frontend + Backend + Database + Explainable ML · Flask · MySQL 8 · SQLite Snapshot · Bootstrap 5 · Chart.js · scikit-learn

---

## Abstract

The Smart Tourism Management System is an integrated, database-driven web application for planning and booking
trips across India. Tourists search destinations, attractions, hotels, restaurants and events; receive explainable
recommendations calibrated with **scikit-learn Linear Regression** models; build day-wise itineraries with transport
and local-cost tracking; inspect travel agency **trust-profile popups**; book hotel rooms and event tickets; make
simulated payments; review places; and converse with a **context-aware Hybrid AI Assistant** that switches
automatically between a **Tourist Guide** and an **Admin Console Assistant**. Administrators manage all data,
keep **admin and tourist tabs signed in simultaneously**, moderate reviews, inspect SQL views and audit logs, and
monitor a SQL-driven analytics dashboard. The foundation remains a normalized **MySQL 8** database (3NF, 22 tables,
7 views, 9 stored procedures/functions, 15 triggers, 19 indexes) mirrored to a portable **SQLite snapshot**
(`backend/data/smart_tourism.db`) for effortless inspection.

## 1. Introduction

Modern travelers often juggle disconnected sites to discover destinations, compare hotels, check local events,
estimate budgets, judge whether a travel agency is trustworthy, and complete bookings. Meanwhile, many student
projects ignore transactional integrity when two users compete for the last available room. This project solves
both challenges: **explainable, ML-calibrated recommendations** paired with a booking workflow whose correctness
is enforced inside the database itself (row-level locking, `CHECK` constraints, and atomic stored procedures),
supported by dual-mode AI guidance for both tourists and administrators.

### 1.1 Objectives

1. Deliver a responsive, offline-ready frontend for tourists (20 pages) and administrators (7 pages), with simultaneous multi-tab sessions and cross-tab update notifications.
2. Build a modular REST backend (67 endpoints) with JWT auth, role-based access control, validation, consistent Indian rupee formatting, and centralized error handling.
3. Design a normalized **3NF relational database** in MySQL 8 with views, stored procedures, triggers, ACID transactions, concurrency control, indexing, security roles, and backup scripts.
4. Provide **explainable recommendation and matching engines** whose factor weights are calibrated using **Linear Regression (`positive=True`)** on clearly labeled synthetic preference datasets, plus hard eligibility rules and agency trust popups.
5. Integrate a **context-aware Hybrid AI Chatbot** (`TF-IDF + LogisticRegression` intent classifier, RAG document search, live MySQL queries, and optional LLM integration) tailored separately for tourist and admin workflows.
6. Verify reliability with automated `pytest` tests, cross-endpoint propagation audits, concurrency stress tests, indexing benchmarks, Postman requests, and live browser smoke tests.

### 1.2 Scope

In scope: authentication/profiles with selectable offline SVG avatars, age-group classification, filtered exploration,
trip planning with transport & local charges, LR-calibrated recommendations, best-agency matching with trust-profile
popups (plus optional Google Maps/Places lookup), hotel & event bookings, simulated payments, reviews, analytics,
administration, dual-mode Hybrid AI Chatbot, SQLite relational inspection snapshot, and all advanced DBMS features.
A live payment gateway is intentionally out of scope (payments are simulated with no card data collected or stored).
The 10 seeded travel agencies use clearly labeled sample partner profiles, and the Linear Regression models are
calibrated on clearly labeled **synthetic preference datasets** until real user interaction logs exist.

## 2. System architecture

| Layer | Technology | Responsibility |
|---|---|---|
| Presentation | HTML, CSS, JavaScript, Bootstrap 5, Chart.js (offline vendored) | 20 tourist pages, 7 admin pages, avatars, agency trust modal, Markdown chatbot widget, cross-tab sync toast |
| Application | Python 3, Flask, SQLAlchemy Core, PyJWT | 67 REST endpoints, auth, validation, LR-backed recommendations, agency trust profiles, hybrid chatbot, analytics, `no-store` cache headers |
| ML & Data (`backend/model/`, `backend/data/`) | scikit-learn, joblib, NumPy, SQLite 3 | 4 `LinearRegression(positive=True)` models (9,600 synthetic rows), TF-IDF + LogisticRegression intent model, RAG docs index, portable `smart_tourism.db` snapshot |
| Primary Database | MySQL 8 (InnoDB) | 22 tables (3NF), 7 views, 9 procedures/functions, 15 triggers, 19 indexes, least-privilege roles |

Backend modularity clearly separates responsibilities:
- `backend/models/` — SQLAlchemy DB access layer (`db.py`) and admin CRUD metadata (`entities.py`).
- `backend/model/` — all ML trainers, loaders, `.joblib` model files, and `recommender_metrics.json`.
- `backend/data/` — standalone synthetic CSV generator (`generate_synthetic_data.py`), `synthetic/*.csv`, MySQL-to-SQLite exporter (`export_mysql_to_sqlite.py`), and `smart_tourism.db`.

Communication is JSON over HTTP with bound SQL parameters, `Cache-Control: no-store` on API and debug frontend responses, and stored procedures for all critical multi-step writes.

## 3. Work distribution

| Member | Role | Main deliverables |
|---|---|---|
| Member 1 | Frontend Lead | Tourist portal, admin console, UI component library, Chart.js dashboard (5 focused charts), avatars, agency trust modal, responsive Markdown chatbot widget, multi-tab auth & cross-tab sync |
| Member 2 | Backend Lead | Flask app, 67 REST endpoints, auth & roles, LR recommender training & loader, agency trust profiles, hybrid chatbot, booking/payment logic, Indian currency/plural formatters, pytest suite, Postman collection |
| Member 3 | Database Lead | ER model, 3NF schema, sample data, SQL queries, views, procedures, triggers, ACID & concurrency demos, indexing report, security & backup, SQLite relational snapshot |

## 4. Database design

![ER diagram](ER_diagram.png)

The full relational design, keys, constraints, and normalization proof are in `docs/database_design.md`. Key decisions:

- **Exactly-one foreign key pattern** for reviews, itinerary items, and payments instead of generic `target_id` columns, letting MySQL enforce referential integrity directly.
- **3NF:** age, trip duration, hotel city, and category names are derived or joined rather than duplicated.
- **Trigger-maintained denormalization:** cached average ratings (`review_count`, `avg_rating`) and live inventory counters (`available_rooms`, `tickets_available`), plus historical agreed booking prices.
- **Inventory as a constraint:** `CHECK (available_rooms BETWEEN 0 AND total_rooms)` blocks overbooking at the storage engine level.
- **Portable inspection snapshot:** `backend/data/smart_tourism.db` exports all 22 base tables (1,968 rows, with `PRIMARY KEY` and `FOREIGN KEY` constraints) and all 7 materialized views (`view_*`) for quick GUI browsing in VS Code or DB Browser.

### 4.1 Advanced DBMS implementation

| Requirement | Implementation |
|---|---|
| Views | `Tourist_Trip_Summary`, `Hotel_Availability`, `Popular_Destinations`, `Admin_Booking_Summary`, `Travel_Agency_Ranking` (+ `All_Bookings`, `Tourist_Spending`) |
| Procedures & functions | `BookHotel`, `CancelBooking`, `CreateTrip`, `AddItineraryItem`, `MakePayment` (+ `BookEvent`, `sp_refresh_rating`, `fn_age`, `fn_age_group`) |
| Triggers (15) | Room/ticket inventory updates & restores, rating recalculation (excluding hidden reviews), append-only `audit_log` |
| ACID | `transactions_demo.sql`: rollback restores trigger-modified counts; `SAVEPOINT`; constraint checks; durability |
| Concurrency | `SELECT … FOR UPDATE` in `BookHotel` and agency slot reservation; 8-thread test confirms 1 succeeds, 7 refused |
| Indexing (19) | 18 B-tree + 1 FULLTEXT index; 95–280× faster lookups on 200k-row benchmark tables (`docs/indexing_report.md`) |
| Security | Least-privilege roles `st_role_admin / app / report`; app account cannot run DDL or alter audit records |
| Backup | `mysqldump --single-transaction --routines --triggers` with rotation and restore scripts |

## 5. Machine Learning, Recommendations & AI Chatbot

Full mathematical details: `docs/algorithms.md`.

### 5.1 Linear Regression Weight Calibration (Synthetic Preference Data)

Four `scikit-learn` **`LinearRegression(positive=True)`** models are trained via `backend/model/train_recommender.py` on clearly labeled CSV datasets generated separately by `backend/data/generate_synthetic_data.py` (**2,400 rows per task, 9,600 total**, `is_synthetic=true`). Using an 80/20 split and 5-fold cross-validation, learned non-negative coefficients are normalized to sum to `1.0000` and loaded live into the running backend (`GET /api/recommendations/model`):

| Recommender | Test R² | 5-Fold CV R² | MAE | RMSE | Learned Weights (normalized) |
|---|---:|---:|---:|---:|---|
| **Destinations** | `0.8038` | `0.8000 ± 0.0142` | `0.0398` | `0.0503` | interest `0.2942`, rating `0.2417`, budget `0.2076`, popularity `0.1480`, age `0.1085` |
| **Travel Agencies** | `0.7974` | `0.7924 ± 0.0131` | `0.0392` | `0.0485` | price `0.2897`, rating `0.2546`, itinerary `0.2440`, availability `0.1065`, experience `0.1052` |
| **Hotels** | `0.7285` | `0.7608 ± 0.0198` | `0.0449` | `0.0549` | rating `0.3474`, budget `0.2957`, stars `0.2094`, availability `0.1475` |
| **Attractions** | `0.8546` | `0.8480 ± 0.0093` | `0.0396` | `0.0493` | interest `0.4109`, rating `0.2465`, popularity `0.1920`, budget `0.1506` |

- **Best travel agency:** hard eligibility rules (active, covers destination, free slot covering all dates) → LR-weighted score → tie-break (cost, rating, id). Clicking any agency opens a **trust-profile modal** showing live DB info alongside curated sample partner details and a Google Maps search link.
- **Hotels:** scored live with the learned hotel weights (returning `score_pct`) rather than a static filter/sort.
- **Itinerary:** greedy day-wise planner (≤ 8 h/day, opening hours, events on their dates, dinner suggestions).

### 5.2 Context-Aware Hybrid AI Chatbot

- **Dual modes driven by URL:** automatically acts as the **Tourist Guide** on user pages (trip picks, destinations, agencies, tech guide) and as the **Admin Console Assistant** on `/admin/*` pages (live KPI summaries, pending payments, booking/review status, catalog inventory, audit activity, SQL views) with separate chat histories.
- **Pipeline:** `TF-IDF + LogisticRegression` intent classifier → entity extractor → live MySQL queries (guarded so only authenticated `ADMIN` tokens receive admin counts) → TF-IDF RAG doc retriever → optional Gemini / Ollama / OpenAI-compatible LLM synthesizer.
- **Presentation polish:** XSS-safe Markdown rendering (bold, headings, lists, inline code), expandable responsive panel (full-screen sheet on mobile), animated typing indicator, and consistent Indian rupee formatting (`₹28,87,196`, `₹1,49,750`).

## 6. UI & Usability Highlights

| | |
|---|---|
| ![Recommendations](screenshots/05_recommendations.jpg) | ![Trip](screenshots/06_trip_itinerary.jpg) |
| Recommendations with avatar, clean info card, LR scores & clickable agency trust modal | Day-wise itinerary, transport/local costs, agency matching |
| ![Hotel](screenshots/04_hotel_booking.jpg) | ![Payment](screenshots/07_payment.jpg) |
| Hotel rooms, room comparison helper & live price quote | Simulated payment with failed attempt and retry |
| ![Dashboard](screenshots/09_admin_dashboard.jpg) | ![Audit](screenshots/12_audit_log.jpg) |
| Admin analytics (5 focused charts, compact tables, no clipped axes) | Trigger-driven audit trail |

Additional usability upgrades:
- **Simultaneous admin & tourist browser tabs** via separate `localStorage` session slots (`st_admin_token` / `st_user_token`).
- **Cross-tab update notifications:** mutating requests broadcast a lightweight `st_data_sync` signal so other open tabs offer a non-destructive one-click **Refresh** toast.
- **Clean admin Categories table:** Bootstrap icons render directly beside each category name without an extra icon-name column.
- **Profile avatars & clean personal info:** 6 built-in offline SVG avatars with a persistent picker modal; redundant "Tourist age group" heading replaced by name, age, city, email, and interests.
- **System-wide formatting & accessibility:** shared `format_inr()` / `plural()` helpers across backend and frontend, plus a global Bootstrap `hide.bs.modal` focus handler preventing `aria-hidden` console warnings.

## 7. Security

Salted PBKDF2-SHA256 password hashes; JWT tokens with expiry and role checks; admin-only guard on live admin chatbot SQL queries; parameterized SQL with whitelisted sort/entity names; secrets stored only in `.env`; least-privilege MySQL accounts; no card data collected or stored; generic login failure messages preventing account enumeration.

## 8. Testing & Verification

| Type | Tool | Result |
|---|---|---|
| API, DB & Chatbot integration | `pytest` — **24 tests** on isolated `smart_tourism_test` DB (`test_api.py`: 16, `test_chatbot.py`: 8) | **24 / 24 passed** |
| Cross-endpoint propagation audit | Automated 78-check script verifying updates propagate across linked endpoints, triggers, views, KPIs, and admin chatbot | **78 / 78 passed** |
| Static & API smoke test | All **27 HTML pages**, **30 JS files**, CSS, and 13 core endpoints checked | **100% `200 OK`** |
| Live browser GUI smoke test | Tourist + admin dual-tab walkthrough covering login, recommendations, agency popup, both chatbots, categories, dashboard, and console errors | **6 / 6 passed, 0 console errors** |
| Concurrency | `concurrency_test.py` (8 parallel threads racing for last room) | **1 booked, 7 refused**, `available_rooms = 0` |
| API contract | Postman collection (**51 requests**, incl. agency detail, LR model metrics, user & admin chatbot) | All valid |
| Query performance | `index_benchmark.py` | 95–280× speedups (`docs/indexing_report.md`) |

## 9. Conclusion and Future Scope

The platform fulfills all **52 core requirements** plus modular ML weight calibration, a dual-purpose Hybrid AI Chatbot, agency trust popups, multi-tab admin/tourist workflows, and a portable SQLite relational snapshot. Future extensions include replacing synthetic calibration datasets with real booking/rating feedback logs, integrating a real payment gateway (Razorpay/Stripe sandbox), date-wise nightly room inventory, interactive map itineraries, email confirmations, and cloud deployment with managed MySQL.

## Appendix – Key Commands

```bash
cd backend
python -m venv venv
venv\Scripts\activate                   # macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
copy .env.example .env                  # set DB_PASSWORD / DB_ADMIN_PASSWORD (DB_PORT=3307 if Docker uses 3307)
python init_db.py                       # creates MySQL smart_tourism DB with sample data
python -m data.generate_synthetic_data  # optional: regenerate synthetic CSVs (9,600 rows)
python -m model.train_recommender       # optional: retrain LR models & save .joblib/.json
python -m model.train_chatbot           # optional: retrain chatbot intent model & RAG index
python -m data.export_mysql_to_sqlite   # optional: refresh backend/data/smart_tourism.db snapshot
python app.py                           # http://localhost:5000
```

Demo logins: `tourist@smarttourism.com / Tourist@123`, `admin@smarttourism.com / Admin@123`.
