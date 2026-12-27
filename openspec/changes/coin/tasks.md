## 0. Spike: streaming (throwaway, outside the repo)

Nothing to try in the app: it answers the proposal's open questions before any code. Made-up numbers only.

- [x] 0.1 A FastAPI route on a Python Worker returns a `StreamingResponse`; `curl -N` shows the pieces arrive one by
      one, locally and deployed to a throwaway Worker (deleted after)
- [x] 0.2 `gpt-oss-120b` with `stream: true` and tools: record what a streamed tool call looks like, and whether the
      Python binding hands back a stream we can read
- [x] 0.3 Write the answer into the proposal's Questions, and pick: stream every round, stream only the last, or
      steps then the whole answer (William, 12-12: **stream every call**)

## 1. Coin answers one question

He opens Coin from the sidebar, asks "How much did I spend on Eating out in November?", and watches Categories'
number type itself out.

API:
- [x] 1.1 `WorkersAi.chat_stream` sends `tools` with `stream: true` and yields `Words` and whole `ToolCalls`
      (`platform/chat_stream.StreamPieces` reads the lines); `tests/ai_fakes.py` `FakeModel.chat_stream`
- [x] 1.2 `conversation.opening`: system instructions with today's date, then the question
- [x] 1.3 `conversation.tool_calls`: reads name, id and inputs from a reply
- [x] 1.4 `tools/tool.py`: `Tool`, `schema(tool)` in the shape the model wants; `tools/menu.py`: `TOOLS`
- [x] 1.5 `tools/category_totals.py`: for a month, each category's spent, the same numbers `load_totals` gives
- [x] 1.6 `asking.ask`: question → tool call → tool result → streamed answer, ending in `Done` with `used` (FakeModel)
- [x] 1.7 `POST /api/coin` streams the events; settings `AI_COIN_ENABLED`, `AI_COIN_MODEL`; `max_tokens` set for
      answers (the model's default is 256)

Web:
- [x] 1.8 **Ask Coin** under the logo on a desktop, beside Refresh on a phone (the bottom bar's five tabs are full); `CoinPanel` on the right (full screen on the
      phone), staying open across pages
- [x] 1.9 `useCoin` reads the stream; the panel shows the answer as it arrives, a waiting state before the first
      piece, and "How I got this: Categories, November 2026"
- [x] 1.10 Playwright (desktop and phone): ask about November's Eating out; the answer holds the Categories page's
      number; the panel stays open going from Transactions to Budget

From William's try on 12-12:

- [x] 1.11 His question shows the moment he presses Enter, with three "thinking" dots until Coin reads a page; if Coin
  isn't answering, the question comes back to the box
- [x] 1.12 `category_totals` gives each kind's total (the Categories page's own, through `categories.totals.total_of`),
  so "how much did I spend" is never added up by the model
- [x] 1.13 Answers: the answer in a sentence with its total in bold, then up to six "- " lines, then one line on what
  stands out from the tools' numbers only; the panel reads just those two marks (`answerText.blocks`)

## 2. Coin knows the page

On Transactions with December tagged, "How much did I spend on Eating out?" answers for December and says so.

API:
- [x] 2.1 `transactions/query.read_query(params) -> TransactionQuery`, moved out of `routes.page_query` with its
      tests first; the route uses it (same behaviour). One `PageFilters` model behind both: FastAPI reads the
      route's query string into it, Coin validates the page's parameters with it
- [x] 2.2 `coin/page.read_page`: Transactions' filters via `read_query`; the month on Categories and Budget;
      `None` for an address it can't read
- [x] 2.3 `conversation.opening` names what the page shows, in plain words ("December 2026, Rides")
- [x] 2.4 The words beat the page: a month in the question is used over the page's (FakeModel)
- [x] 2.5 `Answer.from_page`: what was taken from the page

Web:
- [x] 2.6 `useCoin` sends the page's path and the same parameters the page sends to the API
- [x] 2.7 The panel shows "(the month on your page)" when the answer used it
- [x] 2.8 Playwright: December tagged, a question with no month → December's number, "on your page"; the same
      question naming November → November's

## 3. More questions

