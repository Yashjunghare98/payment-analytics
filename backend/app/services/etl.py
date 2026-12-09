"""
ETL pipeline: raw CSV -> cleaned data -> database.
Run from backend folder:  python -m app.services.etl
"""
import pandas as pd
from sqlalchemy import text
from app.core.database import engine, SessionLocal, Base
from app.models.models import User, Category, Merchant, Transaction
import app.models.models  # noqa: registers tables

RAW_PATH = "data/raw/transactions.csv"
CLEAN_PATH = "data/processed/transactions_clean.csv"


# ---------- EXTRACT ----------
def extract(path: str = RAW_PATH) -> pd.DataFrame:
    df = pd.read_csv(path, parse_dates=["txn_time"])
    print(f"[Extract] Rows read: {len(df):,}")
    return df


# ---------- TRANSFORM ----------
def transform(df: pd.DataFrame) -> pd.DataFrame:
    report = {"raw_rows": len(df)}

    # 1. Remove exact duplicates
    df = df.drop_duplicates()
    report["after_dedup"] = len(df)

    # 2. Drop rows missing critical fields
    df = df.dropna(subset=["user_id", "amount", "txn_time", "category"])

    # 3. Remove invalid amounts
    df = df[df["amount"] > 0]
    report["after_validation"] = len(df)

    # 4. Standardize text columns
    for col in ["category", "merchant", "city", "payment_mode", "status"]:
        df[col] = df[col].astype(str).str.strip()
    df["category"] = df["category"].str.title()
    df["payment_mode"] = df["payment_mode"].str.upper().replace({"NETBANKING": "NetBanking", "CARD": "Card", "WALLET": "Wallet"})
    df["status"] = df["status"].str.upper()

    # 5. Feature engineering
    df["hour"] = df["txn_time"].dt.hour
    df["weekday"] = df["txn_time"].dt.day_of_week
    df["is_weekend"] = df["weekday"] >= 5
    df["month"] = df["txn_time"].dt.to_period("M").astype(str)
    df["is_night"] = df["hour"].between(0, 5)

    # 6. Per-user z-score: how unusual is this amount for this user?
    grp = df.groupby("user_id")["amount"]
    df["amount_zscore"] = ((df["amount"] - grp.transform("mean")) / grp.transform("std")).round(3)

    df = df.sort_values("txn_time").reset_index(drop=True)
    report["final_rows"] = len(df)

    print("[Transform] Data quality report:")
    for k, v in report.items():
        print(f"   {k}: {v:,}")
    return df


# ---------- LOAD ----------
def load(df: pd.DataFrame) -> None:
    Base.metadata.drop_all(bind=engine)   # fresh start for dev
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        # Categories
        cat_map = {}
        for name in sorted(df["category"].unique()):
            c = Category(name=name)
            db.add(c)
            db.flush()
            cat_map[name] = c.id

        # Merchants
        mer_map = {}
        for (m, cat), _ in df.groupby(["merchant", "category"]):
            mer = Merchant(name=m, category_id=cat_map[cat])
            db.add(mer)
            db.flush()
            mer_map[(m, cat)] = mer.id

        # Users (demo password hash placeholder; real auth comes in the API step)
        for uid in sorted(df["user_id"].unique()):
            db.add(User(id=int(uid), name=f"User {uid}",
                        email=f"user{uid}@demo.com", password_hash="demo"))
        db.commit()

        # Transactions (bulk insert for speed)
        records = [
            {
                "user_id": int(r.user_id),
                "merchant_id": mer_map[(r.merchant, r.category)],
                "category_id": cat_map[r.category],
                "amount": float(r.amount),
                "txn_time": r.txn_time.to_pydatetime(),
                "payment_mode": r.payment_mode,
                "status": r.status,
                "city": r.city,
                "hour": int(r.hour),
                "weekday": int(r.weekday),
                "is_weekend": bool(r.is_weekend),
            }
            for r in df.itertuples(index=False)
        ]
        db.bulk_insert_mappings(Transaction, records)
        db.commit()
        print(f"[Load] Inserted {len(records):,} transactions into the database")
    finally:
        db.close()


def run_pipeline():
    import os
    os.makedirs("data/processed", exist_ok=True)
    raw = extract()
    clean = transform(raw)
    clean.to_csv(CLEAN_PATH, index=False)   # keep for notebooks and ML
    load(clean)
    print("ETL complete.")


if __name__ == "__main__":
    run_pipeline()