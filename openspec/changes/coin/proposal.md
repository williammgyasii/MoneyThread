# Coin: ask about my money, from any page, and get the exact number

**Story.** As William, I want to open Coin beside whatever page I'm on and ask about my money in my own words
("how much went on rides?", "what's left for Eating out?"), and watch a short answer with the exact number type
itself out, so that I don't have to click through Transactions, Categories, Budget and Recurring to find it.

**Acceptance.** On localhost against prod-copy: William is on **Transactions** with **December** tagged. He clicks
**Coin** in the sidebar; a panel opens on the right and the table stays where it was (on the phone, Coin
is in the bottom bar and opens full screen). He types "How much did I
spend on Eating out?". Within a few seconds the answer starts typing: "You spent $214.60 on Eating out in December
so far." Under it: **How I got this: Categories, December 2026 (the month on your page)**. The $214.60 is the number
the Categories page shows for December, to the cent. He then asks "What's left in my Eating out budget?" and gets
the Budget page's number.

## How it works (one question)

1. The panel sends William's question and **the page he's on** (its address: `/transactions?month=2026-12`).
2. The API reads the page with the same code the page itself uses, so "the month on your page" means exactly what
   the page shows.
3. The question, the page and a short menu of **tools** go to a chat model on Workers AI. A tool is one of the
   app's existing functions, described in a sentence (`category_totals`: "each category's spending for a month").
4. The model doesn't answer yet; it replies with the tool to run and its inputs (`category_totals`, `2026-12`).
5. The API runs that function, the same code as the page, so the number is exact.
6. The result goes back to the model, which writes the sentence; the API streams it to the panel as it comes.
7. The panel shows the sentence and the tools used, and says what it took from the page.

The model reads the question and words the answer. **It never adds up or makes up a number.**

## Cast

- **Eating out, December on the page.** "How much did I spend on Eating out?" names no month; the page has December
  tagged, so the tool runs for December and the answer says it took December from the page.
- **The words beat the page.** On December, he asks "…in November?". The answer is November's, and nothing is said
  about the page.
- **"These" on a filtered page.** On Transactions with Rides tagged and the week Dec 7–13: "how much are these?"
  gives the money out for that week's ride rows, the same rows the table shows.
- **"That dinner with Ama".** The find-by-meaning tool finds the rows (the same search as the search bar's
  **Looking for similar**), and the answer names the date and amount.
- **"What's left in my budget for Eating out?"** One call (budget, this month); the answer matches the Budget page.
- **"When is my next rent payment?"** One call (recurring); the date and amount Recurring shows.
- **"How much on groceries in March 2026?"** History starts Nov 23, 2026. The tool returns nothing for March, and
  the answer says there's no data for that month rather than "$0".
- **"Should I buy a car?"** The model pulls budget and recurring and answers from their numbers. Under the answer:
  "From your own pages; not financial advice."
- **"What's the weather tomorrow?"** No tool fits. The answer says Coin only knows his money, with two example
  questions.
- **Workers AI is down or slow.** After 20 seconds the panel says "Coin isn't answering right now. Try again in a
  minute." and the question stays in the box.
- **The 51st question today.** The panel says the daily limit is reached and Coin is back tomorrow; no model call.

## Rules

- **Every number in an answer comes from a tool's result.** The model doesn't calculate totals.
- **Tools only read.** No tool changes a category, a note, a budget or anything else.
- A tool sees only William's own data, through the same functions and checks the pages use.
- **The page fills gaps; the question wins.** The page is used only for what the question leaves out (a month,
  "these", "this category"), and the answer says what it took from it.
- The page is read by the page's own parser. An address the API can't read is ignored, never guessed at.
- Each answer shows **which tools it used** (page and month), so he can check it.
- A question no tool fits gets "I can't answer that", never a guess.
- Every answer carries "From your own pages; not financial advice." The API adds it, not the model. (William, 12-12)
- A tool call with broken inputs ends in "I couldn't work that out. Try rewording it.", never an error page.
- Coin can be switched off. When it's off, the button, the panel and the endpoint aren't there.
- At most **50 questions a day** (cost cap).

