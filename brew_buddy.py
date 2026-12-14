"""brew_buddy.py: my cheaper version of baseline.py.

Three changes, each one switchable from the command line so its effect can be
measured on its own:
  1. Skip the LLM for order-status questions ("where is my order?"). The KB says
     to hand these to support anyway, so a fixed reply is just as good and free.
  2. Retrieval: send only the top 3 KB entries (BM25 keyword search) instead of all 20.
  3. A smaller model (gpt-oss-20b) with low reasoning effort instead of gpt-oss-120b.

Run:  python brew_buddy.py                      -> all three, writes results_mine.json
      python brew_buddy.py --model big --out results_retrieval_only.json
      python brew_buddy.py --dry-run          -> routing + retrieval only, no API calls
"""
import argparse
import glob
import json
import math
import re
import time
from collections import Counter

import yaml

from llm import chat, BIG_MODEL, SMALL_MODEL

TOP_K = 3

# v1 used the baseline's prompt word for word (results_mine_v1.json). v2 adds the rules my
# hand scoring showed were missing: off-topic replies, Hinglish, every number from the entry,
# no internal ids. Short on purpose: every line here is paid for on every question.
SYSTEM_PROMPT = """You are Brew Buddy, the friendly assistant for Daily Brew coffee.
Answer ONLY using the knowledge base below. If the answer is not in it, say you
are not sure and offer to connect the customer to the support team.
Never give medical advice.
Rules:
- If the question is not about Daily Brew or coffee, say politely that you can only help with Daily Brew questions.
- Reply in English. Only if the customer writes in Hinglish (Hindi words in English letters), reply in Hinglish in English letters, never in Devanagari script.
- Include every number from the relevant entry (amounts, times, temperatures, prices).
- Be warm and professional, 2 to 4 short sentences, no headings. Never mention entry ids or the knowledge base.

KNOWLEDGE BASE:
{kb}
"""


# ---------- Knowledge base ----------

def load_entries():
    """Each kb/*.yaml file is a one-item YAML list: [{id, topic, text}]."""
    entries = []
    for path in sorted(glob.glob("kb/*.yaml")):
        with open(path, encoding="utf-8") as f:
            entries.extend(yaml.safe_load(f))
    return entries


def format_entries(entries):
    # Same shape as the files, so the model sees the same format as the baseline.
    return "\n".join(f"- id: {e['id']}\n  topic: {e['topic']}\n  text: {e['text']}"
                     for e in entries)


# ---------- 1. Order-status detection (no LLM) ----------

ORDER_ID = re.compile(r"\bDB\d{4,}\b", re.IGNORECASE)

# Phrases that mean "where is my order". Deliberately NOT just the word "order":
# "Can I cancel my order?" must still go to the LLM, because the KB answers it.
ORDER_STATUS = re.compile(
    r"where('?s| is) my (order|parcel|package|coffee)"
    # "hasn't arrived", "not delivered yet", "never got my coffee"...
    # but not "I have not received my refund", which is a different question.
    r"|(not|n't|never) (yet )?(arrived|received|got|delivered|come|came)"
    r"(?! (my |the |a )?(refund|replacement|money|reply|call|email))"
    r"|track(ing)? (my )?order|order status"
    r"|order kab|kab aayega|kab milega|abhi tak nahi",
    re.IGNORECASE,
)


def is_order_status(question):
    return bool(ORDER_STATUS.search(question))


def order_status_reply(question):
    """Fixed reply that follows kb-004: ask for the order number, hand over to support."""
    found = ORDER_ID.search(question)
    if found:
        ask = (f"I've noted your order number {found.group(0).upper()}, and I'm handing "
               "this to our support team so they can check exactly where it is.")
    else:
        ask = ("Please share your order number (it starts with DB, for example DB10231) "
               "and I'll hand this to our support team so they can check exactly where it is.")
    return ("I'm really sorry your order hasn't reached you yet. " + ask +
            " Orders usually ship in 1–2 business days and arrive in 3–7 business days "
            "depending on your pin code. Our team replies on WhatsApp and email, "
            "Monday to Saturday, 9 AM to 7 PM.")


# ---------- 2. Retrieval (BM25) ----------

# Common words that carry no meaning for search (English + a few Hinglish fillers).
# Without this, "how", "do", "the", "my" decided the ranking in my first test run.
STOPWORDS = set("""
a an the and or but if of to in on at by for with from as is are was were be been am
i me my we our you your it its this that these those he she they them
do does did can could should would will shall may might must have has had
how what when where which who whom why there here any some all not no
much many more most very so just about after before into over than then too
ka ki ke hai hota hoti mein me se ko kya kitna kitne kitni ek
""".split())


