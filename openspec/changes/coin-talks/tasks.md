# Tasks

Each task starts with its failing test. The real model is only called by the scripts and the browser spec.

## 0. The "before" picture

Nothing new in the app: it saves how Coin talks today, so there is something to compare with.

- [x] 0.1 `scripts/coin_voice.py --save before`: asks ten questions on the local API and saves the answers outside the
      repo; `--compare before after` prints them one above the other. Verify: ten answers saved, `git status` shows
      only the script

## 1. A made-up amount gets a warning

Try it: ask anything; an answer whose amounts match shows no warning. The warning itself is shown by the browser spec.

API:
- [x] 1.1 `amounts.in_text`: `$1,234.56`, `$12` as 12.00, inside bold, with narrow spaces. Verify: `test_amounts.py`
- [x] 1.2 `amounts.typed`: "900", "$900" and "5k" from his words. Verify: `test_amounts.py`
- [x] 1.3 `amounts.unmatched`: only amounts that weren't given, as written, once each. Verify: `test_amounts.py`
- [x] 1.4 `ask` fills `Answer.unmatched` from the tools' results and his words (FakeModel). Verify: `test_asking.py`
- [x] 1.5 Earlier answers' amounts count as given, except the ones flagged in them. Verify: `test_asking.py`,
      `test_routes.py`
- [x] 1.6 An answer with unmatched amounts logs `coin_unmatched` with the count and no amounts. Verify: `test_asking.py`

Web:
- [x] 1.7 The panel shows "I couldn't match $1,040.00 to your pages. Check it before relying on it."; nothing when the
      list is empty. Verify: `App.test.tsx`
- [x] 1.8 `useCoin` sends each earlier turn's `unmatched` back. Verify: `App.test.tsx`
- [x] 1.9 Playwright: the warning, by overriding the API's answer in the browser. Verify: `coin.e2e.ts`

## 2. Coin looks inside a category

Try it: "What's in my Other category this month?" names the payments, and "How I got this" says Transactions.

API:
- [x] 2.1 `category_rows`: a category's settled rows and money for a month, largest first, the same net as Categories shows;
      pending charges come apart, because Categories doesn't count them. Verify: `test_category_rows.py`
- [x] 2.2 The name matches whatever its case; an unknown one gives `BadInput` with his category names. Verify:
      `test_category_rows.py`
- [x] 2.3 A month before his history says "no data". Verify: `test_category_rows.py`
- [x] 2.4 On the menu, with a description that says when to open a category; the import rules still pass. Verify:
      `test_import_rules.py`, and a new `coin_eval.py` case that needs it

Web:
- [x] 2.5 Playwright: ask what is in a category; the answer holds a payment the Transactions page shows. Verify:
      `coin.e2e.ts`

## 3. Coin talks

Try it: "where am I bleeding money the most?", then "that was for my sister".

API:
- [x] 3.1 A reply that read no page is `chat`: no examples, no footnote; a failed read stays `unclear`. Verify:
      `test_asking.py`
- [x] 3.2 `MAX_ROUNDS` 6: five reads and then an answer works; a sixth ask for a tool is `unclear`. Verify:
      `test_asking.py`
- [x] 3.3 The new instructions: who Coin is, the number rules, how to talk, examples with placeholder amounts, the
      month order. Verify: a test that no example holds a real-looking amount, and that the page and date are still in
- [ ] 3.4 `coin_eval.py`: weather is `chat`; "that was for my sister" is `chat` and claims no change or memory; "move
      that payment" claims no change; the November follow-up is scored; a warning on a passing answer is reported.
      Verify: full marks on prod-copy, twice running

- [x] 3.4a (added) `category_totals` names the three largest payments of the five biggest spending categories. Verify:
      `test_tools.py`
- [x] 3.4b (added) The month his history starts in is marked as part of a month. Verify: `test_tools.py`,
      `test_category_rows.py`
- [x] 3.4c (added) This month is named in the instructions; a month before his history comes back with the one he most
      likely means; the recurring tool gives what is left after the usual bills. Verify: `test_tools.py`

Web:
- [x] 3.5 `chat` in the schema; a chat reply shows words only. Verify: `CoinPanel` test
- [x] 3.6 Playwright: a reply to Coin's question shows no example questions. Verify: `coin.e2e.ts`
- [ ] 3.7 `coin_voice.py --save after`, compared with `before`. Verify: **William reads the ten pairs** and says which
      he prefers; the instructions are tuned until he is happy

## 4. Coin thinks

- [x] 4.1 `AI_COIN_THINKING` reaches the model; anything but `low`, `medium` or `high` is refused at start. Verify:
      `test_config.py`, `test_asking.py`
- [ ] 4.2 The scored test and the ten questions on `low` and `medium`: score, slowest answer, neurons a question, any
      answer cut short. Verify: a table in `design.md`; **William picks the level**

## 5. Ship

- [x] 5.1 Full API suite, pyright, web tests, tsc, oxlint, build, the whole Coin browser spec, then the watch run.
      Verify: all green, runs written in `browser-findings.md`
- [x] 5.2 `prod-plan.md` matches what was built. Verify: every setting and check in it exists
