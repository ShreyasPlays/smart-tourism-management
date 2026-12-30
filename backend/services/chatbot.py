"""
Hybrid ML + RAG + Optional LLM chatbot service.

Architecture:
1. ML Intent Classifier (scikit-learn TF-IDF + LogisticRegression) predicts the
   user's intent and confidence score.
2. Entity Extractor parses budget, trip duration, travelers, categories, and
   destination names from free text.
3. Live DB Tooling queries MySQL (recommendations, destinations, agencies)
   using the existing service layer, degrading gracefully if DB is offline.
4. RAG Retriever ranks project documentation chunks (README, SETUP_GUIDE,
   docs/*.md) by TF-IDF cosine similarity.
5. Hybrid Synthesizer uses Gemini, Ollama, or an OpenAI-compatible LLM when
   configured in `.env`, or produces a grounded answer directly from the ML
   intent, live DB facts, and retrieved doc snippets.
"""
import json
import os
import re
from datetime import date, timedelta
from urllib.error import URLError
from urllib.request import Request, urlopen

import joblib
from sklearn.metrics.pairwise import cosine_similarity

from config import Config
from model.train_chatbot import MODEL_PATH, RAG_PATH, build_rag_index, train_intent_model
from models.db import fetch_all
from services import recommendation as rec
from services.agency_matcher import match_agencies
from utils.formatters import format_inr

CATEGORIES = [
    "Beach", "Heritage", "Adventure", "Nature", "Spiritual",
    "Wildlife", "Culture", "Food", "Nightlife", "Shopping", "Wellness",
]

_intent_bundle = None
_intent_mtime = None
_rag_bundle = None


def _get_intent_bundle():
    global _intent_bundle, _intent_mtime
    if os.path.exists(MODEL_PATH):
        mtime = os.path.getmtime(MODEL_PATH)
        if _intent_bundle is None or _intent_mtime != mtime:
            _intent_bundle = joblib.load(MODEL_PATH)
            _intent_mtime = mtime
    elif _intent_bundle is None:
        _intent_bundle = train_intent_model(save=True, evaluate=False)
    return _intent_bundle


def _get_rag_bundle():
    global _rag_bundle
    if _rag_bundle is None:
        if os.path.exists(RAG_PATH):
            _rag_bundle = joblib.load(RAG_PATH)
        else:
            _rag_bundle = build_rag_index(save=True)
    return _rag_bundle


def reload_models():
    """Force-reload cached ML and RAG bundles (useful after retraining)."""
    global _intent_bundle, _rag_bundle
    _intent_bundle = None
    _rag_bundle = None
    return status()


def active_llm_provider():
    if Config.GEMINI_API_KEY:
        return ("gemini", Config.GEMINI_MODEL)
    if Config.OLLAMA_MODEL:
        return ("ollama", Config.OLLAMA_MODEL)
    if Config.OPENAI_API_KEY:
        return ("openai", Config.OPENAI_MODEL)
    return (None, None)


def status(context="user"):
    intent_b = _get_intent_bundle()
    rag_b = _get_rag_bundle()
    provider, model_name = active_llm_provider()
    role_label = "Admin Assistant" if context == "admin" else "Tourist Guide"
    return {
        "context": context,
        "label": role_label,
        "ml_model": "TF-IDF + LogisticRegression (scikit-learn)",
        "intents": len(intent_b["intents"]),
        "rag_chunks": len(rag_b["chunks"]),
        "llm_provider": provider,
        "llm_model": model_name,
        "mode": f"hybrid-llm ({provider})" if provider else "ml-rag-offline",
    }


def classify_intent(message):
    bundle = _get_intent_bundle()
    pipeline = bundle["pipeline"]
    clean = (message or "").strip().lower()
    probs = pipeline.predict_proba([clean])[0]
    classes = pipeline.classes_
    best_idx = int(probs.argmax())
    return str(classes[best_idx]), float(probs[best_idx])


