#!/usr/bin/env python3
"""Penny Pilot: read-only bank sync through Plaid, plus weekly and monthly reports.
Python 3 standard library only. macOS (uses the Keychain, launchd and notifications).

  setup        save your Plaid keys in the macOS Keychain (typed by you, never shown)
  connect      open Plaid's sign-in page in your browser and link a bank (read-only)
  sync         fetch new transactions from every linked bank
  report       answer "how am I doing?" (month, week, year, plan, monthly-review, subscriptions or all)
  subscriptions  every autopay and subscription: which card/account, amount, how often, next charge
  cancel       open the OFFICIAL cancel page for one and watch for charges after you cancel
  privacy-check  confirm your data and keys are not exposed
  weekly       sync + weekly alert (notification + saved report)
  monthly      sync + last month's report + year to date (notification + saved report)
  schedule     install/remove the automatic weekly (Mon 9am) and monthly (1st, 9am) runs
  status       what is linked, last sync, schedule
  disconnect   unlink a bank at Plaid and delete its token (and optionally its data)

Security model
  * You type bank credentials only into Plaid's own page. This script never sees them.
  * Plaid keys and bank access tokens live in the macOS Keychain, never in files or git.
  * Access is read-only: the only Plaid product requested is "transactions".
  * Data is written to ~/PennyPilot (folder 700, files 600), outside any git repo.
  * The connect page is served on 127.0.0.1 only, with a one-time secret, and stops after use.
  * The only network calls go to Plaid's API. Analysis runs offline (analyze.py).
"""
import argparse, csv, getpass, io, json, os, re, secrets, shutil, subprocess, sys, time
import urllib.error, urllib.request, webbrowser
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import analyze as A  # noqa: E402

HOME = Path(os.environ.get("PENNY_PILOT_HOME", str(Path.home() / "PennyPilot")))
CFG, DATA, REPORTS, LOGS, APP = HOME / "config.json", HOME / "data", HOME / "reports", HOME / "logs", HOME / "app"
KC = os.environ.get("PENNY_PILOT_KEYCHAIN_SERVICE", "penny-pilot-plaid")
HOSTS = {"sandbox": "https://sandbox.plaid.com", "production": "https://production.plaid.com"}
LABEL = "com.pennypilot"


# ---------------- storage ----------------
def ensure_dirs():
    for d in (HOME, DATA, REPORTS, LOGS):
        d.mkdir(parents=True, exist_ok=True)
        os.chmod(d, 0o700)


