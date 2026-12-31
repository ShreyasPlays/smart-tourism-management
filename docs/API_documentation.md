# REST API Documentation

Base URL: `http://localhost:5000/api` · all bodies are JSON · **67 endpoints**.

Every API response includes `Cache-Control: no-store, max-age=0` so tabs always receive fresh database state.

**Authentication.** `POST /auth/login` returns a JWT. Send it on protected calls as
`Authorization: Bearer <token>`. 🔒 = tourist login required, 🛡️ = admin role required.

**Errors.** Every error has the same shape:

```json
{ "error": "Human readable message", "details": { "field": "what is wrong" } }
```

| Status | Meaning |
|---|---|
| 400 | Business rule failed (e.g. *"Sorry, not enough rooms of this type are available"*, raised by a stored procedure with `SIGNAL SQLSTATE '45000'`) |
| 401 / 403 | Not logged in / not allowed (role-based access) |
| 404 | Record not found (or not yours) |
| 409 | Duplicate (unique key) or record still referenced (foreign key) |
| 422 | Validation failed; `details` lists each invalid field |

**List endpoints** return `{ items, page, per_page, total, pages }` and accept `?page=&per_page=&sort=`.
A Postman collection with every request is in [`postman/Smart_Tourism.postman_collection.json`](../postman/Smart_Tourism.postman_collection.json).

---

## 1. Authentication & profile

| Method | Endpoint | Description |
|---|---|---|
| POST | `/auth/register` | Create a tourist account; returns `token` + `user` |
| POST | `/auth/login` | Log in; returns `token` + `user` (incl. `age`, `age_group`, `interests`) |
| POST | `/auth/logout` 🔒 | Logout (client discards the stateless JWT) |
| GET | `/auth/me` 🔒 | Current profile |
| PUT | `/auth/profile` 🔒 | Update name, date of birth, phone, gender, city, `interests: [category_id]` |
| PUT | `/auth/password` 🔒 | `{current_password, new_password}` |

```json
POST /api/auth/register
{ "full_name": "Riya Shah", "email": "riya@example.com", "password": "Travel123",
  "date_of_birth": "2001-04-12", "gender": "Female", "city": "Pune", "interests": [2, 7] }
```
Password rule: 8+ characters with letters and digits. Stored as a salted PBKDF2-SHA256 hash.

## 2. Exploration (public)

| Method | Endpoint | Filters (query string) | Sort values |
|---|---|---|---|
| GET | `/home` | – | featured destinations, popular attractions, upcoming events, stats |
| GET | `/categories` | – | |
| GET | `/states` | – | |
| GET | `/destinations` | `q, state, city, category, max_budget, min_rating` | `popularity, rating, price, price_desc, name` |
| GET | `/destinations/{id}` | – | includes attractions, hotels, restaurants, events, agencies |
| GET | `/destinations/{id}/online/{agencies\|reviews}` | – | optional live Google Maps/Places lookup (uses `GOOGLE_PLACES_API_KEY` when set) |
| GET | `/agencies/{id}` | – | live agency details (rating, experience, trips planned, specialties, coverage, availability) + curated sample `trust_profile` & Google Maps link |
| GET | `/attractions` | `q, destination_id, category, max_fee, min_rating, free=1` | `popularity, rating, price, name` |
| GET | `/attractions/{id}` | – | |
| GET | `/hotels` | `q, destination_id, city, stars, min_rating, max_price, available=1` | `rating, price, price_desc, stars, name` |
| GET | `/hotels/{id}` | – | includes `rooms` from view `Hotel_Availability` |
| GET | `/hotels/{id}/availability` | `check_in, check_out, rooms` | price quote + `can_book` per room type |
| GET | `/restaurants` | `q, destination_id, cuisine, price_range, veg=1, max_cost, min_rating` | `rating, price, price_desc, name` |
| GET | `/restaurants/{id}` | – | |
| GET | `/events` | `q, destination_id, category, from, to, upcoming=1, free=1` | `date, price, name` |
| GET | `/events/{id}` | – | |
| GET | `/health` | – | DB connectivity check |

## 3. Trips & itineraries 🔒

