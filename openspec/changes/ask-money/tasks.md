## 1. One question, one tool

He asks "How much did I spend on Eating out in November?" on the Ask page and gets Categories' number.

API:
- [ ] 1.1 `platform/workers_ai.py`: `chat` passes model, messages and tools to the binding and returns the reply;
      `tests/ai_fakes.py` `FakeModel`
- [ ] 1.2 `conversation.opening`: system instructions with today's date, then the question
- [ ] 1.3 `conversation.tool_calls`: reads name, id and inputs from a reply; `final_text` reads the answer
- [ ] 1.4 `tools/menu.py`: `Tool`, `schema(tool)` in the shape the model wants
- [ ] 1.5 `tools/category_totals.py`: for a month, each category's spent, the same numbers `load_totals` gives
- [ ] 1.6 `asking.ask`: question → tool call → tool result → answer, with `used` filled (FakeModel)
- [ ] 1.7 `POST /api/ask`; settings `AI_ASK_ENABLED`, `AI_MODEL`; the `AI` binding in `wrangler.jsonc` (remote in
      dev and prodcopy)

Web:
- [ ] 1.8 `features/ask`: schema, api, `AskPage` at `/ask`, sidebar link
- [ ] 1.9 `AskAnswer`: the sentence and "How I got this: Categories, November 2026"; a waiting state while it thinks
- [ ] 1.10 Playwright (desktop): ask about November's Eating out; the answer holds the Categories page's number

## 2. More questions

- [ ] 2.1 `tools/budget.py`: a month's budget rows (budget, spent, left), from `load_budget`
- [ ] 2.2 `tools/recurring_bills.py`: each bill and paycheck with its amount and next date, from `load_recurring`
- [ ] 2.3 A month before history starts: the tool returns nothing and the answer says "no data", not "$0"
- [ ] 2.4 Web: "How I got this" names Budget and Recurring
- [ ] 2.5 Playwright (desktop): ask what's left in a budget; the answer holds the Budget page's number

## 3. Safety rails

- [ ] 3.1 Broken tool inputs → outcome `unclear`, "I couldn't work that out. Try rewording it."
- [ ] 3.2 A tool name not on the menu → `unclear`; no code runs
- [ ] 3.3 Still asking for tools after 3 rounds → `unclear`
- [ ] 3.4 No tool used and no number to give ("What's the weather?") → `cant_answer` with two example questions
- [ ] 3.5 Model error or 20 s timeout → 503; the page says "Ask isn't answering right now", the question stays
- [ ] 3.6 The footnote (decision 1)
- [ ] 3.7 Daily cap (decision 2): migration 0016 if a table (0014 is find-by-meaning's, 0015 reconnect-bank's); the 51st question → 429 and the page says when it's back
- [ ] 3.8 Switch off → `POST /api/ask` 404 and no sidebar link
- [ ] 3.9 Playwright (desktop): the cap and the off switch, by overriding the API's answer in the browser

## 4. The eval

- [ ] 4.1 `scripts/ask_eval.py`: the 10 questions against the local API, scoring the tool and the number
- [ ] 4.2 Run it once on prod-copy; record the score in `design.md`

## Ship

- [ ] 5.1 Full API suite, pyright, web tests, tsc, oxlint, build; the whole Playwright spec, then the watch run
- [ ] 5.2 `prod-plan.md`: the binding, `AI_ASK_ENABLED` off on prod, migration 0016; `browser-findings.md` per group
