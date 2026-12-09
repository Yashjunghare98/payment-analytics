"""
ML pipeline. Run from backend folder:  python -m ml.train
Outputs: anomalies, user segments and forecast CSVs in data/processed/, models in ml/saved/
"""
import os
import warnings
import numpy as np
import pandas as pd
import joblib
from sklearn.ensemble import IsolationForest
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import precision_score, recall_score, f1_score, silhouette_score
from statsmodels.tsa.holtwinters import ExponentialSmoothing

warnings.filterwarnings("ignore")
os.makedirs("ml/saved", exist_ok=True)
CLEAN = "data/processed/transactions_clean.csv"


def load():
    df = pd.read_csv(CLEAN, parse_dates=["txn_time"])
    df["txn_id"] = df.index + 1
    return df


# ---------- 1. ANOMALY DETECTION ----------
def train_anomaly(df):
    d = df.copy()
    d["is_foreign_city"] = d["city"].isin(["Dubai", "Singapore", "Unknown"]).astype(int)
    d["log_amount"] = np.log1p(d["amount"])
    d["is_failed"] = (d["status"] == "FAILED").astype(int)
    features = ["log_amount", "amount_zscore", "hour", "is_night",
                "is_weekend", "is_foreign_city", "is_failed"]
    d["is_night"] = d["is_night"].astype(int)
    d["is_weekend"] = d["is_weekend"].astype(int)

    X = d[features]
    model = IsolationForest(n_estimators=200, contamination=0.006, random_state=42, n_jobs=-1)
    model.fit(X)
    d["pred"] = (model.predict(X) == -1).astype(int)
    d["anomaly_score"] = -model.score_samples(X)   # higher = more unusual

    y = d["is_injected_fraud"]
    p, r, f = precision_score(y, d["pred"]), recall_score(y, d["pred"]), f1_score(y, d["pred"])
    print("\n[Anomaly] Isolation Forest vs z-score baseline (P 0.69 / R 0.62)")
    print(f"   Precision: {p:.2f} | Recall: {r:.2f} | F1: {f:.2f}")

    def reason(row):
        bits = []
        if row.amount_zscore > 4: bits.append("amount far above user's normal")
        if row.is_night: bits.append("night-time payment")
        if row.is_foreign_city: bits.append("unusual location")
        return "; ".join(bits) or "unusual combination of features"

    out = d[d["pred"] == 1].copy()
    out["reason"] = out.apply(reason, axis=1)
    out[["txn_id", "user_id", "amount", "txn_time", "city", "anomaly_score", "reason"]] \
        .sort_values("anomaly_score", ascending=False) \
        .to_csv("data/processed/anomalies.csv", index=False)
    joblib.dump(model, "ml/saved/isolation_forest.pkl")
    print(f"   Saved {len(out)} flagged transactions")
    return {"precision": p, "recall": r, "f1": f}


# ---------- 2. USER SEGMENTATION ----------
def train_segments(df):
    ok = df[df["status"] == "SUCCESS"]
    u = ok.groupby("user_id").agg(
        total_spend=("amount", "sum"),
        avg_ticket=("amount", "mean"),
        txn_count=("amount", "count"),
        night_share=("is_night", "mean"),
        weekend_share=("is_weekend", "mean"),
    )
    X = StandardScaler().fit_transform(u)

    best_k, best_s = 2, -1
    for k in range(2, 7):
        s = silhouette_score(X, KMeans(n_clusters=k, n_init=10, random_state=42).fit_predict(X))
        if s > best_s:
            best_k, best_s = k, s
    km = KMeans(n_clusters=best_k, n_init=10, random_state=42).fit(X)
    u["segment_id"] = km.labels_

    # name segments by average spend rank
    rank = u.groupby("segment_id")["total_spend"].mean().rank().astype(int)
    names = {1: "Saver", 2: "Balanced", 3: "Big Spender", 4: "Premium", 5: "Elite", 6: "Elite+"}
    u["segment"] = u["segment_id"].map(lambda s: names[rank[s]])
    u.round(2).to_csv("data/processed/user_segments.csv")
    print(f"\n[Segments] Best k = {best_k} (silhouette {best_s:.2f})")
    print(u.groupby("segment")[["total_spend", "avg_ticket", "txn_count"]].mean().round(0))


# ---------- 3. 30-DAY FORECAST ----------
def train_forecast(df):
    ok = df[df["status"] == "SUCCESS"]
    daily = ok.set_index("txn_time")["amount"].resample("D").sum()
    train, test = daily[:-30], daily[-30:]

    def fit(series):
        return ExponentialSmoothing(series, trend="add", seasonal="add",
                                    seasonal_periods=7).fit()

    pred = fit(train).forecast(30)
    mape = (np.abs((test - pred) / test).mean()) * 100
    mae = np.abs(test - pred).mean()
    print(f"\n[Forecast] Holdout last 30 days -> MAPE: {mape:.1f}% | MAE: Rs {mae:,.0f}")

    future = fit(daily).forecast(30)
    pd.DataFrame({"date": future.index, "forecast": future.values.round(0)}) \
        .to_csv("data/processed/forecast.csv", index=False)
    print("   Saved 30-day forecast")


if __name__ == "__main__":
    data = load()
    train_anomaly(data)
    train_segments(data)
    train_forecast(data)
    print("\nML pipeline complete.")