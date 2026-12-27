# Coin: prod plan

## Migrations, in order

- None yet (group 5's daily cap adds `0018_coin_questions`).

## Config and infra

- [ ] `AI_COIN_ENABLED` stays absent from the top-level `vars` in `apps/api/wrangler.jsonc` at ship, so Coin is off
      on prod (`/api/me` says `"coin": false`, `POST /api/coin` answers 404). On for `dev` and `prodcopy` since 12-12.
- [ ] Turning it on is adding `"AI_COIN_ENABLED": "1"` to the top-level `vars` and releasing. William decides when.
- Nothing new to bind: Coin uses the `AI` binding and the `moneythread` AI Gateway search by meaning already has.

## Deploy order

1. API and web ship together in one release (one Worker); with the switch off nothing changes for him.

## Checks after

- [ ] `GET /api/me` on prod has `"coin": false` while it's off.
- [ ] After turning it on: Ask Coin "How much did I spend on Eating out in November?" and compare with Categories,
      November.

## Rollback

- Remove `AI_COIN_ENABLED` and release: the button goes, the address answers 404. Nothing is stored yet.

## Decisions for release

- When to turn it on, and the daily cap's number (group 5).
