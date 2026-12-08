#!/usr/bin/env python3
"""Penny Pilot budget analyzer. Offline, stdlib only. Reads bank CSV exports, prints JSON.

Usage:
  python3 analyze.py FILE.csv [FILE2.csv ...] [--limit 1500] [--as-of YYYY-MM-DD]
                     [--report all|month|week|year|plan|monthly-review]

Reports
  month           this month so far: % used, projection, daily ceiling, alerts, categories
  week            the last 7 days vs the 7 before
  year            year to date: total, each month vs limit, categories, top places
  plan            exact amount to cut to stay inside the limit + monthly savings opportunities
  monthly-review  the last complete month: total, vs limit, saved, categories, top places
  all (default)   everything above

Nothing is sent anywhere. Account numbers and long digit runs are masked in output.
Transfers, card payments and income are ignored so money is not double counted.
"""
import argparse, calendar, csv, json, math, re, sys
from collections import defaultdict
from datetime import date, datetime, timedelta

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
FIXED = {"Subscriptions", "Utilities", "Rent", "Insurance"}
ESSENTIAL = {"Groceries", "Transport", "Health"}
ESSENTIAL_WEIGHT = 0.35
SKIP_CAT = re.compile(r"transfer|credit card payment|^payment|loan|income|payroll|deposit", re.I)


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
            try:
                head = [h.strip().lower() for h in next(rd)]
            except StopIteration:
                continue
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
                cat = r[iC].strip() if iC >= 0 and len(r) > iC and r[iC].strip() else ""
                if cat and SKIP_CAT.search(cat):
                    continue  # transfers, card payments, income
                m = mask(r[iM].strip())[:60]
                rows.append({"date": d, "merchant": m, "category": cat or guess(m), "amount": round(a, 2),
                             "account": mask(r[iAc].strip()) if iAc >= 0 and len(r) > iAc else "imported"})
    return rows


# ---------- helpers ----------
def by(rows, key):
    d = defaultdict(float)
    for t in rows:
        d[t[key]] += t["amount"]
    return d


def in_month(rows, y, m):
    return [t for t in rows if t["date"].year == y and t["date"].month == m]


def prev_month(y, m, k=1):
    for _ in range(k):
        y, m = (y - 1, 12) if m == 1 else (y, m - 1)
    return y, m


def r2(x):
    return round(x + 0.0, 2)


def recurring(tx):
    g = defaultdict(list)
    for t in tx:
        g[t["merchant"].lower()].append(t)
    rec = {}
    for k, v in g.items():
        months = {(t["date"].year, t["date"].month) for t in v}
        amts = [t["amount"] for t in v]
        if (len(months) >= 2 or v[0]["category"] in FIXED) and max(amts) - min(amts) <= max(amts) * .06 + .01:
            rec[k] = max(v, key=lambda t: t["date"])
    return rec


def top_places(rows, n=5):
    d, c = by(rows, "merchant"), defaultdict(int)
    for t in rows:
        c[t["merchant"]] += 1
    return [{"place": k, "spent": r2(v), "visits": c[k]} for k, v in sorted(d.items(), key=lambda x: -x[1])[:n]]


def cat_table(rows, total=None):
    total = total if total is not None else sum(t["amount"] for t in rows)
    return [{"category": k, "spent": r2(v), "share_pct": round(v / total * 100) if total else 0}
            for k, v in sorted(by(rows, "category").items(), key=lambda x: -x[1])]