def write_private(path, text):
    path = Path(path)
    tmp = path.with_suffix(path.suffix + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
        f.write(text)
    os.replace(tmp, path)


def load_cfg():
    if CFG.exists():
        return json.loads(CFG.read_text())
    return {"env": "production", "limit": 1500, "items": []}


def save_cfg(cfg):
    ensure_dirs()
    write_private(CFG, json.dumps(cfg, indent=2))


# ---------------- keychain ----------------
def kc_get(acct):
    r = subprocess.run(["security", "find-generic-password", "-s", KC, "-a", acct, "-w"],
                       capture_output=True, text=True)
    return r.stdout.strip() if r.returncode == 0 else None


def kc_set(acct, val):
    subprocess.run(["security", "add-generic-password", "-U", "-s", KC, "-a", acct, "-w", val],
                   check=True, capture_output=True)


def kc_del(acct):
    subprocess.run(["security", "delete-generic-password", "-s", KC, "-a", acct], capture_output=True)


# ---------------- Plaid API ----------------
def host(env):
    return os.environ.get("PENNY_PILOT_PLAID_URL") or HOSTS[env]


def plaid(env, path, body):
    cid, sec = kc_get("client_id"), kc_get("secret-" + env)
    if not cid or not sec:
        sys.exit(f"Plaid keys not found. Run:  python3 {Path(__file__).name} setup --env {env}")
    req = urllib.request.Request(host(env) + path, data=json.dumps(dict(body, client_id=cid, secret=sec)).encode(),
                                 headers={"Content-Type": "application/json", "Plaid-Version": "2020-09-14"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read())
        except Exception:
            err = {}
        raise PlaidError(err.get("error_code", str(e.code)), err.get("display_message") or err.get("error_message") or "")


class PlaidError(Exception):
    def __init__(self, code, msg):
        super().__init__(f"{code}: {msg}")
        self.code = code


# ---------------- categories ----------------
PFC = {"FOOD_AND_DRINK": "Dining", "GENERAL_MERCHANDISE": "Shopping", "TRANSPORTATION": "Transport",
       "TRAVEL": "Travel", "RENT_AND_UTILITIES": "Utilities", "ENTERTAINMENT": "Entertainment",
       "MEDICAL": "Health", "PERSONAL_CARE": "Personal care", "GENERAL_SERVICES": "Services",
       "HOME_IMPROVEMENT": "Home", "BANK_FEES": "Fees", "GOVERNMENT_AND_NON_PROFIT": "Taxes & giving"}
SUBS = re.compile(r"netflix|spotify|hulu|disney|icloud|apple\.com/bill|youtube|prime video|adobe|chatgpt|openai|gym|fitness", re.I)


def category(t):
    pfc = t.get("personal_finance_category") or {}
    p, d = pfc.get("primary", ""), pfc.get("detailed", "")
    if p in ("TRANSFER_IN", "TRANSFER_OUT", "LOAN_PAYMENTS", "INCOME"):
        return "Transfer"  # ignored by the analyzer so nothing is double counted
    if d == "FOOD_AND_DRINK_GROCERIES":
        return "Groceries"
    if d == "RENT_AND_UTILITIES_RENT":
        return "Rent"
    if SUBS.search(t.get("merchant_name") or t.get("name") or ""):
        return "Subscriptions"
    if p in PFC:
        return PFC[p]
    return A.guess(t.get("merchant_name") or t.get("name") or "")


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40] or "bank"


# ---------------- commands ----------------
def cmd_setup(a):
    cfg = load_cfg()
    cfg["env"] = a.env
    if a.limit:
        cfg["limit"] = a.limit
    print(f"Saving Plaid keys for the {a.env} environment in your macOS Keychain.")
    print("Find them at dashboard.plaid.com -> Developers -> Keys. Input is hidden.")
    cid = getpass.getpass("Plaid client_id: ").strip()
    sec = getpass.getpass(f"Plaid {a.env} secret: ").strip()
    if not cid or not sec:
        sys.exit("Nothing saved.")
    kc_set("client_id", cid)
    kc_set("secret-" + a.env, sec)
    save_cfg(cfg)
    print(f"Saved. Monthly limit: ${cfg['limit']:,.0f}. Next: python3 {Path(__file__).name} connect")


PAGE = """<!doctype html><html><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src https://cdn.plaid.com 'nonce-{nonce}'; frame-src https://cdn.plaid.com https://*.plaid.com; connect-src 'self' https://*.plaid.com; style-src 'unsafe-inline'; img-src data: https://*.plaid.com">
<title>Penny Pilot: connect a bank</title>
<style>body{{font:16px -apple-system,Helvetica,sans-serif;max-width:560px;margin:60px auto;color:#14201e;padding:0 20px}}
h1{{color:#0f766e}}button{{background:#0f766e;color:#fff;border:0;border-radius:10px;padding:12px 20px;font-size:16px;cursor:pointer}}
.box{{background:#e6f5f3;border-radius:12px;padding:14px 18px;margin:18px 0}}</style></head><body>
<h1>💰 Penny Pilot</h1>
<p>Connect a bank <b>read-only</b> through Plaid. You will sign in on Plaid's secure window; Penny Pilot never sees your bank username or password.</p>
<div class="box">Access requested: <b>transactions only</b>. No payments, no transfers. You can disconnect anytime.</div>
<button id="go">Connect a bank</button>
<p id="msg"></p>
<script src="https://cdn.plaid.com/link/v2/stable/link-initialize.js"></script>
<script nonce="{nonce}">
const msg=t=>document.getElementById('msg').textContent=t;
const h=Plaid.create({{token:"{link_token}",
 onSuccess:(pt,meta)=>{{msg('Saving…');fetch('/done',{{method:'POST',headers:{{'Content-Type':'application/json'}},
   body:JSON.stringify({{state:"{state}",public_token:pt,institution:(meta.institution||{{}}).name||'Bank'}})}})
   .then(r=>r.text()).then(t=>msg(t)).catch(()=>msg('Could not reach Penny Pilot. Is the terminal still running?'))}},
 onExit:(err)=>{{if(err)msg('Plaid: '+(err.display_message||err.error_message||err.error_code))}}}});
document.getElementById('go').onclick=()=>h.open();
</script></body></html>"""


def cmd_connect(a):
    cfg = load_cfg()
    env = cfg["env"]
    ensure_dirs()
    if a.sandbox_auto:  # test bank with fake data, no browser (sandbox only)
        if env != "sandbox":
            sys.exit("--sandbox-auto only works after: setup --env sandbox")
        pt = plaid(env, "/sandbox/public_token/create",
                   {"institution_id": "ins_109508", "initial_products": ["transactions"],
                    "options": {"override_username": "user_transactions_dynamic", "override_password": "test"}})["public_token"]
        return finish_link(cfg, env, pt, "Sandbox Bank")
    lt = plaid(env, "/link/token/create", {
        "client_name": "Penny Pilot", "language": "en", "country_codes": ["US"],
        "user": {"client_user_id": "penny-pilot-" + secrets.token_hex(4)},
        "products": ["transactions"], "transactions": {"days_requested": 730}})["link_token"]
    state, nonce, box = secrets.token_urlsafe(24), secrets.token_urlsafe(16), {}
    page = PAGE.format(link_token=lt, state=state, nonce=nonce).encode()

    class H(BaseHTTPRequestHandler):
        def log_message(self, *x):
            pass

        def _send(self, code, body, ctype="text/plain; charset=utf-8"):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path == "/?k=" + state:
                self._send(200, page, "text/html; charset=utf-8")
            else:
                self._send(404, b"Not found")

        def do_POST(self):
            if self.path != "/done":
                return self._send(404, b"Not found")
            try:
                body = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 10000)))
            except Exception:
                return self._send(400, b"Bad request")
            if not secrets.compare_digest(str(body.get("state", "")), state):
                return self._send(403, b"Forbidden")
            box.update(body)
            self._send(200, "Connected to {}. You can close this tab and go back to the terminal.".format(
                str(body.get("institution", "your bank"))[:60]).encode())

    srv = HTTPServer(("127.0.0.1", a.port), H)
    url = f"http://127.0.0.1:{srv.server_address[1]}/?k={state}"
    print("Opening Plaid in your browser. If it does not open, visit:\n  " + url, flush=True)
    if not a.no_browser:
        webbrowser.open(url)
    srv.timeout = 1
    end = time.time() + 900
    while not box and time.time() < end:
        srv.handle_request()
    srv.server_close()
    if not box:
        sys.exit("Timed out after 15 minutes. Nothing was saved.")
    finish_link(cfg, env, box["public_token"], str(box.get("institution", "Bank"))[:60])