def retrieve_docs(query, top_k=3, min_score=0.07):
    bundle = _get_rag_bundle()
    matrix = bundle.get("matrix")
    if matrix is None or not bundle["chunks"]:
        return []
    q_vec = bundle["vectorizer"].transform([query])
    sims = cosine_similarity(q_vec, matrix).ravel()
    ranked_idx = sims.argsort()[::-1][:top_k]
    results = []
    for idx in ranked_idx:
        score = float(sims[idx])
        if score >= min_score:
            chunk = bundle["chunks"][int(idx)]
            results.append({
                "source": chunk["source"],
                "section": chunk["section"],
                "text": chunk["text"],
                "score": round(score, 3),
            })
    return results


def extract_entities(message, known_destinations=None):
    text = message or ""
    low = text.lower()

    # Budget: e.g. "50000", "50,000", "50k", "rs 35000", "₹40,000"
    budget = None
    m_k = re.search(r"(?:₹|rs\.?|inr|budget|under|below|within)?\s*(\d{1,3})\s*k\b", low)
    if m_k:
        budget = int(m_k.group(1)) * 1000
    else:
        m_num = re.search(r"(?:₹|rs\.?|inr|budget|under|below|within|of)\s*[:\-]?\s*([\d,]{4,9})", low)
        if not m_num:
            m_num = re.search(r"\b(\d{4,7})\b", low)
        if m_num:
            val = int(m_num.group(1).replace(",", ""))
            if 1000 <= val <= 10_000_000:
                budget = val

    # Days: e.g. "4 days", "5-day", "weekend"
    days = None
    m_days = re.search(r"\b(\d{1,2})\s*[-\s]?days?\b", low)
    if m_days:
        days = max(1, min(30, int(m_days.group(1))))
    elif "weekend" in low:
        days = 2

    # Travelers: e.g. "2 travelers", "4 people", "couple", "solo"
    travelers = None
    m_trav = re.search(r"\b(\d{1,2})\s*(?:travelers?|travellers?|people|persons?|adults?|guests?)\b", low)
    if m_trav:
        travelers = max(1, min(20, int(m_trav.group(1))))
    elif "couple" in low:
        travelers = 2
    elif "solo" in low:
        travelers = 1

    interests = [c for c in CATEGORIES if c.lower() in low]

    matched_dest = None
    if known_destinations:
        for d in known_destinations:
            if d["name"].lower() in low or (d.get("city") and d["city"].lower() in low):
                matched_dest = d
                break

    return {
        "budget": budget,
        "days": days,
        "travelers": travelers,
        "interests": interests,
        "destination": matched_dest,
    }


def _safe_destinations():
    try:
        return fetch_all(
            "SELECT destination_id, name, city, state, best_time_to_visit, avg_daily_cost, "
            "avg_rating, review_count, popularity_score, description "
            "FROM destination ORDER BY popularity_score DESC"
        )
    except Exception:
        return []


def _user_profile_context(user):
    if not user:
        return "Adult", []
    group = rec.age_group(user["date_of_birth"]) if user.get("date_of_birth") else "Adult"
    try:
        rows = fetch_all(
            "SELECT c.name FROM user_interest ui JOIN category c ON c.category_id = ui.category_id "
            "WHERE ui.user_id = :u",
            u=user["user_id"],
        )
        return group, [r["name"] for r in rows]
    except Exception:
        return group, []


