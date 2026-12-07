"""Flask REST API serving the 7-day BTC close price forecast."""

import json
import logging
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import joblib
from flask import Flask, jsonify, request

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "src"))
sys.path.append(os.path.join(os.path.dirname(__file__), "src"))
from common import recursive_forecast  # noqa: E402

MODEL_DIR = os.getenv("MODEL_DIR", "models")
MODEL_PATH = os.path.join(MODEL_DIR, "model.joblib")
METRICS_PATH = os.path.join(MODEL_DIR, "metrics.json")
MODEL_STAGE = os.getenv("MODEL_STAGE", "production")
RELOAD_TOKEN = os.getenv("RELOAD_TOKEN", "")
MAX_DAYS = 30

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
log = logging.getLogger("btc-api")

app = Flask(__name__)
START = time.time()
STATE = {"bundle": None}


def load_model() -> bool:
    if not os.path.exists(MODEL_PATH):
        STATE["bundle"] = None
        return False
    STATE["bundle"] = joblib.load(MODEL_PATH)
    log.info("Loaded model version %s", STATE["bundle"]["version"])
    return True


load_model()


def err(msg, code):
    return jsonify({"error": msg}), code


@app.get("/health")
def health():
    b = STATE["bundle"]
    return jsonify(
        {
            "status": "ok",
            "uptime_seconds": round(time.time() - START, 1),
            "model_loaded": b is not None,
            "model_version": b["version"] if b else None,
            "stage": MODEL_STAGE,
        }
    )


@app.post("/predict")
def predict():
    try:
        if STATE["bundle"] is None:
            return err("model not loaded", 503)
        payload = request.get_json(silent=True)
        if payload is None:
            payload = {} if not request.data else None
        if payload is None or not isinstance(payload, dict):
            return err("body must be a JSON object", 400)

        days = payload.get("forecast_days", 7)
        if isinstance(days, bool) or not isinstance(days, int) or not 1 <= days <= MAX_DAYS:
            return err(f"forecast_days must be an integer in 1..{MAX_DAYS}", 400)

        closes = STATE["bundle"]["last_closes"]
        last_date = STATE["bundle"]["last_date"]
        hist = payload.get("history")
        if hist is not None:
            if (
                not isinstance(hist, list)
                or len(hist) < 31
                or not all(
                    isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 for v in hist
                )
            ):
                return err("history must be a list of >=31 positive numbers", 400)
            closes = hist
            last_date = datetime.now(timezone.utc).date().isoformat()

        preds = recursive_forecast(STATE["bundle"]["model"], closes, days)
        start = datetime.fromisoformat(last_date)
        dates = [(start + timedelta(days=i + 1)).date().isoformat() for i in range(days)]
        return jsonify(
            {
                "model_version": STATE["bundle"]["version"],
                "last_observed_date": last_date,
                "predictions": [
                    {"date": d, "predicted_close": round(p, 2)} for d, p in zip(dates, preds)
                ],
            }
        )
    except Exception:  # noqa: BLE001
        log.exception("prediction failed")
        return err("internal server error", 500)


@app.get("/metrics")
def metrics():
    if not os.path.exists(METRICS_PATH):
        return err("no metrics available yet", 404)
    with open(METRICS_PATH) as f:
        return jsonify(json.load(f))


@app.post("/reload")
def reload_model():
    """Called by Airflow after retraining to re-read model weights."""
    if RELOAD_TOKEN and request.headers.get("X-Reload-Token") != RELOAD_TOKEN:
        return err("unauthorized", 401)
    ok = load_model()
    return (
        jsonify({"reloaded": True, "model_version": STATE["bundle"]["version"]})
        if ok
        else err("model file not found", 404)
    )


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.getenv("PORT", 5000)))