def finish_link(cfg, env, public_token, institution):
    ex = plaid(env, "/item/public_token/exchange", {"public_token": public_token})
    item_id = ex["item_id"]
    kc_set("item-" + item_id, ex["access_token"])
    cfg["items"] = [i for i in cfg["items"] if i["item_id"] != item_id] + [
        {"item_id": item_id, "institution": institution, "env": env, "cursor": None, "linked": str(date.today()),
         "file": f"{slug(institution)}-{item_id[-6:]}"}]
    save_cfg(cfg)
    print(f"Linked {institution} (read-only). Token stored in your Keychain.")
    print("Fetching transactions (the first sync can take a minute while the bank prepares history)…")
    sync(cfg, quiet=False)


def sync(cfg, quiet=True):
    ensure_dirs()
    total = 0
    for it in cfg["items"]:
        tok = kc_get("item-" + it["item_id"])
        if not tok:
            print(f"! {it['institution']}: token missing from Keychain; run connect again", file=sys.stderr)
            continue
        store_p = DATA / (it["file"] + ".json")
        store = json.loads(store_p.read_text()) if store_p.exists() else {}
        cursor, accts = it.get("cursor"), {}
        start_cursor = cursor
        for attempt in range(3):
            try:
                added = {}
                removed = set()
                while True:
                    body = {"access_token": tok, "count": 500}
                    if cursor:
                        body["cursor"] = cursor
                    r = plaid(it["env"], "/transactions/sync", body)
                    for ac in r.get("accounts", []):
                        accts[ac["account_id"]] = f"{ac.get('name') or 'Account'} ••{ac.get('mask') or ''}".strip()
                    for t in r.get("added", []) + r.get("modified", []):
                        added[t["transaction_id"]] = t
                    for t in r.get("removed", []):
                        removed.add(t["transaction_id"])
                    cursor = r["next_cursor"]
                    if not r.get("has_more"):
                        break
                break
            except PlaidError as e:
                if e.code == "TRANSACTIONS_SYNC_MUTATION_DURING_PAGINATION" and attempt < 2:
                    cursor = start_cursor
                    continue
                if e.code == "ITEM_LOGIN_REQUIRED":
                    print(f"! {it['institution']}: the bank needs you to sign in again. Run: connect", file=sys.stderr)
                else:
                    print(f"! {it['institution']}: {e}", file=sys.stderr)
                added, removed = None, None
                break
        if added is None:
            continue
        for tid in removed:
            store.pop(tid, None)
        for tid, t in added.items():
            if t.get("pending"):
                store.pop(tid, None)
                continue
            store[tid] = {"date": t["date"], "description": t.get("merchant_name") or t.get("name") or "",
                          "amount": -float(t["amount"]), "category": category(t),
                          "account": accts.get(t.get("account_id"), it["institution"])}
        write_private(store_p, json.dumps(store))
        rows = sorted(store.values(), key=lambda x: x["date"])
        out = [["date", "description", "amount", "category", "account"]] + [
            [x["date"], x["description"], f"{x['amount']:.2f}", x["category"], A.mask(x["account"])] for x in rows]
        buf = io.StringIO()
        csv.writer(buf).writerows(out)
        write_private(DATA / (it["file"] + ".csv"), buf.getvalue())
        it["cursor"], it["last_sync"] = cursor, datetime.now().isoformat(timespec="minutes")
        total += len(added)
        if not quiet:
            print(f"  {it['institution']}: {len(rows)} transactions on file (+{len(added)} new/updated)")
    save_cfg(cfg)
    return total


