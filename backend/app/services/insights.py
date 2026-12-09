import pandas as pd

ORDER = {"alert": 0, "warning": 1, "trend": 2, "tip": 3}


def _current_month_spend(df: pd.DataFrame):
    ok = df[df["status"] == "SUCCESS"]
    if ok.empty:
        return "", {}
    cur = ok["month"].max()
    return cur, ok[ok["month"] == cur].groupby("category")["amount"].sum().to_dict()


def budget_status(df: pd.DataFrame, budgets: dict) -> dict:
    month, spent = _current_month_spend(df)
    rows = []
    for cat, limit in budgets.items():
        s = float(spent.get(cat, 0))
        pct = s / limit * 100
        status = "over" if pct > 100 else "warning" if pct >= 80 else "ok"
        rows.append({"category": cat, "limit": round(limit, 2), "spent": round(s, 2),
                     "used_pct": round(pct, 1), "status": status})
    rows.sort(key=lambda r: r["used_pct"], reverse=True)
    return {"month": month, "budgets": rows}


def generate_insights(df: pd.DataFrame, budgets: dict) -> list[dict]:
    ok = df[df["status"] == "SUCCESS"]
    if ok.empty:
        return [{"type": "tip", "message": "No transactions yet. Upload a CSV to see insights."}]

    out = []
    months = sorted(ok["month"].unique())
    cur = months[-1]
    cur_cat = ok[ok["month"] == cur].groupby("category")["amount"].sum()

    # 1. Month-over-month change per category
    if len(months) >= 2:
        prev_cat = ok[ok["month"] == months[-2]].groupby("category")["amount"].sum()
        for cat, now in cur_cat.items():
            before = prev_cat.get(cat, 0)
            if before >= 1000:   # ignore tiny bases, they give silly percentages
                chg = (now - before) / before * 100
                if chg >= 300:
                    out.append({"type": "alert", "message":
                        f"{cat} spending is {now / before:.1f}x last month (Rs {now:,.0f} vs Rs {before:,.0f})."})
                elif chg >= 20:
                    out.append({"type": "alert", "message":
                        f"{cat} spending is up {chg:.0f}% vs last month (Rs {now:,.0f} vs Rs {before:,.0f})."})
                elif chg <= -20:
                    out.append({"type": "trend", "message":
                        f"{cat} spending is down {abs(chg):.0f}% vs last month. Nice work."})
        t_now, t_prev = cur_cat.sum(), prev_cat.sum()
        if t_prev > 0:
            chg = (t_now - t_prev) / t_prev * 100
            word = "up" if chg >= 0 else "down"
            out.append({"type": "trend", "message":
                f"Total spend in {cur} was Rs {t_now:,.0f}, {word} {abs(chg):.0f}% from last month."})

    # 2. Budget checks
    for cat, limit in budgets.items():
        spent = float(cur_cat.get(cat, 0))
        if spent > limit:
            out.append({"type": "alert", "message":
                f"You went over your {cat} budget by Rs {spent - limit:,.0f} in {cur}."})
        elif spent >= 0.8 * limit:
            out.append({"type": "warning", "message":
                f"You have used {spent / limit * 100:.0f}% of your {cat} budget in {cur}."})

    # 3. Habits
    top = cur_cat.idxmax()
    out.append({"type": "tip", "message":
        f"{top} is your biggest category in {cur}: {cur_cat[top] / cur_cat.sum() * 100:.0f}% of spend."})
    night_share = (ok["hour"] <= 5).mean() * 100
    if night_share > 10:
        out.append({"type": "tip", "message":
            f"{night_share:.0f}% of your payments happen between midnight and 5 AM."})
    fail = (df["status"] == "FAILED").mean() * 100
    if fail > 5:
        out.append({"type": "tip", "message":
            f"{fail:.1f}% of your payment attempts failed. Check your bank or payment mode."})

    out.sort(key=lambda x: ORDER[x["type"]])
    return out