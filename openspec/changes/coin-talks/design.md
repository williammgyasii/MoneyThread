# Design

## Context

`asking.ask` already runs the loop an agent framework would: send the question and the tools, run what the model asks
for, send the results back, stream the answer. This change alters what goes into that loop and what is checked when it
ends.

Constraints: a Python Worker; `gpt-oss-120b` on Workers AI (thinking levels `low`, `medium`, `high`; 128k context; $0.35
per million tokens in, $0.75 out; model page read 12-27); at most 20 s between pieces of a reply; a public repo.

## Goals / Non-Goals

**Goals:** Coin sounds like someone who looked into it; numbers stay exact, now checked by code as well as asked for in
the instructions; each piece can be tested without a model, except the voice.

**Non-Goals:** checking percentages, dates or claims ("your biggest"); checking amounts written without a dollar sign.

## The tree

```
Coin talks (root: the acceptance in proposal.md)
|-- 0. The "before" picture     today's answers to ten questions, kept outside the repo
|-- 1. The amount check         warn under an answer whose amount isn't in what Coin was given
|-- 2. Looks inside a category  category_rows
|-- 3. Talks                    chat replies, the new instructions, six turns
+-- 4. Thinks                   the thinking level as a setting, low against medium
```

The check comes first on purpose: freer writing (3) is what makes made-up amounts likelier.

## One question, in calls

```
"where am I bleeding money the most?"
  turn 1  model --> category_totals {month: 2026-12}
  turn 2  model --> category_rows {category: "Other", month: 2026-12}     (group 2)
  turn 3  model --> the answer, streamed as it is written                 (group 3)
  then    amounts.unmatched(answer, given) --> []  or ["$1,040.00"]       (group 1)
  Done(Answer(..., unmatched=[...])) --> the panel shows the warning, if any
```

## Seams (for William)

| Piece | Layer | Name and shape |
|---|---|---|
| Amount check (pure) | `coin/amounts.py` | `in_text(text) -> set[Decimal]`: dollar amounts. `typed(text) -> set[Decimal]`: any number he typed ("900", "$900", "5k"). `unmatched(answer: str, given: set[Decimal]) -> list[str]`: as written, in order, once each |
| Answer | `coin/models.py` | `Outcome = "answered" \| "chat" \| "unclear"`; `Answer.unmatched: list[str]` |
| Earlier turns | `coin/routes.py` | `EarlierTurn.unmatched: list[str] = []`, sent back by the browser with the turn; `ask(..., earlier: list[Earlier])`, a small dataclass in place of today's pair |
| Tool | `coin/tools/category_rows.py` | inputs `category` (a name) and `month`; `rows.matching(context, TransactionQuery(category_ids=..., months=...))`; `page="Transactions"` |
| Voice | `coin/instructions.py` | `system(today, page_words)` keeps its shape; the text is rewritten in sections: who Coin is, numbers, how to talk, examples, the page |
| Use case | `coin/asking.py` | gathers what was given from the tool messages, his words and earlier turns; `MAX_ROUNDS = 6` |
| Setting | `config.py` | `ai_coin_thinking` (`AI_COIN_THINKING`): `low`, `medium` or `high`; `low` until 4.2 decides. `Chat.chat_stream` gains `reasoning_effort` in `coin/ports.py` |
| Web | `features/coin/` | `schemas.ts` (`chat`, `unmatched`), `useCoin.earlierOf` sends `unmatched`, `CoinPanel` shows the warning |
| By hand | `scripts/coin_voice.py` | asks the ten questions and saves the answers under a label; prints two labels one above the other |

## Decisions

**A check in code, not a second model.** A second model could judge claims too, but it costs another call and can be
wrong itself. Comparing amounts is exact and free.

**Warn, don't retry.** Sending a wrong answer back to be rewritten is the obvious next step, but the first version has
already streamed, so it would have to be replaced on screen. First see how often it happens: each answer with an
unmatched amount logs `coin_unmatched` with the count, never the amounts.

**What counts as given.** The tool messages are read after `conversation._written_out`, so the check sees what the model
saw. His own words count, with or without the dollar sign. Earlier answers count except the amounts flagged in them;
otherwise a made-up amount would become true by being said twice.

**`category_rows` takes a name, not an id.** The model only ever sees names. Matching ignores case; an unknown name
raises `BadInput` listing his categories, which the loop already sends back so the model can try again.

