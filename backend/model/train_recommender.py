"""
Train scikit-learn Linear Regression models to learn recommendation weights.

How it works (step by step):
  1. Load each clearly labeled synthetic CSV dataset from backend/data/synthetic/.
     (To regenerate the CSV files, run: python -m data.generate_synthetic_data)
  2. Split the data into 80% training and 20% testing sets.
  3. Fit LinearRegression(positive=True) so every learned weight is non-negative.
  4. Evaluate accuracy on the held-out test set (R², MAE, RMSE) and 5-fold CV R².
  5. Normalize the positive coefficients so the weights sum cleanly to 1.0000.
  6. Save the trained models to backend/model/recommender_model.joblib and a
     human-readable report to backend/model/recommender_metrics.json.

Run from backend/:
    python -m model.train_recommender
"""
import csv
import json
import os
from datetime import datetime, timezone

import joblib
import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import KFold, cross_val_score, train_test_split

MODEL_DIR = os.path.dirname(os.path.abspath(__file__))
BACKEND_DIR = os.path.dirname(MODEL_DIR)
SYNTHETIC_DATA_DIR = os.path.join(BACKEND_DIR, "data", "synthetic")

MODEL_PATH = os.path.join(MODEL_DIR, "recommender_model.joblib")
METRICS_PATH = os.path.join(MODEL_DIR, "recommender_metrics.json")

RANDOM_SEED = 42
TEST_SIZE = 0.2
CV_FOLDS = 5

# Map each recommender task to its CSV file and input feature columns
TASKS = {
    "destinations": {
        "csv": "synthetic_destination_preferences.csv",
        "features": ["interest", "rating", "budget", "popularity", "age"],
    },
    "agencies": {
        "csv": "synthetic_agency_preferences.csv",
        "features": ["price", "rating", "itinerary", "availability", "experience"],
    },
    "hotels": {
        "csv": "synthetic_hotel_preferences.csv",
        "features": ["rating", "stars", "budget", "availability"],
    },
    "attractions": {
        "csv": "synthetic_attraction_preferences.csv",
        "features": ["interest", "rating", "popularity", "budget"],
    },
}


def load_dataset(csv_path, feature_names):
    """Read a CSV file and return (X feature matrix, y target scores)."""
    if not os.path.exists(csv_path):
        raise FileNotFoundError(
            f"Dataset not found: {csv_path}\n"
            "Run `python -m data.generate_synthetic_data` first."
        )

    X_rows = []
    y_values = []

    with open(csv_path, "r", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        for row in reader:
            X_rows.append([float(row[name]) for name in feature_names])
            y_values.append(float(row["satisfaction_score"]))

    return np.array(X_rows, dtype=float), np.array(y_values, dtype=float)


def normalize_weights(feature_names, coefficients):
    """Scale positive OLS coefficients so they sum cleanly to 1.0000."""
    positive_coefs = np.clip(np.asarray(coefficients, dtype=float), 0.0, None)
    total = float(positive_coefs.sum())

    if total == 0:
        # Equal weights fallback if all coefficients are zero
        equal_weight = round(1.0 / len(feature_names), 4)
        return {name: equal_weight for name in feature_names}

    weights = {
        name: round(float(positive_coefs[i] / total), 4)
        for i, name in enumerate(feature_names)
    }

    # Fix tiny rounding drift on the largest weight so the total is exactly 1.0000
    rounding_diff = round(1.0 - sum(weights.values()), 4)
    if rounding_diff != 0:
        largest_feature = max(weights, key=weights.get)
        weights[largest_feature] = round(weights[largest_feature] + rounding_diff, 4)

    return weights


def train_single_model(task_name, task_config):
    """Load data, train one Linear Regression model, evaluate, and return results."""
    features = task_config["features"]
    csv_path = os.path.join(SYNTHETIC_DATA_DIR, task_config["csv"])
    relative_csv = os.path.relpath(csv_path, BACKEND_DIR).replace("\\", "/")

    # Step 1: Load features (X) and simulated satisfaction scores (y)
    X, y = load_dataset(csv_path, features)

    # Step 2: 80% training / 20% testing split
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_SIZE, random_state=RANDOM_SEED
    )

    # Step 3: Fit positive-constrained Linear Regression
    model = LinearRegression(positive=True)
    model.fit(X_train, y_train)

    # Step 4: Evaluate on held-out test set and via 5-fold cross-validation
    y_pred = model.predict(X_test)
    r2 = float(r2_score(y_test, y_pred))
    mae = float(mean_absolute_error(y_test, y_pred))
    rmse = float(np.sqrt(mean_squared_error(y_test, y_pred)))

    cv = KFold(n_splits=CV_FOLDS, shuffle=True, random_state=RANDOM_SEED)
    cv_scores = cross_val_score(LinearRegression(positive=True), X, y, cv=cv, scoring="r2")

    # Step 5: Convert raw coefficients into interpretable weights summing to 1.0
    raw_coefficients = {
        name: round(float(model.coef_[i]), 5)
        for i, name in enumerate(features)
    }
    learned_weights = normalize_weights(features, model.coef_)

    metrics = {
        "samples": int(len(y)),
        "train_samples": int(len(X_train)),
        "test_samples": int(len(X_test)),
        "r2": round(r2, 4),
        "cv_r2_mean": round(float(cv_scores.mean()), 4),
        "cv_r2_std": round(float(cv_scores.std()), 4),
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "intercept": round(float(model.intercept_), 5),
        "raw_coefficients": raw_coefficients,
        "learned_weights": learned_weights,
        "dataset_file": relative_csv,
    }
    return model, learned_weights, metrics


