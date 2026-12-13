"""part_c/views.py: the HTML pieces of the support page, built on the server.

app.py puts these into the page (and sends them again as fragments when the page's
JavaScript asks, e.g. after a search or a resolve). Nothing here changes data.
"""
import html
import re
from datetime import datetime, timedelta

import db
from generate_data import AS_OF
from replies import short_date, suggested_reply

esc = html.escape
CHANNELS = {"whatsapp": "WhatsApp", "email": "Email", "instagram": "Instagram"}
DELIVERY_DAYS = 7  # kb-004: delivery takes 3–7 business days after shipping

# Public tracking pages, best effort: URL formats are taken from each courier's site and may
# change. The AWBs in this dataset are made up, so the courier will report "not found".
TRACKING_URLS = {
    "Delhivery": "https://www.delhivery.com/track/package/{awb}",
    "BlueDart": "https://www.bluedart.com/web/guest/trackdartresultthirdparty?trackFor=0&trackNo={awb}",
    "Ecom Express": "https://ecomexpress.in/tracking/?awb_field={awb}",
    "XpressBees": "https://www.xpressbees.com/shipment/tracking?awbNo={awb}",
}


# ---------- small pieces ----------

def chip(text, kind=""):
    return f'<span class="chip {kind}">{esc(text)}</span>'


def status_chip(status):
    return f'<span class="status {esc(status)}"><i></i>{esc(status)}</span>'


def days_since(iso_text):
    return (AS_OF - datetime.fromisoformat(iso_text)).days


def ago(iso_text):
    days = days_since(iso_text)
    return "today" if days == 0 else "yesterday" if days == 1 else f"{days}d ago"


def initials(name):
    return "".join(part[0] for part in name.split()[:2]).upper()


def phone_link(phone, label=None):
    """Clicking a phone runs a search for that customer."""
    return f'<a href="#" data-search="{esc(phone)}">{esc(label or phone)}</a>'


def track_link(order):
    url = TRACKING_URLS.get(order["courier"])
    if not url:
        return ""
    return (f' <a class="track" href="{esc(url.format(awb=order["awb"]))}" target="_blank" '
            'rel="noopener">Track ↗</a>')


def empty(text):
    return f'<div class="empty"><div class="empty-icon">✓</div>{esc(text)}</div>'


# ---------- order timeline ----------

def timeline(order):
    """Placed → Packed → Shipped → Delivered (or Returned), with what we know about each step.
    We have no delivered date in the data, so none is shown."""
    status = order["status"]
    steps = [("Placed", short_date(order["created_at"]), "done")]
    if status == "packed":
        waiting = f"waiting {days_since(order['created_at'])}d to ship"
        steps += [("Packed", waiting, "stuck" if order["stuck"] else "current"),
                  ("Shipped", "", "todo"), ("Delivered", "", "todo")]
    else:
        steps += [("Packed", "", "done"), ("Shipped", short_date(order["shipped_at"]), "done")]
        if status == "shipped":
            expected = datetime.fromisoformat(order["shipped_at"]) + timedelta(days=DELIVERY_DAYS)
            in_transit = f"in transit {days_since(order['shipped_at'])}d · expected by {expected:%d %b}"
            steps.append(("Delivered", in_transit, "late" if order["late"] else "current"))
        elif status == "returned":
            steps.append(("Returned", "", "returned"))
        else:
            steps.append(("Delivered", "", "done"))
    items = "".join(f'<li class="{state}"><span class="dot"></span><b>{label}</b>'
                    f'<small>{esc(note)}</small></li>' for label, note, state in steps)
    return f'<ol class="timeline">{items}</ol>'


def order_card(order, title="Order", show_customer=False):
    # Red is only for late shipments; stuck in packing needs attention but is amber.
    late = (chip("Late", "danger") if order["late"] else
            chip("Stuck in packing", "warn") if order["stuck"] else "")
    tone = "is-late" if order["late"] else "is-stuck" if order["stuck"] else ""
    courier = (f' · {esc(order["courier"])} <span class="mono">{esc(order["awb"])}</span>{track_link(order)}'
               if order["awb"] else "")
    customer = (f'<div class="small">{phone_link(order["customer_phone"], order["customer_name"])} '
                f'<span class="muted">· {esc(order["customer_phone"])}</span></div>'
                if show_customer else "")
    return (f'<div class="order-card {tone}"><div class="order-head">'
            f'<span class="label">{title}</span><span class="mono strong">{esc(order["order_id"])}</span>'
            f'{status_chip(order["status"])}{late}<span class="price">₹{order["total"]}</span></div>'
            f'{customer}<div class="muted small">{esc(order["items"])}{courier}</div>{timeline(order)}</div>')


# ---------- inbox: open tickets, urgent first ----------

