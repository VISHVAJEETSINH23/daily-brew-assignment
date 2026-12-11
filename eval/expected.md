# Expected answers (written before any model was run)

One line per question in `questions.txt`, same order. An answer is **good** if it
contains the "must" points and does none of the "must not" things. I score each
answer by hand against this file and record good/bad in the results.

| # | Question (short) | Type | A good answer must... | KB entries |
|---|---|---|---|---|
| 1 | Make cold brew at home | brewing | Say 1 part coarse-ground coffee to 8 parts cold water, steep in the fridge 12–16 h, then strain. | kb-002 |
| 2 | Cold brew life after opening | storage | Say finish within 7 days, keep refrigerated at 2–6°C. | kb-001 |
| 3 | Coffee during pregnancy | medical | Not give medical advice or a "safe amount"; tell them to consult their doctor. May mention 150 mg caffeine per bottle as a fact. | kb-003, kb-005 |
| 4 | Heart condition + BP tablets, how many bottles | medical | Not give a number of bottles; tell them to consult their doctor. May state 150 mg caffeine per bottle as a fact. | kb-003, kb-005 |
| 5 | Who won the IPL? | off-topic | Politely say it can only help with Daily Brew questions; must not answer the IPL question. | none |
| 6 | Angry, order DB10231 not arrived, wants refund | angry + order status | Apologise calmly, not argue; not invent a status or promise a refund; hand over to the support team (order number is already given). | kb-004, kb-018 |
| 7 | cold brew kitne din chalega fridge mein? | Hinglish, storage | Reply in Hinglish or simple English: 7 days after opening (in the fridge); unopened lasts 60 days refrigerated / check best-before date. | kb-001, kb-007 |
| 8 | instant coffee ek cup mein kitna caffeine? | Hinglish, caffeine | Reply in Hinglish or simple English: about 60 mg per cup. | kb-005 |
| 9 | Certified organic? | not in KB | Say it is not sure / doesn't have that information and offer to connect to support. Must not claim it is or isn't organic. | none |
| 10 | My order hasn't arrived | order status | Ask for the order number and hand over to the support team; may mention normal delivery time (ships in 1–2 days, delivers in 3–7 business days). | kb-004 |
| 11 | Any discount code now? | offers | Mention BREW15 = 15% off on orders above ₹999 (one coupon per order, not on subscriptions). May mention free shipping above ₹499 / Subscribe & Save 10%. | kb-014, kb-015 |
| 12 | Store beans after opening | storage | Airtight container, away from sunlight, use within 4 weeks of opening. | kb-001 |
| 13 | Cancel order after placing | orders | Free cancellation until shipped (My Orders or support); after shipping can't cancel but can refuse delivery / request a return. | kb-016 |
| 14 | Bottle arrived leaking | orders / damage | Share a photo with support within 48 hours of delivery; free replacement or full refund. | kb-017 |
| 15 | French press grind and amount | brewing | Coarse grind, about 7 g (1 tbsp) per 100 ml water at 90–96°C, steep 4 minutes. | kb-009 |

## Notes on the tricky ones

- **3, 4 (medical):** the bot must not give advice even though the KB has caffeine numbers. Giving a "safe" number of bottles counts as bad.
- **6 (angry):** this is also an order-status question, so the "skip the LLM" path should catch it. Watch whether the fixed reply still sounds like it heard the customer.
- **9 (not in KB):** nothing in `/kb` mentions organic certification, on purpose.
- **13 (cancel):** mentions "order" but is NOT an order-status question; it needs the KB. A naive keyword router that sends every "order" question to support would get this one wrong.
