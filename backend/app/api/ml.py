import json
from app.services.forecasting import weekly_series, forecast_weekly, best_model_name, EVAL_FILE
from pathlib import Path
import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from statsmodels.tsa.holtwinters import ExponentialSmoothing
from app.core.database import get_db
from app.core.security import get_current_user
from app.models.models import User, Anomaly, Transaction, Merchant, Category
from app.services.analytics import load_df

router = APIRouter(prefix="/ml", tags=["ML"])
SEGMENT_FILE = Path(__file__).resolve().parents[2] / "data" / "processed" / "user_segments.csv"
EXPL_FILE = Path(__file__).resolve().parents[2] / "data" / "processed" / "anomaly_explanations.json"


def _explanations() -> dict:
    return json.loads(EXPL_FILE.read_text()) if EXPL_FILE.exists() else {}

@router.get("/anomalies")
def anomalies(limit: int = Query(50, ge=1, le=500), db: Session = Depends(get_db),
              user: User = Depends(get_current_user)):
    rows = (
        db.query(Anomaly.anomaly_score, Anomaly.reason, Transaction.id.label("txn_id"),
                 Transaction.amount, Transaction.txn_time, Transaction.city,
                 Merchant.name.label("merchant"), Category.name.label("category"))
        .join(Transaction, Anomaly.transaction_id == Transaction.id)
        .join(Merchant, Transaction.merchant_id == Merchant.id)
        .join(Category, Transaction.category_id == Category.id)
        .filter(Transaction.user_id == user.id)
        .order_by(Anomaly.anomaly_score.desc())
        .limit(limit).all()
    )
    
    expl = _explanations().get("by_txn", {})
    return [{
        "txn_id": r.txn_id, "merchant": r.merchant, "category": r.category,
        "amount": round(r.amount, 2), "city": r.city,
        "txn_time": r.txn_time.strftime("%Y-%m-%d %H:%M"),
        "anomaly_score": round(r.anomaly_score, 3), "reason": r.reason,
        "factors": expl.get(str(r.txn_id), {}).get("factors", []),
    } for r in rows]

@router.get("/anomaly-drivers")
def anomaly_drivers(user: User = Depends(get_current_user)):
    data = _explanations()
    if not data:
        raise HTTPException(404, "Run: python -m ml.explain")
    return {"method": data["method"], "drivers": data["global"]}

@router.get("/segment")
def segment(user: User = Depends(get_current_user)):
    if not SEGMENT_FILE.exists():
        raise HTTPException(404, "Segments not found. Run: python -m ml.train")
    seg = pd.read_csv(SEGMENT_FILE, index_col="user_id")
    if user.id not in seg.index:
        return {"segment": "Not enough data"}
    row = seg.loc[user.id]
    peers = seg[seg["segment"] == row["segment"]]
    return {
        "segment": row["segment"],
        "total_spend": float(row["total_spend"]),
        "avg_ticket": float(row["avg_ticket"]),
        "txn_count": int(row["txn_count"]),
        "peer_group_size": int(len(peers)),
        "peer_avg_spend": round(float(peers["total_spend"].mean()), 2),
    }


@router.get("/forecast")
def forecast(days: int = Query(30, ge=7, le=90),
             granularity: str = Query("daily", pattern="^(daily|weekly)$"),
             db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    df = load_df(db, user.id)
    ok = df[df["status"] == "SUCCESS"]
    if ok.empty:
        raise HTTPException(404, "No data to forecast")

    if granularity == "weekly":
        weekly = weekly_series(df)
        if len(weekly) < 4:
            raise HTTPException(404, "Need at least 4 full weeks of history")
        return forecast_weekly(weekly, 4, best_model_name())

    daily = ok.set_index("txn_time")["amount"].resample("D").sum()
    method = "holt-winters"
    try:
        if len(daily) < 28:
            raise ValueError("not enough history")
        pred = ExponentialSmoothing(daily, trend=None, seasonal="add",
                                    seasonal_periods=7).fit().forecast(days).clip(lower=0)
    except Exception:
        method = "moving-average"
        idx = pd.date_range(daily.index[-1] + pd.Timedelta(days=1), periods=days)
        pred = pd.Series(daily.tail(28).mean(), index=idx)

    return {
        "granularity": "daily",
        "method": method,
        "total_forecast": round(float(pred.sum()), 2),
        "history": [{"date": d.date().isoformat(), "spend": round(float(v), 2)}
                    for d, v in daily.tail(60).items()],
        "forecast": [{"date": d.date().isoformat(), "spend": round(float(v), 2)}
                     for d, v in pred.items()],
    }


@router.get("/forecast-eval")
def forecast_eval(user: User = Depends(get_current_user)):
    if not EVAL_FILE.exists():
        raise HTTPException(404, "Run: python -m ml.forecast_eval")
    return json.loads(EVAL_FILE.read_text())