# ---------- reports ----------
def month_report(tx, limit, asof, rec):
    n = calendar.monthrange(asof.year, asof.month)[1]
    day = asof.day
    mon = in_month(tx, asof.year, asof.month)
    py, pm = prev_month(asof.year, asof.month)
    prev = in_month(tx, py, pm)
    spent = sum(t["amount"] for t in mon)
    exp_fixed = sum(t["amount"] for t in rec.values())
    fixed_sofar = sum(t["amount"] for t in mon if t["merchant"].lower() in rec)
    var_rate = (spent - fixed_sofar) / day
    projected = max(exp_fixed, fixed_sofar) + var_rate * n
    cm, cp = by(mon, "category"), by(prev, "category")
    cats = [{"category": c, "spent": r2(v),
             "vs_last_month_same_point_pct": round((v / (cp[c] * day / n) - 1) * 100) if cp.get(c) else None}
            for c, v in sorted(cm.items(), key=lambda x: -x[1])]
    used = round(spent / limit * 100)
    days_left = n - day + 1
    alerts = []
    if spent >= limit:
        alerts.append(f"OVER: ${spent - limit:,.0f} over your ${limit:,.0f} limit")
    elif used >= 80:
        alerts.append(f"80%+: {used}% used, ${limit - spent:,.0f} left for {days_left} days")
    elif used >= 50 and day <= 15:
        alerts.append(f"HALF: {used}% used by day {day}")
    if spent < limit < projected:
        over = projected - limit
        cross = None
        if var_rate > 0:
            dd = math.ceil((limit - max(exp_fixed - fixed_sofar, 0) - spent) / var_rate)
            if dd >= 0 and day + dd <= n:
                cross = date(asof.year, asof.month, day + dd).isoformat()
        alerts.append(f"PACE: heading for ${projected:,.0f}, ${over:,.0f} over" + (f"; you'd cross the limit around {cross}" if cross else ""))
    for c in cats:
        p = c["vs_last_month_same_point_pct"]
        if p is not None and p >= 35 and c["spent"] - cp[c["category"]] * day / n > 35:
            alerts.append(f"SPIKE: {c['category']} is {p}% above last month's pace")
    return {"as_of": str(asof), "limit": limit, "spent_month_to_date": r2(spent), "percent_used": used,
            "days_left": days_left, "projected_month_end": r2(projected),
            "projected_leftover": r2(max(0, limit - projected)),
            "daily_ceiling": r2(max(0, limit - spent) / days_left),
            "alerts": alerts, "categories": cats,
            "recurring": [{"merchant": t["merchant"], "amount": t["amount"]}
                          for t in sorted(rec.values(), key=lambda t: -t["amount"])]}


def week_report(tx, asof):
    wk = [t for t in tx if asof - timedelta(days=6) <= t["date"] <= asof]
    pwk = [t for t in tx if asof - timedelta(days=13) <= t["date"] < asof - timedelta(days=6)]
    big = max(wk, key=lambda t: t["amount"]) if wk else None
    return {"from": str(asof - timedelta(days=6)), "to": str(asof),
            "spent": r2(sum(t["amount"] for t in wk)), "previous_week": r2(sum(t["amount"] for t in pwk)),
            "top_categories": cat_table(wk)[:3],
            "biggest": {"merchant": big["merchant"], "amount": big["amount"], "date": str(big["date"])} if big else None,
            "no_spend_days": 7 - len({t["date"] for t in wk})}


def year_report(tx, limit, asof):
    yr = [t for t in tx if t["date"].year == asof.year]
    first = min((t["date"] for t in tx), default=asof)
    months = []
    for m in range(1, asof.month + 1):
        rows = in_month(yr, asof.year, m)
        if not rows and date(asof.year, m, 1) < first.replace(day=1):
            continue  # no data imported yet for that month
        s = sum(t["amount"] for t in rows)
        done = m < asof.month
        months.append({"month": f"{asof.year}-{m:02d}", "spent": r2(s), "complete": done,
                       "vs_limit": r2(limit - s), "status": ("under" if s <= limit else "over") if done else "in progress"})
    complete = [x for x in months if x["complete"]]
    total = sum(t["amount"] for t in yr)
    return {"year": asof.year, "data_from": str(max(first, date(asof.year, 1, 1))), "to": str(asof),
            "spent_year_to_date": r2(total),
            "average_per_complete_month": r2(sum(x["spent"] for x in complete) / len(complete)) if complete else None,
            "months_under_limit": sum(x["status"] == "under" for x in complete),
            "months_over_limit": sum(x["status"] == "over" for x in complete),
            "saved_vs_limit_complete_months": r2(sum(x["vs_limit"] for x in complete)),
            "months": months, "categories": cat_table(yr), "top_places": top_places(yr, 10)}


def monthly_review(tx, limit, asof):
    y, m = prev_month(asof.year, asof.month)
    rows = in_month(tx, y, m)
    if not rows:
        return None
    py, pm = prev_month(y, m)
    before = sum(t["amount"] for t in in_month(tx, py, pm))
    s = sum(t["amount"] for t in rows)
    return {"month": f"{y}-{m:02d}", "spent": r2(s), "limit": limit,
            "result": f"${limit - s:,.0f} under your limit" if s <= limit else f"${s - limit:,.0f} over your limit",
            "saved": r2(max(0, limit - s)), "vs_previous_month": r2(s - before) if before else None,
            "categories": cat_table(rows), "top_places": top_places(rows, 5),
            "no_spend_days": calendar.monthrange(y, m)[1] - len({t["date"] for t in rows})}


