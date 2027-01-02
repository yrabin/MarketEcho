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
- Per name: **buy, hold, reduce** or **not enough information**, with a confidence level (low,
  medium, high), reasons, quotes the app confirms are in the source, links and dates. Sponsor
  decision; changes BRD v1.0. No price targets, return forecasts or trading.
- Confidence comes from fixed rules (number of independent sources, how recent, whether they
  agree, whether any source failed), not from the model's own claim. It is not a probability of
  being right.
- Every call is logged and shown against what the price did afterwards. Rights issue, halt,
  suspension and dividend cut are still matched by keyword and always shown.
- Provider: any OpenAI-compatible API. Settings: address, model name, price per token and the
  monthly spending limit. Key in `.env` only.
- Optional web search, off by default, switched on in settings: a limit on searches per name,
  allow and block lists, results shown separately as "Found on the web", each with a link and
  quoted text. "Nothing found" never means nothing happened. Many OpenAI-compatible services
  have no built-in search; one that lacks it needs a separate search service and key.
- Sends public page text and the security name only (searches include the name). No amounts
  or notes.
- Month-to-date spend shown. No key or limit reached: keywords only.
- Key in `.env` on your computer only.
- You label 20 items without seeing the AI's answer, then 5 a week. Results are reported as
  counts. This is too small a sample to claim the AI is reliable.

## Needed before freezing
- 4a: nothing further.
- 4b: the pages you want to use, so they can be tried first.
- 4c: which service the key is for (its address and model), and whether it has web search.
