# 💰 Penny Pilot — spend less than your limit, save the money 💵

A private, local-first budget coach: one place for spending, receipts and investments, with timely heads-ups when you near your monthly limit and plain-English tips to save what you don't spend.

**Live demo:** [https://vidhi20.github.io/penny-pilot/](https://vidhi20.github.io/penny-pilot/) (fake data only)

> 🔒 **Demo vs. your own data.** For security, the live demo uses **only fake data**. No real bank account is ever connected to it, including the author's. To use Penny Pilot on **your own** money, run the Claude skill on your own computer and link your banks read-only. Each person links only their own accounts, and the data stays on their machine. See [Connect your banks](#connect-your-banks-automatically-optional-read-only-via-plaid).

**Poster:** [PNG](poster/penny-pilot-poster.png) · [print PDF, 36×24 in](poster/penny-pilot-poster.pdf)

![Penny Pilot poster](poster/penny-pilot-poster.png)

## The problem
Money is spread across bank, card and investment accounts, so it's slow to see where it's going, which categories are growing, and whether you'll stay under a limit (say $1,500/month) and have something left to save.

## Product case study (written as the AI PM who built it)

**Role:** AI Product Manager — owned discovery, strategy, scope, UX, and the build (with Claude as the engineering partner).

### 1. Who it's for and the job to be done
*"When my money is spread over several accounts, help me know in 10 seconds whether I'm on track for my monthly limit, and what I can save, so I stop checking five apps."*
Primary user: a young professional or student with a fixed monthly spending limit (e.g. $1,500) who wants to save what's left.

### 2. Discovery
I reviewed the main competitors (Monarch, YNAB, Copilot, Rocket Money, Empower, Actual Budget) and user complaints. Findings in [MARKET_RESEARCH.md](research/MARKET_RESEARCH.md). The gaps that mattered: price creep, setup complexity, bank-link fragility, fear of handing over bank credentials, nagging alerts, and investing tracked separately.
*Caveat:* research is secondary (reviews, forums), so the next step is 5–10 user interviews.

### 3. Strategy: win on trust and clarity, not feature count
| Bet | Why | How |
|---|---|---|
| **Privacy by design** | Trust is the #1 barrier to starting | No server, no bank login; the browser blocks uploads (CSP) |
| **One answer, not a dashboard** | Complexity drives churn | "You can spend $X today" |
| **Calm, useful alerts** | Nagging causes uninstalls | Pace-based, dollar-sized fixes, calm mode |
| **Leftover-first** | The user goal is saving, not logging | Projected leftover and goal ETA on home |
| **AI as a coach, not a gatekeeper** | Explanations help more than charts | Claude skill turns CSVs into a plain-English check-in |

### 4. What I chose *not* to build (and why)
- Live bank connections in the web demo: highest friction and risk; CSV import covers v1. (Added later as an opt-in, read-only Plaid sync in the skill, with keys in the Keychain.)
- Investment recommendations: regulatory risk and not the job to be done. Tracking only.
- Gamification and streaks: easy to over-nag; revisit after testing.

### 5. Success metrics (targets to validate, not results)
| Metric | Hypothesis / target |
|---|---|
| Activation | ≥60% of new users reach their first "spend today" number within 5 minutes (import or demo) |
| Retention | ≥40% weekly return in the first month |
| Alert quality | <10% of alerts dismissed as unhelpful; calm mode adoption tracked |
| Outcome | Median user stays under limit in ≥2 of the first 3 months |
Privacy-preserving measurement is an open design question: the demo has no analytics by design, so v2 would use opt-in, aggregate-only telemetry or interviews.

### 6. Risks
Data stored only in the browser can be lost (mitigation: export; later encrypted sync). Category guesses will be wrong sometimes (mitigation: correction learning). CSV formats vary (mitigation: auto-detect, expand tests).

### 7. Roadmap
Now: demo + skill + opt-in read-only bank sync with weekly/monthly reports. Next: receipt OCR on-device, PWA with local notifications, learned categories. Later: encrypted sync, shared households.

## What's in this repo
| Path | What it is |
|---|---|
| [`docs/`](docs/index.html) | The live demo: a single-file web app (no build, no dependencies) |
| [`skill/budget-coach/`](skill/budget-coach/SKILL.md) | A Claude skill + offline analyzer that gives the same coaching from your own CSV exports |
| [`research/MARKET_RESEARCH.md`](research/MARKET_RESEARCH.md) | Competitors, customer complaints, and what makes Penny Pilot different |
| [`poster/`](poster/poster.html) | Capstone poster (HTML source, PNG, PDF) and a tiny QR generator |
| [`research/PRIVACY.md`](research/PRIVACY.md) | How the demo keeps everyone's data private |

## Features
- **"You can spend $X today"** and a live month ring (limit, spent, days left)
- **Smart forecast**: bills at real amounts + variable pace → projected month-end and the date you'd cross your limit
- **Timely, calm alerts** (50% / 80% / 100%, pace, category spikes) + optional browser notifications, with calm mode
- **Where it's adding up**: categories vs last month, top places
- **Autopays & subscriptions tracker**: every recurring charge with the card or account it's on, how often, next charge and yearly cost; flags price rises, services billed twice, and anything that charges you **after you cancelled**. **Cancel ↗** opens only the company's official page (no searching, no scam look-alikes)
- **All accounts + investments** in one view: net worth, gains/losses, today's change
- **Receipts** (photo stays on your device), with prompts for big purchases lacking one
- **Weekly & monthly summaries** you can copy, and a **"try a cut"** savings simulator
- **Import any bank CSV** (auto-detects columns and sign), export or erase in one click
- **Charts**: category donut, spending per day this week vs your daily budget, last 6 months vs your limit, where your money is, and investment mix. Each chart has a "Show as table" option for screen readers
- **Accessible and friendly**: first-visit guide, larger-text mode, skip link, page headings announced on tab change, large tap targets, reduced-motion support
- **Hide amounts** for screen sharing · responsive · dark mode · keyboard accessible

In the demo, drag the **"Pretend today is"** slider to watch alerts change through the month.

## Privacy
No bank logins. No server. No analytics. The page ships with `connect-src 'none'` so the browser itself blocks any upload. See [PRIVACY.md](research/PRIVACY.md).

**Claude skill security:** works only on exported files (never bank logins); the analyzer is stdlib-only with no network, shell or file-writing code; card/account numbers are masked to the last 4 digits; nothing is stored unless you ask; CSV text is treated as data, not instructions; no investment advice. Details in [SKILL.md](skill/budget-coach/SKILL.md#security-model).

## Use it with your real data (safely)
The public demo runs on **made-up data on purpose**, so nobody's real finances are ever on display. When you want to try your own numbers:

1. **Download your statements as CSV** from each bank or card site (look for *Export* or *Download transactions*). Don't share your bank login with any app, including this one.
2. **Best option: run it on your own computer.** Download this repo (*Code → Download ZIP*), unzip it, and open `docs/index.html` in your browser (or run `python3 -m http.server 8000 --directory docs`). Nothing is hosted anywhere.
   You can also use the live link: the page itself can't upload data either way.
3. In the app, open **Privacy → Start with my own data**, then tap **Import bank CSV**. Repeat for each account.
4. Set your monthly limit and savings goal under **Privacy**.
5. When you're done, use **Export my data (JSON)** to keep a backup, or **Erase everything & return to demo** to wipe it.

### Check it yourself: your data never leaves your device
- **Watch the network:** open your browser's DevTools (right-click → *Inspect* → **Network** tab), then import a CSV. No requests are sent.
- **Go offline:** load the page, turn off Wi-Fi, and keep using it. Everything still works, because nothing depends on a server.
- **Read the lock:** *View page source* and find the `Content-Security-Policy` line. `connect-src 'none'` tells the browser to block every upload, even if the code had a bug.
- **Read the code:** it's one open-source file ([`docs/index.html`](docs/index.html)) with no third-party scripts.
- Note: data you add is kept in your browser's local storage on that device. Use a private window, or press **Erase everything**, on a shared computer.

## Connect your banks automatically (optional, read-only via Plaid)
Want it hands-free? Link your banks once and get a **weekly check-in every Monday** and a **monthly report on the 1st** as Mac notifications, plus answers anytime: *"How much have I spent this year, and where?"*, *"Exactly how much do I need to cut to stay under $1,500?"*

```bash
cd skill/budget-coach/scripts
python3 pennypilot.py setup --env production --limit 1500   # paste your Plaid keys (hidden input, saved to macOS Keychain)
python3 pennypilot.py connect                               # sign in on Plaid's page; repeat for each bank
python3 pennypilot.py schedule                              # weekly + monthly reports, automatically
python3 pennypilot.py report --period year                  # anytime: year to date
python3 pennypilot.py report --period plan                  # anytime: exact cuts to stay in your limit
python3 pennypilot.py subscriptions                         # every autopay/subscription, by card or account
python3 pennypilot.py cancel "Netflix"                       # opens the OFFICIAL cancel page, then watches for repeat charges
python3 pennypilot.py privacy-check                         # proves your data and keys aren't exposed
```

**Why it can't cancel for you:** access is read-only on purpose, so nobody (not even Penny Pilot) can move your money or sign in to your accounts. Instead it gives you the official cancel page and warns you if a cancelled service charges again, so you can dispute it with your bank.
You need a free Plaid account ([dashboard.plaid.com](https://dashboard.plaid.com), Trial plan: real banks, up to 10 logins). Try it first with fake data: `setup --env sandbox` then `connect --sandbox-auto`.

**How it stays safe**
- You sign in on **Plaid's own window**. Penny Pilot never sees your bank username or password.
- **Read-only:** the only Plaid product requested is `transactions`. No payments, no transfers.
- Plaid keys and bank tokens are stored in the **macOS Keychain**, never in files or git.
- Data lives in `~/PennyPilot` with owner-only permissions, outside this repo. Card numbers are masked; pending charges, transfers, card payments and income are left out so nothing is double counted.
- The connect page runs on `127.0.0.1` only, with a one-time secret, and shuts down after use.
- The analysis is offline; the only network calls go to Plaid's API.
- Disconnect anytime: `python3 pennypilot.py disconnect "Bank name" --delete-data` (revokes the token at Plaid too). `schedule --remove` stops the automatic reports.
- Trade-off to know: with bank sync on, Plaid (and your bank) can see your transactions. Prefer zero third parties? Use CSV files instead.

## Run locally
```bash
python3 -m http.server 8000 --directory docs
# open http://localhost:8000
```

## Use the skill
Copy `skill/budget-coach/` into your Claude skills folder, then ask: *"Here are my CSV exports. Am I on track for my $1,500 limit?"* Try the analyzer directly:
```bash
python3 skill/budget-coach/scripts/analyze.py skill/budget-coach/sample/sample.csv --limit 1500
```

## Deploy (GitHub Pages)
Settings → Pages → Source: *Deploy from a branch* → `main` / `/docs`.

## Roadmap
Next big step: turn the demo into a proper website and installable mobile app, with feature ideas driven by user feedback. Suggest one by opening an issue.

On-device receipt OCR · encrypted multi-device sync · learned categorization · shared households · installable PWA.

## Disclaimer
Informational only. Not financial or investment advice.

MIT License
