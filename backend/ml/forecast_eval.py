"""Backtest weekly forecasting models. Run from backend:  python -m ml.forecast_eval"""
import json
import warnings

import numpy as np
import pandas as pd
from statsmodels.tsa.holtwinters import ExponentialSmoothing

from app.services.forecasting import WEEKLY_MODELS, weekly_series

warnings.filterwarnings("ignore")
CLEAN = "data/processed/transactions_clean.csv"
ANOM = "data/processed/anomalies.csv"
OUT = "data/processed/forecast_backtest.json"
HORIZON, FOLDS = 4, 12      # forecast 4 weeks ahead, from 12 different starting points


def daily_series(df):
    ok = df[df["status"] == "SUCCESS"]
    return ok.set_index("txn_time")["amount"].resample("D").sum()


def holt_winters_daily(daily, origin, h):
    """Your previous method: daily Holt-Winters, summed into weeks."""
    train = daily.loc[:origin]
    pred = ExponentialSmoothing(train, trend="add", seasonal="add",
                                seasonal_periods=7).fit().forecast(7 * h)
    return np.asarray(pred).reshape(h, 7).sum(axis=1)


def backtest(df):
    weekly, daily = weekly_series(df), daily_series(df)
    n = len(weekly)
    names = list(WEEKLY_MODELS) + ["holt_winters_daily"]
    apes = {m: [] for m in names}
    maes = {m: [] for m in names}

    for o in range(n - HORIZON - FOLDS + 1, n - HORIZON + 1):
        train, actual = weekly.iloc[:o], weekly.iloc[o:o + HORIZON].to_numpy()
        for m in names:
            try:
                if m == "holt_winters_daily":
                    pred = holt_winters_daily(daily, train.index[-1], HORIZON)
                else:
                    pred = WEEKLY_MODELS[m](train, HORIZON)
            except Exception:
                continue
            pred = np.clip(np.asarray(pred, dtype=float), 0, None)
            apes[m].append(np.abs(actual - pred) / actual)
            maes[m].append(np.abs(actual - pred))

    return {m: {"mape": round(float(np.concatenate(apes[m]).mean()) * 100, 1),
                "mae": round(float(np.concatenate(maes[m]).mean()))}
            for m in names if apes[m]}


def main():
    df = pd.read_csv(CLEAN, parse_dates=["txn_time"])
    df["txn_id"] = df.index + 1                      # same ids as ml/train.py
    flagged = set(pd.read_csv(ANOM)["txn_id"])
    scenarios = {"raw": df, "cleaned": df[~df["txn_id"].isin(flagged)]}

    out = {"horizon_weeks": HORIZON, "folds": FOLDS, "scenarios": {}}
    for name, d in scenarios.items():
        res = backtest(d)
        best = min(res, key=lambda m: res[m]["mape"])
        out["scenarios"][name] = {"results": res, "best": best}
        print(f"\n[{name}] {FOLDS} rolling windows, {HORIZON}-week horizon")
        for m, r in sorted(res.items(), key=lambda kv: kv[1]["mape"]):
            print(f"   {m:20s} MAPE {r['mape']:5.1f}%   MAE Rs {r['mae']:,}")

    raw = out["scenarios"]["raw"]["results"]
    out["selected_model"] = min((m for m in WEEKLY_MODELS if m in raw), key=lambda m: raw[m]["mape"])
    json.dump(out, open(OUT, "w"), indent=2)
    print("\nSelected model for the API:", out["selected_model"])


if __name__ == "__main__":
    main()