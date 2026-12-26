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
from ml.train_chatbot import MODEL_PATH, RAG_PATH, build_rag_index, train_intent_model
from models.db import fetch_all
from services import recommendation as rec
from services.agency_matcher import match_agencies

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


def status():
    intent_b = _get_intent_bundle()
    rag_b = _get_rag_bundle()
    provider, model_name = active_llm_provider()
    return {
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
    """Fetch structured facts from MySQL when relevant to the user's question."""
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
                facts.append(
                    f"Top destination recommendations for {days} day(s), {travelers} traveler(s), "
                    f"budget Rs. {budget:,.0f} (age group: {group}"
                    + (f", interests: {', '.join(interests)}" if interests else "") + "):"
                )
                for d in ranked:
                    cost = d["estimated_cost"]["total"]
                    fit_note = "within budget" if d["within_budget"] else "over budget"
                    facts.append(
                        f"- #{d['rank']} {d['name']} ({d['state']}, {d['category']}): "
                        f"match score {d['score_pct']}%, est. Rs. {cost:,.0f} ({fit_note}), "
                        f"rating {d['avg_rating']:.1f}/5."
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
                    f"{dest['name']} ({dest['city']}, {dest['state']}): avg daily cost Rs. {dest['avg_daily_cost']:,.0f}, "
                    f"best time: {dest.get('best_time_to_visit') or 'year-round'}, rating {dest['avg_rating']:.1f}/5."
                )
                if dest.get("description"):
                    facts.append(dest["description"])
                if atts:
                    facts.append("Top attractions: " + ", ".join(
                        f"{a['name']} ({'Free' if a['entry_fee'] == 0 else 'Rs. ' + str(int(a['entry_fee']))})" for a in atts
                    ) + ".")
                if hotels:
                    facts.append("Hotels: " + ", ".join(f"{h['name']} ({h['star_rating']}★)" for h in hotels) + ".")
                facts.append(
                    f"Want a full itinerary or agency match? Ask: \"Plan a 3-day {dest['name']} trip under 25000\"."
                )
                links.append({"label": f"View {dest['name']}", "href": f"destination.html?id={did}"})
                links.append({"label": f"Plan {dest['name']} Trip", "href": f"trip-planner.html?destination_id={did}"})
            else:
                dests = _safe_destinations()[:5]
                if dests:
                    facts.append("Popular destinations in our database:")
                    for d in dests:
                        facts.append(
                            f"- {d['name']} ({d['state']}): avg daily Rs. {d['avg_daily_cost']:,.0f}, "
                            f"rating {d['avg_rating']:.1f}/5"
                        )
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
                    facts.append(
                        f"Best agency match for {dest['name']} ({days} days, {travelers} travelers): "
                        f"{b['name']} — score {b['score_pct']}%, est. Rs. {b['estimated_cost']:,.0f}, "
                        f"rating {b['rating']:.1f}/5, {b['slots']} slot(s) free."
                    )
                if res["ineligible"]:
                    facts.append(
                        "Excluded by eligibility rules: " + "; ".join(
                            f"{x['name']} ({', '.join(x['reasons'])})" for x in res["ineligible"][:3]
                        ) + "."
                    )
                links.append({"label": "Compare in Recommendations", "href": "recommendations.html"})
            else:
                agencies = fetch_all(
                    "SELECT name, rating, years_experience, is_active FROM travel_agency "
                    "ORDER BY is_active DESC, rating DESC LIMIT 6"
                )
                if agencies:
                    facts.append("Travel agencies registered in the system:")
                    for a in agencies:
                        state = "Active" if a["is_active"] else "Inactive"
                        facts.append(f"- {a['name']}: {a['rating']:.1f}/5 ({a['years_experience']} yrs exp, {state})")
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


def _call_llm(provider, model_name, message, history, intent, facts, docs):
    """Call the configured LLM provider (Gemini, Ollama, or OpenAI-compatible)."""
    context_parts = [f"Detected user intent: {intent}"]
    if facts:
        context_parts.append("LIVE DATABASE RESULTS:\n" + "\n".join(facts))
    if docs:
        doc_block = "\n\n".join(f"[{d['source']} - {d['section']}]\n{d['text']}" for d in docs)
        context_parts.append("PROJECT DOCUMENTATION EXCERPTS:\n" + doc_block)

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


def _offline_reply(intent, facts, docs):
    if intent == "greeting":
        return (
            "Hi! I am the Smart Tourism Hybrid Assistant (scikit-learn intent router + RAG doc search). "
            "Ask me anything about:\n"
            "• Project architecture, MySQL schema, triggers, stored procedures, or setup\n"
            "• How destination scoring and agency matching algorithms work\n"
            "• Trip recommendations by budget/days, destination details, or travel agencies"
        )

    parts = []
    if facts:
        parts.append("\n".join(facts))
    # Only attach documentation snippets for project/docs questions, or as fallback when no DB facts matched
    if docs and (intent not in LIVE_INTENTS or not facts):
        top = docs[0]
        snippet = _summarize_doc_chunk(top["text"])
        if snippet:
            header = f"From {top['source']} ({top['section']}):"
            parts.append(f"{header}\n{snippet}")

    if not parts:
        return (
            "I could not find an exact match in the project docs or live database for that phrasing. "
            "Try asking about setup (`init_db.py`), concurrency/triggers, recommendation weights, "
            "or a destination like Jaipur, Goa, Kerala, or Agatti."
        )
    return "\n\n".join(parts)


def answer(message, user=None, history=None):
    """Run the full Hybrid ML + RAG + optional LLM pipeline for one user query."""
    intent, confidence = classify_intent(message)
    known_dests = _safe_destinations()
    entities = extract_entities(message, known_dests)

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
            reply_text = _call_llm(provider, model_name, message, history, intent, facts, docs)
            if reply_text:
                mode = f"hybrid-llm ({provider})"
        except (OSError, URLError, ValueError, KeyError, IndexError):
            reply_text = None

    if not reply_text:
        reply_text = _offline_reply(intent, facts, docs)

    return {
        "reply": reply_text,
        "intent": intent,
        "confidence": round(confidence, 3),
        "mode": mode,
        "sources": [{"source": d["source"], "section": d["section"], "score": d["score"]} for d in docs],
        "links": links,
    }
