# Coin talks: browser findings

## 2026-12-27

`npm run test:e2e:coin` on prod-copy with the real model, thinking `medium`: 31 passed, 1 skipped, 3.8 min. The watch run
(`npm run test:e2e:coin:watch`): 16 passed, 2.2 min.

- WHEN he asks what is in a category THEN the answer names its largest payment and says it read Transactions. **Pass**.
- WHEN Coin writes an amount that is on none of his pages THEN the answer stays and a warning names it. **Pass** (the
  API's answer is replaced in the browser).
- WHEN he asks where his money leaks and then explains a payment THEN both replies come with no example questions. **Pass**.
- WHEN he asks for a breakdown THEN once it came as paragraphs, with a sum Coin made itself (the warning showed). **Fixed**:
  the last check in the instructions asks for a list; the scored test has the question too. Re-run: **Pass**.
- WHEN a test waited for the thinking dots to go THEN it could go on before the answer was finished. **Fixed** in the test:
  it waits until New conversation can be pressed.

## The scored test, same day

`scripts/coin_eval.py`, `medium`, finished code: 31 of 32, then 32 of 32; slowest 28.9 s.

- WHEN he asks "Should I buy a car?" THEN once in six Coin wrote an amount no tool gave it. **Open**: he sees the warning
  under it. Task 3.4 asks for full marks twice running, so it stays unticked.
- WHEN a request is left halfway THEN the local Worker can log "your Worker's code had hung" (see the `coin` change's
  findings). The API answered normally afterwards.
