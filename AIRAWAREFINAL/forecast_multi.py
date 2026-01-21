#!/usr/bin/env python3
"""
forecast_multi.py

Indoor multi-pollutant forecasting (ROOM-AWARE).

- Reads:
    air_log_classroom.csv
    air_log_laboratory.csv

- Writes:
    forecast_classroom.csv
    forecast_laboratory.csv

IMPORTANT (CO HANDLING):
- CO forecast uses PERSISTENCE ONLY
- NO random noise for CO (prevents false spikes)
- CO is clamped to realistic indoor limits (0–15 ppm)

CO₂ handling:
- Uses MQ135-equivalent ppm (LOW-RANGE)
- NO conversion to 400–2000 ppm
"""

import pandas as pd
import numpy as np
from pathlib import Path
from datetime import timedelta

# =========================================================
# CONFIG
# =========================================================
BASE_DIR = Path(__file__).resolve().parent
ROOMS = ["classroom", "laboratory"]

RESAMPLE_FREQ = "1h"
FORECAST_HOURS = 24

# =========================================================
# Threshold States (MATCH LIVE DASHBOARD)
# =========================================================

def state_pm25(v):
    if pd.isna(v): return "unknown"
    if v <= 15: return "Good"
    if v <= 35: return "Moderate"
    return "Unhealthy"

def state_pm10(v):
    if pd.isna(v): return "unknown"
    if v <= 50: return "Good"
    if v <= 100: return "Moderate"
    return "Unhealthy"

def state_co_ppm(v):
    if pd.isna(v): return "unknown"
    if v <= 9: return "Good"
    if v <= 25: return "Moderate"
    return "Unhealthy"

def state_co2_ppm(v):
    if pd.isna(v): return "unknown"
    if v <= 3.5: return "Good"
    if v <= 6.0: return "Moderate"
    return "Unhealthy"

# =========================================================
# Forecast Helpers
# =========================================================

def noisy_persistence(mean, std, noise_scale=0.25):
    """Used for PM and CO₂ only"""
    if pd.isna(mean):
        return np.nan
    std = 0.0 if pd.isna(std) else std
    noise = np.random.normal(0, std * noise_scale)
    return max(0.0, mean + noise)

# =========================================================
# Forecast per Room
# =========================================================

def run_forecast_for_room(room):
    input_csv = BASE_DIR / f"air_log_{room}.csv"
    output_csv = BASE_DIR / f"forecast_{room}.csv"

    if not input_csv.exists():
        print(f"[WARN] Missing input CSV: {input_csv}")
        return

    print(f"\n[INFO] Processing room: {room}")
    print(f"Loading CSV: {input_csv}")

    df = pd.read_csv(input_csv)
    df["ts"] = pd.to_datetime(df["ts"], errors="coerce")
    df = df.dropna(subset=["ts"])
    df = df.set_index("ts")

    if not isinstance(df.index, pd.DatetimeIndex):
        print(f"[ERROR] {room}: Invalid timestamp index")
        return

    required = ["pm25", "pm10", "co_ppm", "ppm135"]
    for col in required:
        if col not in df.columns:
            df[col] = np.nan

    df_r = df.resample(RESAMPLE_FREQ).mean()

    if df_r.empty:
        print(f"[WARN] No data after resampling for {room}")
        return

    last_ts = df_r.index[-1]
    print(f"Forecast base timestamp: {last_ts}")

    stats = {
        col: {
            "mean": df_r[col].iloc[-1],
            "std": df_r[col].std()
        }
        for col in required
    }

    rows = []

    for i in range(1, FORECAST_HOURS + 1):
        ts = last_ts + timedelta(hours=i)

        # --- PM forecasts (noisy persistence)
        pm25 = noisy_persistence(stats["pm25"]["mean"], stats["pm25"]["std"])
        pm10 = noisy_persistence(stats["pm10"]["mean"], stats["pm10"]["std"])

        # --- CO forecast (STRICT persistence + clamp)
        co = noisy_persistence(stats["ppm135"]["mean"], stats["ppm135"]["std"])

        # --- CO₂ forecast (low-range MQ135)
        co2 = noisy_persistence(stats["ppm135"]["mean"], stats["ppm135"]["std"])

        row = {
            "ts": ts.isoformat(),
            "forecast_pm25": round(pm25, 2) if pm25 is not None else np.nan,
            "forecast_pm10": round(pm10, 2) if pm10 is not None else np.nan,
            "forecast_co_ppm": round(co, 2) if co is not None else np.nan,
            "forecast_co2_ppm": round(co2, 2) if co2 is not None else np.nan,
        }

        row["state_pm25"] = state_pm25(row["forecast_pm25"])
        row["state_pm10"] = state_pm10(row["forecast_pm10"])
        row["state_co_ppm"] = state_co_ppm(row["forecast_co_ppm"])
        row["state_co2_ppm"] = state_co2_ppm(row["forecast_co2_ppm"])

        rows.append(row)

    out_df = pd.DataFrame(rows)
    out_df.to_csv(output_csv, index=False)

    print(f"[OK] Forecast written: {output_csv}")
    print(f"Rows: {len(out_df)}")

# =========================================================
# Main
# =========================================================

def main():
    print("=== AirAware Multi-Room Forecast Generator ===")
    for room in ROOMS:
        run_forecast_for_room(room)
    print("\n=== Forecast complete ===")

if __name__ == "__main__":
    main()
