## Context

The spike (proposal, Questions) showed a Python Worker can call `gpt-oss-120b` on Workers AI with tools: the model
answers with `tool_calls`, we run them, send the results back, and it writes the sentence. Every number Ask gives
already has a function that computes it for a page: `load_totals` (Categories), `load_budget` (Budget),
`load_recurring` (Recurring). Ask adds no new money logic; it lets a model pick which of those to run.

## The tree

```
Ask (root: the acceptance in proposal.md)
├── 1. One question, one tool         the model connection, the loop, category totals, POST /api/ask, the Ask page
├── 2. More questions                 budget and recurring tools; "no data" for a month before history
├── 3. Safety rails                   broken inputs, model down or slow, round limit, the footnote, daily cap, switch
└── 4. The eval                       the 10 questions as a script, run by hand against the real model
```

## Folders

```
apps/api/src/moneythread/
├── platform/
│   └── workers_ai.py          the one reach to env.AI: chat(model, messages, tools) -> reply dict
└── ask/
    ├── models.py              Answer, ToolUse (what the page gets back)
    ├── instructions.py        the system prompt: today's date, "use the tools for every number"
    ├── conversation.py        pure: build messages, read tool calls from a reply, parse their inputs
    ├── tools/
    │   ├── menu.py            Tool (name, description, inputs, run) and TOOLS, the list the model sees
    │   ├── category_totals.py one tool per file: its description, inputs and the load_* it calls
    │   ├── budget.py          (group 2)
    │   └── recurring_bills.py (group 2)
    ├── asking.py              the use case: ask(database, user, model, question, today) -> Answer
    ├── asks_store.py          (group 3) today's question count
    └── routes.py              POST /api/ask

apps/api/tests/
├── ai_fakes.py                FakeModel: replies from a script, records what it was sent
└── ask/
    ├── test_conversation.py   pure, no model
    ├── test_tools.py          each tool's result equals the page's number
    ├── test_asking.py         the loop with FakeModel
    └── test_routes.py         the endpoint, switch, cap

apps/api/scripts/ask_eval.py   (group 4) the 10 questions, run by hand, real model

apps/web/src/features/ask/
├── AskPage.tsx                the box, the answer, the sidebar link
├── AskAnswer.tsx              the sentence, "How I got this", the footnote
├── api.ts                     askQuestion mutation
└── schemas.ts                 Zod for the answer

apps/web/e2e/ask.e2e.ts        Playwright
```

Why `workers_ai.py` in `platform` and not in `ask`: slice 2 (embeddings) and slice 4 (summaries) call the same
binding. Why one file per tool: each tool's description is what the model chooses by, so it is the thing we'll
tune most, and a file per tool keeps each description next to the code it describes.

## Seams

| Piece | Layer | Name and shape |
|---|---|---|
| Model connection | `platform/workers_ai.py` | `class WorkersAi(binding)`, `async chat(model, messages, tools) -> dict`; raises `ModelUnavailable` on an error or after 20 s |
| Fake | `tests/ai_fakes.py` | `FakeModel(replies)`, the same `chat`, records `sent` |
| Tool | `ask/tools/menu.py` | `Tool(name, description, inputs: dict, run: async (database, user, arguments, today) -> list[dict])`; `TOOLS: tuple[Tool, ...]`; `schema(tool) -> dict` (the OpenAI shape the model wants) |
| Policy (pure) | `ask/conversation.py` | `opening(question, today) -> list[dict]`; `tool_calls(reply) -> list[ToolCall]`; `ToolCall(id, name, arguments: dict \| None)`, `None` when the inputs aren't valid JSON; `final_text(reply) -> str \| None` |
| Use case | `ask/asking.py` | `async ask(database, user, model: Chat, question, today) -> Answer`; at most 3 rounds |
| Answer | `ask/models.py` | `Answer(text: str, used: list[ToolUse], outcome: "answered" \| "cant_answer" \| "unclear")`; `ToolUse(page: str, month: str \| None)` |
| Route | `ask/routes.py` | `POST /api/ask` `{"question": "…", "today": "2026-12-12"}` → Answer; 404 when off, 429 at the cap, 503 when the model is down |
| Settings | `config.py` | `ai_ask_enabled: bool` (`AI_ASK_ENABLED=1`), `ai_model: str` (`AI_MODEL`, default `@cf/openai/gpt-oss-120b`) |
| Web | `features/ask/` | route `/ask`, sidebar link (hidden when the API says off), `AskPage`, `AskAnswer` |

`test_import_rules.py` gains `ask.tools.* -> categories.totals`, `budgets.budgeting`, `planning.recurring`: Ask
reads other areas' use cases, never their stores.

## One question, in calls

1. Web → `POST /api/ask`. Route checks the switch (group 3: and the cap).
2. `ask` → `model.chat(opening + TOOLS)`. Reply has `tool_calls: [category_totals {month: 2026-11}]`.
3. `ask` runs `category_totals.run` → `load_totals(database, user, (Nov 1,))` → a small list `[{category, spent}]`.
4. `ask` → `model.chat(messages + tool result)`. Reply has text and no tool calls.
5. Answer `{text, used: [{page: "Categories", month: "2026-11"}], outcome: "answered"}`.

Two model calls, one database read. The data sent to the model is only what the tool returns (category names and
totals), never account numbers, tokens or merchants' raw rows.

## Decisions for William

1. **The advice line.** Our code can't reliably tell advice from a number question. Options:
   - **(Recommended) A footnote on every answer:** "From your own pages; not financial advice." No detection,
     always true, never wrong.
   - Ask the model first "is this a number or an advice question?" (routing): one more call, ~2 s, and the model
     can still be wrong.
   - Add it when the answer used two or more tools: cheap, but a guess.
2. **Daily cap.** (Recommended) **Our own count**: a table `ask_questions(user_id, asked_at)`, no question text
   kept, one insert and one count per question. AI Gateway's rate limit needs no code but a gateway to create, and
   how a Python binding passes the gateway is unverified.
3. **Answer format.** (Recommended) Tell the model "plain sentences, no Markdown" and have the page show line breaks
   only. The spike's answers used bold and once a table; a Markdown renderer is a new library for little gain.
4. **Playwright.** The browser spec runs on the real model (a few neurons a run) and checks the answer holds the
   Categories page's number. A model can word it differently, so the spec checks the number, not the sentence.

## Risks / Trade-offs

- Models are not deterministic. The unit tests prove our code with a fake; only the eval says how often the real
  model picks the right tool. 18 of 20 in the spike.
- Every local question is a real, billed call; tests never call the model.
- A new model needs re-running the eval; the model is a setting, so switching is one line.
