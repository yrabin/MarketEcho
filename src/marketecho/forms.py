"""Edit, settings and blind-check pages."""
from __future__ import annotations

import os
from html import escape

from . import editor, settings
from .advise import CALLS, NONE, month_spend
from .page import STYLE
from .portfolio import DATE_TYPES, KINDS

FORM_STYLE = ("fieldset{border:1px solid #bbb;border-radius:8px;margin:.8rem 0}"
              "label.row{display:block;margin:.35rem 0}label.row input[type=text],label.row textarea,"
              "label.row input[type=url]{width:100%;box-sizing:border-box;font:inherit;padding:.25rem}"
              "nav a{margin-right:1rem}.error{background:#f8d7da;padding:.5rem .8rem;border-radius:6px}"
              "summary{cursor:pointer;padding:.3rem 0}")
NAV = ("<nav><a href='/'>Weekly check</a><a href='/edit'>Investments</a>"
       "<a href='/settings'>Settings</a><a href='/blind'>Blind check</a></nav>")


def shell(title: str, body: str, message: str = "") -> str:
    note = f"<p class=error>{escape(message)}</p>" if message else ""
    return ("<!doctype html><html lang=en><meta charset=utf-8>"
            "<meta name=viewport content='width=device-width,initial-scale=1'>"
            f"<title>MarketEcho: {title}</title><style>{STYLE}{FORM_STYLE}</style><main>{NAV}"
            f"<h1>{title}</h1>{note}{body}</main></html>")


def field(label: str, name: str, value="", kind="text", hint="") -> str:
    hint = f" <span class=muted>{escape(hint)}</span>" if hint else ""
    if kind == "area":
        control = f"<textarea name={name} rows=3>{escape(str(value))}</textarea>"
    elif kind == "check":
        return (f"<label class=row><input type=checkbox name={name}{' checked' if value else ''}> "
                f"{escape(label)}{hint}</label>")
    else:
        control = f"<input type={kind} name={name} value='{escape(str(value))}'>"
    return f"<label class=row>{escape(label)}{hint}{control}</label>"


def form(action: str, token: str, body: str, button: str, **hidden) -> str:
    extra = "".join(f"<input type=hidden name={k} value='{escape(str(v))}'>" for k, v in hidden.items())
    return (f"<form method=post action={action}><input type=hidden name=token value={token}>"
            f"{extra}{body}<button>{button}</button></form>")


def choice(label: str, name: str, options, current) -> str:
    items = "".join(f"<option{' selected' if o == current else ''}>{o}</option>" for o in options)
    return f"<label class=row>{label} <select name={name}>{items}</select></label>"


def holding_fields(document, table) -> str:
    symbol = table.get("symbol", "")
    out = (field("Yahoo symbol", "symbol", symbol, hint="for example AAPL or D05.SI")
           + field("Name", "name", table.get("name", ""))
           + choice("Type", "kind", KINDS, table.get("kind", "etf"))
           + field("Amount in SGD (optional)", "amount_sgd", table.get("amount_sgd", ""))
           + field("Your reason", "reason", table.get("reason", ""))
           + field("Alerts, one per line", "triggers",
                   editor.triggers_text(document, symbol) if symbol else "", "area",
                   'price|drawdown above|below number "note"')
           + field("Your dates, one per line", "dates", editor.dates_text(table), "area",
                   f"YYYY-MM-DD type label; type is {', '.join(DATE_TYPES)}")
           + field("Announcements link", "announcements", table.get("announcements", ""), "url"))
    return out + (field("Gearing % and date (REIT)", "gearing", editor.pair_text(table, "gearing"))
                  + field("Interest cover and date (REIT)", "interest_cover",
                          editor.pair_text(table, "interest_cover")))


def edit_page(config, token: str, message: str = "") -> str:
    document, version = config.document(), config.version()
    holdings = document.get("holding", [])
    out = [f"<p class=muted>{len(holdings)} of 20 names. Saved to {escape(config.path.name)}. "
           "The weekly check page updates shortly after a save; reload it.</p>"]
    if config.history():
        out.append(form("/edit/undo", token, "", "Undo last change", version=version))
    for table in holdings:
        symbol = table.get("symbol", "")
        out.append(f"<details><summary><b>{escape(str(table.get('name', symbol)))}</b> {escape(symbol)}</summary>"
                   + form("/edit/save", token, holding_fields(document, table), "Save",
                          version=version, original=symbol)
                   + form("/edit/remove", token,
                          field(f"Yes, remove {symbol} and its alerts", "confirm", False, "check"),
                          "Remove", version=version, original=symbol) + "</details>")
    out.append("<details><summary><b>Add an investment</b></summary>"
               + form("/edit/save", token, holding_fields(document, {}), "Add",
                      version=version, original="") + "</details>")
    return shell("Investments", "".join(out), message)


