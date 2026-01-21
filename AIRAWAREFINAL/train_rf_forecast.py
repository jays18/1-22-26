#!/usr/bin/env python3
"""
train_rf_forecast.py

Random Forest Air Quality Forecast Trainer (ROOM-AWARE)

- Uses 10-minute aggregated data
- Predicts 6 hours ahead (direct horizon)
- Trains separate models per room and pollutant
- Saves RMSE, MAE, R² metrics per room

Usage:
  python3 train_rf_forecast.py classroom
  python3 train_rf_forecast.py laboratory
"""

import sys
import pandas as pd
from pathlib import Path
import joblib
import json

from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score
from sklearn.model_selection import train_test_split

# =========================================================
# ARGUMENTS
# =========================================================
if len(sys.argv) != 2 or sys.argv[1] not in ("classroom", "laboratory"):
    print("Usage: python3 train_rf_forecast.py [classroom|laboratory]")
    sys.exit(1)

ROOM = sys.argv[1]

# =========================================================
# CONFIG
# =========================================================
DATASET = f"air_log_{ROOM}.csv"

RESAMPLE_FREQ = "10min"        # ✅ 10-minute interval
FORECAST_HOURS = 6
STEPS_AHEAD = int((FORECAST_HOURS * 60) / 10)  # 36 steps

TEST_RATIO = 0.2
RANDOM_STATE = 42
MIN_SAMPLES = 30               # safer for 10-min data

MODEL_DIR = Path("models")
MODEL_DIR.mkdir(exist_ok=True)

print(f"[INFO] Training RF for room: {ROOM}")
print(f"[INFO] Using 10-minute intervals")
print(f"[INFO] Forecast horizon: {FORECAST_HOURS} hours ({STEPS_AHEAD} steps)")

# =========================================================
# Load & Prepare Dataset
# =========================================================
df = pd.read_csv(DATASET)

df["ts"] = pd.to_datetime(df["ts"], errors="coerce")
df = df.dropna(subset=["ts"])
df = df.set_index("ts")

FEATURES = [
    "pm25",
    "pm10",
    "co_ppm",
    "ppm135",
    "tempC",
    "humidity",
    "pressure_hPa",
]

df = df[FEATURES]

# ---------------- 10-MIN RESAMPLING ----------------
df = df.resample(RESAMPLE_FREQ).mean()

# ---------------- SENSOR SANITY LIMITS ----------------
df["co_ppm"] = df["co_ppm"].clip(0, 50)
df["ppm135"] = df["ppm135"].clip(0, 10)

df = df.dropna()

print(f"[INFO] Total 10-min rows after cleaning: {len(df)}")

# =========================================================
# Train Function
# =========================================================
def train_target(target_col, model_name):
    print(f"\n[TRAINING] Target: {target_col}")

    y = df[target_col].shift(-STEPS_AHEAD)
    X = df.iloc[:-STEPS_AHEAD]
    y = y.iloc[:-STEPS_AHEAD]

    if len(X) < MIN_SAMPLES:
        print(f"[SKIP] Not enough samples ({len(X)})")
        return None

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=TEST_RATIO, shuffle=False
    )

    model = RandomForestRegressor(
        n_estimators=400,
        min_samples_leaf=3,
        random_state=RANDOM_STATE,
        n_jobs=-1
    )

    model.fit(X_train, y_train)
    preds = model.predict(X_test)

    rmse = mean_squared_error(y_test, preds) ** 0.5
    mae = mean_absolute_error(y_test, preds)
    r2 = r2_score(y_test, preds)

    print(f"Samples used: {len(X)}")
    print(f"RMSE: {rmse:.3f}")
    print(f"MAE : {mae:.3f}")
    print(f"R²  : {r2:.3f}")

    joblib.dump(model, MODEL_DIR / model_name)
    print(f"[SAVED] models/{model_name}")

    return {
        "rmse": float(rmse),
        "mae": float(mae),
        "r2": float(r2),
        "horizon_hours": FORECAST_HOURS,
        "interval_minutes": 10
    }

# =========================================================
# Train All Targets
# =========================================================
results = {}

results["pm25"] = train_target("pm25", f"rf_pm25_{ROOM}.pkl")
results["pm10"] = train_target("pm10", f"rf_pm10_{ROOM}.pkl")
results["co"]   = train_target("co_ppm", f"rf_co_{ROOM}.pkl")
results["co2"]  = train_target("ppm135", f"rf_co2_{ROOM}.pkl")

# =========================================================
# Save Metrics
# =========================================================
metrics_path = MODEL_DIR / f"rf_metrics_{ROOM}.json"
with open(metrics_path, "w") as f:
    json.dump(results, f, indent=2)

print(f"\n[OK] Metrics saved: {metrics_path}")
print("[OK] RF training complete.")
