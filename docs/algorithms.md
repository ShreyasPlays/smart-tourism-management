# Recommendation & Matching Algorithms

Every recommendation remains **100% explainable**: each factor is normalized to `0..1`, multiplied by a weight,
and returned with a plain-English reason so tourists and examiners can inspect *why* a place, hotel, or agency
was picked.

The weights are **learned via `scikit-learn` `LinearRegression(positive=True)`** trained on clearly labeled
**synthetic (simulated) preference datasets** stored under `backend/data/synthetic/` (**2,400 rows per task,
9,600 total**, marked `is_synthetic=true`). This keeps the weights data-calibrated and reproducible while
honestly serving as a proof-of-concept until real user feedback logs are collected.

**Key files:**
- Dataset generator: `backend/data/generate_synthetic_data.py` → `backend/data/synthetic/*.csv`
- Model trainer: `backend/model/train_recommender.py` → `backend/model/recommender_model.joblib`, `backend/model/recommender_metrics.json`
- Runtime loader: `backend/model/model_loader.py` (cached, auto-reloads on retrain, safe fallback defaults)
- Scoring services: `backend/services/recommendation.py`, `backend/services/agency_matcher.py`
- Live metrics endpoint: `GET /api/recommendations/model`

---

## 1. Linear Regression Weight Calibration Summary

Using an **80/20 train/test split** (`random_state=42`) and **5-fold cross-validation**, each model fits positive
ordinary least squares (`LinearRegression(positive=True)`) and normalizes coefficients so weights sum to `1.0000`:

| Recommender Task | Samples | Test R² | 5-Fold CV R² | MAE | RMSE | Intercept |
|---|---:|---:|---:|---:|---:|---:|
| **Destinations** | 2,400 | `0.8038` | `0.8000 ± 0.0142` | `0.0398` | `0.0503` | `-0.00372` |
| **Travel Agencies** | 2,400 | `0.7974` | `0.7924 ± 0.0131` | `0.0392` | `0.0485` | `0.00593` |
| **Hotels** | 2,400 | `0.7285` | `0.7608 ± 0.0198` | `0.0449` | `0.0549` | `0.00706` |
| **Attractions** | 2,400 | `0.8546` | `0.8480 ± 0.0093` | `0.0396` | `0.0493` | `0.00075` |

---

## 2. Age-group classification

Age is **derived** from `users.date_of_birth` (never stored, keeping the schema in 3NF):
`age = years between date_of_birth and today` (birthday-aware).

| Age | Group |
|---|---|
| < 13 | Child |
| 13 – 17 | Teen |
| 18 – 25 | Young Adult |
| 26 – 40 | Adult |
| 41 – 59 | Middle-aged |
| 60 + | Senior |

The same mapping lives in SQL (`fn_age_group(dob)`) and Python (`age_group()`). An **age-affinity table**
(`AGE_AFFINITY`) scores category suitability per group (e.g., Adventure = `1.0` for Teens, `0.2` for Seniors;
Spiritual = `1.0` for Seniors).

---

## 3. Destination recommendation

| Factor | Learned Weight | Old Baseline | Score (0..1) |
|---|---:|---:|---|
| Interest match | **0.2942** | 0.30 | `0.7 × (matched interests / selected interests) + 0.3 × (main category matched)` |
| Rating | **0.2417** | 0.25 | `avg_rating / 5` (neutral `0.6` when there are no reviews) |
| Budget compatibility | **0.2076** | 0.20 | `1` if estimated cost ≤ budget, else `max(0, 1 − overspend / budget)` |
| Popularity | **0.1480** | 0.15 | `popularity_score / 100` |
| Age suitability | **0.1085** | 0.10 | `0.5 × affinity(main theme) + 0.5 × mean affinity(all tags)` |

**Quick baseline cost estimate** = stay (cheapest room × nights × ⌈travellers/2⌉ rooms) + food & local travel
(`avg_daily_cost × days × travellers`) + sightseeing (average entry fee × min(attractions, 2/day) × travellers).  
*(The detailed budget card on the results page then substitutes the LR-selected hotel and planned itinerary items.)*

**Tie-break:** score ↓, rating ↓, popularity ↓, estimated cost ↑. Top 5 destinations are returned.

---

## 4. Attraction recommendation

