## Context

The `ask-money` spike (proposal, Questions) showed a Python Worker can call `gpt-oss-120b` on Workers AI with tools:
the model answers with `tool_calls`, we run them, send the results back, and it writes the sentence. Since then,
find-by-meaning shipped two things Coin builds on:

- `platform/workers_ai.py` already has `WorkersAi.chat(model, messages, max_tokens=…)`, its timeout, the AI Gateway
  option and the `ai_call` log line. Coin adds `tools` and streaming to it; there is no second connection.
- `meaning/finding.find_similar(database, model, index, user, query)` already finds rows by meaning for a
  `TransactionQuery`. It becomes a tool as it is.

Every number Coin gives already has a function that computes it for a page: `load_totals` (Categories),
`load_budget` (Budget), `load_recurring` (Recurring), `load_transactions_page` and `load_week_totals`
(Transactions). Coin adds no new money logic; it lets a model pick which of those to run.

## The tree

```
Coin (root: the acceptance in proposal.md)
├── 0. Spike: streaming       throwaway, outside the repo; answers the proposal's open questions
├── 1. Coin answers           the panel, one tool (category totals), the loop, POST /api/coin streamed
├── 2. Coin knows the page    the page's address read by the page's own parser; "this month", "these"
├── 3. More tools             budget, recurring, find by meaning, the page's transactions
├── 4. Follow-ups             the last turns from the browser; nothing stored
├── 5. Safety rails           broken inputs, down or slow, round limit, footnote, daily cap, switch
└── 6. The eval               the questions as a script, run by hand against the real model
```

## Folders

```
apps/api/src/moneythread/
├── platform/
│   ├── workers_ai.py          + chat_stream (tools, stream: true)
│   └── chat_stream.py         pure: the model's streamed lines into words and whole tool calls
├── transactions/
│   └── query.py               (group 2) read_query(params) -> TransactionQuery, moved out of routes.page_query
└── coin/
    ├── models.py              Answer, ToolUse, Page, the stream's events
    ├── instructions.py        the system prompt: today's date, the page, "use the tools for every number"
    ├── conversation.py        pure: build messages, read tool calls from a reply, parse their inputs
    ├── page.py                (group 2) read_page(path, params, today) -> Page | None
    ├── tools/
    │   ├── menu.py            Tool (name, description, inputs, run) and TOOLS, the list the model sees
    │   ├── category_totals.py one tool per file: its description, inputs and the load_* it calls
    │   ├── budget.py          (group 3)
    │   ├── recurring_bills.py (group 3)
    │   ├── find_by_meaning.py (group 3)
    │   └── page_rows.py       (group 3) the rows and their money in/out for the page's filters
    ├── asking.py              the use case: ask(...) -> events, ending in an Answer
    ├── asks_store.py          (group 5) count_question: one more on his day, or False at the limit
    └── routes.py              POST /api/coin

apps/api/tests/coin/           test_conversation, test_page, test_tools, test_asking, test_routes
apps/api/scripts/coin_eval.py  (group 6) the questions, run by hand, real model

apps/web/src/features/coin/
├── CoinButton.tsx             in the sidebar and the phone's bottom bar
├── CoinPanel.tsx              the panel: the box, the answer, "How I got this", the footnote
├── useCoin.ts                 sends the question and the page, reads the stream
└── schemas.ts                 Zod for the stream's events

apps/web/e2e/coin.e2e.ts       Playwright
```

Why one file per tool: each tool's description is what the model chooses by, so it is what we'll tune most, and a
file per tool keeps each description beside the code it describes. Why `read_query` moves out of the route: the
page's filters must mean the same thing to Coin as to the Transactions table, so both read them with one function
(one rule, one place).

## Seams (for William)

| Piece | Layer | Name and shape |
|---|---|---|
| Model connection | `platform/workers_ai.py` | `chat_stream(model, messages, *, tools, max_tokens) -> AsyncIterator[Words \| ToolCalls]`: reads the binding's `ReadableStream`; `ModelUnavailable` on an error or no first piece in 20 s. `chat` stays for find-by-meaning |
| Stream reading (pure) | `platform/chat_stream.py` | `StreamPieces().feed(chunk) -> list[Words \| ToolCalls]`: keeps a line buffer (a chunk can end mid-line), skips what isn't a `data:` line, drops `reasoning`, yields `Words(text)` for `content`, joins `tool_calls` fragments by `index` into `ToolCalls([RawCall(id, name, arguments: str)])` at `finish_reason: "tool_calls"` |
| Fake | `tests/ai_fakes.py` | `FakeModel(replies)`: the same `chat` and `chat_stream`, records what was sent |
| Page | `coin/page.py` | `Page(path: str, months: tuple[date, ...], transactions: TransactionQuery \| None, category_id: UUID \| None)`; `read_page(path, params, today) -> Page \| None`; `None` for an address it can't read |
| Tool | `coin/tools/menu.py` | `Tool(name, description, inputs: dict, run: async (context, arguments) -> list[dict])`; `TOOLS`; `schema(tool) -> dict` (the OpenAI shape) |
| Policy (pure) | `coin/conversation.py` | `opening(question, page, today) -> list[dict]`; `tool_calls(reply) -> list[ToolCall]`; `ToolCall(id, name, arguments: dict \| None)`, `None` when the inputs aren't valid JSON |
| Use case | `coin/asking.py` | `ask(database, user, model, question, page, today) -> AsyncIterator[Event]`; at most 4 model turns (three pages read, then the answer) |
| Events | `coin/models.py` | `Step(tool, month)` while a tool runs · `Text(piece)` as the answer is written · `Done(answer: Answer)` |
| Answer | `coin/models.py` | `Answer(text, used: list[ToolUse], from_page: list[str], outcome: "answered" \| "cant_answer" \| "unclear")`; `ToolUse(page, month)` |
| Route | `coin/routes.py` | `POST /api/coin` `{"question", "page": {"path", "params"}, "today"}` → server-sent events, one `data:` line per `Step`, `Text` or `Done`; 404 when off, 429 at the cap, 503 when the model is down before anything was sent |
| Settings | `config.py` | `ai_coin_enabled` (`AI_COIN_ENABLED=1`), `ai_coin_model` (default `@cf/openai/gpt-oss-120b`) |
| Web | `features/coin/` | `CoinButton`, `CoinPanel`, `useCoin`; the panel lives in `AppShell` so it stays open across pages |

