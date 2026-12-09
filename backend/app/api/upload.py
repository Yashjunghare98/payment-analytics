import pandas as pd
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user
from app.models.models import User, Category, Merchant, Transaction

router = APIRouter(tags=["Upload"])
REQUIRED = ["txn_time", "amount", "category", "merchant", "payment_mode", "status", "city"]
MODES = {"UPI": "UPI", "CARD": "Card", "WALLET": "Wallet", "NETBANKING": "NetBanking"}


@router.post("/upload")
def upload_csv(file: UploadFile = File(...), db: Session = Depends(get_db),
               user: User = Depends(get_current_user)):
    if not (file.filename or "").lower().endswith(".csv"):
        raise HTTPException(400, "Please upload a .csv file")
    try:
        df = pd.read_csv(file.file)
    except Exception:
        raise HTTPException(400, "Could not read the CSV file")

    df.columns = [c.strip().lower() for c in df.columns]
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise HTTPException(400, f"Missing columns: {missing}")

    received = len(df)
    df = df[REQUIRED].drop_duplicates()
    df["txn_time"] = pd.to_datetime(df["txn_time"], errors="coerce")
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    df = df.dropna(subset=["txn_time", "amount", "category", "merchant"])
    df = df[df["amount"] > 0].copy()

    df["category"] = df["category"].astype(str).str.strip().str.title()
    df["merchant"] = df["merchant"].astype(str).str.strip()
    df["city"] = df["city"].fillna("Unknown").astype(str).str.strip()
    df["payment_mode"] = (df["payment_mode"].astype(str).str.strip().str.upper()
                          .map(MODES).fillna("UPI"))
    df["status"] = df["status"].astype(str).str.strip().str.upper()
    df.loc[~df["status"].isin(["SUCCESS", "FAILED"]), "status"] = "SUCCESS"

    cats = {c.name: c.id for c in db.query(Category).all()}
    for name in df["category"].unique():
        if name not in cats:
            c = Category(name=name)
            db.add(c)
            db.flush()
            cats[name] = c.id

    mers = {(m.name, m.category_id): m.id for m in db.query(Merchant).all()}
    records = []
    for r in df.itertuples(index=False):
        cid = cats[r.category]
        key = (r.merchant, cid)
        if key not in mers:
            m = Merchant(name=r.merchant, category_id=cid, city=r.city)
            db.add(m)
            db.flush()
            mers[key] = m.id
        records.append({
            "user_id": user.id, "merchant_id": mers[key], "category_id": cid,
            "amount": float(r.amount), "txn_time": r.txn_time.to_pydatetime(),
            "payment_mode": r.payment_mode, "status": r.status, "city": r.city,
            "hour": int(r.txn_time.hour), "weekday": int(r.txn_time.day_of_week),
            "is_weekend": bool(r.txn_time.day_of_week >= 5),
        })
    db.bulk_insert_mappings(Transaction, records)
    db.commit()
    return {"rows_received": received, "rows_loaded": len(records),
            "rows_rejected": received - len(records)}