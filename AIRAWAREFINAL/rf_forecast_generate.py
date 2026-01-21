#!/usr/bin/env python3
"""
rf_forecast_generate.py

Random Forest Air Quality Forecast Generator (ROOM-AWARE)

- Uses 10-minute aggregated data
- Generates 6-hour (36-step) recursive forecasts
- Uses room-specific RF models
- Outputs room-specific forecast CSVs

Outputs:
- forecast_rf_classroom.csv
- forecast_rf_laboratory.csv
"""

import pandas as pd
from pathlib import Path
from datetime import timedelta
import joblib

# =========================================================
# CONFIG
# =========================================================
BASE_DIR = Path(__file__).parent
MODEL_DIR = BASE_DIR / "models"

ROOMS = ["classroom", "laboratory"]

FEATURES = [
    "pm25",
    "pm10",
    "co_ppm",
    "ppm135",
    "tempC",
    "humidity",
    "pressure_hPa",
]

RESAMPLE_FREQ = "10min"        # ✅ MUST match training
FORECAST_HOURS = 6
STEPS = int((FORECAST_HOURS * 60) / 10)  # 36 steps

# =========================================================
# Forecast per Room
# =========================================================
def run_rf_forecast(room):
    input_csv = BASE_DIR / f"air_log_{room}.csv"
    output_csv = BASE_DIR / f"forecast_rf_{room}.csv"

    model_paths = {
        "pm25": MODEL_DIR / f"rf_pm25_{room}.pkl",
        "pm10": MODEL_DIR / f"rf_pm10_{room}.pkl",
        "co":   MODEL_DIR / f"rf_co_{room}.pkl",
        "co2":  MODEL_DIR / f"rf_co2_{room}.pkl",
    }

    # ---------------- CHECK FILES ----------------
    if not input_csv.exists():
        print(f"[WARN] Missing data file: {input_csv}")
        return

    for k, p in model_paths.items():
        if not p.exists():
            print(f"[WARN] Missing model: {p}")
            return

    print(f"\n[INFO] RF Forecasting for room: {room}")

    # ---------------- LOAD MODELS ----------------
    models = {k: joblib.load(p) for k, p in model_paths.items()}

    # ---------------- LOAD & CLEAN DATA ----------------
    df = pd.read_csv(input_csv)

    df["ts"] = pd.to_datetime(df["ts"], errors="coerce")
    df = df.dropna(subset=["ts"])
    df = df.set_index("ts")

    if not isinstance(df.index, pd.DatetimeIndex):
        print("[ERROR] Timestamp parsing failed")
        return

    df = df[FEATURES]

    # ---------------- 10-MIN AGGREGATION ----------------
    df = df.resample(RESAMPLE_FREQ).mean().dropna()

    if len(df) < 10:
        print(f"[WARN] Not enough data after resampling ({len(df)} rows)")
        return

    # ---------------- SENSOR SAFETY CLIP ----------------
    df["co_ppm"] = df["co_ppm"].clip(0, 50)
    df["ppm135"] = df["ppm135"].clip(0, 10)

    last_row = df.iloc[-1].copy()
    last_ts = df.index[-1]

    rows = []

    # ---------------- FORECAST LOOP (36 STEPS) ----------------
    for step in range(1, STEPS + 1):
        ts = last_ts + timedelta(minutes=10 * step)

        X = pd.DataFrame([last_row], columns=FEATURES)

        pm25 = models["pm25"].predict(X)[0]
        pm10 = models["pm10"].predict(X)[0]
        co   = models["co"].predict(X)[0]
        co2  = models["co2"].predict(X)[0]

        # Safety clipping
        pm25 = max(0, pm25)
        pm10 = max(0, pm10)
        co   = max(0, min(co, 50))
        co2  = max(0, min(co2, 10))

        rows.append({
            "ts": ts.isoformat(),
            "forecast_pm25": round(float(pm25), 2),
            "forecast_pm10": round(float(pm10), 2),
            "forecast_co_ppm": round(float(co), 2),
            "forecast_co2_ppm": round(float(co2), 2),
        })

        # ---------------- RECURSIVE UPDATE ----------------
        last_row["pm25"] = pm25
        last_row["pm10"] = pm10
        last_row["co_ppm"] = co
        last_row["ppm135"] = co2

    out_df = pd.DataFrame(rows)
    out_df.to_csv(output_csv, index=False)

    print(f"[OK] RF forecast saved: {output_csv}")
    print(f"Steps: {len(out_df)} (10-min resolution, {FORECAST_HOURS} hours)")

# =========================================================
# Main
# =========================================================
def main():
    print("=== AirAware Random Forest Forecast Generator ===")
    for room in ROOMS:
        run_rf_forecast(room)
    print("\n=== RF forecasting complete ===")

if __name__ == "__main__":
    main()
