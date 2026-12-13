# Ask: questions about my money, answered in plain words

**Story.** As William, I want to type a question about my money ("how much did I spend on groceries in
November?") and get a short answer with the exact number, so that I don't have to click through Categories,
Budget and Recurring to find it.

**Acceptance.** On localhost against prod-copy: William opens **Ask** and types "How much did I spend on Eating out
in November?". A few seconds later the answer reads "You spent $214.60 on Eating out in November.", and under it
**How I got this: Categories, November 2026**. The $214.60 is the same number the Categories page shows for
November, to the cent. He asks "What's left in my Eating out budget?" and gets the Budget page's number.

## How it works (one question)

1. William's question and a short menu of **tools** go to a chat model on Workers AI. A tool is one of the app's
   existing functions, described in a sentence (`load_totals`: "category totals for one or more months").
2. The model doesn't answer yet; it replies with the tool to run and its inputs (`category_totals`, `2026-11`).
3. The API runs that function, the same code as the page, so the number is exact.
4. The result goes back to the model, which writes the sentence.
5. The page shows the sentence and the tools that were used.

The model reads the question and words the answer. **It never adds up or makes up a number.**

## Cast

- **Eating out in November.** One tool call (category totals, November); the answer's $214.60 matches Categories.
- **"What's left in my budget for Eating out?"** One call (budget, this month); the answer matches the Budget page.
- **"When is my next rent payment?"** One call (recurring); the answer gives the date and amount Recurring shows.
- **"How much on groceries in March 2026?"** History starts Nov 23, 2026. The tool returns nothing for March, and
  the answer says there's no data for that month rather than "$0".
- **"Should I buy a car?"** The model pulls budget and recurring, and answers from their numbers. Under the answer:
  "This isn't financial advice; it's based on your budget and bills." (Real advice is slice 3.)
- **"What's the weather tomorrow?"** No tool is used. The answer says it only knows his money, with two example
  questions.
- **Workers AI is down or slow.** After 20 seconds the page says "Ask isn't answering right now. Try again in a
  minute." and the question stays in the box.
- **The 51st question today.** The page says the daily limit is reached and Ask is back tomorrow; no model call
  is made.

## Rules

- **Every number in an answer comes from a tool's result.** The model doesn't calculate totals.
- **Tools only read.** No tool changes a category, a note or anything else.
- A tool sees only William's own data, through the same functions and checks the pages use.
- Each answer shows **which tools it used** (page and month), so he can check it.
- A question no tool fits gets "I can't answer that", never a guess.
- An answer that goes beyond a number (should I, can I afford) carries the line "This isn't financial advice; it's
  based on <the pages used>." The API adds it, not the model. (William, 12-12)
- A tool call with broken inputs ends in "I couldn't work that out. Try rewording it.", never an error page.
- Ask can be switched off. When it's off, the page and its endpoint aren't there.
- At most **50 questions a day** (cost cap; about $0.10 a day on the model's prices, mostly inside the free amount).

## Slice 1 scope

- **In:** number questions over three tools: category totals for a month, the budget for a month, recurring bills.
  One question, one answer; no conversation history.
- **Out, for later slices:**
  - Finding by meaning ("rides", "that dinner with Ama"): Vectorize and embeddings, slice 2.
  - Advice ("can I afford…"), slice 3.
  - Weekly summaries and suggested categories without asking, slice 4.
  - Follow-up questions that remember the last answer: once single questions work.

## Proposed decisions (for William)

1. **Model:** `@cf/openai/gpt-oss-120b` ($0.35/M in, $0.75/M out), from the spike below: as accurate as
   `@cf/zai-org/glm-4.7-flash`, three times faster, steadier. Both support function calling and zero data retention
   (Cloudflare model pages, read 12-12). The model name is one setting, so the eval can re-run when new models come.
2. **Switch:** an `AI_ASK_ENABLED` setting, on locally, off on prod until William turns it on. MoneyThread has no
   flag system; one setting is enough for one reader.
3. **Area:** a new `ask` area, the same name in the API and the web. Tools call the existing `load_*` functions
   directly.
4. **Where it lives in the app:** an **Ask** page in the sidebar (not a chat bubble on every page).
5. **Testing:** tools by unit tests; the ask loop with a fake model (as `FakePlaid` fakes Plaid); the real model
   by a small eval set of questions run by hand, not in the test suite.

## Questions

Answered by a throwaway spike on 12-12 (`MoneyThread-spikes/ask-tools`, outside the repo; made-up numbers only):

- **Can the Python Worker call `env.AI.run` with tools?** Yes. `await self.env.AI.run(model, {"messages": …,
  "tools": …})` takes a plain Python dict; the `workers` SDK converts both ways (no `to_js`, no `.to_py()`). Both
  models reply in the OpenAI shape: `choices[0].message.tool_calls[]`, each with `function.name` and
  `function.arguments` as a JSON string. The tool's result goes back as `{"role": "tool", "tool_call_id", "content"}`.
- **Does local development work?** Yes, with `"ai": {"binding": "AI", "remote": true}` and the token from
  `infra.env` (the API's start command already sources it). Every local question is a real, billed model call.
- **Which model?** The same 10 questions, twice each:

  | Model | Right tool and number | Typical time | Neurons per question |
  |---|---|---|---|
  | `gpt-oss-120b` | 18 of 20 | 2.5 s | 30 |
  | `glm-4.7-flash` | 18 of 20 (one miss was the scorer's wording) | 8 s, up to 22 s | 15 |

  gpt-oss-120b is three times faster and steadier; glm-4.7-flash once asked "which month?" instead of assuming
  this one. At 50 questions a day either stays inside the 10,000 free neurons, so cost doesn't decide it.

New findings for the design:

- **Neither model refused "Should I buy a car?".** Both pulled budget and recurring data and gave advice (with the
  tools' numbers, not invented ones). A sentence in the instructions isn't enough to hold the "can't answer" rule.
- **A model can send broken tool inputs.** Once gpt-oss-120b's `arguments` was cut-off JSON; the API must answer
  "couldn't work that out, try rewording" rather than fail.
- **Answers come as Markdown** (bold, sometimes a table) and use narrow no-break spaces in dates; the page renders
  Markdown or we ask for plain text.
- **Cost cap:** an AI Gateway in front of the binding offers spend limits and rate limits (Workers AI bindings
  page); compare it with our own daily count in the design.

## Impact

- API: a new `ask` area; `POST /api/ask`; the Workers AI binding in `wrangler.jsonc`; the `AI_ASK_ENABLED`
  setting; a daily question count (a small table, so a migration).
- Web: an **Ask** page and sidebar link.
- No change to filing, totals, budgets or recurring.