- [x] 3.1 `tools/budget.py`: a month's budget rows (budget, spent, left), from `load_budget`
  (a month not yet started says so, as the page does; the standings in the page's words)
- [x] 3.2 `tools/recurring_bills.py`: each bill and paycheck with its amount and next date, from `load_recurring`
  (the page's frequency words; dates in words; the monthly figure named an average so it isn't read as "due soon")
- [x] 3.3 `tools/find_by_meaning.py`: rows like the words ("that dinner with Ama"), from `find_similar`
  (seam redrawn with William, 12-13: `find_similar` gives only the rows the letters missed, so alone it answered
  "$0.00 on Uber in December" against the page's $…. Now `by_words` is the page's letter search through
  `tools/rows.matching`, and `also_by_meaning` is `find_similar`'s extra rows, added up apart)
- [x] 3.4 `tools/page_rows.py`: "these": the page's rows and their money in and out, from the Transactions loaders
  (`rows.matching`: the first 20 rows from `load_transactions_page`, the money of every row from the new
  `transactions.listing.load_money_in_out`, and `by_name` only when every row is in hand)
- [x] 3.5 A month before history starts: the tool returns nothing and the answer says "no data", not "$0"
- [x] 3.6 Web: "How I got this" names Budget, Recurring, Search and Transactions
- [x] 3.7 Playwright: what's left in a budget (the Budget page's number); "how much are these?" on a filtered page
      (the table's total)

## 4. Follow-ups

- [x] 4.1 `POST /api/coin` takes the last few turns (questions and answers, no tool data); at most 6
  (`earlier: [{question ≤500, answer ≤2000}]`, 7 or a longer one is a 422; the web sends the last 6 answered
  turns, a cut-off one left out, each answer cut to 2,000 characters so a long one can't refuse the next question)
- [x] 4.2 "And in November?" after a December answer runs the same tool for November (FakeModel)
- [x] 4.3 Web: the panel keeps the conversation while it's open and across pages; **New** clears it; nothing is saved
  (brought forward after William's try on 12-12: the shell holds it, so closing the panel keeps it too; a reload clears it)
- [x] 4.4 Playwright: a follow-up answer holds November's number

**Paused after group 4 (William, 12-13):** the `payers` change goes first, so Recurring and Coin see one payer per
job. Groups 5 and 6 pick up after it.

## 5. Safety rails

- [x] 5.1 Broken tool inputs → outcome `unclear`, "I couldn't work that out. Try rewording it."
- [x] 5.2 A tool name not on the menu → `unclear`; no code runs
- [x] 5.3 Still asking for tools after 3 rounds → `unclear`
- [x] 5.4 No tool used and no number to give ("What's the weather?") → `cant_answer` with two example questions
- [x] 5.5 Model error or 20 s timeout before the first piece → 503; the panel says "Coin isn't answering right now",
      the question stays
- [x] 5.6 The stream breaks halfway → the panel keeps what arrived and says it was cut off
- [x] 5.7 The footnote on every answered answer, added by the API (not on "I can only answer questions about
      your money", where "from your own pages" would be untrue)
- [x] 5.8 Daily cap (decision 2): migration 0018 `coin_questions`; the 51st question → 429 and the panel says when
      it's back (`AI_COIN_DAILY_QUESTIONS`, 50 unless set; 500 on the laptop, where test runs ask many)
- [x] 5.11 A model that hangs (12-13: four local requests killed by the Workers runtime as "hung") ends in Coin's
      own timeout and a clean "isn't answering" or "cut off", never a request the runtime cancels; find first
      whether the 20 s timeout covers the wait that hung, and whether the day's 10,000 free neurons ran out
      (12-27: the timeout covers every wait on the model; "hung" is him leaving mid-answer. `browser-findings.md`)
- [x] 5.12 (found by 6.1) No amount the model worked out itself: `category_totals` gives `received_less_spent`; the
      instructions want every dollar amount digit for digit from a tool
- [x] 5.13 (found by 6.1) `budget` gives what came in without a budget, and says "no budgets set" rather than $0
- [x] 5.14 (found by 6.1) "Should I buy a car?" is answered from his budget, bills and month (it was refused); a
      question gets four model turns, so three pages can be read before the answer
- [x] 5.9 Switch off → `POST /api/coin` 404, no button, no panel (`/api/me` says `coin`)
- [x] 5.10 Playwright: the cap and the off switch, by overriding the API's answer in the browser

## 6. The eval

- [x] 6.1 `scripts/coin_eval.py`: the proposal's questions, with and without a page, against the local API, scoring
      the tool, the month and the number. Also: "Uber" vs Uber Eats (which one the answer counts); "$0.00 over
      budget" wording; asking the same question several times (the phone run once missed its 45 s, 12-13); a
      follow-up naming no month ("What about Groceries?") after a November answer on a December page: the month
      of the talk or the page's (William to pick)
- [x] 6.2 Run it once on prod-copy; record the score in `design.md`

## Ship

- [x] 7.1 Full API suite, pyright, web tests, tsc, oxlint, build; the whole Playwright spec, then the watch run
- [x] 7.2 `prod-plan.md`: the binding, `AI_COIN_ENABLED` off on prod, migration 0018; `browser-findings.md` per group
