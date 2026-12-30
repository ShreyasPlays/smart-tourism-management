"""Shared cached loader for the trained Linear Regression recommender bundle."""
import os

import joblib

MODEL_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.dirname(MODEL_DIR)
MODEL_PATH = os.path.join(MODEL_DIR, "recommender_model.joblib")
SNAPSHOT_DB_PATH = os.path.join(BACKEND_DIR, "data", "smart_tourism.db")

_bundle = None
_bundle_mtime = None


def load_recommender_bundle():
    """Return the cached joblib bundle (auto-reloads if retrained), or None."""
    global _bundle, _bundle_mtime
    if not os.path.exists(MODEL_PATH):
        return None
    mtime = os.path.getmtime(MODEL_PATH)
    if _bundle is None or _bundle_mtime != mtime:
        _bundle = joblib.load(MODEL_PATH)
        _bundle_mtime = mtime
    return _bundle


def get_weights(task_name, fallback):
    """Return learned positive normalized weights for a task, or fallback."""
    bundle = load_recommender_bundle()
    if bundle and task_name in bundle.get("weights", {}):
        return dict(bundle["weights"][task_name])
    return dict(fallback)


def get_model_info():
    """Return JSON-safe metadata, learned weights, and evaluation metrics."""
    bundle = load_recommender_bundle()
    if not bundle:
        return {"loaded": False, "algorithm": "static-fallback", "dataset_type": "none"}
    return {
        "loaded": True,
        "algorithm": bundle.get("algorithm"),
        "dataset_type": bundle.get("dataset_type"),
        "disclaimer": bundle.get("disclaimer"),
        "total_samples": bundle.get("total_samples"),
        "trained_at": bundle.get("trained_at"),
        "seed": bundle.get("seed"),
        "model_file": bundle.get("model_file", "model/recommender_model.joblib"),
        "snapshot_db": "data/smart_tourism.db" if os.path.exists(SNAPSHOT_DB_PATH) else None,
        "metrics": bundle.get("metrics", {}),
    }
