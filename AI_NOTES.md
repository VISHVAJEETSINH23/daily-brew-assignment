# AI_NOTES

## How I Used AI

I used Claude Code as my primary AI development assistant during this assignment. It generated most of the code based on my instructions, but I didn't rely on its output blindly.

I ran the application, tested different scenarios, reviewed the results, checked the UI manually, and evaluated all chatbot responses myself. Whenever I found something incorrect or inefficient, I investigated the issue and made changes.

Below are some examples where the AI's initial implementation was not good enough and how I identified and addressed those problems.

## 1. Part C – Search Suggestions and SQLite Indexing

**What went wrong:**

The initial search only worked when the user entered a complete phone number, order ID, or AWB. If an agent entered only a few characters, the application displayed "No customer found".

This made the search less practical because support agents might not always have complete customer information.

**How I identified it:**

I tested the search from a support agent's perspective. I expected suggestions to appear while typing, similar to how search works on platforms like Flipkart.

**What I changed:**

I implemented a dropdown that provides suggestions for customers, orders, and AWBs using partial input, including customer names.

While working on this, I also identified a performance issue in the AI-generated SQL query. Its initial implementation constructed the search pattern inside SQL using `:prefix || '*'`, which prevented SQLite from using the index efficiently.

I investigated this using `EXPLAIN QUERY PLAN`.

I changed the implementation so Python generates the complete search pattern (for example, `98765*`) and passes it directly to SQLite.

I also added a test in `part_c/test_part_c.py` to verify that suggestion queries use indexes.

**Commit:** `2aa1983`

## 2. Part B – Chatbot Responding in the Wrong Language

**What went wrong:**

My first chatbot implementation scored 12/15 during manual evaluation.

Based on the results, I updated the prompt to make responses follow the customer's language and writing style. I also added instructions for Hinglish responses to use English letters.

However, the updated prompt introduced an unexpected issue.

When I tested Q11, "Is there any discount code I can use right now?", the chatbot responded entirely in Hindi using Devanagari script, even though the question was written in English.

**How I identified it:**

I manually reviewed all 15 responses before assigning scores. This helped me catch the language inconsistency instead of assuming that the prompt changes had worked correctly.

**What I changed:**

I made the language instructions more explicit:

- Respond in English by default.
- If the customer writes in Hinglish, respond in Hinglish using English letters.
- Never use Devanagari when responding in Hinglish.

After updating the prompt, I tested the responses again and confirmed that Q11 was answered in English.

One of the subsequent runs also encountered Groq's rate limit, which affected the response-time measurement and resulted in an average of 4.50 seconds. I didn't use that result for the final evaluation. Instead, I waited and ran the evaluation again.

The final run achieved **15/15**.

I also retained the original results in `results_mine_v1.json` so the comparison between the first and final versions remained available.

**Commit:** `87ca002`

## 3. Baseline Evaluation – Windows Unicode Encoding Error

**What went wrong:**

Before spending money on the actual LLM evaluation, I tested `baseline.py` using a mock LLM that returned short, plain-English responses. The test passed successfully.

However, during the first actual run, all 15 calls to the larger model completed, but the application crashed while trying to save the results to `results_baseline.json`.

The issue was related to Windows' default text encoding. The starter code opened the output file without specifying an encoding, so Python used cp1252. This encoding could not handle a special space character (`\u202f`) returned in the actual model responses, resulting in a `UnicodeEncodeError`.

As a result, the 15 responses were not saved.

**How I identified it:**

The application ended with a `UnicodeEncodeError`, and the expected results file was not created.

The earlier mock test had not caught this because its responses did not contain the special characters returned by the real model.

**What I changed:**

The assignment restricted modifications to `baseline.py` outside the `call_llm` function, so I avoided changing the starter code or adding an encoding parameter.

Instead, I reran the application using Python's UTF-8 mode through the environment variable `PYTHONUTF8=1`.

This resolved the encoding issue without modifying the restricted starter code.

I also documented the Windows-specific workaround in the README so reviewers can reproduce the run.

The failed attempt cost approximately ₹1 extra. Its 15 API calls are still recorded in the first 15 lines of `usage_log.jsonl`, but I excluded them from the evaluation table and documented why.

**Key learning:** A successful mock test doesn't guarantee that the application will work with real model output. My mock responses should have included special characters and other realistic content, such as Hindi text, the ₹ symbol, and special whitespace characters.

**Commit:** `65e1c22`

## 4. A Decision I Made Differently from AI's Recommendation

One decision where I deliberately went against the AI's recommendation was whether to build Part A.

**What AI suggested:**

The assignment allowed Part B followed by either Part A or Part C. Since I had already completed Part C, Claude Code recommended skipping Part A and spending the remaining time improving the README, notes, and video.

**What I decided:**

I built Part A as well.

**Why I made that decision:**

The role involves working with Shopify stores and e-commerce operations. I felt that building a functional product page would demonstrate something directly relevant to that work.

I implemented:

- A product page that loads product information from individual JSON configurations.
- An offer banner that automatically activates and expires based on configured dates.
- A functional shopping cart and checkout flow.
- A separate test suite containing 16 tests.

I deliberately used plain HTML, CSS, and JavaScript so the project could run without additional installations and remain easy for me to understand, test, and explain.

I wanted to demonstrate both the internal tooling side through Part C and the customer-facing e-commerce experience through Part A.

**Commit:** `cd1272a`

## 5. Development Timeline

| Date | Work completed |
|---|---|
| 12–13 December | Part B implementation, baseline evaluation, and manual scoring. Baseline: 11/15; my version: 12/15. |
| 13 December | Part C implementation using SQLite and benchmarking with 100,000 orders. |
| 13–14 December | Part A product page, offer banner, cart, checkout, and testing. |
| 14 December | Prompt improvements, three evaluation runs, and final chatbot score of 15/15. |

## Final Reflection

The biggest lesson from this assignment was that AI-generated code should never be treated as automatically correct.

AI helped me implement features faster, but testing and reviewing its output were equally important. Some issues only became visible when I used the application in realistic scenarios or tested it with actual model responses.

I also learned to look beyond whether a feature simply works. Performance, usability, error handling, and the quality of the final experience matter just as much.

Most importantly, I learned not to follow AI recommendations without evaluating them against the actual objective. Building Part A despite the suggestion to skip it was one example of making that decision myself.