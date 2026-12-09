from datetime import date, datetime, time, timedelta

import pandas as pd
from sqlalchemy.orm import Session

from app.models.models import Transaction, Category, Merchant

COLS = ["id", "amount", "txn_time", "payment_mode", "status", "city",
        "hour", "weekday", "is_weekend", "category", "merchant"]


def load_df(db: Session, user_id: int, start: date | None = None, end: date | None = None,
            category: str | None = None, mode: str | None = None) -> pd.DataFrame:
    """Load ONE user's transactions (with optional filters) as a DataFrame."""
    q = (
        db.query(Transaction.id, Transaction.amount, Transaction.txn_time,
                 Transaction.payment_mode, Transaction.status, Transaction.city,
                 Transaction.hour, Transaction.weekday, Transaction.is_weekend,
                 Category.name, Merchant.name)
        .join(Category, Transaction.category_id == Category.id)
        .join(Merchant, Transaction.merchant_id == Merchant.id)
        .filter(Transaction.user_id == user_id)
    )
    if start:
        q = q.filter(Transaction.txn_time >= datetime.combine(start, time.min))
    if end:
        q = q.filter(Transaction.txn_time < datetime.combine(end + timedelta(days=1), time.min))
    if category:
        q = q.filter(Category.name == category)
    if mode:
        q = q.filter(Transaction.payment_mode == mode)

    df = pd.DataFrame([tuple(r) for r in q.all()], columns=COLS)
    df["txn_time"] = pd.to_datetime(df["txn_time"])
    df["month"] = df["txn_time"].dt.to_period("M").astype(str)
    return df