def _query_live_context(intent, entities, user):
    """Fetch structured, clean human-readable facts from MySQL."""
    links = []
    facts = []

    if intent == "recommend_trip":
        budget = entities["budget"] or 40000
        days = entities["days"] or 4
        travelers = entities["travelers"] or 2
        group, saved_interests = _user_profile_context(user)
        interests = entities["interests"] or saved_interests
        try:
            ranked = rec.recommend_destinations(interests, group, budget, days, travelers, limit=3)
            if ranked:
                people_word = "person" if travelers == 1 else "people"
                facts.append(
                    f"Here are your top picks for a **{days} day trip** for **{travelers} {people_word}** with a **{_inr(budget)} budget**:"
                )
                for i, d in enumerate(ranked, start=1):
                    cost = d["estimated_cost"]["total"]
                    fit_note = "Fits budget" if d["within_budget"] else "Over budget"
                    facts.append(
                        f"**{i}. {d['name']}**\n"
                        f"{d['state']}  |  {d['category']}\n"
                        f"Match: **{round(d['score_pct'])}%**  |  Rating: **{d['avg_rating']:.1f} / 5**\n"
                        f"Estimated cost: **{_inr(cost)}**  |  {fit_note}"
                    )
                    links.append({"label": f"Explore {d['name']}", "href": f"destination.html?id={d['destination_id']}"})
                links.append({"label": "Open Smart Recommendations", "href": "recommendations.html"})
        except Exception:
            pass
        return facts, links

    if intent == "destination_info":
        dest = entities["destination"]
        try:
            if dest:
                did = dest["destination_id"]
                atts = fetch_all(
                    "SELECT name, entry_fee FROM attraction WHERE destination_id = :d "
                    "ORDER BY popularity_score DESC LIMIT 4",
                    d=did,
                )
                hotels = fetch_all("SELECT name, star_rating, avg_rating FROM hotel WHERE destination_id = :d LIMIT 3", d=did)
                facts.append(
                    f"**{dest['name']}**\n"
                    f"{dest['city']} in {dest['state']}\n"
                    f"Daily cost: **{_inr(dest['avg_daily_cost'])} per person**\n"
                    f"Best time to visit: **{dest.get('best_time_to_visit') or 'Year-round'}**\n"
                    f"Rating: **{dest['avg_rating']:.1f} / 5**"
                )
                if dest.get("description"):
                    facts.append(dest["description"])
                if atts:
                    lines = ["**Top attractions**"]
                    for a in atts:
                        fee = "Free entry" if a["entry_fee"] == 0 else _inr(a["entry_fee"])
                        lines.append(f"- {a['name']} — {fee}")
                    facts.append("\n".join(lines))
                if hotels:
                    lines = ["**Recommended stays**"]
                    for h in hotels:
                        lines.append(f"- {h['name']} — {h['star_rating']} star hotel")
                    facts.append("\n".join(lines))
                facts.append(f"Try asking: *Plan a 3 day {dest['name']} trip under 25000*")
                links.append({"label": f"View {dest['name']}", "href": f"destination.html?id={did}"})
                links.append({"label": f"Plan {dest['name']} Trip", "href": f"trip-planner.html?destination_id={did}"})
            else:
                dests = _safe_destinations()[:5]
                if dests:
                    lines = ["**Popular destinations**"]
                    for d in dests:
                        lines.append(
                            f"- **{d['name']}** in {d['state']} — {_inr(d['avg_daily_cost'])} per day and {d['avg_rating']:.1f} / 5 rating"
                        )
                    facts.append("\n".join(lines))
                    links.append({"label": "Browse all destinations", "href": "destinations.html"})
        except Exception:
            pass
        return facts, links

    if intent == "agency_info":
        dest = entities["destination"]
        try:
            if dest:
                start = date.today() + timedelta(days=14)
                days = entities["days"] or 4
                end = start + timedelta(days=days - 1)
                travelers = entities["travelers"] or 2
                budget = entities["budget"] or 50000
                res = match_agencies(dest["destination_id"], start, end, travelers, budget, entities["interests"])
                if res["best"]:
                    b = res["best"]
                    slot_word = "slot" if b["slots"] == 1 else "slots"
                    facts.append(
                        f"**Best travel agency for {dest['name']}**\n"
                        f"**{b['name']}**\n"
                        f"Match: **{round(b['score_pct'])}%**  |  Rating: **{b['rating']:.1f} / 5**\n"
                        f"Estimated cost: **{_inr(b['estimated_cost'])}**  |  {b['slots']} {slot_word} free"
                    )
                if res["ineligible"]:
                    lines = ["**Excluded agencies**"]
                    for x in res["ineligible"][:3]:
                        lines.append(f"- **{x['name']}** — {' and '.join(x['reasons'])}")
                    facts.append("\n".join(lines))
                links.append({"label": "Compare in Recommendations", "href": "recommendations.html"})
            else:
                agencies = fetch_all(
                    "SELECT name, rating, years_experience, is_active FROM travel_agency "
                    "ORDER BY is_active DESC, rating DESC LIMIT 6"
                )
                if agencies:
                    lines = ["**Registered travel agencies**"]
                    for a in agencies:
                        state = "Active" if a["is_active"] else "Inactive"
                        lines.append(f"- **{a['name']}** — {a['rating']:.1f} / 5 rating and {a['years_experience']} years experience — {state}")
                    facts.append("\n".join(lines))
                    links.append({"label": "Plan & Match Agencies", "href": "recommendations.html"})
        except Exception:
            pass
        return facts, links

    if intent == "booking_help":
        links.extend([
            {"label": "Trip Planner", "href": "trip-planner.html"},
            {"label": "Browse Hotels", "href": "hotels.html"},
            {"label": "My Bookings", "href": "bookings.html"},
        ])
    elif intent == "algorithms_explain":
        links.append({"label": "Try Smart Recommendations", "href": "recommendations.html"})
    elif intent == "project_overview":
        links.extend([
            {"label": "Explore Destinations", "href": "destinations.html"},
            {"label": "Smart Recommendations", "href": "recommendations.html"},
        ])

    return facts, links