def cmd_sync(a):
    cfg = load_cfg()
    if not cfg["items"]:
        sys.exit("No banks linked yet. Run: connect")
    sync(cfg, quiet=False)


def files():
    return sorted(str(p) for p in DATA.glob("*.csv")) if DATA.exists() else []


def run_analysis(report="all", as_of=None):
    cfg, fs = load_cfg(), files()
    if not fs:
        sys.exit("No transaction files yet. Run connect, or put bank CSV exports in " + str(DATA))
    tx = A.read(fs)
    if not tx:
        sys.exit("No spending found in " + str(DATA))
    asof = date.fromisoformat(as_of) if as_of else min(date.today(), max(t["date"] for t in tx))
    return A.analyze(tx, float(cfg.get("limit", 1500)), asof, report, cfg.get("cancelled", {})), cfg


def cmd_report(a):
    res, _ = run_analysis(a.period, a.as_of)
    print(json.dumps(res, indent=2, ensure_ascii=False))


def money(x):
    return f"-${-x:,.0f}" if x < 0 else f"${x:,.0f}"


def weekly_text(r):
    w, p = r["week"], r["savings_plan"]["stay_in_limit"]
    lines = [f"# Penny Pilot: weekly check-in ({r['as_of']})", "",
             f"**This week:** {money(w['spent'])} (previous week {money(w['previous_week'])})",
             f"**This month:** {money(r['spent_month_to_date'])} of {money(r['limit'])} ({r['percent_used']}%), "
             f"{r['days_left']} days left, heading for {money(r['projected_month_end'])}",
             f"**You can spend:** {money(r['daily_ceiling'])}/day and stay inside your limit", ""]
    if r["alerts"]:
        lines += ["## Alerts"] + [f"- {x}" for x in r["alerts"]] + [""]
    lines += ["## To stay in your limit", p["message"]]
    for c in p.get("by_category", []):
        lines.append(f"- {c['category']}: cut {money(c['cut_this_month'])}; keep it under {money(c['weekly_cap'])}/week")
    lines += ["", "## Where it went this week"] + [f"- {c['category']}: {money(c['spent'])}" for c in w["top_categories"]]
    if w["biggest"]:
        lines.append(f"- Biggest purchase: {w['biggest']['merchant']} {money(w['biggest']['amount'])}")
    lines += subs_lines(r["autopays_and_subscriptions"], full=False)
    short = (f"Week {money(w['spent'])} · Month {r['percent_used']}% of {money(r['limit'])} · "
             + (f"Cut {money(p['per_day'])}/day to stay in limit" if not p["on_track"] else f"On track, ~{money(p['projected_leftover'])} to save"))
    ca = r["autopays_and_subscriptions"]["charged_after_cancel"]
    if ca:
        short = f"⚠ {ca[0]['name']} charged after you cancelled · " + short
    return "\n".join(lines) + "\n", short


