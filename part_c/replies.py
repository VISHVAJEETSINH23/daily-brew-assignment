"""part_c/replies.py: the suggested reply for a ticket, based on the customer's latest order.

One template per order status. The facts come from the Part B knowledge base
(kb-004 shipping times, kb-017 damaged items, kb-018 refunds), so the support tool
and Brew Buddy tell customers the same thing. Support edits the text before sending.
"""
from datetime import datetime

SIGN_OFF = "\n\nThanks,\nDaily Brew Support"


def short_date(iso_text):
    return datetime.fromisoformat(iso_text).strftime("%d %b")  # "21 Nov"


def suggested_reply(order):
    """order: a row from db.latest_order() (or None if the customer has no orders)."""
    if order is None:
        return ("Hi, thanks for reaching out! Could you share your order number "
                "(it starts with DB) so I can check it for you?" + SIGN_OFF)

    first_name = order["customer_name"].split()[0]
    hello = f"Hi {first_name}, thanks for reaching out!"
    oid, status = order["order_id"], order["status"]

    if status == "packed" and order["stuck"]:
        body = (f"I'm sorry, your order {oid} ({order['items']}) is taking longer than usual to "
                "ship. I've flagged it with our warehouse team and will share the tracking number "
                "as soon as it's on its way.")
    elif status == "packed":
        body = (f"Your order {oid} ({order['items']}) is packed and will be handed to the "
                "courier soon. Orders usually ship within 1–2 business days, and you'll get "
                "the tracking number as soon as it ships.")
    elif status == "shipped" and order["late"]:
        body = (f"I'm sorry, your order {oid} shipped with {order['courier']} on "
                f"{short_date(order['shipped_at'])} and is taking longer than it should. "
                f"I've raised it with {order['courier']} (AWB {order['awb']}) and we'll update "
                "you as soon as we hear back.")
    elif status == "shipped":
        body = (f"Your order {oid} shipped with {order['courier']} on "
                f"{short_date(order['shipped_at'])}. You can track it with AWB {order['awb']} "
                "on the courier's website. Delivery usually takes 3–7 business days "
                "depending on your pin code.")
    elif status == "delivered":
        body = (f"Our records show your order {oid} as delivered. If you haven't received it, "
                "or anything arrived damaged, leaking or wrong, please reply with a photo within "
                "48 hours of delivery and we'll send a free replacement or a full refund.")
    elif status == "returned":
        body = (f"We've received the return for your order {oid}. The refund goes back to your "
                "original payment method within 5–7 business days after the return is received. "
                "If you paid Cash on Delivery, please share a UPI ID or bank account for the refund.")
    else:  # a status we don't know: never guess, just hand it over
        body = f"I'm checking on your order {oid} with the team and will get back to you shortly."
    return f"{hello} {body}{SIGN_OFF}"
