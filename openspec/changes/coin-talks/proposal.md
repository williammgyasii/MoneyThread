# Coin talks like a person

**Story.** As William, I want Coin to talk with me about my money the way a financial assistant would (notice what's
odd, look into it, say what it thinks, ask me when it can't tell), so that I understand my money instead of reading a
list of totals.

**Acceptance.** On localhost against prod-copy, William asks "where am I bleeding money the most?". Coin reads
December's categories, sees a large **Other**, opens it, and answers in a few plain sentences: what is biggest, which
of it looks planned, and what it would look at first. It may end with one question for him. He replies "that was for my
sister" and Coin answers that like a person: no "I can't answer", no example questions. Every dollar amount it wrote is
on one of his pages; if one isn't, a warning under the answer names it.

(All names and amounts in this change are made up: the repo is public.)

## Why

Coin's numbers are right, but it reads like a report. That comes from our own code, not the model:

1. `coin/instructions.py` dictates the shape of every answer: one sentence, up to six lines, one closing sentence.
2. No tool lists what is inside a category, so "Other: $400.00" is where Coin has to stop.
3. The model runs at its lowest thinking level.
4. A reply that reads no page is marked "can't answer", even when William was just talking.

## What Changes

- **Voice:** a few principles and three or four example conversations replace the fixed answer shape.
- **Open a category:** a new read-only tool gives one category's payments for a month.
- **Amount check:** code compares every dollar amount in an answer with what Coin was given, and warns under the answer
  about any it can't match.
- **Plain replies:** an answer that reads no page is ordinary talk. The `cant_answer` outcome becomes `chat`.
- **Thinking level:** a setting, chosen by measuring.

## Cast

- **The big "Other".** "Where am I bleeding money the most?" Family and gifts is $640.00 and Other is $400.00. Coin
  opens Other, finds one $400.00 payment to "Transfer 0412", says it can't tell what that was, and asks.
- **"That was for my sister."** Coin takes it in and carries on. It doesn't say it will remember, because it won't yet,
  and doesn't say it moved the payment, because it can't.
- **"Break it down for me."** He asks for a list, so he gets one.
- **"How much did I spend on Eating out in November?"** A plain question still gets a short, exact answer.
- **"Should I buy a car?"** Coin reads his budget, bills and month, says what they mean for it, and leaves the choice
  to him.
- **The made-up total.** Coin writes "about $1,040.00 on those two", which it added up itself. The answer stays, and
  under it: "I couldn't match $1,040.00 to your pages. Check it before relying on it."
- **"Can I afford a $900 flight?"** $900 is his own number, so it is never flagged.
- **"Open Fun."** He has no category called Fun. The tool says so and lists the real names, and Coin picks one or asks.
- **"What's the weather tomorrow?"** Coin says in its own words that it only knows his money. No example questions.

## Rules

- **Every dollar amount comes from a tool's result, from William, or from an earlier answer that passed the check.**
  Coin still never adds up, subtracts or rounds.
- **The check warns; it never edits or hides an answer.**
- **Tools only read.** William, 12-27: Coin may look into things and later speak first, but changes nothing without his
  yes.
- Coin never claims to have done, saved or remembered something it can't.
- Sentences by default; a list when he asks for one or when there are several dates or payments to name.
- At most one question back, and only when the answer would change what Coin says.
- "From your own pages; not financial advice." stays on every answer that read a page.

## Not in this change

- **Memory** (saved conversations, facts such as "tithe is planned"): the next change.
- **Speaking first** (a look after a bank sync): the change after that.
- **An agent framework.** An agent is a model using tools in a loop, which `asking.py` already is.
- **A vector store for memory.** Vectorize stays for finding transactions.
- **Changes made by Coin**, even suggested ones.

## Capabilities

### New Capabilities

- `coin-conversation`: how Coin converses about his money: its voice, what it may look into, and how its amounts are
  checked. (The `coin` change has no spec, so there is none to modify.)

### Modified Capabilities

None.

## Decisions for William

1. **`chat` replaces `cant_answer`** rather than sitting beside it. (Recommended) Both mean "no page was read", and
   telling them apart would need the model to label itself. The two example questions stay only on "I couldn't work that
   out".
2. **Stream, then warn.** (Recommended) A wrong amount can be on screen for a moment before its warning. Checking first
   would mean waiting for the whole answer with nothing to read.
3. **A follow-up that names no month keeps the month being talked about**, not the page's: "What about Groceries?" after
   a November answer means November, with December on the page. (Recommended; what Coin does today, now written down.)
4. **Up to six model turns a question, from four.** (Recommended) Categories, one or two looks inside, the budget, then
   the answer. Most questions will still use two or three.

## Questions

None that block the build. Which thinking level to use is answered by task 4.2.

## Impact

- API: `coin` area (instructions, asking, models, one new tool, one new file for the check), one setting. No migration,
  no new dependency.
- Web: the panel shows the warning; `chat` replaces `cant_answer` in the schema.
- Cost: more neurons a question. Measured in task 4.2 before the level is chosen.
- Coin should not go on for prod before this ships.