def source_fields(table) -> str:
    return (field("Name", "name", table.get("name", ""))
            + field("Web address", "url", table.get("url", ""), "url")
            + choice("Type", "type", settings.SOURCE_TYPES, table.get("type", "rss"))
            + field("Investments", "holdings", ", ".join(table.get("holdings", ["*"])),
                    hint="symbols separated by commas, or * for any that are mentioned")
            + field("Only links containing (web pages)", "link_contains", table.get("link_contains", ""))
            + field("On", "enabled", table.get("enabled", True), "check"))


def settings_page(config, token: str, db, today, message: str = "", test: str = "") -> str:
    document, version = config.document(), config.version()
    ai = settings.AI_DEFAULTS | dict(document.get("ai", {}))
    search = settings.SEARCH_DEFAULTS | dict(document.get("search", {}))
    out = [test]
    if config.history():
        out.append(form("/settings/undo", token, "", "Undo last change", version=version))
    out.append("<h2>News sources</h2>")
    for table in document.get("source", []):
        name = str(table.get("name", ""))
        out.append(f"<details><summary><b>{escape(name)}</b> <span class=muted>{escape(str(table.get('url', '')))}"
                   "</span></summary>"
                   + form("/settings/source", token, source_fields(table), "Save", version=version, original=name)
                   + form("/settings/test", token, "", "Test this source", original=name)
                   + form("/settings/remove", token, "", "Remove", version=version, original=name)
                   + "</details>")
    out.append("<details><summary><b>Add a source</b></summary>"
               + form("/settings/source", token, source_fields({}), "Add", version=version, original="")
               + "</details>")

    def key_state(name):
        if config.default:  # only the demo has built-in defaults
            return "not needed in the demo"
        return "set" if os.environ.get(name) else f"not set: add {name} to your .env file"

    spent = month_spend(db, today.strftime("%Y-%m"))
    out.append(f"<h2>AI service</h2><p class=muted>Key: {key_state('AI_API_KEY')}. "
               f"Spent this month: {spent:.4f} of {ai['monthly_limit']:g}.</p>")
    out.append(form("/settings/ai", token,
                    field("Use AI", "enabled", ai["enabled"], "check")
                    + field("API address", "url", ai["url"], "url", "OpenAI-compatible, such as https://host/v1")
                    + field("Model", "model", ai["model"])
                    + field("Price per million input tokens", "input_price_per_million", ai["input_price_per_million"])
                    + field("Price per million output tokens", "output_price_per_million", ai["output_price_per_million"])
                    + field("Monthly spending limit", "monthly_limit", ai["monthly_limit"],
                            hint="same currency as the prices; 0 means no calls"),
                    "Save AI settings", version=version))
    out.append(f"<h2>Web search (optional)</h2><p class=muted>Key: {key_state('SEARCH_API_KEY')}.</p>")
    out.append(form("/settings/search", token,
                    field("Search the web", "enabled", search["enabled"], "check")
                    + field("Search address", "url", search["url"], "url")
                    + field("Searches per name", "max_per_name", search["max_per_name"])
                    + field("Price per search", "price_per_search", search["price_per_search"])
                    + field("Only these sites", "allow", ", ".join(search["allow"]))
                    + field("Never these sites", "block", ", ".join(search["block"])),
                    "Save search settings", version=version))
    return shell("Settings", "".join(out), message)


def blind_page(db, token: str, message: str = "") -> str:
    """Choose from the evidence before seeing what the AI said."""
    import json

    done = db.execute("SELECT b.choice, c.call FROM blind b JOIN calls c ON c.id = b.call_id").fetchall()
    matched = sum(choice_ == call for choice_, call in done)
    out = [f"<p>You have done {len(done)} of 20 to start, then about 5 a week. "
           f"Your choice matched the AI in {matched} of {len(done)}. "
           "These are counts only; they are too few to show the AI is reliable.</p>"]
    row = db.execute("SELECT id, symbol, day, evidence FROM calls WHERE id NOT IN (SELECT call_id FROM blind) "
                     "ORDER BY id LIMIT 1").fetchone()
    if not row:
        return shell("Blind check", "".join(out) + "<p>Nothing new to check.</p>", message)
    call_id, symbol, when, evidence = row
    out.append(f"<h2>{escape(symbol)} <span class=muted>{when}</span></h2><ul>")
    for e in json.loads(evidence):
        out.append(f"<li><a href='{escape(e['url'])}' rel=noreferrer>{escape(e['title'])}</a> "
                   f"<span class=muted>{e['published'] or 'date unknown'}</span><br>{escape(e['text'][:600])}</li>")
    out.append("</ul>" + form("/blind", token, choice("Your call", "choice", (*CALLS, NONE), NONE),
                             "Record", call_id=call_id))
    return shell("Blind check", "".join(out), message)
