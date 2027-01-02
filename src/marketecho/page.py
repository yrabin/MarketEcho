"""The one-page weekly digest."""
from __future__ import annotations

from html import escape

from .store import DECISIONS, VIEWS

STYLE = """body{font:15px/1.45 system-ui,sans-serif;max-width:44rem;margin:1rem auto;padding:0 1rem;
color:#1a1a1a}h1{font-size:1.3rem}h2{font-size:1.05rem;margin:1.2rem 0 .4rem}
.card{border:1px solid #bbb;border-radius:8px;padding:.6rem .8rem;margin:.6rem 0}
.advice{background:#eef4ff;border-radius:6px;padding:.1rem .8rem;margin:.5rem 0}
.warn{background:#fff3cd;padding:.5rem .8rem;border-radius:6px}.muted{color:#555;font-size:.9rem}
table{border-collapse:collapse;width:100%}td{padding:.1rem .4rem .1rem 0;vertical-align:top}
input,select,button{font:inherit;padding:.2rem}
form label{display:inline-block;margin:.2rem .6rem .2rem 0}"""

COSTS = [
    ("Gains and dividends", "IRAS treats share gains held as personal investments as generally not "
     "taxable. S-REIT distributions to individuals are generally tax exempt, with exceptions such "
     "as holdings through a partnership or a trade.", "https://www.iras.gov.sg/taxes/individual-income-tax/"
     "basics-of-individual-income-tax/what-is-taxable-what-is-not/gains-from-sale-of-property-shares-and-financial-instruments"),
    ("US dividends", "Withholding for non-resident aliens is generally 30% unless a treaty lowers it. "
     "We found no confirmation of a reduced rate for Singapore.",
     "https://www.irs.gov/pub/irs-pdf/p515.pdf"),
    ("US estate tax", "Estates of non-US persons with more than US$60,000 of US-situated assets, "
     "including US company stock, generally have to file. Check how your US-listed funds are treated.",
     "https://www.irs.gov/businesses/small-businesses-self-employed/estate-tax-for-nonresidents-not-citizens-of-the-united-states"),
]
CHECKED = "29 December 2026"


def pct(value, signed=True):
    if value is None:
        return "n/a"
    return f"{value:+.0%}" if signed else f"{value:.0%}"


def money(value):
    return f"-S${abs(value):,.0f}"


def when_line(value):
    return f"{escape(value[0])} ({escape(value[1])})" if value else "unknown"


def dividend_text(view, off):
    if off:
        return "source off"
    if not view:
        return "not available"
    parts = []
    for label, payments in (("Last 365 days", view["recent"]), ("365 days before", view["before"])):
        listed = ", ".join(f"{p[1]:g} {escape(p[2])} ({p[0]})" for p in payments) or "none recorded"
        parts.append(f"{label}: {listed}")
    if view["totals"]:
        a, b, currency = view["totals"]
        parts.append(f"Totals: {a:g} against {b:g} {escape(currency)}")
    else:
        parts.append(f"No total: {view['why_no_total'] or 'no payments'}")
    return "<br>".join(parts) + f"<br><span class=muted>Yahoo, fetched {view['fetched']}</span>"


def fact_rows(n):
    """Rows for dates, dividends and company figures."""
    if "off" not in n:
        return []
    etf, off = n["kind"] == "etf", set(n["off"])
    rows = []
    for label, key in (("Next results", "results"), ("Next ex-dividend", "ex_dividend")):
        if n[key]:
            rows.append((label, when_line(n[key])))
        else:
            rows.append((label, "not applicable" if etf else "source off" if "calendar" in off else "unknown"))
    rows.append(("Dividends", dividend_text(n["dividends"], "dividends" in off)))
    figures = [f"{escape(a)}: {escape(b)} <span class=muted>(Yahoo, {c}{', old' if old else ''})</span>"
               for a, b, c, old in n["company"]]
    figures += [f"{escape(k)}: {v['value']:g} <span class=muted>(entered by you, {v['date']})</span>"
                for k, v in n["manual"].items()]
    empty = "not applicable" if etf else "source off" if "company" in off else "not available"
    rows.append(("Company figures", "<br>".join(figures) or empty))
    return rows


