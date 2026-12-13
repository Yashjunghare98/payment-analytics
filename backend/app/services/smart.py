"""Health score, next-month budget outlook and category averages."""
import numpy as np
import pandas as pd


def _ok(df: pd.DataFrame) -> pd.DataFrame:
    return df[df["status"] == "SUCCESS"]


def _label(score: float) -> str:
    return ("Excellent" if score >= 80 else "Good" if score >= 65
            else "Fair" if score >= 50 else "Needs attention")


def health_score(df: pd.DataFrame, budgets: dict):
    """0-100 score from four parts. The weights are a design choice, not an industry standard."""
    ok = _ok(df)
    if ok.empty:
        return None
    months = sorted(ok["month"].unique())
    cur = months[-1]
    cur_cat = ok[ok["month"] == cur].groupby("category")["amount"].sum()
    comps = []

    # 1. Budget adherence (40 points)
    if budgets:
        ratios = []
        for cat, limit in budgets.items():
            spent = float(cur_cat.get(cat, 0))
            ratios.append(min(1.0, limit / spent) if spent > 0 else 1.0)
        within = sum(r >= 1.0 for r in ratios)
        pts, note = 40 * float(np.mean(ratios)), f"{within} of {len(ratios)} budgets within limit in {cur}"
    else:
        pts, note = 20.0, "No budgets set (neutral score)"
    comps.append(("Budget adherence", pts, 40, note))

    # 2. Spending stability (25 points): lower weekly variation is better
    weekly = ok.set_index("txn_time")["amount"].resample("W-SUN").sum()
    if len(weekly) > 4:
        weekly = weekly.iloc[1:-1]          # drop partial first and last weeks
    if len(weekly) >= 4 and weekly.mean() > 0:
        cv = float(weekly.std() / weekly.mean())
        pts, note = 25 * float(np.clip(1 - cv, 0, 1)), f"Weekly spend varies by {cv * 100:.0f}% around its average"
    else:
        pts, note = 12.5, "Not enough history (neutral score)"
    comps.append(("Spending stability", pts, 25, note))

    # 3. Payment reliability (20 points): fewer failed payments is better
    fail = float((df["status"] == "FAILED").mean())
    pts = 20 * float(np.clip(1 - fail / 0.15, 0, 1))
    comps.append(("Payment reliability", pts, 20, f"{fail * 100:.1f}% of payment attempts failed"))

    # 4. Spending trend (15 points): latest month vs the 3 months before it
    prior = months[-4:-1]
    if prior:
        totals = ok.groupby("month")["amount"].sum()
        base = float(totals[prior].mean())
        ratio = float(totals[cur] / base) if base > 0 else 1.0
        pts = 15 * float(np.clip(1 - (ratio - 1) / 0.5, 0, 1))
        note = f"{cur} spend is {ratio * 100:.0f}% of the previous {len(prior)}-month average"
    else:
        pts, note = 7.5, "Not enough history (neutral score)"
    comps.append(("Spending trend", pts, 15, note))

    score = sum(c[1] for c in comps)
    return {
        "score": round(score), "label": _label(score), "month": cur,
        "components": [{"name": n, "points": round(p, 1), "max": m, "note": t}
                       for n, p, m, t in comps],
    }


def next_month_outlook(df: pd.DataFrame, budgets: dict) -> list:
    """Projected next-month spend per budget = average of the last 3 months. A simple average, not a model."""
    ok = _ok(df)
    if ok.empty or not budgets:
        return []
    recent = sorted(ok["month"].unique())[-3:]
    if len(recent) < 2:
        return []
    pivot = (ok[ok["month"].isin(recent)].groupby(["category", "month"])["amount"]
             .sum().unstack(fill_value=0).reindex(columns=recent, fill_value=0))
    rows = []
    for cat, limit in budgets.items():
        vals = pivot.loc[cat].to_numpy() if cat in pivot.index else np.zeros(len(recent))
        proj = float(vals.mean())
        pct = proj / limit * 100
        rows.append({
            "category": cat, "limit": round(limit, 2), "projected": round(proj, 2),
            "used_pct": round(pct, 1),
            "months_over": int((vals > limit).sum()), "months_checked": len(recent),
            "status": "likely over" if proj > limit else "at risk" if pct >= 90 else "on track",
        })
    rows.sort(key=lambda r: r["used_pct"], reverse=True)
    return rows


def category_averages(df: pd.DataFrame, months: int = 6) -> list:
    ok = _ok(df)
    if ok.empty:
        return []
    ms = sorted(ok["month"].unique())[-months:]
    g = ok[ok["month"].isin(ms)].groupby("category")["amount"].sum() / len(ms)
    return [{"category": c, "monthly_avg": round(float(v), 2)}
            for c, v in g.sort_values(ascending=False).items()]