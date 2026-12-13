import os
import subprocess
import sys
from pathlib import Path

# The Workers runtime refuses randomness while the Worker starts, so our modules may not ask for it at import time
# (an anonymous SQLAlchemy alias does: its name ends in os.urandom). The libraries load first: the runtime makes its
# own allowances for them.
IMPORT_WITHOUT_RANDOMNESS = """
import fastapi, pydantic, sqlalchemy, sqlalchemy.dialects.postgresql, starlette
import os, random, secrets
def refuse(*args, **kwargs):
    raise OSError(29, "randomness at import")
os.urandom = refuse
random.random = refuse
secrets.token_bytes = refuse
import moneythread.app
import moneythread.scheduled
"""


def test_the_app_imports_without_asking_for_randomness():
    source = Path(__file__).parents[1] / "src"
    result = subprocess.run(
        [sys.executable, "-c", IMPORT_WITHOUT_RANDOMNESS],
        capture_output=True,
        text=True,
        env={**os.environ, "PYTHONPATH": str(source)},
    )

    assert result.returncode == 0, result.stderr[-2000:]
