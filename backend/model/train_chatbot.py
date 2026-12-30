"""
Train the scikit-learn intent classifier and build the project documentation RAG index.

Run standalone:
    cd backend
    python -m model.train_chatbot
"""
import os
import re

import joblib
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import FeatureUnion, Pipeline

from model.intent_dataset import INTENT_EXAMPLES

ML_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.dirname(ML_DIR)
PROJECT_ROOT = os.path.dirname(BACKEND_DIR)
MODEL_PATH = os.path.join(ML_DIR, "intent_model.joblib")
RAG_PATH = os.path.join(ML_DIR, "rag_index.joblib")

DOC_FILES = [
    "README.md",
    "SETUP_GUIDE.md",
    os.path.join("docs", "algorithms.md"),
    os.path.join("docs", "database_design.md"),
    os.path.join("docs", "API_documentation.md"),
    os.path.join("docs", "feature_checklist.md"),
    os.path.join("docs", "indexing_report.md"),
    os.path.join("docs", "team_guide.md"),
    os.path.join("docs", "project_report.md"),
]


def _chunk_markdown(rel_path, content, max_chars=900):
    """Split markdown into heading-aware chunks with source labels."""
    sections = re.split(r"(?m)^(?=#{1,3}\s+)", content)
    chunks = []
    for sec in sections:
        sec = sec.strip()
        if not sec or len(sec) < 25:
            continue
        first_line = sec.splitlines()[0].lstrip("# ").strip()
        if len(sec) <= max_chars:
            chunks.append({"source": rel_path.replace("\\", "/"), "section": first_line, "text": sec})
            continue
        # Split oversized sections on paragraph boundaries while keeping the section heading
        paragraphs = sec.split("\n\n")
        buf = ""
        for para in paragraphs:
            if len(buf) + len(para) + 2 > max_chars and buf:
                chunks.append({"source": rel_path.replace("\\", "/"), "section": first_line, "text": buf.strip()})
                buf = f"## {first_line}\n\n{para}"
            else:
                buf = f"{buf}\n\n{para}" if buf else para
        if buf.strip():
            chunks.append({"source": rel_path.replace("\\", "/"), "section": first_line, "text": buf.strip()})
    return chunks


def build_rag_index(project_root=PROJECT_ROOT, save=True):
    """Build a TF-IDF vector index over project markdown documentation."""
    chunks = []
    for rel in DOC_FILES:
        full = os.path.join(project_root, rel)
        if not os.path.exists(full):
            continue
        with open(full, encoding="utf-8", errors="ignore") as f:
            chunks.extend(_chunk_markdown(rel, f.read()))

    texts = [f"{c['section']}\n{c['text']}" for c in chunks]
    vectorizer = TfidfVectorizer(ngram_range=(1, 2), stop_words="english", sublinear_tf=True)
    matrix = vectorizer.fit_transform(texts) if texts else None
    bundle = {"chunks": chunks, "vectorizer": vectorizer, "matrix": matrix}
    if save:
        os.makedirs(ML_DIR, exist_ok=True)
        joblib.dump(bundle, RAG_PATH)
    return bundle


def train_intent_model(save=True, evaluate=False):
    """Train a TF-IDF + LogisticRegression classifier for chatbot intent routing."""
    texts, labels = [], []
    for intent, samples in INTENT_EXAMPLES.items():
        for s in samples:
            texts.append(s.lower().strip())
            labels.append(intent)

    pipeline = Pipeline([
        ("features", FeatureUnion([
            ("word", TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True, min_df=1)),
            ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True, min_df=1)),
        ])),
        ("clf", LogisticRegression(C=8.0, max_iter=1000, class_weight="balanced", random_state=42)),
    ])
    cv_accuracy = None
    if evaluate:
        cv = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
        cv_accuracy = float(cross_val_score(pipeline, texts, labels, cv=cv).mean())

    pipeline.fit(texts, labels)
    bundle = {
        "pipeline": pipeline,
        "intents": sorted(INTENT_EXAMPLES.keys()),
        "num_examples": len(texts),
        "cv_accuracy": cv_accuracy,
    }
    if save:
        os.makedirs(ML_DIR, exist_ok=True)
        joblib.dump(bundle, MODEL_PATH)
    return bundle


def train_all(evaluate=True):
    intent_bundle = train_intent_model(save=True, evaluate=evaluate)
    rag_bundle = build_rag_index(save=True)
    return {
        "model_path": MODEL_PATH,
        "rag_path": RAG_PATH,
        "intents": len(intent_bundle["intents"]),
        "training_examples": intent_bundle["num_examples"],
        "cv_accuracy": intent_bundle["cv_accuracy"],
        "rag_chunks": len(rag_bundle["chunks"]),
    }


if __name__ == "__main__":
    summary = train_all(evaluate=True)
    print(f"Trained intent model ({summary['intents']} intents, {summary['training_examples']} examples, "
          f"5-fold CV accuracy={summary['cv_accuracy']:.3f}) -> {summary['model_path']}")
    print(f"Built RAG doc index ({summary['rag_chunks']} chunks) -> {summary['rag_path']}")
