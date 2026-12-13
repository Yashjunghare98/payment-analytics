"""Explain flagged transactions. Run from backend:  python -m ml.explain
Needs ml.train to have run first (model + anomalies.csv)."""
import json
import warnings

import joblib
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
CLEAN = "data/processed/transactions_clean.csv"
ANOM = "data/processed/anomalies.csv"
MODEL = "ml/saved/isolation_forest.pkl"
OUT = "data/processed/anomaly_explanations.json"

# must match ml/train.py exactly
FEATURES = ["log_amount", "amount_zscore", "hour", "is_night",
            "is_weekend", "is_foreign_city", "is_failed"]
NAMES = {"log_amount": "Large amount", "amount_zscore": "Unusual for this user",
         "hour": "Time of day", "is_night": "Night-time payment",
         "is_weekend": "Weekend payment", "is_foreign_city": "Unusual location",
         "is_failed": "Failed payment"}


def build_features(df):
    d = pd.DataFrame(index=df.index)
    d["log_amount"] = np.log1p(df["amount"])
    d["amount_zscore"] = df["amount_zscore"]
    d["hour"] = df["hour"]
    d["is_night"] = df["is_night"].astype(int)
    d["is_weekend"] = df["is_weekend"].astype(int)
    d["is_foreign_city"] = df["city"].isin(["Dubai", "Singapore", "Unknown"]).astype(int)
    d["is_failed"] = (df["status"] == "FAILED").astype(int)
    return d[FEATURES]


def shap_contributions(model, X_flag, X_ref):
    """Positive value = pushed the transaction toward 'anomaly'."""
    import shap
    ex = shap.TreeExplainer(model)
    sf, sr = ex.shap_values(X_flag), ex.shap_values(X_ref)
    # score_samples is LOWER for anomalies; if flagged rows sum lower, flip the sign
    sign = -1 if sf.sum(axis=1).mean() < sr.sum(axis=1).mean() else 1
    return sign * np.asarray(sf)


def occlusion_contributions(model, X_flag, X_all):
    """Fallback: replace one feature with its median and see how much the score rises."""
    base = model.score_samples(X_flag)
    out = np.zeros(X_flag.shape)
    med = X_all.median()
    for j, f in enumerate(FEATURES):
        X_mod = X_flag.copy()
        X_mod[f] = med[f]
        out[:, j] = model.score_samples(X_mod) - base   # higher = feature made it look more anomalous
    return out


def label(f, r):
    return {
        "log_amount": f"Large amount (Rs {r.amount:,.0f})",
        "amount_zscore": f"Amount is {abs(r.amount_zscore):.1f} standard deviations from this user's normal",
        "hour": f"Paid at {int(r.hour):02d}:00",
        "is_night": "Night-time payment (12 AM to 5 AM)",
        "is_weekend": "Weekend payment",
        "is_foreign_city": f"Unusual location ({r.city})",
        "is_failed": "Payment failed",
    }[f]


def main():
    df = pd.read_csv(CLEAN, parse_dates=["txn_time"])
    df["txn_id"] = df.index + 1                      # same ids as ml/train.py
    model = joblib.load(MODEL)
    flagged = set(pd.read_csv(ANOM)["txn_id"])

    X_all = build_features(df)
    mask = df["txn_id"].isin(flagged)
    X_flag, rows = X_all[mask], df[mask]
    X_ref = X_all[~mask].sample(500, random_state=0)

    try:
        contrib, method = shap_contributions(model, X_flag, X_ref), "SHAP (TreeExplainer)"
    except Exception as e:
        print("SHAP not available, using occlusion fallback:", type(e).__name__)
        contrib, method = occlusion_contributions(model, X_flag, X_all), "feature occlusion (fallback)"

    pos = np.clip(contrib, 0, None)                  # keep only what pushed toward 'anomaly'
    by_txn = {}
    for i, r in enumerate(rows.itertuples()):
        total = pos[i].sum()
        if total <= 0:
            continue
        top = np.argsort(pos[i])[::-1][:3]
        by_txn[str(int(r.txn_id))] = {"factors": [
            {"feature": FEATURES[j], "label": label(FEATURES[j], r),
             "share_pct": round(float(pos[i][j] / total * 100), 1)}
            for j in top if pos[i][j] > 0]}

    overall = pos.mean(axis=0)
    overall = overall / overall.sum() * 100
    global_ = sorted(({"feature": f, "name": NAMES[f], "share_pct": round(float(v), 1)}
                      for f, v in zip(FEATURES, overall)),
                     key=lambda x: -x["share_pct"])

    json.dump({"method": method, "global": global_, "by_txn": by_txn}, open(OUT, "w"), indent=2)
    print(f"\nExplained {len(by_txn)} flagged transactions using {method}\n")
    print("Overall drivers of anomaly flags:")
    for g in global_:
        print(f"   {g['name']:24s} {g['share_pct']:5.1f}%")


if __name__ == "__main__":
    main()