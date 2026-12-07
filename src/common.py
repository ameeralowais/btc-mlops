"""Shared paths, feature engineering and forecasting helpers."""

import os

import numpy as np
import pandas as pd

DATA_DIR = os.getenv("DATA_DIR", "data")
MODEL_DIR = os.getenv("MODEL_DIR", "models")
RAW_PATH = os.path.join(DATA_DIR, "btc_raw.csv")
FEATURES_PATH = os.path.join(DATA_DIR, "btc_features.csv")
MODEL_PATH = os.path.join(MODEL_DIR, "model.joblib")
METRICS_PATH = os.path.join(MODEL_DIR, "metrics.json")

HORIZON = 7
LAGS = 14
FEATURE_COLS = [f"ret_lag_{i}" for i in range(1, LAGS + 1)] + [
    "ma7_ratio",
    "ma30_ratio",
    "vol7",
    "vol30",
]


def add_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """Clean data and add technical indicators (MA7/MA30, volatility)."""
    df = df.copy()
    df["Date"] = pd.to_datetime(df["Date"])
    df = df.sort_values("Date").drop_duplicates("Date")
    df = df.dropna(subset=["Close"]).reset_index(drop=True)
    df["ret"] = np.log(df["Close"]).diff()
    df["ma7"] = df["Close"].rolling(7).mean()
    df["ma30"] = df["Close"].rolling(30).mean()
    df["vol7"] = df["ret"].rolling(7).std()
    df["vol30"] = df["ret"].rolling(30).std()
    df["ma7_ratio"] = df["Close"] / df["ma7"] - 1
    df["ma30_ratio"] = df["Close"] / df["ma30"] - 1
    for i in range(1, LAGS + 1):
        df[f"ret_lag_{i}"] = df["ret"].shift(i - 1)
    return df


def feature_row(df_feat: pd.DataFrame) -> np.ndarray:
    """Feature vector for predicting the day after the last row."""
    return df_feat.iloc[[-1]][FEATURE_COLS].to_numpy()


def recursive_forecast(model, closes, days=HORIZON):
    """Forecast `days` ahead by feeding predicted returns back as lags."""
    closes = list(map(float, closes))
    for _ in range(days):
        s = pd.Series(closes)
        r = np.log(s).diff()
        row = {f"ret_lag_{i}": r.iloc[-i] for i in range(1, LAGS + 1)}
        row["ma7_ratio"] = s.iloc[-1] / s.iloc[-7:].mean() - 1
        row["ma30_ratio"] = s.iloc[-1] / s.iloc[-30:].mean() - 1
        row["vol7"] = r.iloc[-7:].std()
        row["vol30"] = r.iloc[-30:].std()
        x = pd.DataFrame([row])[FEATURE_COLS]
        pred_ret = float(model.predict(x)[0])
        closes.append(closes[-1] * float(np.exp(pred_ret)))
    return closes[-days:]
