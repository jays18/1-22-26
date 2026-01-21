# web/api.py
"""
Flask API for AirAware dashboard (room-aware).

Provides:
- /                     -> Live dashboard (index.html)
- /forecast             -> Baseline forecast dashboard (forecast.html)
- /forecast_ml          -> ML forecast dashboard (forecast_ml.html)
- /api/latest           -> Latest sensor data (per room)
- /api/forecast         -> Baseline forecast data (per room)
- /api/forecast_rf      -> Random Forest forecast data (per room)
- /api/forecast_rf/metrics -> Random Forest training metrics
"""

from pathlib import Path
import csv
import logging
import json
from datetime import datetime, timezone

from flask import Flask, jsonify, render_template, send_from_directory, request

# ---------------------------------------------------------------------
# App & logging
# ---------------------------------------------------------------------
logging.basicConfig(level=logging.INFO)
log = logging.getLogger("airaware.api")

BASE_DIR = Path(__file__).resolve().parents[1]

app = Flask(
    __name__,
    template_folder=str(Path(__file__).parent / "templates"),
    static_folder=str(Path(__file__).parent / "static"),
)

VALID_ROOMS = ("classroom", "laboratory")

# ---------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------
def _to_number(val):
    if val is None:
        return None
    val = str(val).strip()
    if val == "":
        return None
    try:
        return int(val)
    except ValueError:
        try:
            return float(val)
        except ValueError:
            return None


def parse_ts_utc(ts_str):
    if not ts_str:
        return None
    try:
        if ts_str.endswith("Z"):
            return datetime.fromisoformat(
                ts_str.replace("Z", "+00:00")
            ).astimezone(timezone.utc)
        return datetime.fromisoformat(ts_str).replace(tzinfo=timezone.utc)
    except Exception:
        return None


def air_log_path(room: str) -> Path:
    return BASE_DIR / f"air_log_{room}.csv"


def forecast_log_path(room: str) -> Path:
    return BASE_DIR / f"forecast_{room}.csv"


def forecast_rf_log_path(room: str) -> Path:
    return BASE_DIR / f"forecast_rf_{room}.csv"


def rf_metrics_path(room: str) -> Path:
    return BASE_DIR / "models" / f"rf_metrics_{room}.json"


def _read_last_valid_csv_row(path: Path):
    """
    Read LAST COMPLETE row from CSV.
    Skips half-written rows from live logging.
    """
    if not path.exists():
        log.warning("CSV not found: %s", path)
        return None

    with path.open("r", newline="") as f:
        rows = list(csv.DictReader(f))

    for row in reversed(rows):
        if (
            row.get("ts")
            and row.get("tempC")
            and row.get("humidity")
            and row.get("pressure_hPa")
        ):
            return row

    return None


def _read_forecast_csv(path: Path):
    if not path.exists():
        log.warning("Forecast CSV not found: %s", path)
        return []

    rows = []
    with path.open("r", newline="") as f:
        reader = csv.DictReader(f)
        for r in reader:
            row = {}
            for k, v in r.items():
                if k == "ts" or k.startswith("state_"):
                    row[k] = v
                else:
                    row[k] = _to_number(v)
            rows.append(row)

    return rows


# ---------------------------------------------------------------------
# Routes – Pages
# ---------------------------------------------------------------------
@app.route("/")
def index():
    return render_template("index.html")


@app.route("/forecast")
def forecast_page():
    return render_template("forecast.html")


@app.route("/forecast_ml")
def forecast_ml_page():
    return render_template("forecast_ml.html")


@app.route("/favicon.ico")
def favicon():
    static_dir = Path(__file__).parent / "static"
    ico = static_dir / "favicon.ico"
    if ico.exists():
        return send_from_directory(static_dir, "favicon.ico")
    return "", 404


# ---------------------------------------------------------------------
# API – LIVE DATA (ROOM-AWARE)
# ---------------------------------------------------------------------
@app.route("/api/latest")
def api_latest():
    room = request.args.get("room", "classroom").lower()

    if room not in VALID_ROOMS:
        return jsonify({
            "ok": False,
            "error": "Invalid room",
            "room": room,
        }), 400

    csv_path = air_log_path(room)
    row = _read_last_valid_csv_row(csv_path)

    if not row:
        return jsonify({
            "ok": True,
            "room": room,
            "data": {},
        })

    data = {k: _to_number(v) for k, v in row.items()}
    ts = parse_ts_utc(row.get("ts"))

    return jsonify({
        "ok": True,
        "room": room,
        "data": {
            "ts": ts.isoformat().replace("+00:00", "Z") if ts else None,

            "pm25": data.get("pm25"),
            "pm10": data.get("pm10"),
            "co_ppm": data.get("co_ppm"),
            "ppm135": data.get("ppm135"),
            "tempC": data.get("tempC"),
            "humidity": data.get("humidity"),
            "pressure_hPa": data.get("pressure_hPa"),
        }
    })


# ---------------------------------------------------------------------
# API – BASELINE FORECAST (ROOM-AWARE)
# ---------------------------------------------------------------------
@app.route("/api/forecast")
def api_forecast():
    room = request.args.get("room", "classroom").lower()

    if room not in VALID_ROOMS:
        return jsonify({
            "ok": False,
            "error": "Invalid room",
            "room": room,
        }), 400

    forecast_path = forecast_log_path(room)
    forecasts = _read_forecast_csv(forecast_path)

    return jsonify({
        "ok": True,
        "room": room,
        "count": len(forecasts),
        "latest": forecasts[0] if forecasts else None,
        "forecasts": forecasts,
    })


# ---------------------------------------------------------------------
# API – RANDOM FOREST FORECAST (ROOM-AWARE)
# ---------------------------------------------------------------------
@app.route("/api/forecast_rf")
def api_forecast_rf():
    room = request.args.get("room", "classroom").lower()

    if room not in VALID_ROOMS:
        return jsonify({
            "ok": False,
            "error": "Invalid room",
            "room": room,
        }), 400

    forecast_path = forecast_rf_log_path(room)
    forecasts = _read_forecast_csv(forecast_path)

    return jsonify({
        "ok": True,
        "model": "random_forest",
        "room": room,
        "count": len(forecasts),
        "latest": forecasts[0] if forecasts else None,
        "forecasts": forecasts,
    })


# ---------------------------------------------------------------------
# API – RANDOM FOREST METRICS
# ---------------------------------------------------------------------
@app.route("/api/forecast_rf/metrics")
def api_forecast_rf_metrics():
    room = request.args.get("room", "classroom").lower()

    if room not in VALID_ROOMS:
        return jsonify({
            "ok": False,
            "error": "Invalid room",
            "room": room,
        }), 400

    path = rf_metrics_path(room)

    if not path.exists():
        return jsonify({
            "ok": False,
            "error": "RF metrics not found",
            "room": room,
        }), 404

    with open(path, "r") as f:
        metrics = json.load(f)

    return jsonify({
        "ok": True,
        "model": "random_forest",
        "room": room,
        "metrics": metrics,
    })



# ---------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------
if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
