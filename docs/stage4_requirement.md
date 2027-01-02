# Stage 4 requirement (DRAFT, not yet frozen)

Three builds, each frozen separately and useful on its own.

## 4a: Edit investments on the page
- Add, edit and remove holdings: symbol, name, type, optional amount, reason, triggers, dates
  and links. No quantity, cost or trading.
- `config/portfolio.toml` stays the only record. Same validation as today, comments kept,
  symbol checked for price data before saving.
- Invalid saves, or saves over a file changed since the form loaded, change nothing.
- One-click undo; backups kept with the app's data, not in the repository.
- Local access only, with protection against other websites submitting the form.
- No keys or passwords in any file the page can write.

Acceptance: add a holding in under 3 minutes without opening the file; bad and conflicting
saves change nothing; undo restores; removing a holding keeps its review history.

## 4b: Your own news sources
- A second config file: name, address, type (RSS/Atom or plain web page), which holdings, on/off.
- A settings screen on the page to add, edit, test and remove these sources, with the same
  protections as 4a.
- A "test this source" button showing what was read. Logins, paywalls, PDFs and pages that
  need scripts are not supported and say so. Site terms are respected.
- Every new item is listed with link and date. Rights issue, halt, suspension and dividend cut
  are matched by keyword and marked "Read now".
- A failed or empty source shows "Could not check", never a clear result.
- Fetching refuses private network addresses and limits size, time and redirects.
- Mark as read, and "this label was wrong".

## 4c: AI assistance (optional)
- Per item: "Read now" or "Read when convenient", a reason, a next step and a quote that the
  app confirms is in the page. It sorts and explains; it never hides an item or lowers a
  keyword match. No buy, sell or hold, price targets or return forecasts.
- Optional web search (the provider's built-in tool), off by default, switched on in settings:
  a limit on searches per name, lists of sites to allow or block, results shown separately as
  "Found on the web", each with a link and quoted text. "Nothing found" never means nothing
  happened.
- Sends public page text and the security name only (searches include the name). No amounts
  or notes.
- Monthly spending cap and month-to-date spend shown. No key or cap reached: keywords only.
- Key in `.env` on your computer only.
- You label 20 items without seeing the AI's answer, then 5 a week. Results are reported as
  counts. This is too small a sample to claim the AI is reliable.

## Needed before freezing
- 4a: nothing further.
- 4b: the pages you want to use, so they can be tried first.
- 4c: whether the recommendation says buy, hold or reduce, or only what to check; the
  provider; and a monthly cap.
