import datetime as dt
import hashlib
import json
from typing import Any

from cryptography.hazmat.primitives.asymmetric import ec
import jwt
from jwt.algorithms import ECAlgorithm


class WebhookSigner:
    """Signs webhooks the way Plaid does (an ES256 JWT in Plaid-Verification), with a key of the test's own."""

    def __init__(self, kid: str = "key-1"):
        self.kid = kid
        self._private_key = ec.generate_private_key(ec.SECP256R1())

    def jwk(self, *, expired_at: int | None = None) -> dict[str, Any]:
        """The public key as /webhook_verification_key/get returns it."""
        key: dict[str, Any] = json.loads(ECAlgorithm.to_jwk(self._private_key.public_key()))
        return {**key, "alg": "ES256", "kid": self.kid, "use": "sig", "created_at": 1700000000, "expired_at": expired_at}

    def sign(self, body: bytes, *, issued_at: dt.datetime, body_hash: str | None = None) -> str:
        claims = {"iat": int(issued_at.timestamp()), "request_body_sha256": body_hash or hashlib.sha256(body).hexdigest()}
        return jwt.encode(claims, self._private_key, algorithm="ES256", headers={"kid": self.kid})


def webhook_body(webhook_type: str = "TRANSACTIONS", webhook_code: str = "SYNC_UPDATES_AVAILABLE", *, item_id: str) -> bytes:
    return json.dumps({"webhook_type": webhook_type, "webhook_code": webhook_code, "item_id": item_id}).encode()
