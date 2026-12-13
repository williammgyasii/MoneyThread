# find-by-meaning: prod plan

## Config and infra

- [x] The Cloudflare token "CLOUDFLARE WORKERS" (id 456bbc03…) gained Vectorize Read/Write, Workers AI Read/Write and
      AI Gateway Read/Run/Write (12-12, set with the master token).
- [x] Prod index, before the deploy (the metadata index must exist before the first vector):
      `npx wrangler vectorize create moneythread-transactions --dimensions=768 --metric=cosine`, then
      `npx wrangler vectorize create-metadata-index moneythread-transactions --property-name=user_id --type=string`.
      Dev: `moneythread-transactions-local` made 12-12, metadata index requested twice (see Checks).
      Prod 12-12: index made; the first metadata request was accepted but never built, the second was listed in 20 s.
- [x] AI gateways `moneythread` and `moneythread-local` (`infra/ai_gateway.tf`: logs off, 120 calls a minute):
      `terraform apply` in `infra/`, 12-12 with William's word: 2 added. Prod's gateway exists but is unused until release.
- [x] After the apply: `AI_GATEWAY: "moneythread-local"` in the `dev` and `prodcopy` vars; two searches counted in
      its analytics, 0 prompt logs stored (12-12).
- [x] Top of `apps/api/wrangler.jsonc`: `AI_GATEWAY: "moneythread"`, with the rest below.
- [x] Top of `apps/api/wrangler.jsonc`: `"ai": { "binding": "AI" }`,
      `"vectorize": [{ "binding": "VECTORIZE", "index_name": "moneythread-transactions" }]`, and vars
      `AI_SEARCH_ENABLED: "1"`, `VECTORIZE_INDEX: "moneythread-transactions"`. Left out until release, so a deploy
      before then changes nothing.

## Migrations, in order

- [x] `0014_transaction_embeddings.py`: one new table, no change to existing ones. Before the deploy:
      `DATABASE_URL=<prod> uv run alembic upgrade head` in `apps/api`. Dev and prod-copy: done 12-12.
      Prod 12-12: 0013 → 0014, the table empty; Terraform plan beforehand showed no changes.

## Data

- [ ] None by hand. The first write or the 11:00 cron after the deploy embeds up to 200 rows a run (prod has 204 on 12-12, so two runs).
      To start it at once: save and clear a note on any row, or Refresh.

## Deploy order

1. Prod index and its metadata index.
2. Migration 0014.
3. The release (bindings and vars in `wrangler.jsonc`).
4. One write (above), then the checks.

## Checks after

- [ ] `npx wrangler vectorize list-metadata-index moneythread-transactions` lists `user_id` (string).
- [ ] `select count(*) from transaction_embeddings where index_name = 'moneythread-transactions'` equals
      `select count(*) from transactions` (read-only).
- [ ] Workers Logs: `embeddings_caught_up` with `embedded` > 0, no `embeddings_catch_up_failed`.
- [ ] On the live site, Transactions, search "rides": a Similar group with ride rows.
- [ ] The `moneythread` gateway's analytics count the release's calls, and its logs list stays empty.

## Rollback

- Set `AI_SEARCH_ENABLED` to `"0"` and deploy: Similar disappears and nothing is embedded; the table and index stay.
- The table: `alembic downgrade 0013` drops it (only this feature reads it).
- The index: `npx wrangler vectorize delete moneythread-transactions`.
- The token's seven permission groups can be removed in the dashboard.
- The gateway: remove `AI_GATEWAY` and deploy (calls go straight to Workers AI), then delete `infra/ai_gateway.tf` and
  apply.

## Decisions for release

- None open.