def _safe_scalar(sql, default=0):
    rows = fetch_all(sql)
    if not rows:
        return default
    val = next(iter(rows[0].values()))
    return default if val is None else val


def _safe_rows(sql):
    return fetch_all(sql) or []


def _inr(amount):
    return format_inr(amount)


def _has_word(text, *words):
    return any(re.search(r"\b" + re.escape(w) + r"\b", text) for w in words)


def _query_admin_context(message, user):
    """Build live, accurately formatted admin dashboard answers for /admin/* pages."""
    low = (message or "").lower()
    is_admin = bool(user and user.get("role") == "ADMIN")
    facts, links = [], []

    # Navigation shortcuts matching the admin sidebar (word-boundary safe!)
    if _has_word(low, "booking", "bookings", "reservation", "reservations"):
        links.append({"label": "Manage Bookings", "href": "admin/bookings.html"})
    if _has_word(low, "payment", "payments", "revenue", "paid", "refund", "refunded", "income", "earning", "earnings", "pending", "failed"):
        links.append({"label": "View Payments", "href": "admin/payments.html"})
    if _has_word(low, "review", "reviews", "moderation", "moderate", "hidden", "rating", "ratings"):
        links.append({"label": "Review Monitoring", "href": "admin/reviews.html"})
    if _has_word(low, "category", "categories", "icon", "icons"):
        links.append({"label": "Categories", "href": "admin/manage.html?entity=categories"})
    if _has_word(low, "audit", "log", "logs", "trigger", "triggers"):
        links.append({"label": "Audit Log", "href": "admin/audit.html"})
    if _has_word(low, "view", "views", "sql"):
        links.append({"label": "SQL Views", "href": "admin/views.html"})
    if _has_word(low, "agency", "agencies", "coverage", "availability"):
        links.append({"label": "Travel Agencies", "href": "admin/manage.html?entity=agencies"})
    if _has_word(low, "user", "users", "tourist", "tourists", "account", "accounts"):
        links.append({"label": "Tourists & Users", "href": "admin/manage.html?entity=users"})
    if _has_word(low, "destination", "destinations", "hotel", "hotels", "room", "rooms", "restaurant", "restaurants", "attraction", "attractions", "event", "events"):
        links.append({"label": "Analytics Dashboard", "href": "admin/index.html"})

    if not is_admin:
        facts.append("Please sign in to the **Admin Console** to view live metrics, pending payments, bookings, and reviews.")
        return facts, links

    wants_summary = _has_word(low, "summary", "dashboard", "overview", "kpi", "kpis", "report", "stats")
    wants_payments = _has_word(low, "payment", "payments", "revenue", "paid", "refund", "refunded", "income", "earning", "earnings", "failed", "unpaid")
    wants_bookings = _has_word(low, "booking", "bookings", "reservation", "reservations", "confirmed", "cancelled", "completed")
    wants_pending = _has_word(low, "pending")
    wants_reviews = _has_word(low, "review", "reviews", "moderation", "moderate", "hidden", "visible")
    wants_users = _has_word(low, "user", "users", "tourist", "tourists", "customer", "customers", "account", "accounts")
    wants_catalog = _has_word(low, "destination", "destinations", "hotel", "hotels", "event", "events", "category", "categories", "agency", "agencies", "room", "rooms", "restaurant", "restaurants", "attraction", "attractions")
    wants_audit = _has_word(low, "audit", "log", "logs")
    wants_views = _has_word(low, "view", "views")

    if wants_payments or (wants_pending and not wants_bookings):
        try:
            rows = _safe_rows(
                "SELECT status, COUNT(*) AS cnt, COALESCE(SUM(amount), 0) AS total "
                "FROM payment GROUP BY status"
            )
            by_status = {r["status"]: (int(r["cnt"]), float(r["total"])) for r in rows}
            p_cnt, p_amt = by_status.get("PENDING", (0, 0.0))
            s_cnt, s_amt = by_status.get("SUCCESSFUL", (0, 0.0))
            f_cnt, f_amt = by_status.get("FAILED", (0, 0.0))
            r_cnt, r_amt = by_status.get("REFUNDED", (0, 0.0))
            c_cnt, c_amt = by_status.get("CANCELLED", (0, 0.0))
            total_cnt = sum(c for c, _ in by_status.values())

            if p_cnt == 0:
                facts.append("There are **no pending payments** right now.")
            else:
                word = "payment" if p_cnt == 1 else "payments"
                facts.append(f"There are currently **{p_cnt} pending {word}** totaling **{_inr(p_amt)}**.")

            facts.append(
                "**Payment breakdown**\n"
                f"- Pending: **{p_cnt}** — {_inr(p_amt)}\n"
                f"- Successful: **{s_cnt}** — {_inr(s_amt)}\n"
                f"- Failed: **{f_cnt}** — {_inr(f_amt)}\n"
                f"- Refunded: **{r_cnt}** — {_inr(r_amt)}\n"
                f"- Cancelled: **{c_cnt}** — {_inr(c_amt)}\n"
                f"- Total payments: **{total_cnt}**"
            )
        except Exception:
            facts.append("I couldn't fetch live payment counts from MySQL right now. Please make sure the database is running and try again.")
        if not links:
            links.append({"label": "View Payments", "href": "admin/payments.html"})

    if wants_bookings:
        try:
            rows = _safe_rows(
                "SELECT booking_status, COUNT(*) AS cnt, COALESCE(SUM(total_amount), 0) AS total "
                "FROM All_Bookings GROUP BY booking_status"
            )
            by_b = {r["booking_status"]: (int(r["cnt"]), float(r["total"])) for r in rows}
            conf_c, conf_a = by_b.get("CONFIRMED", (0, 0.0))
            comp_c, comp_a = by_b.get("COMPLETED", (0, 0.0))
            canc_c, canc_a = by_b.get("CANCELLED", (0, 0.0))
            unpaid_c = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM All_Bookings WHERE payment_status = 'PENDING'"))
            total_b = conf_c + comp_c + canc_c
            facts.append(
                f"There are **{total_b} total bookings** with **{unpaid_c} awaiting payment**.\n\n"
                "**Booking breakdown**\n"
                f"- Confirmed: **{conf_c}** — {_inr(conf_a)}\n"
                f"- Completed: **{comp_c}** — {_inr(comp_a)}\n"
                f"- Cancelled: **{canc_c}** — {_inr(canc_a)}\n"
                f"- Pending payment: **{unpaid_c}**"
            )
        except Exception:
            facts.append("I couldn't fetch live booking counts from MySQL right now.")
        if not links:
            links.append({"label": "Manage Bookings", "href": "admin/bookings.html"})

    if wants_summary and not (wants_payments or wants_bookings or wants_pending):
        try:
            users_cnt = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM users WHERE role = 'TOURIST'"))
            active_users = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM users WHERE role = 'TOURIST' AND is_active = 1"))
            dest_cnt = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM destination"))
            hotel_cnt = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM hotel"))
            event_cnt = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM event"))
            cat_cnt = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM category"))
            agency_cnt = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM travel_agency WHERE is_active = 1"))
            booking_cnt = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM All_Bookings"))
            pending_pay_cnt = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM payment WHERE status = 'PENDING'"))
            pending_pay_amt = float(_safe_scalar("SELECT COALESCE(SUM(amount), 0) AS total FROM payment WHERE status = 'PENDING'"))
            rev_amt = float(_safe_scalar("SELECT COALESCE(SUM(amount), 0) AS total FROM payment WHERE status = 'SUCCESSFUL'"))
            rev_cnt = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM review"))
            hidden_cnt = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM review WHERE status = 'HIDDEN'"))
            audit_cnt = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM audit_log"))

            facts.append(
                "**Admin Dashboard Summary**\n"
                f"- Successful revenue: **{_inr(rev_amt)}**\n"
                f"- Pending payments: **{pending_pay_cnt}** — {_inr(pending_pay_amt)}\n"
                f"- Total bookings: **{booking_cnt}**\n"
                f"- Reviews: **{rev_cnt}** total with **{hidden_cnt}** hidden\n\n"
                "**Platform Inventory**\n"
                f"- Tourists: **{users_cnt}** registered and **{active_users}** active\n"
                f"- Destinations: **{dest_cnt}**\n"
                f"- Hotels: **{hotel_cnt}**\n"
                f"- Events: **{event_cnt}**\n"
                f"- Categories: **{cat_cnt}**\n"
                f"- Active agencies: **{agency_cnt}**\n"
                f"- Audit log entries: **{audit_cnt}**"
            )
        except Exception:
            facts.append("I couldn't load the live dashboard summary from MySQL right now.")
        if not links:
            links.append({"label": "Open Analytics Dashboard", "href": "admin/index.html"})

    if wants_reviews:
        try:
            rows = _safe_rows("SELECT status, COUNT(*) AS cnt FROM review GROUP BY status")
            by_r = {r["status"]: int(r["cnt"]) for r in rows}
            vis = by_r.get("VISIBLE", 0)
            hid = by_r.get("HIDDEN", 0)
            facts.append(
                f"There are **{vis + hid} reviews** in total.\n\n"
                "**Review status**\n"
                f"- Visible: **{vis}**\n"
                f"- Hidden: **{hid}**"
            )
        except Exception:
            facts.append("I couldn't fetch live review counts from MySQL right now.")

    if wants_users:
        try:
            total_u = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM users WHERE role = 'TOURIST'"))
            active_u = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM users WHERE role = 'TOURIST' AND is_active = 1"))
            admins = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM users WHERE role = 'ADMIN'"))
            facts.append(
                "**Account overview**\n"
                f"- Registered tourists: **{total_u}**\n"
                f"- Active tourists: **{active_u}**\n"
                f"- Administrators: **{admins}**"
            )
        except Exception:
            facts.append("I couldn't fetch live user counts from MySQL right now.")

    if wants_catalog and not wants_summary:
        try:
            dest_cnt = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM destination"))
            hotel_cnt = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM hotel"))
            room_cnt = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM hotel_room"))
            event_cnt = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM event"))
            rest_cnt = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM restaurant"))
            attr_cnt = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM attraction"))
            cat_cnt = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM category"))
            agency_cnt = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM travel_agency WHERE is_active = 1"))
            facts.append(
                "**Catalog inventory**\n"
                f"- Destinations: **{dest_cnt}**\n"
                f"- Attractions: **{attr_cnt}**\n"
                f"- Hotels: **{hotel_cnt}** with **{room_cnt}** room types\n"
                f"- Restaurants: **{rest_cnt}**\n"
                f"- Events: **{event_cnt}**\n"
                f"- Categories: **{cat_cnt}**\n"
                f"- Active travel agencies: **{agency_cnt}**"
            )
        except Exception:
            facts.append("I couldn't fetch live catalog counts from MySQL right now.")

    if wants_audit:
        try:
            audit_cnt = int(_safe_scalar("SELECT COUNT(*) AS cnt FROM audit_log"))
            recent = _safe_rows(
                "SELECT table_name, action, details, changed_at "
                "FROM audit_log ORDER BY audit_id DESC LIMIT 3"
            )
            lines = [f"The audit log currently holds **{audit_cnt} entries**."]
            if recent:
                lines.append("**Most recent activity**")
                for r in recent:
                    detail = f" — {r['details']}" if r.get("details") else ""
                    lines.append(f"- {r['action']} on {r['table_name']}{detail}")
            facts.append("\n".join(lines))
        except Exception:
            facts.append("I couldn't fetch recent audit log entries from MySQL right now.")

    if wants_views:
        facts.append(
            "This database includes **7 SQL views** for analytics and reporting.\n\n"
            "**Available views**\n"
            "- **Tourist Trip Summary** — trip details and itinerary totals\n"
            "- **Hotel Availability** — live room capacity by hotel\n"
            "- **Popular Destinations** — ranked by trips and bookings\n"
            "- **All Bookings** — unified hotel and event bookings\n"
            "- **Admin Booking Summary** — monthly booking and revenue trends\n"
            "- **Travel Agency Ranking** — overall agency quality ranking\n"
            "- **Tourist Spending** — spend and average booking value per tourist"
        )

    return facts, links


