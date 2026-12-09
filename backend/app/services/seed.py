"""Run from backend folder:  python -m app.services.seed"""
import pandas as pd

from app.core.database import SessionLocal, Base, engine
from app.core.security import hash_password
from app.models.models import User, Anomaly, Budget, Category


def seed():
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        # 1. Demo logins: user1@demo.com ... user50@demo.com, password demo1234
        pw = hash_password("demo1234")
        db.query(User).filter(User.email.like("%@demo.com")).update(
            {User.password_hash: pw}, synchronize_session=False)

        # 2. Anomalies from the ML step (txn_id matches the database id)
        db.query(Anomaly).delete()
        an = pd.read_csv("data/processed/anomalies.csv")
        db.bulk_insert_mappings(Anomaly, [
            {"transaction_id": int(r.txn_id), "anomaly_score": float(r.anomaly_score),
             "reason": r.reason} for r in an.itertuples()])

        # 3. Budgets = 105% of each user's average monthly spend per category
        db.query(Budget).delete()
        cat_id = {c.name: c.id for c in db.query(Category).all()}
        df = pd.read_csv("data/processed/transactions_clean.csv")
        ok = df[df["status"] == "SUCCESS"]
        monthly = ok.groupby(["user_id", "category", "month"])["amount"].sum().reset_index()
        avg = monthly.groupby(["user_id", "category"])["amount"].mean().reset_index()
        db.bulk_insert_mappings(Budget, [
            {"user_id": int(r.user_id), "category_id": cat_id[r.category],
             "monthly_limit": round(float(r.amount) * 1.05, -2)} for r in avg.itertuples()])

        db.commit()
        print(f"Seeded: {len(an)} anomalies, {len(avg)} budgets, demo password set.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()