| Method | Endpoint | Description |
|---|---|---|
| GET | `/trips` | My trips (view `Tourist_Trip_Summary`: duration, planned items, costs) |
| POST | `/trips` | Create trip → `CALL CreateTrip()` makes one itinerary row per day. Optional `items` and `agency_id` |
| GET | `/trips/{id}` | Trip + day-wise itinerary + **estimated cost breakdown** + linked bookings |
| PUT | `/trips/{id}` | Edit title, dates (days are added/removed safely), budget, travellers, status |
| DELETE | `/trips/{id}` | Delete (refused while confirmed bookings exist) |
| GET | `/trips/{id}/agencies` | Best-available-agency ranking for this trip |
| POST | `/trips/{id}/agency` | `{agency_id}` – reserves one agency slot (row-locked) |
| DELETE | `/trips/{id}/agency` | Release the agency slot |
| POST | `/itineraries` | Add item → `CALL AddItineraryItem()` |
| PUT | `/itineraries/{itinerary_id}` | Rename a day / add notes |
| DELETE | `/itineraries/items/{item_id}` | Remove an item |

```json
POST /api/trips
{ "destination_id": 2, "title": "Jaipur weekend", "start_date": "2026-12-20",
  "end_date": "2026-12-22", "budget": 40000, "travelers": 2 }

POST /api/itineraries
{ "trip_id": 31, "day": 1, "item_type": "ATTRACTION", "ref_id": 6, "start_time": "09:00" }
// item_type: ATTRACTION | EVENT | RESTAURANT | CUSTOM (custom_title, estimated_cost)
```
The procedure rejects items from another destination, events not held on that day, and the same attraction twice.

## 4. Smart recommendations

`GET /recommendations/model` (public) – returns metadata for the 4 live `scikit-learn` Linear Regression models (`algorithm`, `dataset_type: "synthetic"`, `disclaimer`, `total_samples`, `model_file`, `snapshot_db`, and per-task `r2`, `cv_r2_mean`, `mae`, `rmse`, `raw_coefficients`, `learned_weights`).

`POST /recommendations` 🔒

```json
{ "budget": 60000, "start_date": "2027-02-01", "days": 4, "travelers": 2,
  "interests": [2, 7], "state": null, "destination_id": null }
```

Response (abridged):

```json
{
  "tourist": { "name": "Aarav Sharma", "age": 28, "age_group": "Adult", "interests": ["Culture", "Heritage"] },
  "weights": { "interest": 0.2942, "rating": 0.2417, "budget": 0.2076, "popularity": 0.148, "age": 0.1085 },
  "model_info": { "algorithm": "LinearRegression(positive=True) — scikit-learn", "dataset_type": "synthetic", "total_samples": 9600 },
  "destinations": [ { "rank": 1, "name": "Jaipur - The Pink City", "score_pct": 92.8,
      "breakdown": { "interest": { "score": 1.0, "weight": 0.2942, "reason": "Matches 2 of your 2 interests (Culture, Heritage)" }, "...": {} },
      "estimated_cost": { "stay": 13800, "food_and_local": 17600, "sightseeing": 4600, "total": 29100 } } ],
  "recommended_destination": { "...": "same shape as above" },
  "recommended_attractions": [ { "name": "Hawa Mahal", "score_pct": 95.5, "reasons": ["..."] } ],
  "suggested_itinerary": [ { "day": 1, "date": "2027-02-01", "items": [ { "start_time": "09:00", "name": "Hawa Mahal" } ] } ],
  "recommended_hotel": { "name": "Jaipur Grand Palace", "stay_cost": 13800, "score_pct": 93.1 },
  "agency": { "best": { "name": "Royal Rajasthan Tours", "score_pct": 97.5, "breakdown": {} },
              "ranking": [], "ineligible": [], "summary": "..." },
  "estimated_budget": { "core_total": 42000, "agency_cost": 16000, "total": 58000, "budget": 60000, "within_budget": true }
}
```

`POST /recommendations/agencies` 🔒 – agency matching only: `{destination_id, start_date, end_date, travelers, budget, interests}`.
The algorithms and LR calibration metrics are explained in [algorithms.md](algorithms.md).

