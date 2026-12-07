"""Train the 7-day BTC close forecaster and save model + metrics.

Model: GradientBoostingRegressor predicting next-day log return from lagged
returns, MA ratios and volatility; multi-step forecast is recursive.
Evaluation: hold out the last 7 days, forecast them recursively.
"""

import argparse
import json
import os
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor

from common import (
    FEATURE_COLS,
    FEATURES_PATH,
    HORIZON,
    METRICS_PATH,
    MODEL_DIR,
    MODEL_PATH,
    RAW_PATH,
    add_indicators,
    recursive_forecast,
)


def preprocess() -> pd.DataFrame:
    df = pd.read_csv(RAW_PATH)
    feat = add_indicators(df)
    os.makedirs(os.path.dirname(FEATURES_PATH), exist_ok=True)
    feat.to_csv(FEATURES_PATH, index=False)
    print(f"[preprocess] {len(feat)} rows -> {FEATURES_PATH}")
    return feat


def fit(feat: pd.DataFrame) -> GradientBoostingRegressor:
    d = feat.dropna(subset=FEATURE_COLS + ["ret"])
    # features at row t-1 -> return at row t
    X = d[FEATURE_COLS].iloc[:-1].reset_index(drop=True)
    y = d["ret"].iloc[1:].reset_index(drop=True)
    m = GradientBoostingRegressor(
        n_estimators=150, max_depth=3, learning_rate=0.05, subsample=0.8, random_state=42
    )
    m.fit(X, y)
    return m


def metrics(y_true, y_pred) -> dict:
    y_true, y_pred = np.asarray(y_true), np.asarray(y_pred)
    err = y_true - y_pred
    return {
        "mae": float(np.mean(np.abs(err))),
        "rmse": float(np.sqrt(np.mean(err**2))),
        "mape": float(np.mean(np.abs(err / y_true)) * 100),
    }


def train(mape_threshold: float = 15.0) -> dict:
    feat = preprocess()
    closes = feat["Close"].to_numpy()
    if len(closes) < 120:
        raise ValueError("Not enough data to train (need >= 120 rows)")

    # 1) evaluation: train without last 7 days, forecast them
    eval_model = fit(feat.iloc[:-HORIZON])
    pred = recursive_forecast(eval_model, closes[:-HORIZON], HORIZON)
    m = metrics(closes[-HORIZON:], pred)

    # 2) final model on all data
    final = fit(feat)
    passed = m["mape"] <= mape_threshold
    version = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    info = {
        **m,
        "threshold_mape": mape_threshold,
        "passed": passed,
        "model_version": version,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "last_data_date": str(feat["Date"].iloc[-1].date()),
        "n_rows": int(len(feat)),
    }
    os.makedirs(MODEL_DIR, exist_ok=True)
    if passed:
        joblib.dump(
            {
                "model": final,
                "version": version,
                "last_closes": closes[-60:].tolist(),
                "last_date": str(feat["Date"].iloc[-1].date()),
            },
            MODEL_PATH,
        )
        print(f"[train] model registered version={version}")
    else:
        print("[train] metrics below threshold - model NOT registered")
    with open(METRICS_PATH, "w") as f:
        json.dump(info, f, indent=2)
    print(json.dumps(info, indent=2))
    return info


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--mape-threshold", type=float, default=15.0)
    train(ap.parse_args().mape_threshold)