def check_text(check):
    if not check:
        return "not reviewed by you"
    text = f"you marked {escape(check['view'])} on {check['recorded_at'][:10]}"
    if check["note"]:
        text += f": {escape(check['note'])}"
    if check["link"]:
        text += f" (<a href='{escape(check['link'])}' rel=noreferrer>your source</a>)"
    return text


def advice_block(n, form, token, read, wrong):
    """The recommendation, shown first on a card."""
    advice = n.get("advice")
    if not advice:
        return ""
    call = advice["call"]
    head = f"<b>{call.upper() if call != 'not enough information' else 'Not enough information'}</b>"
    if advice["confidence"]:
        head += f" · confidence {advice['confidence']}"
    out = [f"<div class=advice><p>AI recommendation: {head}</p>"]
    if advice["reasons"]:
        out.append("<ul>" + "".join(
            f"<li>{escape(r['text'])}<br><span class=muted>“{escape(r['quote'])}” "
            f"<a href='{escape(r['url'])}' rel=noreferrer>source</a> {r['published'] or 'date unknown'}</span></li>"
            for r in advice["reasons"]) + "</ul>")
    if advice["next_step"]:
        out.append(f"<p>Next step: {escape(advice['next_step'])}</p>")
    out += [f"<p class=muted>{escape(note)}</p>" for note in advice["notes"]]
    if n.get("past_calls"):
        parts = []
        for c in n["past_calls"]:
            since = "" if c["since"] is None else f", price {c['since']:+.1%} since"
            parts.append(f"{c['day']} {c['call']}{since}")
        out.append(f"<p class=muted>Logged calls: {escape('; '.join(parts))}</p>")
    if form and advice["reasons"]:
        if (n["symbol"], call) in wrong:
            out.append("<p class=muted>You marked this kind of call as wrong.</p>")
        else:
            out.append(mark_button(token, n["symbol"], "wrong", call, "This was wrong"))
    return "".join(out) + "</div>"


def mark_button(token, symbol, kind, ref, label):
    return (f"<form method=post action=/mark style=display:inline><input type=hidden name=token value={token}>"
            f"<input type=hidden name=symbol value='{escape(symbol)}'><input type=hidden name=kind value={kind}>"
            f"<input type=hidden name=ref value='{escape(str(ref))}'><button>{label}</button></form>")


def news_block(n, form, token, read):
    state = n.get("news")
    if state is None:
        return ""
    if not state["sources"]:
        summary = "No source configured for this name."
    elif state["failed"]:
        summary = "Could not check: " + "; ".join(state["failed"])
    else:
        latest = max((i["published"] or "" for i in state["items"]), default="") or "date unknown"
        summary = f"{len(state['sources'])} source(s) read, {len(state['items'])} recent item(s), latest {latest}."
    out = [f"<p class=muted>News: {escape(summary)}</p>"]
    web = [w | {"id": None, "read_now": False, "headline_only": False}
           for w in (n.get("advice") or {}).get("web", [])]
    for heading, items in (("", state["items"]), ("Found on the web", web)):
        shown = [i for i in items if (n["symbol"], str(i["id"])) not in read]
        if not shown:
            continue
        out.append(f"<p class=muted>{heading}</p>" if heading else "")
        out.append("<ul>")
        for i in shown:
            tag = "<b>Read now:</b> " if i["read_now"] else ""
            extra = " · headline only" if i["headline_only"] else ""
            button = mark_button(token, n["symbol"], "read", i["id"], "Mark read") if form and i["id"] else ""
            out.append(f"<li>{tag}<a href='{escape(i['url'])}' rel=noreferrer>{escape(i['title'])}</a> "
                       f"<span class=muted>{escape(i['source'])}, {i['published'] or 'date unknown'}{extra}</span> "
                       f"{button}</li>")
        out.append("</ul>")
    return "".join(out)


