# Launch kit

Don't add any real numbers about users or results you don't have.

## LinkedIn post

💵 I set a $1,500 monthly spending limit with one goal: save the money I don't spend. The hard part wasn't discipline, it was visibility. My accounts and investments live in different apps, so I never had one answer to "am I on track?"

So I built Penny Pilot 💰, a private AI budget co-pilot, and approached it like a PM.

🔍 Discovery: I studied Monarch, YNAB, Copilot, Rocket Money and Empower, and what users complain about: complex setup, rising prices, broken bank links, nagging alerts, and handing over bank logins.

🎯 What it does:
• One number: "You can spend $X today"
• Names the date you'd cross your limit
• Calm alerts at 50/80/100% + category spikes
• Spending, receipts and investment gains/losses in one place
• A "try a cut" slider that shows what you'd save
• A Claude skill that turns bank CSVs into a plain-English check-in

🔒 Security first: the live demo uses made-up data on purpose, so no real finances are ever on display. No bank login, no server, no analytics; the browser itself blocks any upload.
🛡️ The Claude skill analyzes offline, never asks for logins, masks card numbers to the last 4 digits, and gives no buy/sell advice. Optional bank sync is read-only via Plaid, with keys locked in your Mac's Keychain, plus automatic weekly alerts and monthly reports.

🧪 Try the demo (60 sec):
1. Open https://vidhi20.github.io/penny-pilot/
2. Drag "Pretend today is" to watch alerts change
3. Open Insights → slide "Try a cut"

💳 Want to use your real data?
1. Download your statements as CSV from your bank (never share your login)
2. Safest: download the repo and open docs/index.html on your own computer
3. Privacy → "Start with my own data" → "Import bank CSV"
4. Done? "Erase everything" wipes it

✅ Check it yourself: open DevTools → Network and import a CSV: zero requests. Or load the page, turn off Wi-Fi, and keep using it.

📂 Code, research and PM case study: https://github.com/vidhi20/penny-pilot

🚀 Next: turning this into a proper website and mobile app 📱💸

💬 I'd love your input:
• What feature should I add next?
• What made you quit your last budgeting app?

🪙 Spend smart. Save the money.

#ProductManagement #AI #Fintech #Privacy #BuildInPublic #PersonalFinance

## 90-second demo script

**0:00 — Problem (10s).** "My money is in five places. I wanted one answer: am I inside my $1,500 limit, and what can I save?"

**0:10 — Today screen (20s).** Open the live link. "This says I can spend $11 more today and still finish the month inside my limit. The ring shows 71% used."

**0:30 — Alerts (20s).** Point to the alerts. "It warns me I'd cross my limit around the 28th and that dining is running 37% above last month. It tells me the fix in dollars a day, without scolding."
Drag the **Pretend today is** slider to the 8th: "Earlier in the month, it's calm. Later, it warns."

**0:50 — Money + receipts (15s).** Money tab: "All accounts and investments in one place, with gains and losses." Receipts tab: "Photos stay on this device."

**1:05 — Insights (10s).** "A 'try a cut' slider shows what trimming dining by 20% saves per month and per year."

**1:15 — Privacy + close (15s).** Privacy tab: "No bank login, no server. The browser blocks uploads, and the demo is fiction. Link in the description."

## Interview answers (AI PM)

- **Why this problem?** Trust and clarity are the barriers, not features. Competitors are strong but complex, subscription-priced, and need bank access.
- **How did you prioritize?** Cut anything that adds risk or friction (bank connections, investment advice). Kept the "10-second answer" and privacy.
- **How would you measure success?** Time to first "spend today" number, weekly return, alert helpfulness, and staying under limit in 2 of 3 months. Targets are hypotheses, not results.
- **What's the biggest risk?** Browser-only data can be lost. Mitigation: export now, encrypted sync later.
- **Where does AI fit?** A skill that explains spending in plain English from the user's own files, with strict privacy rules, instead of a black-box recommender.
