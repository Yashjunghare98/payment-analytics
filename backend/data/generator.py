import os
import numpy as np
import pandas as pd

rng = np.random.default_rng(42)

N_USERS = 50
START, END = "2025-01-01", "2026-11-30"

CATEGORIES = {
    "Food":          (["Swiggy", "Zomato", "Dominos", "Cafe Coffee Day", "Local Restaurant"], 350, 200, 0.28, [13, 20, 21, 22]),
    "Groceries":     (["BigBasket", "DMart", "Blinkit", "Zepto", "Local Kirana"], 700, 400, 0.18, [10, 11, 18, 19]),
    "Travel":        (["Uber", "Ola", "IRCTC", "RedBus", "Rapido"], 450, 350, 0.12, [8, 9, 18, 19]),
    "Shopping":      (["Amazon", "Flipkart", "Myntra", "Ajio", "Croma"], 1800, 1500, 0.12, [12, 20, 21, 22]),
    "Bills":         (["Electricity Board", "Jio", "Airtel", "Gas Agency", "Broadband"], 900, 500, 0.10, [10, 11, 17]),
    "Entertainment": (["Netflix", "BookMyShow", "Spotify", "Hotstar", "PVR"], 400, 250, 0.07, [19, 20, 21]),
    "Health":        (["Apollo Pharmacy", "Practo", "1mg", "Local Clinic"], 600, 450, 0.06, [10, 11, 17]),
    "Education":     (["Udemy", "Coursera", "College Fees", "Book Store"], 1200, 900, 0.04, [11, 15, 16]),
    "Fuel":          (["HP Petrol Pump", "Indian Oil", "Bharat Petroleum"], 1000, 400, 0.03, [8, 9, 18]),
}
CITIES = ["Nanded", "Pune", "Mumbai", "Nagpur", "Hyderabad", "Delhi", "Bengaluru", "Aurangabad"]
MODES = ["UPI", "Card", "Wallet", "NetBanking"]
MODE_P = [0.68, 0.18, 0.10, 0.04]


def generate():
    cat_names = list(CATEGORIES)
    cat_w = np.array([CATEGORIES[c][3] for c in cat_names])
    cat_w = cat_w / cat_w.sum()

    days = pd.date_range(START, END, freq="D")
    rows = []

    for uid in range(1, N_USERS + 1):
        city = rng.choice(CITIES)
        income_level = rng.choice([0.7, 1.0, 1.4, 2.0])
        txns_per_day = rng.uniform(0.8, 2.2)
        user_cat_bias = rng.dirichlet(np.ones(len(cat_names)) * 3)
        w = 0.5 * cat_w + 0.5 * user_cat_bias
        w = w / w.sum()

        for day in days:
            boost = 1.0
            if day.weekday() >= 5:
                boost += 0.35
            if day.day <= 5:
                boost += 0.30
            n = rng.poisson(txns_per_day * boost)

            for _ in range(n):
                cat = rng.choice(cat_names, p=w)
                merchants, mu, sd, _, peaks = CATEGORIES[cat]
                amount = max(10, rng.normal(mu, sd) * income_level)
                hour = int(rng.choice(peaks)) if rng.random() < 0.65 else int(rng.integers(7, 24))
                ts = day + pd.Timedelta(hours=hour, minutes=int(rng.integers(0, 60)))
                status = "FAILED" if rng.random() < 0.045 else "SUCCESS"

                rows.append({
                    "user_id": uid,
                    "merchant": rng.choice(merchants),
                    "category": cat,
                    "amount": round(float(amount), 2),
                    "txn_time": ts,
                    "payment_mode": rng.choice(MODES, p=MODE_P),
                    "status": status,
                    "city": city,
                    "is_injected_fraud": 0,
                })

    df = pd.DataFrame(rows)

    n_fraud = int(len(df) * 0.005)
    idx = rng.choice(df.index, n_fraud, replace=False)
    df.loc[idx, "amount"] = (df.loc[idx, "amount"] * rng.uniform(8, 25, n_fraud)).round(2)
    night = rng.choice([1, 2, 3, 4], n_fraud)
    df.loc[idx, "txn_time"] = [
        t.normalize() + pd.Timedelta(hours=int(h), minutes=int(rng.integers(0, 60)))
        for t, h in zip(df.loc[idx, "txn_time"], night)
    ]
    df.loc[idx, "city"] = rng.choice(["Dubai", "Singapore", "Unknown"], n_fraud)
    df.loc[idx, "is_injected_fraud"] = 1

    return df.sort_values("txn_time").reset_index(drop=True)


if __name__ == "__main__":
    os.makedirs("data/raw", exist_ok=True)
    df = generate()
    df.to_csv("data/raw/transactions.csv", index=False)
    print(f"Generated {len(df):,} transactions for {df.user_id.nunique()} users")
    print(df.head())
    print("\nCategory share:\n", df.category.value_counts(normalize=True).round(3))