def inbox(conn):
    """Open tickets with why each is urgent. Urgent = the customer has a late order, an
    order stuck in packing, or more than one open ticket.
    Sort: urgent first, then whoever has waited longest."""
    rows = []
    for t in db.open_tickets(conn):
        orders = db.orders_for_phone(conn, t["customer_phone"])
        reasons = []
        if any(o["late"] for o in orders):
            reasons.append("late order")
        if any(o["stuck"] for o in orders):
            reasons.append("stuck in packing")
        if t["open_count"] > 1:
            reasons.append(f"{t['open_count']} open tickets")
        rows.append({"ticket": t, "orders": orders, "reasons": reasons})
    rows.sort(key=lambda r: (not r["reasons"], r["ticket"]["created_at"]))
    return rows


def ticket_card(row):
    t, orders = row["ticket"], row["orders"]
    latest = orders[0] if orders else None
    name = latest["customer_name"] if latest else "Unknown customer"
    urgent = "".join(chip(r, "danger" if r == "late order" else "warn") for r in row["reasons"])
    level = ("urgent" if "late order" in row["reasons"] else "attention" if row["reasons"] else "")

    # The latest order isn't always the one they're asking about: show any other late order.
    other_late = "".join(
        '<div class="warning">⚠ <b>Also has a late order.</b> They may be asking about this one.</div>'
        + order_card(o, "Late order")
        for o in orders if o["late"] and o["order_id"] != latest["order_id"])

    reply = esc(suggested_reply(latest))
    return (f'<article class="ticket {level}" data-id="{esc(t["ticket_id"])}">'
            f'<header class="ticket-head"><div class="who"><div class="avatar">{initials(name)}</div><div>'
            f'<div class="name">{esc(name)} {urgent}</div><div class="muted small">'
            f'{phone_link(t["customer_phone"])} · {esc(t["ticket_id"])} · waiting {days_since(t["created_at"])} days'
            f'</div></div>{chip(CHANNELS.get(t["channel"], t["channel"]), t["channel"])}</div></header>'
            f'<div class="info"><div class="label">Customer wrote</div>'
            f'<div class="bubble">{esc(t["message"])}</div>'
            f'{order_card(latest, "Latest order") if latest else empty("No orders for this phone.")}'
            f'{other_late}</div>'
            f'<div class="composer"><div class="label">Suggested reply · edit before sending</div>'
            f'<textarea rows="8" data-original="{reply}">{reply}</textarea><div class="actions">'
            f'<button class="ghost" data-action="reset">Reset</button>'
            f'<button class="ghost" data-action="copy">Copy</button>'
            f'<button class="whatsapp" data-action="whatsapp" data-phone="{esc(t["customer_phone"])}">'
            f'WhatsApp</button><button class="primary" data-action="resolve">Resolve</button>'
            f'</div></div></article>')


# ---------- the tab panels ----------

def inbox_panel(conn):
    rows = inbox(conn)
    head = (f'<div class="section-head"><h2>Open tickets <span class="count">{len(rows)}</span></h2>'
            '<div class="legend"><span class="key danger"></span>late order'
            '<span class="key warn"></span>needs attention</div></div>')
    return head + ("".join(ticket_card(r) for r in rows) or empty("Inbox zero: every ticket is resolved."))


def late_panel(conn):
    """Two flags: shipped 7+ days and not delivered (the PDF's), and stuck in packing."""
    late = db.late_orders(conn)
    by_courier = " · ".join(f'{esc(r["courier"])} <b>{r["n"]}</b>' for r in db.late_by_courier(conn))
    stuck = db.stuck_in_packing(conn)
    late_html = empty("No late shipments.")
    if late:
        late_html = '<div class="grid">' + "".join(order_card(o, "Order", True) for o in late) + "</div>"
    stuck_html = empty("Nothing stuck in packing.")
    if stuck:
        stuck_html = '<div class="grid">' + "".join(order_card(o, "Order", True) for o in stuck) + "</div>"
    return (f'<div class="section-head"><h2>Shipped over 7 days ago, not delivered '
            f'<span class="count danger">{len(late)}</span></h2>'
            f'<div class="by-courier">By courier: {by_courier}</div></div>{late_html}'
            f'<div class="section-head"><h2>Packed over {db.PACKING_DAYS} days ago, not shipped '
            f'<span class="count warn">{len(stuck)}</span></h2></div>{stuck_html}')


def repeat_panel(conn):
    cards = []
    for r in db.customers_with_many_open_tickets(conn):
        phone, n_open = r["customer_phone"], r["open_count"]
        latest = db.latest_order(conn, phone)
        tickets = "".join(f'<li><b>{esc(t["ticket_id"])}</b> “{esc(t["message"])}” '
                          f'<span class="muted">{ago(t["created_at"])}</span></li>'
                          for t in db.open_tickets_for_phone(conn, phone))
        cards.append(f'<div class="person"><div class="who"><div class="avatar">'
                     f'{initials(latest["customer_name"])}</div><div><div class="name">'
                     f'{phone_link(phone, latest["customer_name"])}</div><div class="muted small">{esc(phone)}'
                     f'</div></div>{chip(f"{n_open} open", "warn")}</div>'
                     f'<ul>{tickets}</ul></div>')
    return f'<div class="grid">{"".join(cards)}</div>' if cards else empty("Nobody has more than one open ticket.")


