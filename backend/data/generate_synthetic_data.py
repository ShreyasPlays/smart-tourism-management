"""
Generate clearly labeled SYNTHETIC (simulated) traveler preference CSV datasets
for calibrating the recommendation weights.

Why this file is separate from train_recommender.py:
- Keeps data creation modular and independent from model training.
- Lets you regenerate datasets without touching the regression code.

Run from backend/:
    python -m data.generate_synthetic_data
"""
import csv
import os

import numpy as np

DATA_DIR = os.path.dirname(os.path.abspath(__file__))
SYNTHETIC_DIR = os.path.join(DATA_DIR, "synthetic")

DEFAULT_SAMPLES = 2400
RANDOM_SEED = 42

# Each recommender task has its own list of normalized features (0.0 to 1.0)
# and preference priors across three simulated traveler segments.
TASK_CONFIGS = {
    "destinations": {
        "filename": "synthetic_destination_preferences.csv",
        "features": ["interest", "rating", "budget", "popularity", "age"],
        "segment_priors": {
            "budget":   {"interest": 0.28, "rating": 0.20, "budget": 0.30, "popularity": 0.12, "age": 0.10},
            "balanced": {"interest": 0.31, "rating": 0.25, "budget": 0.19, "popularity": 0.15, "age": 0.10},
            "comfort":  {"interest": 0.27, "rating": 0.31, "budget": 0.11, "popularity": 0.18, "age": 0.13},
        },
        "noise_std": 0.045,
    },
    "agencies": {
        "filename": "synthetic_agency_preferences.csv",
        "features": ["price", "rating", "itinerary", "availability", "experience"],
        "segment_priors": {
            "budget":   {"price": 0.38, "rating": 0.20, "itinerary": 0.24, "availability": 0.10, "experience": 0.08},
            "balanced": {"price": 0.29, "rating": 0.25, "itinerary": 0.25, "availability": 0.11, "experience": 0.10},
            "comfort":  {"price": 0.18, "rating": 0.34, "itinerary": 0.24, "availability": 0.10, "experience": 0.14},
        },
        "noise_std": 0.045,
    },
    "hotels": {
        "filename": "synthetic_hotel_preferences.csv",
        "features": ["rating", "stars", "budget", "availability"],
        "segment_priors": {
            "budget":   {"rating": 0.30, "stars": 0.12, "budget": 0.44, "availability": 0.14},
            "balanced": {"rating": 0.36, "stars": 0.22, "budget": 0.28, "availability": 0.14},
            "comfort":  {"rating": 0.42, "stars": 0.30, "budget": 0.14, "availability": 0.14},
        },
        "noise_std": 0.045,
    },
    "attractions": {
        "filename": "synthetic_attraction_preferences.csv",
        "features": ["interest", "rating", "popularity", "budget"],
        "segment_priors": {
            "budget":   {"interest": 0.36, "rating": 0.22, "popularity": 0.18, "budget": 0.24},
            "balanced": {"interest": 0.41, "rating": 0.25, "popularity": 0.20, "budget": 0.14},
            "comfort":  {"interest": 0.43, "rating": 0.29, "popularity": 0.21, "budget": 0.07},
        },
        "noise_std": 0.045,
    },
}

# Share of simulated travelers in each preference segment
SEGMENT_PROBS = {
    "budget": 0.30,
    "balanced": 0.45,
    "comfort": 0.25,
}


def sample_feature_values(rng, feature_name, count):
    """Draw realistic feature scores scaled between 0.0 and 1.0."""
    if feature_name in ("rating", "stars"):
        return np.clip(rng.beta(5.0, 1.8, size=count), 0.15, 1.0)
    if feature_name in ("budget", "price"):
        return np.clip(rng.beta(2.6, 1.7, size=count), 0.0, 1.0)
    if feature_name == "availability":
        return np.clip(rng.beta(2.8, 1.6, size=count), 0.2, 1.0)
    if feature_name in ("interest", "itinerary"):
        return np.clip(rng.beta(2.2, 2.0, size=count), 0.0, 1.0)
    if feature_name == "experience":
        return np.clip(rng.beta(2.0, 2.2, size=count), 0.05, 1.0)
    if feature_name == "age":
        return np.clip(rng.beta(3.0, 2.0, size=count), 0.1, 1.0)
    return np.clip(rng.uniform(0.0, 1.0, size=count), 0.0, 1.0)


def compute_simulated_satisfaction(rng, row_features, base_weights, noise_std):
    """Compute one simulated satisfaction score with per-user jitter and noise."""
    jitter = rng.normal(0.0, 0.02, size=len(base_weights))
    user_weights = np.clip(base_weights + jitter, 0.01, None)
    user_weights = user_weights / user_weights.sum()

    raw_score = float(np.dot(row_features, user_weights))
    noisy_score = raw_score + float(rng.normal(0.0, noise_std))
    return float(np.clip(noisy_score, 0.0, 1.0))


def generate_task_csv(task_name, n_samples=DEFAULT_SAMPLES, seed=RANDOM_SEED):
    """Generate one synthetic CSV file and return its path."""
    cfg = TASK_CONFIGS[task_name]
    features = cfg["features"]
    rng = np.random.default_rng(seed)

    segments = list(SEGMENT_PROBS.keys())
    probs = [SEGMENT_PROBS[name] for name in segments]
    chosen_segments = rng.choice(segments, size=n_samples, p=probs)

    feature_matrix = np.column_stack([
        sample_feature_values(rng, feature, n_samples)
        for feature in features
    ])

    scores = []
    for i in range(n_samples):
        segment = chosen_segments[i]
        priors = cfg["segment_priors"][segment]
        base_weights = np.array([priors[f] for f in features], dtype=float)
        score = compute_simulated_satisfaction(
            rng, feature_matrix[i], base_weights, cfg["noise_std"]
        )
        scores.append(score)

    os.makedirs(SYNTHETIC_DIR, exist_ok=True)
    csv_path = os.path.join(SYNTHETIC_DIR, cfg["filename"])

    with open(csv_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["record_id", "traveler_segment", *features, "satisfaction_score", "is_synthetic"])
        for i in range(n_samples):
            row_vals = [f"{feature_matrix[i, j]:.4f}" for j in range(len(features))]
            writer.writerow([i + 1, chosen_segments[i], *row_vals, f"{scores[i]:.4f}", "true"])

    return csv_path


def generate_all_datasets(n_samples=DEFAULT_SAMPLES, seed=RANDOM_SEED):
    """Generate CSV datasets for all four recommender tasks."""
    paths = {}
    for index, task_name in enumerate(TASK_CONFIGS):
        task_seed = seed + index * 17
        paths[task_name] = generate_task_csv(task_name, n_samples=n_samples, seed=task_seed)
    return paths


if __name__ == "__main__":
    created = generate_all_datasets()
    print(f"Generated {len(created)} synthetic CSV datasets ({DEFAULT_SAMPLES:,} rows each):")
    for task, path in created.items():
        print(f"  - {task}: {os.path.relpath(path, os.path.dirname(DATA_DIR))}")
