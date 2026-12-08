# Launch kit

Don't add any real numbers about users or results you don't have.

## LinkedIn post

💵 I set a $1,500 monthly spending limit with one goal: save the money I don't spend. The hard part wasn't discipline, it was visibility. My accounts, cards and investments live in different apps, so I never had one answer to "am I on track?"

So I built Penny Pilot 💰, a private AI budget co-pilot, and approached it like a PM: research first, then build.

🎯 What it does:
• One number: "You can spend $X today"
• Names the date you'd cross your limit, and the exact amount to cut to stay inside it
• 📊 Clear charts: spending by category, day by day this week, and 6 months vs your limit
• Weekly alerts + monthly reports, year-to-date totals and where you can save
• 🔁 Every autopay & subscription, on which card or account, with price rises, double billing, and charges after you cancelled
• One-tap official cancel pages, so you never land on a scam site
• Spending, receipts and investment gains/losses in one place
• ♿ Larger-text mode, screen-reader friendly charts, works on phone and desktop

🧪 Try the live demo:
https://vidhi20.github.io/penny-pilot/
For security, the demo runs on fake data only. No real bank account is connected to it, including mine. Tap "Tour & feedback" and try every feature.

🏦 Want to use it with your real money? Run the free Claude skill on your own computer and link your own banks, read-only:
• You sign in on Plaid's own window. Penny Pilot never sees your password
• Read-only: it can't move money, pay or transfer
• Keys are locked in your Mac's Keychain; your data stays on your computer, never on a server
• Run "privacy-check" to verify it yourself. Disconnect and delete anytime

📂 Setup guide, code and PM case study: https://github.com/vidhi20/penny-pilot

🙏 Please try it, with the demo or your own data, and give me genuine, honest feedback:
• What confused you or felt slow?
• Would you link your bank? What would make you trust it more?
• What should I build next? (A full website and mobile app are on the way 📱)
Critical feedback helps most. Comment below or open a GitHub issue.

🪙 Spend smart. Save the money.

#ProductManagement #AI #Fintech #Privacy #BuildInPublic #PersonalFinance

## 90-second demo script

**0:00 — Problem (10s).** "My money is in five places. I wanted one answer: am I inside my $1,500 limit, and what can I save?"

**0:10 — Today screen (20s).** Open the live link. "This says how much I can spend today and still finish the month inside my limit. The ring shows how much of my $1,500 is used."

**0:30 — Alerts (20s).** Point to the alerts. "It warns me I'd cross my limit around the 28th and that dining is running 37% above last month. It tells me the fix in dollars a day, without scolding."
Drag the **Pretend today is** slider to the 8th: "Earlier in the month, it's calm. Later, it warns."

**0:45 — Autopays (10s).** Spending → Autopays: "Every subscription and which card it's on. It caught a price rise, Spotify billed twice, and a service charging after I cancelled. Cancel opens only the official page."

**0:55 — Money + receipts (10s).** Money tab: "All accounts and investments in one place, with gains and losses." Receipts tab: "Photos stay on this device."

**1:05 — Insights (10s).** "A 'try a cut' slider shows what trimming dining by 20% saves per month and per year."

**1:15 — Privacy + close (15s).** Privacy tab: "No bank login, no server. The browser blocks uploads, and the demo is fiction. Link in the description."

## Interview answers (AI PM)

- **Why this problem?** Trust and clarity are the barriers, not features. Competitors are strong but complex, subscription-priced, and need bank access.
- **How did you prioritize?** Cut anything that adds risk or friction (bank connections, investment advice). Kept the "10-second answer" and privacy.
- **How would you measure success?** Time to first "spend today" number, weekly return, alert helpfulness, and staying under limit in 2 of 3 months. Targets are hypotheses, not results.
- **What's the biggest risk?** Browser-only data can be lost. Mitigation: export now, encrypted sync later.
- **Where does AI fit?** A skill that explains spending in plain English from the user's own files, with strict privacy rules, instead of a black-box recommender.