def card(n, digest, review, form, check=None, changes=(), token="", read=(), wrong=()):
    out = [f"<div class=card><h2>{escape(n['name'])} <span class=muted>{escape(n['symbol'])}</span></h2>"]
    if n["reason"]:
        out.append(f"<p>Your reason: {escape(n['reason'])}</p>")
    if "price" not in n:
        return "".join(out) + "<p>No data.</p></div>"
    rows = [("Last close", f"{n['price']:,.2f} {escape(n['currency'])} on {n['price_date']}; "
                           f"{n['drawdown_pct']:.0f}% below its 1-year high")]
    amount = n["amount_sgd"] or 10000
    basis = f"on your S${amount:,.0f}" if n["amount_sgd"] else "per S$10,000"
    if n.get("loss") is None:
        rows.append(("Bad 3 months", "No estimate (not enough history or no exchange rate)"))
    else:
        lead = ("About 1 in 10 three-month periods lose more than" if digest["estimate_validated"]
                else "Historically, 1 in 10 three-month periods lost more than")
        label = "" if n["validated"] else " <b>Not validated for this instrument.</b>"
        rows.append(("Bad 3 months", f"{lead} {n['loss']:.0%} ({money(n['loss'] * amount)} {basis}).{label}"))
    if "worst" in n:
        rows.append(("Worst 3 months", f"{n['worst']:.0%} ({money(n['worst'] * amount)}) "
                                       f"since {n['history_from']}. It can be worse than this."))
    rows.append(("Past 12 months", f"{pct(n.get('past_year'))} in SGD; {escape(digest['index'])} "
                                   f"{pct(digest['index_past_year'])}; cash {digest['cash_rate']:.1%} a year"))
    if "share" in n:
        rows.append(("Share", f"{n['share']:.0%} of the amounts you entered"))
    if n.get("next_date"):
        rows.append(("Next date", escape(n["next_date"])))
    rows += fact_rows(n)
    link = n.get("announcements")
    verify = (f"<a href='{escape(link)}' rel=noreferrer>Announcements</a>: link available, not read"
              if link else "No announcements link set")
    rows.append(("Your review", f"{check_text(check)}. {verify}"))
    if changes:
        rows.append(("Since your review", "<br>".join(escape(c) for c in changes)))
    out.append(advice_block(n, form, token, read, wrong))
    out.append("<table>" + "".join(f"<tr><td class=muted>{k}</td><td>{v}</td></tr>" for k, v in rows) + "</table>")
    out.append(news_block(n, form, token, read))
    out += [f"<p class=muted>{escape(note)}</p>" for note in n["notes"]]
    if review:
        out.append(f"<p class=muted>Last review: {escape(review['decision'])} "
                   f"({review['recorded_at'][:10]}) {escape(review['note'])}</p>")
    if form:
        options = "".join(f"<option>{d}</option>" for d in DECISIONS)
        views = "".join(f"<option>{v}</option>" for v in VIEWS)
        options = "<option value=''>choose</option>" + options
        out.append(f"<form method=post action=/review><input type=hidden name=token value={token}><input type=hidden name=symbol value='{escape(n['symbol'])}'>"
                   f"<input type=hidden name=as_of value='{digest['as_of']}'>"
                   f"<label>Decision <select name=decision>{options}</select></label> "
                   f"<label>News and fundamentals <select name=view><option value=''>not checked</option>"
                   f"{views}</select></label> "
                   f"<label>Note <input name=note maxlength=500></label> "
                   f"<label>Source link <input name=link maxlength=500 type=url></label> "
                   f"<button>Save</button></form>")
    return "".join(out) + "</div>"