def _call_llm(provider, model_name, message, history, intent, facts, docs, context="user"):
    """Call the configured LLM provider (Gemini, Ollama, or OpenAI-compatible)."""
    context_parts = [f"Detected user intent: {intent}", f"Active portal context: {context}"]
    if facts:
        context_parts.append("LIVE DATABASE RESULTS:\n" + "\n".join(facts))
    if docs:
        doc_block = "\n\n".join(f"[{d['source']} - {d['section']}]\n{d['text']}" for d in docs)
        context_parts.append("PROJECT DOCUMENTATION EXCERPTS:\n" + doc_block)

    if context == "admin":
        system_prompt = (
            "You are the Smart Tourism Admin Console Assistant. Help administrators manage the dashboard, "
            "tourism data (destinations, hotels, rooms, restaurants, events, categories), travel agencies, "
            "bookings, payments, review moderation, SQL views, and trigger-driven audit logs. "
            "Rely strictly on the provided LIVE DATABASE RESULTS and PROJECT DOCUMENTATION EXCERPTS; "
            "do not invent counts, endpoints, or records."
        )
    else:
        system_prompt = (
            "You are the Smart Tourism Management System assistant. Guide users clearly and concisely "
            "on both (1) how this project works (Flask + MySQL 8 + Bootstrap 5, stored procedures, triggers, "
            "explainable scoring, setup) and (2) live tourism data (destinations, trips, hotels, agencies). "
            "Rely strictly on the provided LIVE DATABASE RESULTS and PROJECT DOCUMENTATION EXCERPTS; "
            "do not invent tables, endpoints, or prices that are not in the context."
        )
    user_prompt = f"{chr(10).join(context_parts)}\n\nUSER QUESTION: {message}"

    if provider == "gemini":
        contents = []
        for turn in (history or [])[-6:]:
            role = "model" if turn.get("role") == "assistant" else "user"
            if turn.get("content"):
                contents.append({"role": role, "parts": [{"text": str(turn["content"])[:800]}]})
        contents.append({"role": "user", "parts": [{"text": user_prompt}]})
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model_name}:generateContent?key={Config.GEMINI_API_KEY}"
        payload = {
            "systemInstruction": {"parts": [{"text": system_prompt}]},
            "contents": contents,
            "generationConfig": {"temperature": 0.2, "maxOutputTokens": 450},
        }
        req = Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=12) as resp:
            data = json.load(resp)
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()

    messages = [{"role": "system", "content": system_prompt}]
    for turn in (history or [])[-6:]:
        role = "assistant" if turn.get("role") == "assistant" else "user"
        if turn.get("content"):
            messages.append({"role": role, "content": str(turn["content"])[:800]})
    messages.append({"role": "user", "content": user_prompt})

    if provider == "ollama":
        url = f"{Config.OLLAMA_URL}/api/chat"
        payload = {"model": model_name, "messages": messages, "stream": False}
        req = Request(url, data=json.dumps(payload).encode(), headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=15) as resp:
            data = json.load(resp)
        return data["message"]["content"].strip()

    if provider == "openai":
        url = f"{Config.OPENAI_BASE_URL}/chat/completions"
        payload = {"model": model_name, "messages": messages, "temperature": 0.2, "max_tokens": 450}
        req = Request(
            url,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {Config.OPENAI_API_KEY}"},
        )
        with urlopen(req, timeout=12) as resp:
            data = json.load(resp)
        return data["choices"][0]["message"]["content"].strip()

    return None


