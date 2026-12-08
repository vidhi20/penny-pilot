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
  subscriptions   every autopay/subscription: card or account, amount, how often, next charge, cancel link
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


# ---------- autopays & subscriptions ----------
# Official manage/cancel pages only (checked by hand). Never search for cancel links: scam sites copy them.
CANCEL = [
    (r"netflix", "Netflix", "https://www.netflix.com/cancelplan"),
    (r"spotify", "Spotify", "https://www.spotify.com/account/subscription/"),
    (r"hulu", "Hulu", "https://secure.hulu.com/account"),
    (r"disney", "Disney+", "https://www.disneyplus.com/account"),
    (r"amazon prime|prime video|amzn prime|prime membership", "Amazon Prime", "https://www.amazon.com/gp/primecentral"),
    (r"apple\.com/bill|itunes|apple music|apple tv|icloud", "Apple (App Store, iCloud, Apple Music)", "https://apps.apple.com/account/subscriptions"),
    (r"youtube", "YouTube Premium", "https://www.youtube.com/paid_memberships"),
    (r"google one|google storage", "Google One", "https://one.google.com/storage"),
    (r"google play", "Google Play subscriptions", "https://play.google.com/store/account/subscriptions"),
    (r"adobe", "Adobe", "https://account.adobe.com/plans"),
    (r"openai|chatgpt", "ChatGPT", "https://help.openai.com/en/articles/7232927-how-do-i-cancel-my-chatgpt-plus-subscription"),
    (r"microsoft|xbox|office 365|m365", "Microsoft / Xbox", "https://account.microsoft.com/services"),
    (r"dropbox", "Dropbox", "https://www.dropbox.com/account/plan"),
    (r"linkedin", "LinkedIn Premium", "https://www.linkedin.com/premium/manage/"),
    (r"audible", "Audible", "https://www.audible.com/account/overview"),
    (r"paramount", "Paramount+", "https://www.paramountplus.com/account/"),
    (r"peacock", "Peacock", "https://www.peacocktv.com/account"),
    (r"\bmax\b|hbo", "Max", "https://www.max.com/account"),
    (r"duolingo", "Duolingo", "https://www.duolingo.com/settings/subscription"),
    (r"canva", "Canva", "https://www.canva.com/settings/billing-and-teams"),
    (r"uber one", "Uber One", "https://www.uber.com/us/en/u/uber-one/"),
    (r"dashpass|doordash", "DoorDash DashPass", "https://www.doordash.com/dashpass/"),
    (r"instacart", "Instacart+", "https://www.instacart.com/store/account/instacart-plus"),
    (r"nytimes|new york times", "The New York Times", "https://www.nytimes.com/account"),
    (r"patreon", "Patreon", "https://www.patreon.com/settings/memberships"),
    (r"playstation|psn|sony interactive", "PlayStation Plus", "https://store.playstation.com/subscriptions"),
    (r"grammarly", "Grammarly", "https://account.grammarly.com/subscription"),
    (r"anthropic|claude\.ai", "Claude", "https://claude.ai/settings/billing"),
]
BILL_CATS = {"Utilities", "Rent", "Insurance"}
FREQ = [("weekly", 5, 9, 7), ("every 2 weeks", 12, 16, 14), ("monthly", 26, 35, 30),
        ("quarterly", 84, 98, 91), ("yearly", 350, 380, 365)]


def norm(m):
    m = m.lower().split("*")[0]  # "AMZN Prime*AB12" -> "amzn prime"
    m = re.sub(r"[•#\d]+", " ", m)
    m = re.sub(r"\b(inc|llc|com|www|pos|ach|debit|purchase|recurring|payment|autopay)\b|[^a-z+& ]", " ", m)
    return " ".join(m.split()[:3]) or m.strip()


def add_months(d, k):
    y, mo = d.year + (d.month - 1 + k) // 12, (d.month - 1 + k) % 12 + 1
    return date(y, mo, min(d.day, calendar.monthrange(y, mo)[1]))


def cancel_info(merchant):
    for rx, name, url in CANCEL:
        if re.search(rx, merchant, re.I):
            return {"service": name, "url": url}
    return None