def render(digest: dict, reviews: dict | None = None, status: str = "", form: bool = False,
           checks: dict | None = None, changes: dict | None = None, token: str = "",
           read: set = frozenset(), wrong: set = frozenset()) -> str:
    out = ["<!doctype html><html lang=en><meta charset=utf-8>"
           "<meta name=viewport content='width=device-width,initial-scale=1'>"
           f"<title>MarketEcho weekly check</title><style>{STYLE}</style><main>"
           f"<h1>Weekly check: data to {digest['as_of']}</h1>"]
    if form:
        out.insert(1, "<nav><a href='/edit'>Investments</a> · <a href='/settings'>Settings</a> · "
                      "<a href='/blind'>Blind check</a></nav>"
                      f"<form method=post action=/run><input type=hidden name=token value={token}>"
                      "<button>Check now</button></form>")
    if digest.get("settings_problem"):
        out.append(f"<p class=warn>Settings problem, so no news or AI: {escape(digest['settings_problem'])}</p>")
    if digest.get("ai") and digest["ai"]["enabled"]:
        out.append(f"<p class=muted>AI spend this month: {digest['ai']['spent']:.4f} of {digest['ai']['limit']:g}. "
                   "AI calls can be wrong and are not advice from a licensed adviser. Read the sources.</p>")
    if digest["synthetic"]:
        out.append("<p class=warn><b>DEMO: made-up data, not market data.</b></p>")
    out.append(f"<p class=muted>{digest['current']} of {len(digest['names'])} names current. {escape(status)}</p>")
    if digest["cash_old"]:
        out.append(f"<p class=warn>Your cash rate is over 45 days old ({digest['cash_date']}).</p>")
    out.append(f"<h2>Needs your attention ({len(digest['flags'])})</h2>")
    if digest["flags"]:
        out.append("<ul>" + "".join(f"<li><b>{escape(f['symbol'])}</b>: {escape(f['message'])}</li>"
                                    for f in digest["flags"]) + "</ul>")
    else:
        out.append("<p>Nothing new was flagged. That does not mean nothing is wrong.</p>")
    reviews = reviews or {}
    out.append("<p class=muted>Keyword matches can miss rights issues, dividend cuts and halts. No news does not mean nothing happened.</p>")
    checks, changes = checks or {}, changes or {}
    out += [card(n, digest, reviews.get(n["symbol"]), form, checks.get(n["symbol"]),
                 changes.get(n["symbol"], ()), token, read, wrong) for n in digest["names"]]
    if digest.get("sources"):
        out.append("<h2>Sources</h2><table><tr><td class=muted>Source</td><td class=muted>State</td></tr>"
                   "<tr><td>prices</td><td>Yahoo, or made-up data in demo mode; see the line at the top</td></tr>")
        for s in digest["sources"]:
            state = "off" if not s["on"] else (
                f"last success {s['last_success'] or 'never'}; last failure {s['last_failure'] or 'none'}")
            if s["failed_now"]:
                state += f"; failed for {', '.join(s['failed_now'])}"
            if s["empty_now"]:
                state += f"; nothing returned for {', '.join(s['empty_now'])}"
            out.append(f"<tr><td>{s['source']}</td><td>{escape(state)}</td></tr>")
        out.append("</table>")
    out.append("<h2>How far to trust the 3-month figure</h2><p class=muted>")
    out.append("On 56 funds from 2008 to 2026 it was exceeded about 8% of the time overall, but 43% "
               "of the time in 2008. It is a typical-conditions figure, not a floor. The method was "
               "chosen after an earlier study of the same period.</p>")
    out.append(f"<h2>Singapore cost and tax notes</h2><p class=muted>Checked {CHECKED}; not advice.</p><ul>")
    out += [f"<li>{escape(t)}: {escape(body)} <a href='{url}'>source</a></li>" for t, body, url in COSTS]
    out.append(f"</ul><p class=muted>Cash rate source: {escape(digest['cash_source'])}, "
               f"{digest['cash_date']}. Past results are not forecasts.</p></main></html>")
    return "".join(out)
