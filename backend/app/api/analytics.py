from fastapi.responses import Response
from datetime import date

import pandas as pd
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.models import User
from app.services.analytics import load_df

router = APIRouter(prefix="/analytics", tags=["Analytics"])


def get_df(start: date | None = None, end: date | None = None,
           category: str | None = None, mode: str | None = None,
           db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> pd.DataFrame:
    """Shared filters (date range, category, payment mode) for every analytics endpoint."""
    return load_df(db, user.id, start, end, category, mode)


def _success(df):
    return df[df["status"] == "SUCCESS"]


@router.get("/summary")
def summary(df: pd.DataFrame = Depends(get_df)):
    if df.empty:
        return {"total_spend": 0, "transactions": 0, "avg_ticket": 0, "failure_rate_pct": 0,
                "top_category": None, "top_merchant": None, "first_txn": None, "last_txn": None}
    ok = _success(df)
    cat = ok.groupby("category")["amount"].sum()
    mer = ok.groupby("merchant")["amount"].sum()
    return {
        "total_spend": round(float(ok["amount"].sum()), 2),
        "transactions": int(len(df)),
        "avg_ticket": round(float(ok["amount"].mean()), 2) if len(ok) else 0,
        "failure_rate_pct": round(float((df["status"] == "FAILED").mean() * 100), 2),
        "top_category": cat.idxmax() if len(cat) else None,
        "top_merchant": mer.idxmax() if len(mer) else None,
        "first_txn": df["txn_time"].min().date().isoformat(),
        "last_txn": df["txn_time"].max().date().isoformat(),
    }


@router.get("/monthly")
def monthly(df: pd.DataFrame = Depends(get_df)):
    g = _success(df).groupby("month").agg(spend=("amount", "sum"), txns=("amount", "count")).reset_index()
    return g.round(2).to_dict("records")


@router.get("/categories")
def categories(df: pd.DataFrame = Depends(get_df)):
    g = _success(df).groupby("category").agg(spend=("amount", "sum"), txns=("amount", "count")).reset_index()
    g["share_pct"] = g["spend"] / g["spend"].sum() * 100 if len(g) else 0
    return g.sort_values("spend", ascending=False).round(2).to_dict("records")


@router.get("/hourly")
def hourly(df: pd.DataFrame = Depends(get_df)):
    h = _success(df).groupby("hour").size().reindex(range(24), fill_value=0)
    return [{"hour": int(i), "txns": int(v)} for i, v in h.items()]


@router.get("/heatmap")
def heatmap(df: pd.DataFrame = Depends(get_df)):
    g = _success(df).groupby(["weekday", "hour"]).size().reset_index(name="txns")
    return g.to_dict("records")


@router.get("/payment-modes")
def payment_modes(df: pd.DataFrame = Depends(get_df)):
    if df.empty:
        return []
    g = df.groupby("payment_mode").agg(
        txns=("status", "size"),
        failure_rate_pct=("status", lambda s: (s == "FAILED").mean() * 100),
    ).reset_index()
    g["share_pct"] = g["txns"] / g["txns"].sum() * 100
    return g.round(2).to_dict("records")


@router.get("/top-merchants")
def top_merchants(limit: int = Query(10, ge=1, le=50), df: pd.DataFrame = Depends(get_df)):
    g = _success(df).groupby("merchant").agg(spend=("amount", "sum"), txns=("amount", "count")).reset_index()
    return g.sort_values("spend", ascending=False).head(limit).round(2).to_dict("records")


@router.get("/transactions")
def transactions(limit: int = Query(25, ge=1, le=200), offset: int = Query(0, ge=0),
                 df: pd.DataFrame = Depends(get_df)):
    d = df.sort_values("txn_time", ascending=False).iloc[offset:offset + limit].copy()
    d["txn_time"] = d["txn_time"].dt.strftime("%Y-%m-%d %H:%M")
    cols = ["id", "txn_time", "merchant", "category", "amount", "payment_mode", "status", "city"]
    return {"total": int(len(df)), "items": d[cols].to_dict("records")}
@router.get("/export")
def export_csv(df: pd.DataFrame = Depends(get_df)):
    d = df.sort_values("txn_time", ascending=False).copy()
    d["txn_time"] = d["txn_time"].dt.strftime("%Y-%m-%d %H:%M")
    cols = ["id", "txn_time", "merchant", "category", "amount", "payment_mode", "status", "city"]
    return Response(d[cols].to_csv(index=False), media_type="text/csv",
                    headers={"Content-Disposition": "attachment; filename=transactions.csv"})