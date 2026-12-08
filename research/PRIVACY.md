# Privacy design

Goal: anyone can open the live demo link and see nothing about the author or any real person, and real users never have to trust a server.

## How the live demo protects the author
1. **100% synthetic data.** Accounts, merchants, balances and holdings are generated in code (seeded random). Merchant names are invented; tickers are fictional.
2. **No personal info in the repo.** No real name, email, bank, or statement. Commit with a project identity or GitHub's `noreply` email (`ID+username@users.noreply.github.com`) and turn on *Keep my email address private* in GitHub settings.
3. **Static site.** No server, database, API keys, analytics, cookies, or third-party scripts/fonts. Nothing to leak or to breach.
4. **Browser-enforced no-upload.** `index.html` ships a Content-Security-Policy with `connect-src 'none'`; `default-src 'none'` blocks all other loads. A bug can't exfiltrate data.
5. **Visitor data isolation.** If a visitor adds data, it lives in their own browser (`localStorage`) and cannot be seen by you or other visitors. They can export or erase it in one click.
6. **Hide amounts** button for screenshots and screen sharing.
7. **Never commit real exports.** `.gitignore` excludes `my-data/` and `*.local.csv`. Test your own statements only locally.

## Before you publish: checklist
- [ ] Search the repo for your name, email, employer, city: `grep -ri "yourname" .`
- [ ] `git log --format='%an <%ae>'` shows only the identity you intend
- [ ] No real CSV/PDF/image files committed
- [ ] GitHub profile email set to private; repo has no secrets (`git log -p | grep -i -E "key|token|secret"`)
- [ ] README states the demo is fictional

## Threat model & honest limits
- Browser `localStorage` is not encrypted. Anyone with access to the device/profile can read it. Roadmap: optional passphrase encryption (Web Crypto).
- Receipt photos stored locally may include card digits; users should avoid photographing full card numbers.
- Hosting providers (e.g. GitHub Pages) see standard request logs (IP, time) for serving the page, but never the data entered, which never leaves the browser.
- Not financial advice. Not a substitute for official statements.
