"""Tests for the Hybrid ML + RAG + Optional LLM chatbot."""
import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app  # noqa: E402
from config import Config  # noqa: E402
from model.train_chatbot import train_all  # noqa: E402
from services import chatbot as bot  # noqa: E402


@pytest.fixture(scope="module")
def chat_client():
    train_all(evaluate=False)
    bot.reload_models()
    # SQLAlchemy creates the MySQL engine lazily without opening a connection until queried
    application = create_app("mysql+pymysql://test:test@127.0.0.1:3306/smart_tourism_test")
    application.config["TESTING"] = True
    return application.test_client()


def test_intent_classifier_predictions():
    train_all(evaluate=False)
    bot.reload_models()

    cases = [
        ("hello there", "greeting"),
        ("how does the database prevent double booking", "database_design"),
        ("how do i run init_db.py and start flask", "setup_guide"),
        ("suggest a 4 day trip under 50000", "recommend_trip"),
        ("why does the highest rated agency not always win", "algorithms_explain"),
    ]
    for query, expected in cases:
        intent, conf = bot.classify_intent(query)
        assert intent == expected, f"Expected {expected} for '{query}', got {intent} ({conf})"
        assert conf > 0.15


def test_rag_retrieves_project_docs():
    docs = bot.retrieve_docs("agency eligibility rules tie breaking and recommendation weights", top_k=3)
    assert docs
    sources = [d["source"] for d in docs]
    assert "docs/algorithms.md" in sources


def test_entity_extraction():
    dests = [{"destination_id": 2, "name": "Jaipur", "city": "Jaipur", "state": "Rajasthan"}]
    ent = bot.extract_entities("Plan a 4-day heritage trip to Jaipur for 2 travelers under 50k", dests)
    assert ent["budget"] == 50000
    assert ent["days"] == 4
    assert ent["travelers"] == 2
    assert "Heritage" in ent["interests"]
    assert ent["destination"]["destination_id"] == 2


def test_chat_status_and_validation(chat_client):
    r = chat_client.get("/api/chat/status")
    assert r.status_code == 200
    st = r.get_json()
    assert "scikit-learn" in st["ml_model"]
    assert st["intents"] >= 8
    assert st["rag_chunks"] > 10

    bad = chat_client.post("/api/chat", json={"message": "   "})
    assert bad.status_code == 422


def test_chat_offline_project_question(chat_client, monkeypatch):
    monkeypatch.setattr(bot, "_safe_destinations", lambda: [])
    r = chat_client.post("/api/chat", json={"message": "How do triggers and SELECT FOR UPDATE prevent double booking?"})
    assert r.status_code == 200
    data = r.get_json()
    assert data["mode"] == "ml-rag-offline"
    assert data["intent"] == "database_design"
    assert data["sources"]
    assert data["reply"]


def test_chat_live_recommendations_with_mocked_db(chat_client, monkeypatch):
    sample_ranked = [{
        "destination_id": 2, "name": "Jaipur", "state": "Rajasthan", "category": "Heritage",
        "rank": 1, "score_pct": 91.2, "avg_rating": 4.6,
        "estimated_cost": {"total": 32000}, "within_budget": True,
    }]
    monkeypatch.setattr(bot, "_safe_destinations", lambda: [])
    monkeypatch.setattr(bot.rec, "recommend_destinations", lambda *a, **kw: sample_ranked)

    r = chat_client.post("/api/chat", json={"message": "Recommend a 4 day heritage trip under 45000"})
    assert r.status_code == 200
    data = r.get_json()
    assert data["intent"] == "recommend_trip"
    assert "Jaipur" in data["reply"]
    assert any(l["href"] == "destination.html?id=2" for l in data["links"])


def test_destination_query_does_not_leak_setup_docs(chat_client, monkeypatch):
    mumbai = {
        "destination_id": 5, "name": "Mumbai", "city": "Mumbai", "state": "Maharashtra",
        "best_time_to_visit": "November - February", "avg_daily_cost": 3200,
        "avg_rating": 3.2, "review_count": 4, "popularity_score": 85,
        "description": "The city that never sleeps.",
    }
    monkeypatch.setattr(bot, "_safe_destinations", lambda: [mumbai])
    monkeypatch.setattr(bot, "fetch_all", lambda sql, **kw: [])

    r = chat_client.post("/api/chat", json={"message": "i wana go mumbai"})
    assert r.status_code == 200
    data = r.get_json()
    assert data["intent"] == "destination_info"
    assert "Mumbai" in data["reply"]
    assert "SETUP_GUIDE.md" not in data["reply"]
    assert data["sources"] == []
    assert any(l["href"] == "destination.html?id=5" for l in data["links"])


def test_chat_hybrid_llm_mode_when_configured(chat_client, monkeypatch):
    monkeypatch.setattr(bot, "_safe_destinations", lambda: [])
    monkeypatch.setattr(Config, "GEMINI_API_KEY", "test-key")
    monkeypatch.setattr(Config, "GEMINI_MODEL", "gemini-2.5-flash")

    class FakeResp:
        def __enter__(self):
            return self
        def __exit__(self, *args):
            return False
        def read(self):
            return json.dumps({
                "candidates": [{"content": {"parts": [{"text": "Mocked Gemini hybrid answer."}]}}]
            }).encode()

    monkeypatch.setattr(bot, "urlopen", lambda *a, **kw: FakeResp())

    r = chat_client.post("/api/chat", json={"message": "Explain the architecture of this project"})
    assert r.status_code == 200
    data = r.get_json()
    assert data["mode"] == "hybrid-llm (gemini)"
    assert data["reply"] == "Mocked Gemini hybrid answer."