def subs_lines(sb, full):
    L = ["", f"## Autopays & subscriptions: {sb['active_count']} active, {money(sb['per_month'])}/month ({money(sb['per_year'])}/year)"]
    for x in sb["charged_after_cancel"]:
        L.append(f"- ⚠ **{x['name']}** charged {', '.join(money(c['amount']) + ' on ' + c['date'] for c in x['charges'])} on {x['account']} "
                 "after you cancelled. Call your bank/card to dispute it and block the merchant.")
    for x in sb["due_next_7_days"]:
        L.append(f"- Due {x['date']}: {x['name']} {money(x['amount'])} on {x['account']}")
    for x in sb["price_increases"]:
        L.append(f"- Price went up: {x['name']} +${x['change']:.2f} on {x['account']}")
    for x in sb["duplicates"]:
        L.append(f"- Paying twice? {x['name']} is billed on {' and '.join(x['accounts'])}")
    if full:
        L += ["", "| Service | Card / account | Amount | How often | Next charge | Per year | Cancel |", "|---|---|---|---|---|---|---|"]
        for x in sb["items"]:
            link = f"[official page]({x['cancel']['url']})" if x["cancel"] else "in the app/site you signed up on"
            st = "" if x["status"] == "active" else " (may have stopped)"
            L.append(f"| {x['name']}{st} | {x['account']} | ${x['amount']:,.2f} | {x['frequency']} | {x['next_expected']} | {money(x['per_year'])} | {link} |")
    return L


def monthly_text(r):
    m, y, pl = r["last_month_review"], r["year_to_date"], r["savings_plan"]
    if not m:
        return None, None
    lines = [f"# Penny Pilot: monthly report for {m['month']}", "",
             f"**Spent:** {money(m['spent'])} of {money(m['limit'])}: {m['result']}",
             f"**Saved vs limit:** {money(m['saved'])}" + (f" · change vs month before: {money(m['vs_previous_month'])}" if m["vs_previous_month"] is not None else ""),
             f"**No-spend days:** {m['no_spend_days']}", "", "## Where it went"]
    lines += [f"- {c['category']}: {money(c['spent'])} ({c['share_pct']}%)" for c in m["categories"][:8]]
    lines += ["", "## Top places"] + [f"- {p['place']}: {money(p['spent'])} ({p['visits']} visits)" for p in m["top_places"]]
    lines += ["", f"## Year to date ({y['year']})", f"**Spent:** {money(y['spent_year_to_date'])} since {y['data_from']}",
              f"**Months under limit:** {y['months_under_limit']} · over: {y['months_over_limit']} · "
              + (f"saved vs limit: {money(y['saved_vs_limit_complete_months'])}" if y['saved_vs_limit_complete_months'] >= 0
                 else f"over the limit in total by {money(-y['saved_vs_limit_complete_months'])}")]
    if pl.get("monthly_savings_opportunities"):
        lines += ["", "## Where you can save every month"]
        lines += [f"- {o['category']}: match your best month and save {money(o['save_per_month'])}/month ({money(o['save_per_year'])}/year)"
                  for o in pl["monthly_savings_opportunities"]]
        lines.append(f"- **Total:** {money(pl['total_save_per_month'])}/month, {money(pl['total_save_per_year'])}/year")
    if pl.get("recurring_charges"):
        rc = pl["recurring_charges"]
        lines.append(f"- Recurring charges: {rc['count']} totalling {money(rc['per_month'])}/month. {rc['tip']}")
    lines += subs_lines(r["autopays_and_subscriptions"], full=True)
    short = f"{m['month']}: {money(m['spent'])} spent, {m['result']}"
    return "\n".join(lines) + "\n", short


def notify(title, text):
    esc = lambda s: s.replace("\\", "\\\\").replace('"', '\\"')
    subprocess.run(["osascript", "-e", f'display notification "{esc(text)}" with title "{esc(title)}"'],
                   capture_output=True)


