# Team Guide

## Ownership (as per the work-distribution document)

| Member | Role | Owns | Key files to know for the viva |
|---|---|---|---|
| **Member 1** | Frontend Lead | Tourist portal, admin dashboard, reusable UI components, API integration, responsiveness | `frontend/js/api.js` (API client + JWT), `frontend/js/ui.js` (components, `ListPage`, review widget, add-to-trip dialog), `pages/recommendations.js`, `pages/trip.js`, `admin/dashboard.js` (Chart.js), `admin/manage.js` (generic CRUD) |
| **Member 2** | Backend Lead | Flask app, REST APIs, auth & roles, validation, recommendation + agency matching, booking/payment workflows, analytics, tests, Postman | `backend/app.py`, `routes/*.py`, `services/recommendation.py`, `services/agency_matcher.py`, `utils/auth.py`, `utils/errors.py`, `tests/test_api.py`, `postman/` |
| **Member 3** | Database Lead | ER model, schema, 3NF, sample data, SQL queries, views, procedures, triggers, ACID, concurrency, indexing, security, backup | everything in `database/`, `docs/database_design.md`, `docs/indexing_report.md`, `docs/ER_diagram.png` |

The shared contracts that keep the three layers consistent:

- **Database ↔ backend:** table/column names in `database/schema.sql`; procedure signatures in `database/procedures.sql`.
- **Backend ↔ frontend:** endpoint list and JSON shapes in `docs/API_documentation.md`.
- **Admin forms:** `backend/models/entities.py` lists the editable columns per table; the admin UI builds itself from it.

## Git workflow

| Branch | Owner / purpose |
|---|---|
| `main` | Stable, integrated project (protected - merge through pull requests) |
| `frontend` | Member 1 |
| `backend` | Member 2 |
| `database` | Member 3 |

```bash
git clone https://github.com/ShreyasPlays/smart-tourism-management.git
git checkout frontend            # or backend / database
git pull origin main             # start from the latest integrated code
# ...work, commit...
git push origin frontend
# open a Pull Request frontend -> main on GitHub, ask a teammate to review
```

Rules: never commit `backend/.env`; if you change a table or column, update `schema.sql`, the affected
procedure/view, `entities.py` and the API docs in the **same** pull request; run `python -m pytest` before pushing.

## Suggested viva demo (10 minutes)

1. **Home → Destinations** - search "Rajasthan", filter by budget/rating, sort, paginate. *(M1)*
2. **Log in as tourist → Plan for me** - budget ₹60,000, 4 days, 2 people, interests Heritage + Culture.
   Show the age group, the score breakdown, why *Royal Rajasthan Tours* beats the higher-rated
   *Incredible India Holidays*, and the excluded inactive agency. **Save as my trip.** *(M2)*
3. **Trip page** - add a custom stop, remove one, watch the cost estimate update; open "Why this score?". *(M1/M2)*
4. **Book a hotel** from the trip → payment page: tick *Simulate a failed payment*, pay (FAILED), pay again by card
   (SUCCESSFUL) - both attempts are listed. Cancel it from *My bookings* → refunded. *(M2/M3)*
5. **Concurrency:** in a terminal run `python ../database/scripts/concurrency_test.py` → 1 booking, 7 refused.
   Optionally repeat with two MySQL Workbench tabs using `database/concurrency_demo.sql`. *(M3)*
6. **Log in as admin** - analytics dashboard (every chart is SQL), *SQL views* page, *Audit log* (rows written by
   triggers for the booking/payment/cancellation you just did), hide a review and show the average change. *(M1/M3)*
7. **Workbench** - run blocks from `test_queries.sql`, `transactions_demo.sql` (ROLLBACK restores the room count),
   and `indexing_performance.sql` (EXPLAIN `ALL` → `ref`). Show `docs/indexing_report.md`. *(M3)*
8. **Security** - `SHOW GRANTS FOR 'st_app'@'localhost' USING 'st_role_app';`, try `DROP TABLE` as `st_app` (denied). *(M3)*

## Likely viva questions (short answers)

- *Why not store age?* It changes every year → update anomaly; derived with `fn_age_group()` (3NF).
- *Why store `total_amount` on the booking?* It is the price agreed at booking time - a historical fact, not a dependency on today's price.
- *How do you stop double booking?* Pessimistic row lock (`FOR UPDATE`) inside a transaction + CHECK constraint; the alternative optimistic approach (`UPDATE … WHERE available_rooms >= 1`, check `ROW_COUNT()`) is shown in `concurrency_demo.sql`.
- *Which isolation level?* InnoDB default REPEATABLE READ; locking reads (`FOR UPDATE`) always read the latest committed row.
- *Why triggers for ratings instead of computing AVG each time?* Listings read ratings constantly; triggers keep a cached value consistent on every insert/update/delete of a review.
- *Is the recommendation ML?* No - a transparent weighted score with documented weights, eligibility rules and tie-breaks (`docs/algorithms.md`).
- *How are passwords stored?* PBKDF2-SHA256 with a random salt (werkzeug); the API never returns hashes.
