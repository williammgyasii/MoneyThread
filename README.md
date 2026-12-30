# MoneyThread

Ask questions about your money and see the transactions behind every number.

| Folder | What it is |
|---|---|
| `apps/web` | React + Vite, installable on a phone (PWA) |
| `apps/api` | Python Worker running FastAPI; also serves `apps/web/dist` |
| `infra` | Terraform: Neon (project, `main` and `dev` branches), Hyperdrive, Cloudflare Access |
| `infra/bootstrap` | Terraform for the R2 bucket that holds `infra`'s state |

Live at <https://app.moneythread.org>, behind Cloudflare Access: the owner, and whoever he shares his accounts with
(`SHARED_EMAILS`, a secret; they see and change what he can).

## Setup

Infra credentials live outside the repo in `~/.config/moneythread/infra.env`
(`CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `NEON_API_KEY`, and the R2 key for Terraform state as
`AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`). App keys for local
development live in `apps/api/.env` (ignored by Git).

```bash
cd apps/api && uv sync && npm install
cd ../web && npm install
```

## Run locally

Two terminals, one each. The API's remote bindings (Hyperdrive, Workers AI, Vectorize) need `infra.env`:

```bash
# Terminal 1: the Worker on :8787, on the Neon dev branch (npm run dev:prod-copy for the copy of prod)
cd apps/api && set -a && source ~/.config/moneythread/infra.env && set +a && npm run dev

# Terminal 2: Vite on :5173, with /api proxied to the Worker
cd apps/web && npm run dev
```

Ctrl-C in each terminal stops it.

## Test

```bash
cd apps/api && NEON_PROJECT_ID=long-wind-05807182 uv run pytest   # Neon tests create and delete a branch
cd apps/web && npm test
```

## Deploy

Pull requests and `main` only run checks (`.github/workflows/checks.yml`): type check and tests, web lint,
tests and build, a Worker dry run, and a Terraform plan. Production changes only on a release tag:

```bash
git tag v0.2.0 && git push origin v0.2.0
```

`release.yml` reruns the checks, applies Terraform (refusing any plan that deletes or replaces something,
`scripts/assert-no-destroy.sh`), deploys the Worker and runs `scripts/smoke-check.sh`.

CI secrets: `SHARED_EMAILS`, `CLOUDFLARE_API_TOKEN`, `NEON_API_KEY`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY` (the R2 key
for Terraform state). The smoke check reads its Access service token from Terraform outputs.

By hand, the same steps:

```bash
set -a; source ~/.config/moneythread/infra.env; set +a
terraform -chdir=infra plan          # then apply; infra.env sets TF_VAR_shared_emails
cd apps/api && npm run deploy        # builds the web app, deploys the Worker
```
