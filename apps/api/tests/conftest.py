import os
import uuid

import httpx
import pytest

NEON_API = "https://console.neon.tech/api/v2"


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(scope="session")
def neon_branch_url():
    """A Neon branch with the main branch's schema and none of its rows, deleted after the run."""
    api_key = os.environ.get("NEON_API_KEY")
    project_id = os.environ.get("NEON_PROJECT_ID")
    if not api_key or not project_id:
        pytest.skip("NEON_API_KEY and NEON_PROJECT_ID are needed for tests against Neon")

    neon = httpx.Client(base_url=NEON_API, headers={"Authorization": f"Bearer {api_key}"}, timeout=60)
    created = neon.post(
        f"/projects/{project_id}/branches",
        json={
            "branch": {"name": f"test-{uuid.uuid4().hex[:8]}", "init_source": "schema-only"},
            "endpoints": [{"type": "read_write"}],
        },
    )
    created.raise_for_status()
    body = created.json()
    try:
        yield body["connection_uris"][0]["connection_uri"]
    finally:
        neon.delete(f"/projects/{project_id}/branches/{body['branch']['id']}").raise_for_status()
        neon.close()
