"""Weekly forecasting models shared by the API and the backtest script."""
import json
import warnings
from pathlib import Path

import numpy as np
import pandas as pd
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.tsa.holtwinters import ExponentialSmoothing

EVAL_FILE = Path(__file__).resolve().parents[2] / "data" / "processed" / "forecast_backtest.json"


def weekly_series(df: pd.DataFrame) -> pd.Series:
    """Weekly successful spend (weeks end on Sunday). Partial first and last weeks are dropped."""
    ok = df[df["status"] == "SUCCESS"]
    if ok.empty:
        return pd.Series(dtype=float)
    s = ok.set_index("txn_time")["amount"].resample("W-SUN").sum()
    first, last = ok["txn_time"].min().normalize(), ok["txn_time"].max().normalize()
    if first > s.index[0] - pd.Timedelta(days=6):
        s = s.iloc[1:]
    if len(s) and last < s.index[-1].normalize():
        s = s.iloc[:-1]
    return s


# Each model: (training series, horizon) -> array of forecasts
def naive(train, h):
    return np.repeat(train.iloc[-1], h)


def moving_avg_8(train, h):
    return np.repeat(train.tail(8).mean(), h)


def ets(train, h):
    m = ExponentialSmoothing(train.values, trend=None, initialization_method="estimated").fit()
    return m.forecast(h)


def ets_damped(train, h):
    m = ExponentialSmoothing(train.values, trend="add", damped_trend=True,
                             initialization_method="estimated").fit()
    return m.forecast(h)


def arima_1_0_1(train, h):
    return ARIMA(train.values, order=(1, 0, 1)).fit().forecast(h)


WEEKLY_MODELS = {
    "naive": naive,
    "moving_avg_8": moving_avg_8,
    "ets": ets,
    "ets_damped": ets_damped,
    "arima_1_0_1": arima_1_0_1,
}


def best_model_name() -> str:
    """Model chosen by the last backtest (falls back to ets_damped)."""
    try:
        name = json.loads(EVAL_FILE.read_text())["selected_model"]
        return name if name in WEEKLY_MODELS else "ets_damped"
    except Exception:
        return "ets_damped"


def forecast_weekly(series: pd.Series, h: int = 4, model: str = "ets_damped") -> dict:
    if len(series) < 12:
        model = "moving_avg_8"          # too little history for fitted models
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            pred = WEEKLY_MODELS.get(model, ets_damped)(series, h)
    except Exception:
        model = "moving_avg_8"
        pred = moving_avg_8(series, h)
    pred = np.clip(np.asarray(pred, dtype=float), 0, None)

    # approximate 80% band from one-step errors of an 8-week moving average
    errs = (series - series.rolling(8).mean().shift(1)).dropna()
    band = 1.28 * float(errs.std()) if len(errs) > 2 else 0.0

    idx = pd.date_range(series.index[-1] + pd.Timedelta(days=7), periods=h, freq="7D")
    return {
        "granularity": "weekly",
        "model": model,
        "method": f"weekly {model}",
        "total_forecast": round(float(pred.sum()), 2),
        "history": [{"date": d.date().isoformat(), "spend": round(float(v), 2)}
                    for d, v in series.tail(26).items()],
        "forecast": [{"date": d.date().isoformat(), "spend": round(float(v), 2),
                      "lower": round(max(float(v) - band, 0), 2),
                      "upper": round(float(v) + band, 2)}
                     for d, v in zip(idx, pred)],
    }