def subscriptions(tx, asof, cancelled=None):
    """Recurring charges (subscriptions and autopay bills), per card/account."""
    cancelled = cancelled or {}
    g = defaultdict(list)
    for t in tx:
        g[(norm(t["merchant"]), t["account"])].append(t)
    out = []
    for (key, acct), v in g.items():
        v.sort(key=lambda t: t["date"])
        if len(v) < 2:
            continue
        gaps = [(b["date"] - a["date"]).days for a, b in zip(v, v[1:])]
        med = sorted(gaps)[len(gaps) // 2]
        f = next((x for x in FREQ if x[1] <= med <= x[2]), None)
        if not f or (f[3] <= 14 and len(v) < 3):
            continue
        amts = [t["amount"] for t in v[-6:]]
        mean = sum(amts) / len(amts)
        spread = (max(amts) - min(amts)) / mean if mean else 1
        cat = v[-1]["category"]
        is_bill = cat in BILL_CATS
        steps = sum(abs(b - a) > max(1, a * .03) for a, b in zip(amts, amts[1:]))
        if not is_bill and not ((steps == 0 or (steps == 1 and len(amts) >= 3)) and spread <= .5):
            continue  # amounts vary: regular shopping, not a subscription (one price change is fine)
        if is_bill and spread > .6:
            continue
        ok = sum(f[1] <= x <= f[2] for x in gaps[-5:]) >= max(1, len(gaps[-5:]) - 1)
        if not ok:
            continue
        last = v[-1]
        nxt = add_months(last["date"], {30: 1, 91: 3, 365: 12}[f[3]]) if f[3] >= 30 else last["date"] + timedelta(days=f[3])
        per_year = {7: 52, 14: 26, 30: 12, 91: 4, 365: 1}[f[3]]
        status = "active" if asof <= nxt + timedelta(days=max(5, f[3] // 4)) else "may have stopped"
        prev_amt = v[-3]["amount"] if len(v) >= 3 else v[-2]["amount"]  # catch a rise within the last 3 charges
        ci = cancel_info(last["merchant"])
        name = (ci or {}).get("service") or last["merchant"]
        c = cancelled.get(key)
        after = [t for t in v if c and t["date"] > date.fromisoformat(c)]
        out.append({
            "name": name, "merchant": last["merchant"], "key": key, "account": acct,
            "type": "autopay bill" if is_bill else "subscription", "category": cat,
            "amount": last["amount"], "frequency": f[0], "per_year": r2(last["amount"] * per_year),
            "last_charged": str(last["date"]), "next_expected": str(nxt), "status": status,
            "times_charged": len(v), "since": str(v[0]["date"]),
            "price_change": r2(last["amount"] - prev_amt) if abs(last["amount"] - prev_amt) >= max(1, prev_amt * .03) and not is_bill else None,
            "cancel": ci,
            "cancelled_on": c, "charged_after_cancel": [{"date": str(t["date"]), "amount": t["amount"]} for t in after],
        })
    out.sort(key=lambda x: (x["status"] != "active", -x["per_year"]))
    # same service billed on more than one card/account
    seen = defaultdict(list)
    for x in out:
        if x["status"] == "active":
            seen[x["key"]].append(x["account"])
    for x in out:
        x["also_on"] = [a for a in seen.get(x["key"], []) if a != x["account"]] or None
    active = [x for x in out if x["status"] == "active"]
    soon = [x for x in active if asof < date.fromisoformat(x["next_expected"]) <= asof + timedelta(days=7)]
    by_acct = defaultdict(float)
    for x in active:
        by_acct[x["account"]] += x["per_year"] / 12
    return {"active_count": len(active),
            "per_month": r2(sum(x["per_year"] for x in active) / 12), "per_year": r2(sum(x["per_year"] for x in active)),
            "by_account_per_month": {k: r2(v) for k, v in sorted(by_acct.items(), key=lambda kv: -kv[1])},
            "due_next_7_days": [{"name": x["name"], "amount": x["amount"], "date": x["next_expected"], "account": x["account"]} for x in soon],
            "price_increases": [{"name": x["name"], "change": x["price_change"], "account": x["account"]} for x in active if (x["price_change"] or 0) > 0],
            "duplicates": list({x["key"]: {"name": x["name"], "accounts": sorted([x["account"]] + x["also_on"])}
                                for x in active if x["also_on"]}.values()),
            "charged_after_cancel": [{"name": x["name"], "charges": x["charged_after_cancel"], "account": x["account"]} for x in out if x["charged_after_cancel"]],
            "items": out}


def analyze(tx, limit, asof, report="all", cancelled=None):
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
    if report in ("all", "subscriptions"):
        res["autopays_and_subscriptions"] = subscriptions(tx, asof, cancelled)
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+")
    ap.add_argument("--limit", type=float, default=1500)
    ap.add_argument("--as-of", help="YYYY-MM-DD (default: latest transaction date)")
    ap.add_argument("--report", default="all", choices=["all", "month", "week", "year", "plan", "monthly-review", "subscriptions"])
    a = ap.parse_args()
    tx = read(a.files)
    if not tx:
        sys.exit("No spending rows found.")
    asof = date.fromisoformat(a.as_of) if a.as_of else max(t["date"] for t in tx)
    print(json.dumps(analyze(tx, a.limit, asof, a.report), indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