def _summarize_doc_chunk(text, max_lines=7):
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    # Skip leading markdown header line so the answer reads cleanly
    if lines and lines[0].startswith("#"):
        lines = lines[1:]
    summary = "\n".join(lines[:max_lines])
    if len(summary) > 550:
        summary = summary[:547].rsplit(" ", 1)[0] + "..."
    return summary


DOC_INTENTS = {"project_overview", "setup_guide", "database_design", "algorithms_explain", "booking_help"}
LIVE_INTENTS = {"recommend_trip", "destination_info", "agency_info"}


def _offline_reply(intent, facts, docs, context="user"):
    if intent == "greeting" and not facts:
        if context == "admin":
            return (
                "Hi! I'm your **Admin Console Assistant**. I can help you with:\n"
                "- Live **dashboard summaries**, revenue, and **pending payments**\n"
                "- **Booking counts**, **review moderation**, users, and catalog inventory\n"
                "- **SQL views**, MySQL **triggers**, and recent **audit log** entries"
            )
        return (
            "Hi! I'm your **Smart Tourism Guide**. I can help you with:\n"
            "- **Trip recommendations** tailored to your budget and duration\n"
            "- Exploring **destinations**, attractions, hotels, and **travel agencies**\n"
            "- Understanding how recommendations, bookings, and this project work"
        )

    parts = []
    if facts:
        parts.append("\n\n".join(facts))
    # Attach a clean doc summary only when helpful (no raw "From docs/..." header spam)
    if docs and (not facts or (context == "user" and intent in DOC_INTENTS and intent not in LIVE_INTENTS)):
        top = docs[0]
        snippet = _summarize_doc_chunk(top["text"])
        if snippet:
            clean_section = re.sub(r"^\d+\.\s*", "", str(top["section"] or "")).strip()
            clean_section = re.sub(r"[^\w\s&/\-()]", "", clean_section).strip()
            heading = f"**{clean_section}**" if clean_section else "**Helpful context**"
            parts.append(f"{heading}\n{snippet}")

    if not parts:
        if context == "admin":
            return (
                "I couldn't match that question to a dashboard report. Try asking:\n"
                "- *Give me a dashboard summary*\n"
                "- *How many payments are pending?*\n"
                "- *Show booking status breakdown*\n"
                "- *Explain the SQL views* or *Show recent audit logs*"
            )
        return (
            "I couldn't find an exact match for that yet. Try asking:\n"
            "- *Recommend a 4-day trip under 50,000*\n"
            "- *Tell me about Goa, Jaipur, or Agatti*\n"
            "- *How does travel agency matching work?*"
        )
    return "\n\n".join(parts)