def cmd_weekly(a):
    cfg = load_cfg()
    if cfg["items"] and not a.no_sync:
        sync(cfg)
    r, _ = run_analysis("all", a.as_of)
    md, short = weekly_text(r)
    ensure_dirs()
    p = REPORTS / f"weekly-{r['as_of']}.md"
    write_private(p, md)
    if not a.quiet:
        print(md)
    notify("Penny Pilot weekly", short)
    print(f"Saved {p}")


def cmd_monthly(a):
    cfg = load_cfg()
    if cfg["items"] and not a.no_sync:
        sync(cfg)
    r, _ = run_analysis("all", a.as_of)
    md, short = monthly_text(r)
    if not md:
        sys.exit("No data for last month yet.")
    ensure_dirs()
    p = REPORTS / f"monthly-{r['last_month_review']['month']}.md"
    write_private(p, md)
    if not a.quiet:
        print(md)
    notify("Penny Pilot monthly", short)
    print(f"Saved {p}")


def cmd_subscriptions(a):
    r, _ = run_analysis("subscriptions", a.as_of)
    sb = r["autopays_and_subscriptions"]
    if a.json:
        return print(json.dumps(sb, indent=2, ensure_ascii=False))
    print("\n".join(subs_lines(sb, full=True)).strip())
    print("\nTo cancel one:  python3 pennypilot.py cancel \"<service>\"")


def cmd_cancel(a):
    cfg = load_cfg()
    r, _ = run_analysis("subscriptions")
    items = [x for x in r["autopays_and_subscriptions"]["items"]
             if a.name.lower() in x["name"].lower() or a.name.lower() in x["merchant"].lower()]
    if not items:
        sys.exit(f"No autopay or subscription matching '{a.name}'. See: python3 pennypilot.py subscriptions")
    x = items[0]
    cfg.setdefault("cancelled", {})
    if a.undo:
        cfg["cancelled"].pop(x["key"], None)
        save_cfg(cfg)
        return print(f"Stopped watching {x['name']}.")
    print(f"{x['name']}: {money(x['amount'])} {x['frequency']} on {x['account']}, next charge around {x['next_expected']} "
          f"({money(x['per_year'])}/year).")
    if x["cancel"]:
        url = x["cancel"]["url"]
        dom = url.split("/")[2]
        print(f"Official page: {url}\nBefore you sign in, check the address bar says {dom}. Never use links from ads, texts or search results.")
        if not a.no_open:
            webbrowser.open(url)
    else:
        print("No official link on file for this one. Cancel in the app or website you signed up on (search your email for its receipt),\n"
              "or ask your bank/card to stop it: most card apps can block a merchant or give you a new card number.")
    if x.get("also_on"):
        print("Also billed on: " + ", ".join(x["also_on"]) + ". Cancel that one too.")
    cfg["cancelled"][x["key"]] = str(date.today())
    save_cfg(cfg)
    print(f"Watching it from today: if {x['name']} charges again, your weekly alert will flag it so you can dispute it.")


