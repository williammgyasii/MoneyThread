# Coin talks: prod plan

## Migrations, data

None in this change. The `coin` change's `0018_coin_questions` still goes first (its own prod plan).

## Config and infra

- [ ] `AI_COIN_THINKING` in the top-level `vars` of `apps/api/wrangler.jsonc`, only if task 4.2 picks something other
      than the default.
- [ ] `AI_COIN_ENABLED` stays absent at ship. Turn Coin on only after this change is live.

## Deploy order

1. API and web ship together in one release (one Worker).

## Checks after

- [ ] `GET /api/me` on prod has `"coin": false` while it's off.
- [ ] After turning it on: ask "How much did I spend on Eating out in November?" and compare with Categories; no
      warning under it.
- [ ] After a week: how many `coin_unmatched` lines there are against questions asked.

## Rollback

- The previous release. Nothing is stored by this change.

## Decisions for release

- The daily limit (50). At about 410 neurons a question, 50 questions are about 20,500 neurons a day: 10,000 are free,
  the rest is about $0.12 a day, so at most about $3.50 a month.
