# Coin: prod plan

## Migrations, in order

- [x] `0018_coin_questions`: a new, empty table (a count per person per day). Before the API that uses it; nothing
      reads it while Coin is off. prod-copy: done 12-27. dev: with its next `alembic upgrade head`.

## Config and infra

- [x] `AI_COIN_ENABLED` stays absent from the top-level `vars` in `apps/api/wrangler.jsonc` at ship, so Coin is off
      on prod (`/api/me` says `"coin": false`, `POST /api/coin` answers 404). On for `dev` and `prodcopy` since 12-12.
- [x] Turning it on is adding `"AI_COIN_ENABLED": "1"` to the top-level `vars` and releasing. William decides when.
- `AI_COIN_DAILY_QUESTIONS` is not set on prod: 50 a day, the default. The laptop's 500 is for test runs.
- Nothing new to bind: Coin uses the `AI` binding and the `moneythread` AI Gateway search by meaning already has.

## Deploy order

1. API and web ship together in one release (one Worker); with the switch off nothing changes for him.

## Checks after

- [ ] `GET /api/me` on prod has `"coin": false` while it's off.
- [ ] After turning it on: Ask Coin "How much did I spend on Eating out in November?" and compare with Categories,
      November.

## Rollback

- Remove `AI_COIN_ENABLED` and release: the button goes, the address answers 404. `coin_questions` can stay: it holds
  counts only.

## Decisions for release

- When to turn it on.
- The daily cap's number. A two-call question measured about 170 neurons (12-27), so 50 are about 8,500 of the
  10,000 a day Cloudflare gives free; past that, $0.011 per 1,000. Questions that read three pages cost more.