## 4.1 Hybrid AI Chatbot

| Method | Endpoint | Description |
|---|---|---|
| GET | `/chat/status?context=user\|admin` | Active ML classifier, RAG chunk count, optional LLM provider, and context label (`Tourist Guide` / `Admin Assistant`) |
| POST | `/chat` | `{message, history?, context?: "user"\|"admin"}` – returns formatted Markdown `reply`, `intent`, `confidence`, `mode`, `context`, `sources`, and quick-navigation `links`. Live admin KPI/payment/booking/review/audit SQL facts are returned only when authenticated as `ADMIN`. |

## 5. Bookings & payments 🔒

| Method | Endpoint | Description |
|---|---|---|
| POST | `/bookings/hotel` | `{room_id, check_in, check_out, rooms, guests, trip_id?}` → `CALL BookHotel()`; returns `booking_id, payment_id, amount` |
| POST | `/bookings/event` | `{event_id, tickets, trip_id?}` → `CALL BookEvent()` |
| POST | `/bookings/cancel` | `{booking_type: HOTEL\|EVENT, booking_id}` → `CALL CancelBooking()`; returns `refund` |
| GET | `/bookings` | History (view `All_Bookings`), `?type=&status=`, plus summary totals |
| GET | `/bookings/{HOTEL\|EVENT}/{id}` | Booking details + payment attempts |
| POST | `/payments` | `{payment_id, method: UPI\|CARD\|NETBANKING\|WALLET, simulate_failure?}` → `CALL MakePayment()` |
| GET | `/payments` | My payments |
| GET | `/payments/{id}` | Payment + every attempt (`payment_transaction`) |

Payments are **simulated**: no card number / CVV is accepted or stored. Status flow:
`PENDING → SUCCESSFUL` (or `FAILED → retry`), `SUCCESSFUL → REFUNDED` on cancellation, `PENDING → CANCELLED`.

## 6. Reviews

| Method | Endpoint | Description |
|---|---|---|
| GET | `/reviews?target_type=HOTEL&target_id=5` | Visible reviews + average + 5→1 distribution |
| GET | `/reviews/mine` 🔒 | My reviews |
| POST | `/reviews` 🔒 | `{target_type: DESTINATION\|ATTRACTION\|HOTEL\|RESTAURANT, target_id, rating 1-5, title?, comment?}` |
| PUT | `/reviews/{id}` 🔒 | Edit my review |
| DELETE | `/reviews/{id}` 🔒 | Delete my review |

One review per tourist per item (unique keys → 409). Average ratings are recomputed by triggers.

## 7. Administration 🛡️

| Method | Endpoint | Description |
|---|---|---|
| GET | `/admin/analytics` | KPIs, monthly trends, revenue by destination, popular destinations, top hotels/attractions, spending by age group, payment methods, booking status, interests, agency ranking |
| GET | `/admin/meta` | Entity definitions used to build admin forms |
| GET | `/admin/options/{entity}` | `[{id, label}]` for dropdowns |
| GET / POST | `/admin/{entity}` | List (`q`, parent filter, pagination) / create |
| PUT / DELETE | `/admin/{entity}/{id}` | Update / delete (`agency_services` uses `agencyId-destinationId`) |
| GET | `/admin/bookings` | All bookings: `?type=&status=&payment=&q=` |
| POST | `/admin/bookings/{HOTEL\|EVENT}/{id}/{cancel\|complete}` | Cancel with refund / mark completed (releases rooms) |
| GET | `/admin/payments` | All payments + totals by status |
| GET | `/admin/reviews` | Review monitoring: `?status=&rating=&q=` |
| PUT | `/admin/reviews/{id}` | `{status: VISIBLE\|HIDDEN}` (hidden reviews leave the averages) |
| DELETE | `/admin/reviews/{id}` | Delete review |
| GET | `/admin/audit` | Trigger-written audit log, `?table=` |
| GET | `/admin/views/{view}` | Rows of a SQL view |

`{entity}` ∈ `users, categories, destinations, attractions, hotels, rooms, restaurants, events, agencies, agency_services, agency_availability`.