def cmd_privacy_check(a):
    ok, warn = "  ✅", "  ⚠️ "
    out = []
    def mode(p):
        return oct(p.stat().st_mode & 0o777)
    if HOME.exists():
        out.append((ok if mode(HOME) == "0o700" else warn) + f" {HOME} is private to you ({mode(HOME)})")
        bad = [p for p in HOME.rglob("*") if p.is_file() and "app" not in p.parts and p.stat().st_mode & 0o077]
        out.append((warn + f" {len(bad)} files readable by other users") if bad else (ok + " every data/report file is owner-only (600)"))
        hits = []
        for p in HOME.rglob("*"):
            if p.is_file() and p.suffix in (".json", ".csv", ".md", ".log"):
                t = p.read_text(errors="ignore")
                if re.search(r"access-(sandbox|production)-[0-9a-f-]{8,}|\bsecret\b\s*[:=]|\b\d{13,19}\b", t):
                    hits.append(p.name)
        out.append((warn + " possible secret or full card number in: " + ", ".join(hits)) if hits else (ok + " no Plaid tokens, keys or full card numbers stored in files"))
        synced = any(s in str(HOME.resolve()) for s in ("Mobile Documents", "/Documents/", "/Desktop/", "Dropbox", "Google Drive", "OneDrive"))
        out.append((warn + " data folder is inside a cloud-synced folder") if synced else (ok + " data folder is not in iCloud Drive, Dropbox, Google Drive or OneDrive"))
        r = subprocess.run(["git", "-C", str(HOME), "rev-parse", "--is-inside-work-tree"], capture_output=True, text=True)
        out.append((warn + " data folder is inside a git repository") if r.stdout.strip() == "true" else (ok + " data folder is not inside any git repository (can't be pushed to GitHub)"))
    else:
        out.append(ok + f" no data stored yet ({HOME} does not exist)")
    cfg = load_cfg()
    out.append((ok if kc_get("client_id") else "  ·  ") + " Plaid keys: " + ("in macOS Keychain" if kc_get("client_id") else "not set up yet"))
    toks = [it["institution"] for it in cfg["items"] if kc_get("item-" + it["item_id"])]
    if cfg["items"]:
        out.append(ok + f" bank tokens in Keychain only: {', '.join(toks)}")
    out.append(ok + " access is read-only: the only Plaid product requested is 'transactions' (no payments, no transfers)")
    fv = subprocess.run(["fdesetup", "status"], capture_output=True, text=True).stdout
    out.append((ok + " FileVault disk encryption is ON") if "On" in fv else (warn + " FileVault is OFF: turn it on in System Settings → Privacy & Security so a lost Mac can't be read"))
    repo = Path(__file__).resolve().parents[3]
    r = subprocess.run(["git", "-C", str(repo), "ls-files"], capture_output=True, text=True)
    if r.returncode == 0:
        risky = [f for f in r.stdout.split() if re.search(r"\.(csv|json)$", f) and "sample" not in f]
        out.append((warn + " repo tracks data-like files: " + ", ".join(risky)) if risky else (ok + " the GitHub repo contains no personal data files (only synthetic samples)"))
    print("Penny Pilot privacy check\n" + "\n".join(out))
    print("\nWho can see what:\n"
          "  • Your Mac: everything, protected by your login, Keychain and FileVault.\n"
          "  • Plaid and your bank: your transactions (that's how sync works). Disconnect anytime: disconnect \"Bank\" --delete-data\n"
          "  • Claude: only what you ask about in chat (e.g. a report you request). Scheduled reports never leave your Mac.\n"
          "  • GitHub / the public demo: nothing of yours. The demo uses made-up data.")


