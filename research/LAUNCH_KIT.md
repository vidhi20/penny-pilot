# Launch kit

Don't add any real numbers about users or results you don't have.

## LinkedIn post

I set myself a $1,500 monthly spending limit and a simple goal: save whatever I don't spend.

The hard part wasn't the discipline. It was seeing everything. Checking accounts, a credit card, and investments in separate apps meant I never had one clear answer to "am I on track?"

So I did a PM's first step: I researched what's out there before building. Common complaints about budgeting apps include rising subscription prices, complicated setup, broken bank connections, nagging alerts, and not wanting to hand over bank logins to a third party. Investing is often tracked somewhere else entirely.

That shaped what I built. Leftover is a private budgeting coach:

• One number: "You can spend $X today"
• A forecast that names the date you'd cross your limit
• Calm alerts at 50% / 80% / 100% (and a calm mode)
• Spending, receipts, and investments in one place
• A "try a cut" slider that shows what you'd save
• A Claude skill that turns your bank CSVs into a plain-English check-in

On privacy: no bank login, no server, no analytics. The page is locked so the browser itself blocks any upload. The demo runs only on made-up data.

Things I deliberately didn't build: live bank connections and investment recommendations. They add risk and friction and aren't the job to be done.

Try it (drag the date slider to watch alerts change): https://vidhi20.github.io/leftover-budget-coach/
Code, research and PM write-up: https://github.com/vidhi20/leftover-budget-coach

I'd love feedback from anyone who's tried to stick to a budget. What made you quit your last app?

#ProductManagement #AI #Fintech #Privacy #BuildInPublic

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
