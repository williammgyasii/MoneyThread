# MoneyThread

Ask questions about your money and see the transactions behind every number.

| Folder | What it is |
|---|---|
| `apps/web` | React + Vite, installable on a phone (PWA) |
| `apps/api` | Python Worker running FastAPI; also serves `apps/web/dist` |
| `infra` | Terraform: Neon (project, `main` and `dev` branches), Hyperdrive, Cloudflare Access |
| `infra/bootstrap` | Terraform for the R2 bucket that will hold `infra`'s state |

Live at <https://money.eycusa.com>, behind Cloudflare Access (one email allowed).

## Setup

Infra credentials live outside the repo in `~/.config/moneythread/infra.env`
(`CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `NEON_API_KEY`). App keys for local
development live in `apps/api/.env` (ignored by Git).

```bash
cd apps/api && uv sync && npm install
cd ../web && npm install
```

## Run locally

```bash
set -a; source ~/.config/moneythread/infra.env; set +a
cd apps/api && npm run dev      # Worker on :8787, Neon dev branch through the dev Hyperdrive
cd apps/web && npm run dev      # Vite on :5173, /api proxied to :8787
```

## Test

```bash
cd apps/api && NEON_PROJECT_ID=long-wind-05807182 uv run pytest   # Neon tests create and delete a branch
cd apps/web && npm test
```

## Deploy

```bash
set -a; source ~/.config/moneythread/infra.env; set +a
terraform -chdir=infra plan          # then apply
cd apps/api && npm run deploy        # builds the web app, deploys the Worker
```