def plan(tx, limit, asof, rec, mrep):
    """Exact cuts to stay inside the limit this month, plus repeatable monthly savings."""
    n = calendar.monthrange(asof.year, asof.month)[1]
    day = asof.day
    rest = n - day  # days after today
    mon = in_month(tx, asof.year, asof.month)
    gap = mrep["projected_month_end"] - limit
    out = {"stay_in_limit": None, "monthly_savings_opportunities": [], "recurring_charges": None}
    flex = {c: v for c, v in by(mon, "category").items() if c not in FIXED}
    if gap > 0 and rest > 0:
        rem = {c: v / day * rest for c, v in flex.items()}
        # lean on optional spending first; essentials are trimmed more gently
        w = {c: r * (ESSENTIAL_WEIGHT if c in ESSENTIAL else 1) for c, r in rem.items()}
        tot = sum(w.values()) or 1
        cuts = []
        for c, r in sorted(rem.items(), key=lambda x: -w[x[0]]):
            cut = min(r * 0.8, gap * w[c] / tot)
            if cut >= 1:
                cuts.append({"category": c, "cut_this_month": math.ceil(cut),
                             "spend_cap_rest_of_month": math.floor(r - cut),
                             "weekly_cap": math.floor((r - cut) / rest * 7)})
        out["stay_in_limit"] = {
            "on_track": False, "cut_needed": math.ceil(gap), "per_day": math.ceil(gap / rest),
            "days_left": rest,
            "message": f"Cut ${math.ceil(gap):,} over the next {rest} days (about ${math.ceil(gap / rest)}/day) to finish at your ${limit:,.0f} limit.",
            "by_category": cuts}
    else:
        left = max(0, limit - mrep["projected_month_end"])
        out["stay_in_limit"] = {"on_track": True, "projected_leftover": math.floor(left),
                                "message": f"On track. Projected leftover ${math.floor(left):,}: move it to savings on the 1st."}
    # repeatable savings: match your best of the last 3 complete months in each flexible category
    hist = [prev_month(asof.year, asof.month, k) for k in (1, 2, 3)]
    hist = [(y, m) for (y, m) in hist if in_month(tx, y, m)]
    if len(hist) >= 2:
        per = {ym: by(in_month(tx, *ym), "category") for ym in hist}
        cats = {c for d in per.values() for c in d if c not in FIXED}
        opp = []
        for c in cats:
            vals = [per[ym].get(c, 0) for ym in hist]
            avg, best = sum(vals) / len(vals), min(vals)
            if avg - best >= 10:
                opp.append({"category": c, "average_month": math.floor(avg), "best_month": math.floor(best),
                            "save_per_month": math.floor(avg - best), "save_per_year": math.floor(avg - best) * 12})
        opp.sort(key=lambda x: -x["save_per_month"])
        out["monthly_savings_opportunities"] = opp
        out["total_save_per_month"] = sum(x["save_per_month"] for x in opp)
        out["total_save_per_year"] = sum(x["save_per_year"] for x in opp)
    subs = list(rec.values())
    if subs:
        mt = sum(t["amount"] for t in subs)
        out["recurring_charges"] = {"count": len(subs), "per_month": r2(mt), "per_year": r2(mt * 12),
                                "tip": "Cancel any you haven't used in 30 days."}
    return out


def analyze(tx, limit, asof, report="all"):
    tx = [t for t in tx if t["date"] <= asof]
    rec = recurring(tx)
    mrep = month_report(tx, limit, asof, rec)
    res = {}
    if report in ("all", "month"):
        res.update(mrep)
    if report in ("all", "week"):
        res["week"] = week_report(tx, asof)
    if report in ("all", "year"):
        res["year_to_date"] = year_report(tx, limit, asof)
    if report in ("all", "plan"):
        res["savings_plan"] = plan(tx, limit, asof, rec, mrep)
    if report in ("all", "monthly-review"):
        res["last_month_review"] = monthly_review(tx, limit, asof)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--limit", type=float, default=1500)
    ap.add_argument("--as-of", help="YYYY-MM-DD (default: latest transaction date)")
    ap.add_argument("--report", default="all", choices=["all", "month", "week", "year", "plan", "monthly-review"])
    a = ap.parse_args()
    tx = read(a.files)
    if not tx:
        sys.exit("No spending rows found.")
    asof = date.fromisoformat(a.as_of) if a.as_of else max(t["date"] for t in tx)
    print(json.dumps(analyze(tx, a.limit, asof, a.report), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