# A few Hinglish/everyday words mapped to the words the KB actually uses.
# BM25 only matches exact words, so "din" would never find "days" without this.
SYNONYMS = {
    "din": "days", "chalega": "last", "fridge": "refrigerated",
    "kitne": "", "rakhe": "store", "rakhna": "store", "banaye": "make", "banana": "make",
    "offer": "code", "coupon": "code", "discount": "code",
}


def stem(word):
    """Very small suffix stripper so "opening"/"opened"/"opens" all become "open"."""
    for suffix in ("ing", "ed", "s"):
        if suffix == "s" and word.endswith("ss"):
            continue  # "press" stays "press"
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            word = word[: -len(suffix)]
            break
    # Drop a final "e" too, so "arrives" -> "arriv" matches "arrived" -> "arriv".
    return word[:-1] if word.endswith("e") and len(word) > 3 else word


def tokenize(text):
    words = re.findall(r"[a-z0-9]+", text.lower())
    words = [SYNONYMS.get(w, w) for w in words]
    return [stem(w) for w in words if w and w not in STOPWORDS]


def bm25_scores(query, entries, k1=1.5, b=0.75):
    """Score every entry against the query with BM25 (the classic keyword-search formula).

    For each query word: rarer words across the KB count more (idf), repeated words
    count more but with diminishing returns (k1), and long entries are slightly
    penalised so they don't win just by being long (b).
    """
    docs = [tokenize(e["topic"] + " " + e["text"]) for e in entries]
    avg_len = sum(len(d) for d in docs) / len(docs)
    n_docs_with = Counter(word for d in docs for word in set(d))
    scores = []
    for doc in docs:
        counts = Counter(doc)
        score = 0.0
        for word in set(tokenize(query)):
            if word not in counts:
                continue
            n = n_docs_with[word]
            idf = math.log(1 + (len(docs) - n + 0.5) / (n + 0.5))
            tf = counts[word]
            score += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * len(doc) / avg_len))
        scores.append(score)
    return scores


def retrieve(question, entries, k=TOP_K):
    """Top-k entries with a score above zero. Zero overlap (e.g. "Who won the IPL?")
    returns nothing, and the prompt then makes the model say it isn't sure."""
    scored = sorted(zip(bm25_scores(question, entries), entries),
                    key=lambda pair: pair[0], reverse=True)
    return [e for score, e in scored[:k] if score > 0]


# ---------- Putting it together ----------

def answer(question, entries, model, reasoning_effort, use_skip=True):
    start = time.time()
    if use_skip and is_order_status(question):
        return {"question": question, "answer": order_status_reply(question),
                "route": "skip", "model": None, "kb_ids": [],
                "input_tokens": 0, "output_tokens": 0,
                "latency_s": round(time.time() - start, 2)}

    picked = retrieve(question, entries)
    kb_text = format_entries(picked) if picked else "(no relevant entries found)"
    text, tok_in, tok_out = chat(SYSTEM_PROMPT.format(kb=kb_text), question,
                                 model=model, reasoning_effort=reasoning_effort)
    return {"question": question, "answer": text,
            "route": "llm", "model": model, "kb_ids": [e["id"] for e in picked],
            "input_tokens": tok_in, "output_tokens": tok_out,
            "latency_s": round(time.time() - start, 2)}


def main():
    parser = argparse.ArgumentParser(description="Cheaper Brew Buddy")
    parser.add_argument("--model", choices=["small", "big"], default="small")
    parser.add_argument("--effort", choices=["low", "medium", "high", "default"], default="low",
                        help="gpt-oss reasoning effort; 'default' sends nothing (like baseline)")
    parser.add_argument("--no-skip", action="store_true", help="send order questions to the LLM too")
    parser.add_argument("--out", default="results_mine.json")
    parser.add_argument("--dry-run", action="store_true",
                        help="show route + retrieved KB ids for each question, no API calls")
    args = parser.parse_args()

    model = SMALL_MODEL if args.model == "small" else BIG_MODEL
    effort = None if args.effort == "default" else args.effort
    entries = load_entries()
    questions = [q.strip() for q in open("eval/questions.txt", encoding="utf-8") if q.strip()]

    if args.dry_run:
        for i, q in enumerate(questions, 1):
            route = "skip" if is_order_status(q) else [e["id"] for e in retrieve(q, entries)]
            print(f"{i:>2}. {route}  {q}")
        return

    results = [answer(q, entries, model, effort, use_skip=not args.no_skip) for q in questions]
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    skipped = sum(r["route"] == "skip" for r in results)
    print(f"done: {len(results)} questions, {skipped} answered without the LLM -> {args.out}")


if __name__ == "__main__":
    main()
