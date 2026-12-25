# Smart Tourism Management System

A complete, database-driven tourism platform built as a final-year DBMS project:
**HTML/CSS/JS + Bootstrap 5 + Chart.js** frontend, **Python Flask** REST API, and a **MySQL 8** database
with views, stored procedures, triggers, transactions, concurrency control, indexing and role-based security.

Tourists explore destinations, attractions, hotels, restaurants and events, get **explainable smart
recommendations** (age group, ranked destinations, attractions, a day-wise itinerary, budget estimate and the
**best available travel agency** with a score breakdown), plan trips, book rooms and tickets, pay (simulated)
and review. Administrators manage all data and see an analytics dashboard built from SQL.

![Recommendations](docs/screenshots/05_recommendations.jpg)

### Travel planning additions

Destination pages include local fee reminders, permit links for supported areas, and guides. For an existing sample database, select it in MySQL Workbench and run `database/island_destination.sql` to add Agatti. New sample installations include it automatically.

On a trip, choose a day and transport mode, compare routes, then save the service and quoted fare per person. Use **Local charge** for additional costs. Both appear in the itinerary and its budget. On a hotel page, enter your group size, nightly limit and preferred room type to compare the recommended room and available alternatives.

The destination’s **Reviews** and **Travel agencies** tabs can load live Google Maps results. Enable Places API (New) for a billing-enabled Google Cloud project, restrict a server key to that API, set `GOOGLE_PLACES_API_KEY` in `backend/.env`, and restart Flask. Google Maps links and agency websites are available without a key.

| | |
|---|---|
| ![Home](docs/screenshots/01_home.jpg) | ![Admin dashboard](docs/screenshots/09_admin_dashboard.jpg) |
| ![Trip itinerary](docs/screenshots/06_trip_itinerary.jpg) | ![Payment](docs/screenshots/07_payment.jpg) |

---

## Quick start (about 5 minutes)

**You need:** Python 3.10+, MySQL 8.0+ (MySQL Installer on Windows includes Workbench), Git.

```bash
git clone https://github.com/ShreyasPlays/smart-tourism-management.git
cd smart-tourism-management/backend

python -m venv venv
venv\Scripts\activate            # Windows
# source venv/bin/activate       # macOS / Linux
pip install -r requirements.txt

copy .env.example .env           # Windows   (macOS/Linux: cp .env.example .env)
# open .env and set DB_PASSWORD / DB_ADMIN_PASSWORD to your MySQL root password

python init_db.py                # creates database smart_tourism with sample data
python app.py                    # starts http://localhost:5000
```

Open **http://localhost:5000** and log in with a demo account (also one-click buttons on the login page):

| Role | Email | Password |
|---|---|---|
| Tourist | `tourist@smarttourism.com` | `Tourist@123` |
| Admin | `admin@smarttourism.com` | `Admin@123` |

The 14 other sample tourists (e.g. `priya.iyer@example.com`) also use `Tourist@123`.

> **Prefer MySQL Workbench?** Run the files in `database/` in this order: `schema.sql`, `indexes.sql`,
> `triggers.sql`, `procedures.sql`, `views.sql`, `sample_data.sql` (and optionally `security.sql`).
> `init_db.py` does exactly this for you.

### Run the tests

```bash
cd backend
python -m pytest -v                                    # 16 API + database integration tests (uses a separate smart_tourism_test DB)
python ../database/scripts/concurrency_test.py         # 8 tourists race for the last room -> exactly 1 succeeds
python ../database/scripts/index_benchmark.py          # before/after-index timings -> docs/indexing_report.md
```

API testing with Postman: import `postman/Smart_Tourism.postman_collection.json`, run **Login as tourist**,
then use the Collection Runner (45 requests, tokens and ids are passed along automatically).

---

## Architecture

```
 Browser (Layer 1)            Flask API (Layer 2)                 MySQL 8 (Layer 3)
 ─────────────────            ───────────────────                 ─────────────────
 frontend/*.html   ─ JSON ─▶  routes/      (REST endpoints)  ─▶   22 tables, 3NF
 js/api.js (fetch + JWT)      services/    (recommendation,      7 views
 js/ui.js  (components)                     agency matching,     9 procedures/functions
 Bootstrap 5, Chart.js                      cost, analytics)     15 triggers
                              utils/       (auth, validation,    19 indexes
                                            error mapping)       roles & privileges
                              models/      (SQLAlchemy engine,
                                            entity metadata)
```