def resolved_panel(conn):
    """Closed tickets, newest first, each with a Reopen button in case it was closed by mistake."""
    cards = []
    for t in db.closed_tickets(conn):
        latest = db.latest_order(conn, t["customer_phone"])
        name = latest["customer_name"] if latest else t["customer_phone"]
        order = (f'<span class="mono">{esc(latest["order_id"])}</span> {status_chip(latest["status"])}'
                 if latest else "")
        cards.append(f'<div class="person resolved" data-id="{esc(t["ticket_id"])}"><div class="who">'
                     f'<div class="avatar">{initials(name)}</div><div><div class="name">'
                     f'{phone_link(t["customer_phone"], name)}</div><div class="muted small">'
                     f'{esc(t["ticket_id"])} · {ago(t["created_at"])} · '
                     f'{esc(CHANNELS.get(t["channel"], t["channel"]))}</div></div>{chip("Resolved", "ok")}</div>'
                     f'<div class="bubble">{esc(t["message"])}</div>'
                     f'<div class="resolved-foot"><span class="small muted">Latest order: {order}</span>'
                     f'<button class="ghost-btn" data-action="reopen">Reopen</button></div></div>')
    return f'<div class="grid">{"".join(cards)}</div>' if cards else empty("No resolved tickets yet.")


PANELS = {"inbox": inbox_panel, "late": late_panel, "repeat": repeat_panel, "resolved": resolved_panel}


def counts(conn):
    return {"inbox": len(db.open_tickets(conn)), "late": len(db.late_orders(conn)),
            "stuck": len(db.stuck_in_packing(conn)),
            "repeat": len(db.customers_with_many_open_tickets(conn)),
            "resolved": len(db.closed_tickets(conn))}


# ---------- suggestions while typing ----------

SUGGEST_LABELS = {"Phone": "phone", "Order": "order", "AWB": "AWB", "Name": "name"}


def suggestions_html(conn, text):
    """The dropdown under the search box: one row per matching customer. The typed part
    of the matched value is shown in bold, like a shop's search box."""
    rows = db.suggest(conn, text)
    if not rows:
        return '<div class="sug-empty">No customer, order or AWB starts with that.</div>'
    typed = re.sub(r"[^A-Za-z0-9 ]", "", text).strip()  # what suggest() matched on
    out = []
    for field, value, phone, name, extra in rows:
        n = len(typed) if field == "Name" else len(typed.replace(" ", ""))  # length of the bold part
        shown = f"<b>{esc(value[:n])}</b>{esc(value[n:])}"
        detail = {"Phone": f"{extra} {'order' if extra == 1 else 'orders'}",
                  "Order": extra, "AWB": extra, "Name": ""}[field]
        tag = SUGGEST_LABELS[field] + (f" · {esc(str(detail))}" if detail else "")
        out.append(f'<button class="sug" data-search="{esc(phone)}"><div class="avatar tiny">'
                   f'{initials(name)}</div><div class="sug-main"><div>{shown}</div>'
                   f'<div class="muted small">{esc(name)} · {esc(phone)}</div></div>'
                   f'<span class="sug-tag">{tag}</span></button>')
    return "".join(out)


# ---------- search result: one customer ----------

def customer_detail(conn, query):
    phone = db.find_phone(conn, query)
    if phone is None:
        kind, value = db.parse_query(query)
        return f'<p class="not-found">No customer found for {kind.replace("_", " ")} <b>{esc(value)}</b>.</p>'
    orders = db.orders_for_phone(conn, phone)
    first = orders[0]
    tickets = db.open_tickets_for_phone(conn, phone)
    ticket_list = "".join(f'<li><b>{esc(t["ticket_id"])}</b> “{esc(t["message"])}” '
                          f'<span class="muted">{ago(t["created_at"])}</span></li>' for t in tickets)
    open_block = f'<div class="label">Open tickets</div><ul class="plain">{ticket_list}</ul>' if tickets else ""
    cards = "".join(order_card(o) for o in orders)
    return (f'<div class="who big"><div class="avatar">{initials(first["customer_name"])}</div><div>'
            f'<div class="name">{esc(first["customer_name"])}</div><div class="muted small">'
            f'{esc(phone)} · pincode {esc(first["pincode"])}</div></div>'
            f'<div class="stats"><div><b>{len(orders)}</b><span>orders</span></div>'
            f'<div><b>₹{sum(o["total"] for o in orders):,}</b><span>spent</span></div></div></div>'
            f'{open_block}<div class="label">All orders, newest first</div><div class="grid">{cards}</div>')
