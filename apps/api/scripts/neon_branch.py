"""The Neon branch `prod-copy`: a copy of prod (`main`) for a laptop. Reads main, never writes it.

    uv run python scripts/neon_branch.py copy   # create prod-copy, or reset it to prod as it is now
    uv run python scripts/neon_branch.py uri    # print its connection string (for dev_prod_copy.sh; holds the password)

Needs NEON_API_KEY (from ~/.config/moneythread/infra.env). NEON_PROJECT_ID defaults to the moneythread project.
"""

import json
import os
import sys
import time
import urllib.request

API = "https://console.neon.tech/api/v2"
PROJECT = os.environ.get("NEON_PROJECT_ID", "long-wind-05807182")
COPY = "prod-copy"


def call(method: str, path: str, body: dict | None = None) -> dict:
    request = urllib.request.Request(
        f"{API}/projects/{PROJECT}{path}",
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={
            "Authorization": f"Bearer {os.environ['NEON_API_KEY']}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request) as response:
        return json.loads(response.read() or b"{}")


def branches() -> list[dict]:
    return call("GET", "/branches")["branches"]


def wait_until_ready(branch_id: str) -> None:
    for _ in range(60):
        if call("GET", f"/branches/{branch_id}")["branch"]["current_state"] == "ready":
            return
        time.sleep(1)
    raise SystemExit(f"{COPY} did not become ready")


def copy() -> None:
    all_branches = branches()
    main = next(b for b in all_branches if b.get("default"))
    existing = next((b for b in all_branches if b["name"] == COPY), None)
    if existing is None:
        created = call(
            "POST",
            "/branches",
            {"branch": {"name": COPY, "parent_id": main["id"]}, "endpoints": [{"type": "read_write"}]},
        )
        branch_id = created["branch"]["id"]
        print(f"Created {COPY} from {main['name']}.")
    else:
        branch_id = existing["id"]
        call("POST", f"/branches/{branch_id}/restore", {"source_branch_id": main["id"]})
        print(f"Reset {COPY} to {main['name']} as it is now.")
    wait_until_ready(branch_id)


def uri() -> None:
    branch = next((b for b in branches() if b["name"] == COPY), None)
    if branch is None:
        raise SystemExit(f"No {COPY} branch yet: run `npm run copy:prod` first.")
    query = f"branch_id={branch['id']}&database_name=moneythread&role_name=moneythread"
    # Wrangler's local Hyperdrive proxy speaks TLS but not channel binding.
    print(call("GET", f"/connection_uri?{query}")["uri"].split("?")[0] + "?sslmode=require")


if __name__ == "__main__":
    {"copy": copy, "uri": uri}[sys.argv[1]]()
