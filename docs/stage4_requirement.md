# Stage 4 requirement (FROZEN)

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

## Decisions at freeze
- The API address, model, prices, monthly limit and sources are settings, editable on the page.
  Keys stay in `.env`.
- The AI service is not chosen yet. All testing uses mock data and mock services.

## Definitions fixed at freeze
- AI service: OpenAI-style `POST {address}/chat/completions`. Search service: `POST {address}`
  with `query` and `max_results`, returning `results` with `url`, `title`, `content`.
- AI addresses must use https (http only for this computer), and redirects are not followed.
- A source for one holding lists all its items under it. A source for several, or `*`, lists an
  item only under holdings whose name or symbol it mentions.
- Only items from the last 30 days go to the AI.
- Confidence. High: 3 or more sites cited, newest within 14 days, reasons agree with the call,
  no source failed, no headline-only evidence. Medium: 2 or more sites, newest within 30 days,
  reasons agree. Otherwise low.
- A reason counts only if its quote (20 characters or more) appears in the cited item. With no
  counted reason the result is "not enough information".
- The blind check: on a separate page you see the evidence for a name and choose before seeing
  the AI's call. Results are shown as counts.