| Factor | Learned Weight | Old Baseline | Score (0..1) |
|---|---:|---:|---|
| Interest match | **0.4109** | 0.40 | `1` if category is a selected interest, else `0.5 × age affinity` |
| Rating | **0.2465** | 0.25 | `avg_rating / 5` |
| Popularity | **0.1920** | 0.20 | `popularity_score / 100` |
| Budget fit | **0.1506** | 0.15 | `1` if fee ≤ 30% of per-person daily budget, decaying linearly after |

---

## 5. Hotel recommendation

Hotels with available rooms (`available_rooms > 0`) are scored directly using the LR-learned hotel weights
(replacing the previous filter-and-sort approach), returning `score` and `score_pct`:

| Factor | Learned Weight | Baseline | Score (0..1) |
|---|---:|---:|---|
| Guest rating | **0.3474** | 0.36 | `avg_rating / 5` (default `3.5 / 5`) |
| Budget fit | **0.2957** | 0.28 | `1.0` if stay cost ≤ 40% of trip budget, else linear decay |
| Star rating | **0.2094** | 0.22 | `star_rating / 5` |
| Room availability | **0.1475** | 0.14 | `min(rooms_free, 10) / 10` |

**Tie-break:** score ↓, guest rating ↓, stay cost ↑.

---

## 6. Best available travel agency

**Step 1 – hard eligibility rules** (excluded agencies list their reasons):
- **E1** is inactive (`travel_agency.is_active = FALSE`)
- **E2** does not cover the destination (no row in `agency_service`)
- **E3** has no `agency_availability` window covering *all* trip dates with `slots_available ≥ 1`

**Step 2 – LR-weighted score** of each eligible agency:

| Factor | Learned Weight | Old Baseline | Score (0..1) |
|---|---:|---:|---|
| Price compatibility | **0.2897** | 0.30 | `share = agency cost / budget`; ≤ 30% → `1.0`, ≥ 70% → `0.0`, linear between |
| Rating | **0.2546** | 0.25 | `rating / 5` |
| Itinerary compatibility | **0.2440** | 0.25 | `0.6 × duration fit + 0.4 × theme overlap` (`agency_specialty`) |
| Availability | **0.1065** | 0.10 | `min(free slots, 5) / 5` |
| Experience | **0.1052** | 0.10 | `min(years_experience, 20) / 20` |

**Step 3 – tie-breaking:** lower total cost → higher rating → lower `agency_id`.  
Clicking any agency in the UI opens a **trust-profile modal** (`GET /api/agencies/{id}`) combining live DB metrics
with clearly labeled sample partner details and a Google Maps search link.

**Reserving the agency:** `POST /api/trips/{id}/agency` re-checks eligibility and decrements `slots_available`
inside a transaction with `SELECT … FOR UPDATE` so concurrent trips cannot claim the last slot.

---

## 7. Suggested itinerary (greedy, balanced)

1. Events running during the trip dates are placed on their respective day.
2. Top-scored attractions are distributed evenly (`⌈attractions / days⌉` per day), capped at **8 sightseeing hours/day**, starting `09:00`, respecting opening hours, with 30-minute travel gaps.
3. One affordable, well-rated restaurant (~25% of daily per-person budget) is added for dinner each day.
4. Any empty day receives a *leisure* slot.

## 8. Trip cost estimate (trip page)

`itinerary items × travellers` + accommodation (actual linked hotel bookings, otherwise cheapest-room estimate)
+ `avg_daily_cost × days × travellers` + travel agency cost (if selected), compared against trip budget.

## 9. Hybrid AI Chatbot Pipeline

- **Intent classification:** `TF-IDF (word + char n-grams) + LogisticRegression` trained by `backend/model/train_chatbot.py`.
- **Context awareness:** URL-based routing switches between **`user`** (*Tourist Guide*) and **`admin`** (*Admin Console Assistant*), using word-boundary topic detection and `ADMIN`-guarded live MySQL queries.
- **RAG retrieval:** TF-IDF cosine similarity over chunked project documentation (`README.md`, `SETUP_GUIDE.md`, `docs/*.md`).
- **Response synthesis:** optional Gemini, local Ollama, or OpenAI-compatible LLM when configured in `.env`; otherwise structured offline Markdown replies formatted with Indian rupee grouping (`format_inr()`).