Flask serves both the API (`/api/...`) and the frontend, so there is nothing else to configure.
Critical operations (booking, cancelling, paying, creating trips, adding itinerary items) run **inside MySQL
stored procedures** in transactions with row locks; the API calls them and turns their `SIGNAL` messages into
friendly errors.

## Project structure

```
smart-tourism-management/
├── frontend/                     Member 1 - Frontend
│   ├── index.html … reviews.html 20 tourist pages
│   ├── admin/                    7 admin pages (dashboard, generic CRUD, bookings, payments, reviews, audit, SQL views)
│   ├── css/style.css             design system on top of Bootstrap 5
│   ├── js/api.js, js/ui.js       API client + reusable components
│   ├── js/pages/, js/admin/      one script per page
│   └── vendor/                   Bootstrap, Bootstrap Icons, Chart.js, fonts (works offline)
├── backend/                      Member 2 - Backend
│   ├── app.py, config.py, init_db.py
│   ├── routes/                   auth, explore, trips, recommendations, bookings, reviews, admin
│   ├── services/                 recommendation, agency_matcher, trip_service, analytics
│   ├── models/                   db access layer, admin entity definitions
│   ├── utils/                    JWT auth & roles, validators, error handling
│   └── tests/                    pytest suite
├── database/                     Member 3 - Database
│   ├── schema.sql  indexes.sql  triggers.sql  procedures.sql  views.sql
│   ├── sample_data.sql           generated by scripts/generate_sample_data.py
│   ├── test_queries.sql          joins, subqueries, aggregates, set operations, window functions
│   ├── transactions_demo.sql     ACID, COMMIT/ROLLBACK, SAVEPOINT
│   ├── concurrency_demo.sql      two-session "last room" demo
│   ├── indexing_performance.sql  EXPLAIN before/after
│   ├── security.sql              roles and least-privilege users
│   ├── backup/                   backup / restore scripts
│   └── scripts/                  data generator, concurrency test, index benchmark, ER generator
├── docs/                         design, API, algorithms, reports, ER diagram, screenshots
└── postman/                      Postman collection
```

## Documentation

| Document | Contents |
|---|---|
| [docs/database_design.md](docs/database_design.md) | Entities, relationships & cardinalities, relational schema, keys, constraints, **normalisation to 3NF**, advanced DBMS map |
| [docs/ER_diagram.png](docs/ER_diagram.png) | ER diagram generated from the live schema (`.svg` and `.dot` too) |
| [docs/API_documentation.md](docs/API_documentation.md) | All 60 endpoints with request/response examples |
| [docs/algorithms.md](docs/algorithms.md) | Age groups, destination/attraction scoring, itinerary, **agency matching rules & tie-breaks** |
| [docs/indexing_report.md](docs/indexing_report.md) | Query plans and timings before/after indexing |
| [docs/feature_checklist.md](docs/feature_checklist.md) | All 52 required features → where they are implemented |
| [docs/team_guide.md](docs/team_guide.md) | Who owns what, Git branches, viva demo script |
| [docs/project_report.pdf](docs/project_report.pdf) | Printable project report |

## Highlights for the viva

- **No double booking:** `BookHotel()` locks the room row with `SELECT … FOR UPDATE`, and the CHECK
  `available_rooms >= 0` is a second safety net. `concurrency_test.py` proves it with 8 parallel threads.
- **Triggers do the bookkeeping:** room/ticket availability, average ratings (hidden reviews excluded), and an
  audit trail the application account cannot modify.
- **Explainable recommendations:** every score shows its weights, factor values and reasons; agencies are
  filtered by hard eligibility rules first, so the highest-rated agency does not automatically win.
- **Security:** PBKDF2 password hashing, JWT with role checks, parameterised SQL, whitelisted sort/entity
  names, credentials in `.env`, least-privilege MySQL accounts, no card data stored.
- **Indexing:** 95–280× faster lookups on 200k-row tables (see the report).

## Troubleshooting

| Problem | Fix |
|---|---|
| `Could not connect to MySQL` | MySQL service not running, or wrong password in `backend/.env` |
| `Access denied ... log_bin_trust_function_creators` | run `init_db.py` with the MySQL root account (it sets this for you), or run `SET GLOBAL log_bin_trust_function_creators = 1;` |
| `INTERSECT`/`EXCEPT` error in `test_queries.sql` | needs MySQL 8.0.31+; the file also contains the equivalent query for older versions |
| Page shows "Cannot reach the server" | start the backend (`python app.py`) and open `http://localhost:5000`, not the file directly |
| Want fresh demo data | `python init_db.py` recreates everything (dates are relative to today, so events stay upcoming) |

## License

MIT - see [LICENSE](LICENSE).
