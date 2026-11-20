# Recommendation & Matching Algorithms

No machine-learning model is used. Every result comes from an **explainable weighted score**:
each factor is normalised to `0..1`, multiplied by a published weight, and returned with a plain-English
reason, so the tourist (and the examiner) can see exactly why something was picked.
Code: `backend/services/recommendation.py` and `backend/services/agency_matcher.py`.

## 1. Age-group classification

Age is **derived** from `users.date_of_birth` (never stored, so it never goes stale):
`age = years between date_of_birth and today` (birthday-aware).

| Age | Group |
|---|---|
| < 13 | Child |
| 13 – 17 | Teen |
| 18 – 25 | Young Adult |
| 26 – 40 | Adult |
| 41 – 59 | Middle-aged |
| 60 + | Senior |

The same rule exists in SQL as the stored function `fn_age_group(dob)` (used by views and analytics) and in Python (`age_group()`), so both layers agree.

An **age-affinity table** (`AGE_AFFINITY`) rates how well each category suits each group, e.g. Adventure = 1.0 for Teens, 0.2 for Seniors; Spiritual = 1.0 for Seniors.

## 2. Destination recommendation

| Factor | Weight | Score (0..1) |
|---|---:|---|
| Interest match | **0.30** | `0.7 × (matched interests / selected interests) + 0.3 × (destination's main theme is an interest)`. A destination's tags = its main category + the categories of its attractions. |
| Rating | **0.25** | `avg_rating / 5` (neutral 0.6 when there are no reviews) |
| Budget compatibility | **0.20** | `1` if estimated cost ≤ budget, else `max(0, 1 − overspend / budget)` |
| Popularity | **0.15** | `popularity_score / 100` |
| Age suitability | **0.10** | `0.5 × affinity(main theme) + 0.5 × mean affinity(all tags)` |

**Estimated cost** = stay (cheapest room × nights × ⌈travellers/2⌉ rooms) + food & local travel (`avg_daily_cost × days × travellers`) + sightseeing (average entry fee × min(attractions, 2/day) × travellers).

**Ranking / tie-break:** score ↓, rating ↓, popularity ↓, estimated cost ↑. The top 5 are returned.

## 3. Attraction recommendation

| Factor | Weight | Score |
|---|---:|---|
| Interest match | 0.40 | `1` if the category is a selected interest, else `0.5 × age affinity` |
| Rating | 0.25 | `avg_rating / 5` |
| Popularity | 0.20 | `popularity_score / 100` |
| Budget fit | 0.15 | `1` if fee ≤ 30 % of the per-person daily budget, decreasing linearly after that |

## 4. Suggested itinerary (greedy, balanced)

1. Events held at the destination during the trip are placed on their own day.
2. Attractions, best score first, are spread evenly (`⌈attractions / days⌉` per day) with at most **8 sightseeing hours a day**, starting 09:00, respecting opening times and adding 30 minutes of travel between stops.
3. A well-rated restaurant that fits ~25 % of the daily budget per person is suggested for dinner each day.
4. Days left empty get a *leisure* slot.

The recommended hotel is the best-rated one whose stay keeps within ~40 % of the budget.

## 5. Best available travel agency

**Step 1 – eligibility (hard rules).** An agency is excluded, with the reason shown, if it:

- **E1** is inactive (`travel_agency.is_active = FALSE`)
- **E2** does not cover the destination (no row in `agency_service`)
- **E3** has no `agency_availability` window covering *all* trip dates with `slots_available ≥ 1`

**Step 2 – weighted score** of each eligible agency:

| Factor | Weight | Score |
|---|---:|---|
| Price compatibility | **0.30** | share = agency cost / trip budget, where agency cost = `price_per_day × days × travellers`. share ≤ 30 % → 1.0; ≥ 70 % → 0.0; linear in between |
| Rating | **0.25** | `rating / 5` |
| Itinerary compatibility | **0.25** | `0.6 × duration fit + 0.4 × theme overlap`. Duration fit = 1 if trip days ∈ [min_days, max_days], else decreases with the gap. Theme overlap = share of the trip's themes (tourist interests + destination theme) the agency specialises in (`agency_specialty`) |
| Availability | **0.10** | `min(free slots, 5) / 5` |
| Experience | **0.10** | `min(years_experience, 20) / 20` |

**Step 3 – tie-breaking** (when scores are equal to 4 decimals): lower total cost → higher rating → lower `agency_id`.

**Why the highest-rated agency does not automatically win:** in the sample data, *Closed Travels Ltd* has the best rating (4.9) but is inactive (rule E1), so it is excluded. For a 4-day Jaipur trip on ₹60,000, *Incredible India Holidays* (4.8★) costs ₹28,000 (47 % of budget → price score 0.58), while *Royal Rajasthan Tours* (4.5★) costs ₹16,000 (27 % → 1.0) and specialises in Heritage/Culture, so it wins 97.5 % vs 86.5 %. The summary sentence returned by the API states this explicitly.

**Reserving the agency.** `POST /api/trips/{id}/agency` re-checks eligibility and decrements `slots_available` inside a transaction with `SELECT … FOR UPDATE`, so two trips cannot take an agency's last slot at once.

## 6. Trip cost estimate (trip page)

`itinerary items × travellers` + accommodation (actual linked hotel bookings, otherwise an estimate) + `avg_daily_cost × days × travellers` + agency cost (if chosen), compared with the trip budget.
