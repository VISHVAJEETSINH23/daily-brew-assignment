"""The one place that talks to the LLM provider (Groq).

Both baseline.py and brew_buddy.py call chat() so they are measured the same way.
Token counts come from Groq's own `usage` field in the response, never estimated.
"""
import json
import os
import time

from dotenv import load_dotenv
from groq import Groq

load_dotenv()  # reads GROQ_API_KEY, BIG_MODEL, SMALL_MODEL from .env

BIG_MODEL = os.getenv("BIG_MODEL", "openai/gpt-oss-120b")
SMALL_MODEL = os.getenv("SMALL_MODEL", "openai/gpt-oss-20b")

# Every call also appends its full usage record here, so details the starter
# code's 3-value return can't carry (reasoning tokens, cached tokens) are kept.
USAGE_LOG = "usage_log.jsonl"

_client = None


def _get_client():
    # Created on first use, so importing this file never needs a key.
    global _client
    if _client is None:
        _client = Groq()  # picks up GROQ_API_KEY from the environment
    return _client


def chat(system, user, model, reasoning_effort=None):
    """Send one system + user message. Returns (answer_text, input_tokens, output_tokens).

    reasoning_effort ("low" / "medium" / "high") only applies to the gpt-oss models.
    None means "don't send it", so Groq uses its default.
    """
    extra = {"reasoning_effort": reasoning_effort} if reasoning_effort else {}
    response = _get_client().chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": system},
                  {"role": "user", "content": user}],
        include_reasoning=False,  # don't send the thinking text back; it is still billed
        **extra,
    )
    usage = response.usage
    _log_usage(model, reasoning_effort, usage)
    # completion_tokens already includes the hidden reasoning tokens, and that is
    # what Groq bills as output, so it is the honest number to report.
    return response.choices[0].message.content, usage.prompt_tokens, usage.completion_tokens


def _log_usage(model, reasoning_effort, usage):
    details = usage.completion_tokens_details
    cached = usage.prompt_tokens_details
    record = {
        "time": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "model": model,
        "reasoning_effort": reasoning_effort,
        "prompt_tokens": usage.prompt_tokens,
        "completion_tokens": usage.completion_tokens,
        "reasoning_tokens": details.reasoning_tokens if details else None,
        "cached_tokens": cached.cached_tokens if cached else None,
    }
    with open(USAGE_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
