#!/usr/bin/env python3
"""Penny Pilot budget analyzer. Offline, stdlib only. Reads bank CSV exports, prints JSON.

Usage: python3 analyze.py FILE.csv [FILE2.csv ...] [--limit 1500] [--as-of YYYY-MM-DD]

Nothing is sent anywhere. Account numbers and long digit runs are masked in output.
"""
import argparse, csv, json, re, sys
from collections import defaultdict
from datetime import date, datetime, timedelta
import calendar

KW = {
    "Utilities": r"electric|water|power|internet|comcast|verizon|at&t|utility|phone",
    "Subscriptions": r"netflix|spotify|hulu|prime|icloud|subscription|gym|fitness|adobe|stream",
    "Groceries": r"grocer|market|co-?op|whole foods|trader joe|safeway|kroger|aldi|costco|walmart|heb",
    "Dining": r"cafe|coffee|restaurant|pizza|taco|burger|grill|doordash|uber ?eats|starbucks|chipotle|noodle|sushi",
    "Transport": r"uber|lyft|transit|metro|fuel|gas|shell|chevron|parking|toll",
    "Shopping": r"amazon|target|store|shop|mall|etsy|best ?buy|ikea",
    "Entertainment": r"cinema|movie|game|concert|ticket|theat|steam",
    "Health": r"pharm|clinic|dental|doctor|cvs|walgreens|health",
}
FIXED = {"Subscriptions", "Utilities"}


def mask(s):
    return re.sub(r"\d{5,}", lambda m: "•" * (len(m.group()) - 4) + m.group()[-4:], s)


def guess(m):
    for k, rx in KW.items():
        if re.search(rx, m, re.I):
            return k
    return "Other"


def to_date(s):
    s = (s or "").strip()
    for f in ("%Y-%m-%d", "%m/%d/%Y", "%m/%d/%y", "%d-%b-%Y", "%b %d, %Y"):
        try:
            return datetime.strptime(s[:12] if f == "%d-%b-%Y" else s, f).date()
        except ValueError:
            pass
    return None


def num(s):
    s = (s or "").replace("$", "").replace(",", "").strip()
    if s.startswith("(") and s.endswith(")"):
        s = "-" + s[1:-1]
    try:
        return float(s)
    except ValueError:
        return None


def read(paths):
    rows = []
    for p in paths:
        with open(p, newline="", encoding="utf-8-sig") as f:
            rd = csv.reader(f)
            head = [h.strip().lower() for h in next(rd)]
            ix = lambda rx: next((i for i, h in enumerate(head) if re.search(rx, h)), -1)
            iD, iM, iA = ix("date"), ix("desc|merchant|payee|name|memo"), ix(r"^amount|amt")
            iDeb, iC, iAc = ix("debit|withdraw"), ix("categ"), ix("account")
            if iD < 0 or iM < 0 or (iA < 0 and iDeb < 0):
                sys.exit(f"{p}: need date, description and amount (or debit) columns; found {head}")
            data = list(rd)
            vals = [num(r[iA]) for r in data if iA >= 0 and len(r) > iA]
            neg_is_spend = sum(v < 0 for v in vals if v) >= sum(v > 0 for v in vals if v)
            for r in data:
                d = to_date(r[iD]) if len(r) > iD else None
                if not d:
                    continue
                a = num(r[iA]) if iA >= 0 else num(r[iDeb])
                if a is None:
                    continue
                if iA >= 0:
                    a = -a if neg_is_spend else a
                if a <= 0:
                    continue  # income / refunds
                m = mask(r[iM].strip())[:60]
                cat = r[iC].strip() if iC >= 0 and r[iC].strip() else guess(m)
                rows.append({"date": d, "merchant": m, "category": cat, "amount": round(a, 2),
                             "account": mask(r[iAc].strip()) if iAc >= 0 else "imported"})
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--limit", type=float, default=1500)
    ap.add_argument("--as-of", help="YYYY-MM-DD (default: latest transaction date)")
    a = ap.parse_args()
    tx = read(a.files)
    if not tx:
        sys.exit("No spending rows found.")
    asof = date.fromisoformat(a.as_of) if a.as_of else max(t["date"] for t in tx)
    tx = [t for t in tx if t["date"] <= asof]
    n = calendar.monthrange(asof.year, asof.month)[1]
    mon = [t for t in tx if (t["date"].year, t["date"].month) == (asof.year, asof.month)]
    pm = (asof.replace(day=1) - timedelta(days=1))
    prev = [t for t in tx if (t["date"].year, t["date"].month) == (pm.year, pm.month)]

    # recurring = same merchant in 2+ months at ~same amount (or fixed categories)
    g = defaultdict(list)
    for t in tx:
        g[t["merchant"].lower()].append(t)
    rec = {}
    for k, v in g.items():
        months = {(t["date"].year, t["date"].month) for t in v}
        amts = [t["amount"] for t in v]
        if (len(months) >= 2 or v[0]["category"] in FIXED) and max(amts) - min(amts) <= max(amts) * .06 + .01:
            rec[k] = max(v, key=lambda t: t["date"])
    exp_fixed = sum(t["amount"] for t in rec.values())
    spent = sum(t["amount"] for t in mon)
    fixed_sofar = sum(t["amount"] for t in mon if t["merchant"].lower() in rec)
    day = asof.day
    var_rate = (spent - fixed_sofar) / day
    projected = max(exp_fixed, fixed_sofar) + var_rate * n

    def by_cat(rows):
        d = defaultdict(float)
        for t in rows:
            d[t["category"]] += t["amount"]
        return d

    cm, cp = by_cat(mon), by_cat(prev)
    cats = [{"category": c, "spent": round(v, 2),
             "vs_last_month_same_point_pct": round((v / (cp[c] * day / n) - 1) * 100) if cp.get(c) else None}
            for c, v in sorted(cm.items(), key=lambda x: -x[1])]
    wk = [t for t in tx if asof - timedelta(days=6) <= t["date"] <= asof]
    pwk = [t for t in tx if asof - timedelta(days=13) <= t["date"] < asof - timedelta(days=6)]
    big = max(wk, key=lambda t: t["amount"]) if wk else None
    used = round(spent / a.limit * 100)
    alerts = []
    if spent >= a.limit:
        alerts.append(f"OVER: {spent - a.limit:.0f} over the {a.limit:.0f} limit")
    elif used >= 80:
        alerts.append(f"80%+: {used}% used, {a.limit - spent:.0f} left for {n - day + 1} days")
    if spent < a.limit < projected:
        alerts.append(f"PACE: projected {projected:.0f} exceeds limit by {projected - a.limit:.0f}")
    print(json.dumps({
        "as_of": str(asof), "limit": a.limit, "spent_month_to_date": round(spent, 2), "percent_used": used,
        "days_left": n - day + 1, "projected_month_end": round(projected, 2),
        "projected_leftover": round(max(0, a.limit - projected), 2),
        "daily_ceiling": round(max(0, a.limit - spent) / (n - day + 1), 2),
        "alerts": alerts, "categories": cats,
        "recurring": [{"merchant": t["merchant"], "amount": t["amount"]} for t in sorted(rec.values(), key=lambda t: -t["amount"])],
        "week": {"spent": round(sum(t["amount"] for t in wk), 2), "previous_week": round(sum(t["amount"] for t in pwk), 2),
                 "biggest": {"merchant": big["merchant"], "amount": big["amount"]} if big else None,
                 "no_spend_days": 7 - len({t["date"] for t in wk})},
    }, indent=2))


if __name__ == "__main__":
    main()
