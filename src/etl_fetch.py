"""Fetch daily BTC-USD OHLCV data and store it as raw CSV.

Order of sources: yfinance -> CoinGecko -> (only with --synthetic) fake data.
"""

import argparse
import os
import sys

import numpy as np
import pandas as pd

from common import DATA_DIR, RAW_PATH


def fetch_yfinance(years: int) -> pd.DataFrame:
    import yfinance as yf

    df = yf.download("BTC-USD", period=f"{years}y", interval="1d", auto_adjust=True, progress=False)
    if df is None or df.empty:
        raise RuntimeError("yfinance returned no data")
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    df = df.reset_index()[["Date", "Open", "High", "Low", "Close", "Volume"]]
    return df


def fetch_coingecko(years: int) -> pd.DataFrame:
    import requests

    days = min(years * 365, 365)  # free API limit
    url = "https://api.coingecko.com/api/v3/coins/bitcoin/market_chart"
    r = requests.get(
        url, params={"vs_currency": "usd", "days": days, "interval": "daily"}, timeout=30
    )
    r.raise_for_status()
    prices = r.json()["prices"]
    df = pd.DataFrame(prices, columns=["ts", "Close"])
    df["Date"] = pd.to_datetime(df["ts"], unit="ms").dt.normalize()
    df = df.drop_duplicates("Date")
    for c in ("Open", "High", "Low"):
        df[c] = df["Close"]
    df["Volume"] = 0.0
    return df[["Date", "Open", "High", "Low", "Close", "Volume"]]


def synthetic(n: int = 800, seed: int = 42) -> pd.DataFrame:
    """Random-walk prices - ONLY for offline tests / demos."""
    rng = np.random.default_rng(seed)
    close = 30000 * np.exp(np.cumsum(rng.normal(0.0005, 0.03, n)))
    dates = pd.date_range(end=pd.Timestamp.today().normalize(), periods=n)
    return pd.DataFrame(
        {
            "Date": dates,
            "Open": close,
            "High": close * 1.01,
            "Low": close * 0.99,
            "Close": close,
            "Volume": rng.uniform(1e9, 5e9, n),
        }
    )


def main(argv=None) -> str:
    p = argparse.ArgumentParser()
    p.add_argument("--years", type=int, default=3)
    p.add_argument("--synthetic", action="store_true", help="use fake data (offline testing only)")
    args = p.parse_args(argv)
    os.makedirs(DATA_DIR, exist_ok=True)

    df = None
    if args.synthetic:
        df = synthetic()
    else:
        for name, fn in (("yfinance", fetch_yfinance), ("coingecko", fetch_coingecko)):
            try:
                df = fn(args.years)
                print(f"[etl_fetch] source={name} rows={len(df)}")
                break
            except Exception as exc:  # noqa: BLE001
                print(f"[etl_fetch] {name} failed: {exc}", file=sys.stderr)
        if df is None:
            raise SystemExit("All data sources failed")
    df.to_csv(RAW_PATH, index=False)
    print(f"[etl_fetch] saved {len(df)} rows -> {RAW_PATH}")
    return RAW_PATH


if __name__ == "__main__":
    main()