def save_outputs(bundle):
    """Save binary joblib bundle (with estimators) and readable JSON report."""
    joblib.dump(bundle, MODEL_PATH)

    json_report = {k: v for k, v in bundle.items() if k != "models"}
    with open(METRICS_PATH, "w", encoding="utf-8") as file:
        json.dump(json_report, file, indent=2)


def train_all():
    """Train all four recommender models and save the bundle + JSON metrics."""
    models = {}
    weights = {}
    metrics = {}
    total_samples = 0

    for task_name, task_config in TASKS.items():
        model, task_weights, task_metrics = train_single_model(task_name, task_config)
        models[task_name] = model
        weights[task_name] = task_weights
        metrics[task_name] = task_metrics
        total_samples += task_metrics["samples"]

    bundle = {
        "algorithm": "LinearRegression(positive=True) — scikit-learn",
        "dataset_type": "synthetic",
        "disclaimer": (
            "Weights are learned from clearly labeled synthetic CSV datasets in "
            "backend/data/synthetic/ to calibrate recommendations until real user "
            "interaction logs are collected."
        ),
        "total_samples": total_samples,
        "trained_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "seed": RANDOM_SEED,
        "models": models,
        "weights": weights,
        "metrics": metrics,
        "model_file": "model/recommender_model.joblib",
        "snapshot_db": "data/smart_tourism.db",
    }

    save_outputs(bundle)
    return bundle


def print_summary(bundle):
    """Display an easy-to-read training summary in the terminal."""
    print(f"Trained {len(TASKS)} Linear Regression models on {bundle['total_samples']:,} synthetic records.")
    print(f"Saved model bundle : {MODEL_PATH}")
    print(f"Saved metrics JSON : {METRICS_PATH}\n")

    for task_name, m in bundle["metrics"].items():
        print(
            f"[{task_name.upper()}] n={m['samples']} | "
            f"R2={m['r2']:.4f} (CV={m['cv_r2_mean']:.4f} ± {m['cv_r2_std']:.4f}) | "
            f"MAE={m['mae']:.4f} | RMSE={m['rmse']:.4f}"
        )
        print(f"  Learned weights: {m['learned_weights']}")


if __name__ == "__main__":
    trained_bundle = train_all()
    print_summary(trained_bundle)