PLIST = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>{label}</string>
<key>ProgramArguments</key><array><string>{py}</string><string>{script}</string><string>{cmd}</string><string>--quiet</string></array>
<key>StartCalendarInterval</key><dict>{when}</dict>
<key>StandardOutPath</key><string>{logs}/{cmd}.log</string>
<key>StandardErrorPath</key><string>{logs}/{cmd}.log</string>
<key>EnvironmentVariables</key><dict><key>PENNY_PILOT_HOME</key><string>{home}</string></dict>
</dict></plist>
"""


def cmd_schedule(a):
    la = Path.home() / "Library" / "LaunchAgents"
    uid = os.getuid()
    jobs = {"weekly": "<key>Weekday</key><integer>1</integer><key>Hour</key><integer>9</integer><key>Minute</key><integer>0</integer>",
            "monthly": "<key>Day</key><integer>1</integer><key>Hour</key><integer>9</integer><key>Minute</key><integer>5</integer>"}
    for cmd, when in jobs.items():
        label = f"{LABEL}.{cmd}"
        plist = la / f"{label}.plist"
        subprocess.run(["launchctl", "bootout", f"gui/{uid}/{label}"], capture_output=True)
        if a.remove:
            plist.unlink(missing_ok=True)
            continue
        ensure_dirs()
        # run a private copy from ~/PennyPilot/app so background jobs never need access to ~/Documents
        APP.mkdir(exist_ok=True)
        for f in ("pennypilot.py", "analyze.py"):
            shutil.copy2(Path(__file__).resolve().parent / f, APP / f)
        la.mkdir(parents=True, exist_ok=True)
        plist.write_text(PLIST.format(label=label, py=sys.executable, script=APP / "pennypilot.py", cmd=cmd,
                                      when=when, logs=LOGS, home=HOME))
        subprocess.run(["launchctl", "bootstrap", f"gui/{uid}", str(plist)], check=True)
    print("Removed the weekly and monthly schedule." if a.remove else
          "Scheduled: weekly check-in every Monday 9:00 and monthly report on the 1st at 9:05.\n"
          "If your Mac is asleep then, it runs when it wakes. Reports are saved in " + str(REPORTS))


def cmd_status(a):
    cfg = load_cfg()
    print(f"Home: {HOME}\nEnvironment: {cfg['env']} · monthly limit ${cfg.get('limit', 1500):,.0f}")
    print("Plaid keys in Keychain:", "yes" if kc_get("client_id") and kc_get("secret-" + cfg["env"]) else "no")
    for it in cfg["items"]:
        print(f"- {it['institution']} ({it['env']}), linked {it['linked']}, last sync {it.get('last_sync', 'never')}")
    if not cfg["items"]:
        print("- No banks linked")
    la = Path.home() / "Library" / "LaunchAgents"
    print("Schedule:", ", ".join(c for c in ("weekly", "monthly") if (la / f"{LABEL}.{c}.plist").exists()) or "off")


def cmd_disconnect(a):
    cfg = load_cfg()
    keep = []
    for it in cfg["items"]:
        if a.bank.lower() not in it["institution"].lower() and a.bank != it["item_id"]:
            keep.append(it)
            continue
        tok = kc_get("item-" + it["item_id"])
        if tok:
            try:
                plaid(it["env"], "/item/remove", {"access_token": tok})
            except PlaidError as e:
                print(f"! Plaid: {e}", file=sys.stderr)
        kc_del("item-" + it["item_id"])
        if a.delete_data:
            for ext in (".json", ".csv"):
                (DATA / (it["file"] + ext)).unlink(missing_ok=True)
        print(f"Disconnected {it['institution']}" + (" and deleted its data." if a.delete_data else "."))
    cfg["items"] = keep
    save_cfg(cfg)


def main():
    ap = argparse.ArgumentParser(description="Penny Pilot: read-only bank sync and budget reports")
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("setup"); s.add_argument("--env", choices=["sandbox", "production"], default="production")
    s.add_argument("--limit", type=float); s.set_defaults(f=cmd_setup)
    s = sp.add_parser("connect"); s.add_argument("--port", type=int, default=0); s.add_argument("--no-browser", action="store_true")
    s.add_argument("--sandbox-auto", action="store_true"); s.set_defaults(f=cmd_connect)
    sp.add_parser("sync").set_defaults(f=cmd_sync)
    s = sp.add_parser("report"); s.add_argument("--period", default="all",
                                                choices=["all", "month", "week", "year", "plan", "monthly-review", "subscriptions"])
    s.add_argument("--as-of"); s.set_defaults(f=cmd_report)
    for name, fn in (("weekly", cmd_weekly), ("monthly", cmd_monthly)):
        s = sp.add_parser(name); s.add_argument("--quiet", action="store_true"); s.add_argument("--no-sync", action="store_true")
        s.add_argument("--as-of"); s.set_defaults(f=fn)
    s = sp.add_parser("schedule"); s.add_argument("--remove", action="store_true"); s.set_defaults(f=cmd_schedule)
    sp.add_parser("status").set_defaults(f=cmd_status)
    s = sp.add_parser("subscriptions"); s.add_argument("--json", action="store_true"); s.add_argument("--as-of"); s.set_defaults(f=cmd_subscriptions)
    s = sp.add_parser("cancel"); s.add_argument("name"); s.add_argument("--undo", action="store_true")
    s.add_argument("--no-open", action="store_true"); s.set_defaults(f=cmd_cancel)
    sp.add_parser("privacy-check").set_defaults(f=cmd_privacy_check)
    s = sp.add_parser("disconnect"); s.add_argument("bank", help="bank name or item id")
    s.add_argument("--delete-data", action="store_true"); s.set_defaults(f=cmd_disconnect)
    a = ap.parse_args()
    try:
        a.f(a)
    except SystemExit as e:
        if a.cmd in ("weekly", "monthly") and getattr(a, "quiet", False) and e.code not in (0, None):
            notify("Penny Pilot", str(e.code)[:180])  # background run: tell the user why there is no report
        raise


if __name__ == "__main__":
    main()