`test_import_rules.py` gains `coin.tools.* -> categories.totals, budgets.budgeting, planning.recurring,
meaning.finding, transactions.listing`: Coin reads other areas' use cases, never their stores.

**Rows (redrawn 12-13, William).** `find_similar` alone was the wrong seam for "search": it returns only the rows
the search's letters missed. Both row tools now share `coin/tools/rows.py`:

| Piece | Layer | Name and shape |
|---|---|---|
| Money of every row | `transactions/listing.py` | `load_money_in_out(database, user, query) -> MoneyInOut(money_in, money_out, count)`: one read through `money_by_day`, the same filters as the page |
| Adding up (pure) | `transactions/weekly.py` | `in_and_out(by_day) -> MoneyInOut`; `week_totals` uses it too |
| Rows for filters | `coin/tools/rows.py` | `matching(context, query) -> {count, money_in, money_out, rows (first 20), rows_not_shown, by_name?}`; `by_name` only when every row is in hand |
| Search | `coin/tools/find_by_meaning.py` | `{by_words: matching(letters), also_by_meaning?: find_similar's rows, added up apart}` |
| "These" | `coin/tools/page_rows.py` | `matching(context.page_query)`; "no rows on his page" off Transactions |

## One question, in calls

1. Panel → `POST /api/coin` with the question and `{"path": "/transactions", "params": [["month", "2026-12"]]}`.
2. Route checks the switch (group 5: the cap), then `read_page` → `Page(months=(Dec 1,), …)`.
3. `ask` → `model.chat(opening + TOOLS)`. The opening says "the page shows December 2026".
4. Reply: `tool_calls: [category_totals {month: "2026-12"}]`. The stream sends `Step("Categories", "2026-12")`.
5. `ask` runs `category_totals.run` → `load_totals(database, user, (Dec 1,))` → `[{category, spent}]`.
6. `ask` → `model.chat_stream(messages + tool result)`. Each piece goes out as `Text`.
7. `Done(Answer(…, used=[Categories, 2026-12], from_page=["December 2026"]))`; the panel shows "How I got this".

Two model calls, one database read. The model sees only what the tools return (category names and totals) and the
page's filters as plain words; never account numbers, tokens or raw bank rows.

## Decisions for William

1. ~~Streaming~~: decided after the spike, every call streams (proposal, Decisions taken).
2. **Daily cap.** Built 12-27: **our own count**, a table `coin_questions(user_id, day, asked)`, no question text
   kept. One statement adds one if the day is under the limit (`INSERT … ON CONFLICT DO UPDATE … WHERE`); Postgres
   locks the row while it checks, so questions sent together can't pass it. (Was: a row per question, then a count,
   where two at once could both see 49.) A question counts when it's asked, even if the model then fails: it may
   have cost already. The day is his own date, as the browser sends it. The AI Gateway's rate limit now works with the binding (find-by-meaning
   uses it), but it limits every model call, embeddings included, not questions.
3. **Answer format.** Decided by William after trying it (12-12): the answer in a sentence with its total in bold,
   then up to six "- " lines, then one line on what stands out from the tools' numbers. The model may write only
   those two marks; the panel reads just them (`answerText.blocks`, about 25 lines) and shows anything else as plain
   words, so no Markdown library and nothing it writes can become a link or HTML. (Was: plain sentences only.)
4. **What the page passes.** (Recommended) The panel sends the same address parameters the page itself sends to the
   API, and the API reads them with the page's own reader (`read_query`). The alternative, the panel describing the
   page in its own words, is a second meaning of the same filters that can drift.
5. **Playwright.** The browser spec runs on the real model (a few neurons a run) and checks the answer holds the
   page's number. A model can word it differently, so the spec checks the number, not the sentence.

## Eval scores (prod-copy, `scripts/coin_eval.py`)

| Run, 2026-12-27 | Score | What changed before it |
|---|---|---|
| 1 | 20 of 20 | First version: too easy, it didn't look for made-up amounts or a refused "Should I buy a car?" |
| 2 | 23 of 23 | Stricter test; `received_less_spent`, four turns, amounts digit for digit |
| 3 | 22 of 23 | Same code: one made-up amount in a car answer |
| 4 | 23 of 23 | Amounts reach the model written out; the closing sentence has no amounts |

A model varies from run to run, so one full score isn't a promise. Nothing in code checks an answer's amounts yet: the
rule "never makes up a number" rests on the instructions and this test.

## Risks / Trade-offs

- Models are not deterministic. The unit tests prove our code with a fake; only the eval says how often the real
  model picks the right tool and reads the page right.
- Page context is a second source of facts: an answer depends on the screen as well as the question. The "question
  wins" rule and "says what it took from the page" keep it checkable.
- Every local question is a real, billed call; tests never call the model.
- A streamed answer can fail halfway. The panel keeps what arrived and says it was cut off; it never shows half a
  number as if it were whole (group 5).
