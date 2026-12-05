import datetime as dt
import hashlib
import hmac
from typing import Any

import jwt

MAX_AGE = dt.timedelta(minutes=5)


class WebhookRejected(Exception):
    pass


def key_id(token: str) -> str:
    """The kid of the key Plaid signed with, read before the signature is checked."""
    try:
        kid = jwt.get_unverified_header(token).get("kid")
    except jwt.PyJWTError as error:
        raise WebhookRejected("not a JWT") from error
    if not isinstance(kid, str) or not kid:
        raise WebhookRejected("no key id")
    return kid


def verify(token: str, body: bytes, key: dict[str, Any], now: dt.datetime) -> dict[str, Any]:
    """Plaid's webhook verification steps: ES256 only, signed by key, issued at most 5 minutes ago, for this body."""
    try:
        if jwt.get_unverified_header(token).get("alg") != "ES256":
            raise WebhookRejected("algorithm is not ES256")
        # Time is checked against now below, not the machine's clock.
        claims = jwt.decode(
            token,
            jwt.PyJWK(key, algorithm="ES256").key,
            algorithms=["ES256"],
            options={"verify_iat": False, "verify_exp": False, "verify_nbf": False, "require": ["iat", "request_body_sha256"]},
        )
    except jwt.InvalidSignatureError as error:
        raise WebhookRejected("signature does not verify") from error
    except jwt.PyJWTError as error:
        raise WebhookRejected(str(error)) from error
    if now - dt.datetime.fromtimestamp(claims["iat"], dt.UTC) > MAX_AGE:
        raise WebhookRejected("too old")
    if not hmac.compare_digest(hashlib.sha256(body).hexdigest(), str(claims["request_body_sha256"])):
        raise WebhookRejected("body does not match its hash")
    return claims