**Settled rows, pending apart.** (Found while building.) Categories doesn't count pending charges and Transactions does,
so opening a category the Transactions way gave a second, different total for it. The tool counts as Categories does and
lists pending charges under `still_pending`.

**Largest first.** Only 20 rows are named; the newest 20 could leave out the payment that matters.

**The totals say what the big categories went on.** (Found while building.) Told to open a vague category before
answering, the model did it in some runs and not in others, on both thinking levels. So `category_totals` now carries the
three largest payments of the five biggest spending categories: one read here instead of one more model turn, and the
same every time. `category_rows` stays for everything beyond those three.

**A name that says what the number is.** (Found while building.) `received_less_spent` read as money still owed to bills,
so in the car question Coin took them off a second time, on both levels, even when told not to. It is now
`left_after_spending_and_bills`. The recurring tool had the same trouble: asked about a car, Coin subtracted the usual
bills from the usual income itself. The tool now gives that as `left_after_these_bills`.

**The month it is, and the year he means.** (Found while building.) Asked about now, Coin sometimes read November, on both
levels: the month input's description held `2026-11` as its example. The example is gone and the instructions name this
month. Once it read November 2023 for "in November". A month before his history now comes back with the month he most
likely means, so the model can read again.

**A part month says so.** (Found while building.) His history starts on November 23, and nothing told the model that
November is a week, so "am I doing better than last month?" got a confident answer. Both category tools now add
`only_part_of_the_month` for that month.

**Instructions by example.** Anthropic's context-engineering guide (read 12-27) warns against hardcoding exact behaviour
in a prompt, which ours does, and suggests a few varied examples over a list of edge cases. The examples show tone only.
Their amounts are written as placeholders (`$A`, `$B`), so none can leak into an answer. The number rules stay strict.

**The voice is judged by William.** Whether something sounds human can't be asserted. `coin_voice.py` shows old and new
answers to the same ten questions; `coin_eval.py` keeps guarding the numbers. The saved answers hold his real figures, so
they go in `MoneyThread-spikes/coin-voice/`, never in this repo.

**No framework.** LangGraph runs on Python Workers with stubs and async calls only (langchain-cloudflare changelog, read
12-27); Pydantic AI has a third-party harness for Durable Objects. Neither changes how an answer sounds, and both would
replace a loop of about 30 lines. Look again when Coin needs work that pauses and resumes, or several agents.

## Risks / Trade-offs

- [A wrong amount shows before its warning] -> accepted (decision 2); the log says how often.
- [False warnings make him ignore real ones] -> his own numbers and matched earlier amounts count as given; the scored
  test reports any warning on an answer it otherwise passes.
- [More turns and more thinking make it slower and dearer] -> measured in 4.2. Today a simple question is about 170
  neurons, and 10,000 a day are free.
- [Thinking counts against `MAX_TOKENS` (4000)] -> 4.2 also looks for answers cut short at `medium`.
- [Coin judges his spending] -> the instructions treat giving and family as his choices, never as waste.
- [Payment names reach the model] -> `find_by_meaning` already sends them; the model page lists zero data retention.

## Low against medium (task 4.2)

Measured 12-27 on prod-copy, the same instructions and tools for both; 30 scored questions, then the ten voice questions.
This was before the month and recurring fixes above, so it compares the levels with each other, not with what ships.

| | `low` | `medium` |
|---|---|---|
| Scored questions right | 26 of 30 | 27 of 30; none of the three misses was a wrong answer (see below) |
| Real mistakes | read November for a question about now, twice; rounded or added amounts, twice | none in this run; read November once in a later one |
| Slowest answer | 24.8 s | 18.5 s |
| Neurons a question, scored set | 418 | 410 |
| Neurons a question, ten voice questions | 389 | 447 |
| Answers with a warning | 3 of 40 | 1 of 40 |
| Answers cut short | 0 | 0 |

Medium's three misses: two were the script not knowing amounts Coin had read correctly, one was "Uber" taken as rides
only. The script was fixed for both. One run each, so a gap of a question or two is noise. Both levels got the month
wrong at some point, which is why the fix went into the tools and not the level.

A question used to cost about 170 neurons. It costs more now because the instructions are longer and the totals carry
payments, and both are sent again on every turn.

**Picked: `medium`** (12-30). William tried Coin on it and said it's fine to ship; on for prod the same day.

## Migration Plan

No data changes. It ships with the next release; Coin was switched on for prod on 12-30. Rollback is the
previous release.