def answer(message, user=None, history=None, context="user"):
    """Run the full Hybrid ML + RAG + optional LLM pipeline for one query."""
    if context not in ("admin", "user"):
        context = "user"
    intent, confidence = classify_intent(message)
    known_dests = _safe_destinations()
    entities = extract_entities(message, known_dests)

    if context == "admin":
        facts, links = _query_admin_context(message, user)
        low = (message or "").lower()
        # Only fetch docs for conceptual DB/project questions or when no live facts answered it
        conceptual = any(k in low for k in (
            "how does", "how do", "explain", "architecture", "setup", "schema",
            "index", "procedure", "trigger", "concurrency", "double booking", "normalization",
        ))
        should_retrieve_docs = (not facts and intent != "greeting") or conceptual
        docs = retrieve_docs(message, top_k=3) if should_retrieve_docs else []
        if facts and intent in ("greeting", "booking_help"):
            intent = "admin_metrics"
    else:
        # Override intent to destination_info if a specific destination is asked about outside trip/agency flows
        if entities["destination"] and intent not in ("recommend_trip", "agency_info", "destination_info"):
            intent = "destination_info"
        facts, links = _query_live_context(intent, entities, user)
        should_retrieve_docs = (intent in DOC_INTENTS) or (intent != "greeting" and not facts)
        docs = retrieve_docs(message, top_k=3) if should_retrieve_docs else []

    provider, model_name = active_llm_provider()
    mode = "ml-rag-offline"
    reply_text = None
    if provider:
        try:
            reply_text = _call_llm(provider, model_name, message, history, intent, facts, docs, context=context)
            if reply_text:
                mode = f"hybrid-llm ({provider})"
        except (OSError, URLError, ValueError, KeyError, IndexError):
            reply_text = None

    if not reply_text:
        reply_text = _offline_reply(intent, facts, docs, context=context)

    return {
        "reply": reply_text,
        "intent": intent,
        "confidence": round(confidence, 3),
        "mode": mode,
        "context": context,
        "sources": [{"source": d["source"], "section": d["section"], "score": d["score"]} for d in docs],
        "links": links,
    }