## Slices

- **First slice (groups 1–3):** one question at a time, from a side panel on any page, page-aware, streamed, with
  category totals, budget, recurring and find-by-meaning.
- **Group 4:** follow-ups ("and in November?"), the last few turns kept in the browser only; nothing saved.
- **Later, not in this change:** Coin as a full page; saved conversations; agents that act on his behalf
  (suggesting categories, weekly summaries); voice.

## Decisions taken (William, 12-12)

- Name: **Coin**. Reshapes the unbuilt `ask-money` change; its tools, rails and eval carry over.
- **A side panel** opened from the sidebar on any page (full screen on the phone), a full page later.
- **Page-aware from the first slice.**
- **Streamed text**: the answer appears as it is written.
- Follow-ups are group 4, kept in the browser.
- **Every model call streams** (after the spike): the words go to the panel as they come; a streamed tool call is
  collected, run, and shown as a step. "Stream only the last reply" can't work: a reply isn't known to be the last
  until it has arrived.

## Proposed decisions (for William)

1. **Model:** `@cf/openai/gpt-oss-120b`: function calling, streaming, zero data retention, 128k context, $0.35/M in
   and $0.75/M out (Cloudflare model page, read 12-12). The `ask-money` spike scored it 18 of 20, three times faster
   than `glm-4.7-flash`. Its replies default to **256 tokens**, so Coin sets its own limit. The model is one setting.
2. **Switch:** `AI_COIN_ENABLED`, on locally, off on prod until William turns it on.
3. **Area:** a new `coin` area, the same name in the API and the web. Tools call the existing `load_*` functions.
4. **Testing:** tools by unit tests; the loop with a fake model; the real model by the eval, run by hand.

## Questions

Answered by the `ask-money` spike on 12-12 (`MoneyThread-spikes/ask-tools`, outside the repo):

- The Python Worker can call `env.AI.run` with tools; replies come in the OpenAI shape (`tool_calls[]`, each with
  `function.name` and `function.arguments` as a JSON string). Local development works with the remote binding.
- Neither model refused "Should I buy a car?", so the footnote is added by the API on every answer.
- A model can send cut-off JSON as tool inputs; the API must answer "couldn't work that out".
- Answers come as Markdown and use narrow no-break spaces in dates.

Answered by the streaming spike on 12-12 (`MoneyThread-spikes/coin-stream`, outside the repo; deployed once to
workers.dev, then deleted):

- **A stream gets out of FastAPI on a Python Worker**, locally and on Cloudflare: five pieces written half a second
  apart reached `curl -N` half a second apart (`StreamingResponse`, no extra setting).
- **The binding's `stream: true` returns a JS `ReadableStream`**: read with `getReader()`, each piece's bytes via
  `to_bytes()`. A piece can end mid-line, so the reader keeps a line buffer.
- **gpt-oss streams in the OpenAI shape**: `data: {…chat.completion.chunk…}` lines, then `data: [DONE]`. Its
  thinking comes as `delta.reasoning` pieces (never shown); the words as `delta.content`. A tool call streams as
  `delta.tool_calls`: the first piece has the call's `id` and `function.name`, then its `arguments` arrive in
  fragments to join; the stream ends with `finish_reason: "tool_calls"`. Every piece carries `usage.neurons`.
- **Timing on Cloudflare** (one question, one tool): the tool step known at 1.5 s, the answer's first words at
  2.7 s, the whole answer at 2.9 s. Short answers land almost at once, so the **step** ("Looking at Categories,
  November…") is what shows Coin is working; word-by-word streaming matters for longer answers.

## Impact

- API: a `coin` area; `POST /api/coin` (streamed); `tools` and streaming on `WorkersAi.chat`; the `AI_COIN_ENABLED`
  setting; a daily question count (a small table, migration 0018).
- Web: **Coin** in the sidebar and the phone's bottom bar, and a side panel, on every page.
- No change to filing, totals, budgets, recurring or search.
