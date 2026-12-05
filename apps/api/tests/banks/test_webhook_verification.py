import base64
import datetime as dt
import json

import jwt
import pytest

from moneythread.banks.webhook_verification import WebhookRejected, key_id, verify
from tests.webhook_signing import WebhookSigner, webhook_body

NOW = dt.datetime(2026, 12, 5, 10, 41, tzinfo=dt.UTC)
BODY = webhook_body(item_id="item-chase")


def test_when_everything_matches_then_the_claims_come_back():
    signer = WebhookSigner()
    token = signer.sign(BODY, issued_at=NOW - dt.timedelta(minutes=1))

    claims = verify(token, BODY, signer.jwk(), NOW)

    assert claims["iat"] == int((NOW - dt.timedelta(minutes=1)).timestamp())


def test_when_a_token_is_read_then_its_key_id_comes_from_the_header():
    signer = WebhookSigner(kid="6c5516e1-92dc-479e-a8ff-5a51992e0001")

    assert key_id(signer.sign(BODY, issued_at=NOW)) == "6c5516e1-92dc-479e-a8ff-5a51992e0001"


def test_when_the_token_is_not_a_jwt_then_it_has_no_key_id():
    with pytest.raises(WebhookRejected):
        key_id("not-a-jwt")


def test_when_the_algorithm_is_hs256_then_it_is_rejected():
    signer = WebhookSigner()
    claims = {"iat": int(NOW.timestamp()), "request_body_sha256": "x"}
    token = jwt.encode(claims, "a-shared-secret-anyone-could-hold-32b", algorithm="HS256", headers={"kid": signer.kid})

    with pytest.raises(WebhookRejected, match="algorithm"):
        verify(token, BODY, signer.jwk(), NOW)


def test_when_the_token_is_unsigned_then_it_is_rejected():
    signer = WebhookSigner()

    def part(fields: dict) -> str:
        return base64.urlsafe_b64encode(json.dumps(fields).encode()).rstrip(b"=").decode()

    unsigned = f"{part({'alg': 'none', 'kid': signer.kid})}.{part({'iat': int(NOW.timestamp()), 'request_body_sha256': 'x'})}."

    with pytest.raises(WebhookRejected, match="algorithm"):
        verify(unsigned, BODY, signer.jwk(), NOW)


def test_when_the_signature_does_not_verify_with_the_key_then_it_is_rejected():
    plaid, forger = WebhookSigner(kid="key-1"), WebhookSigner(kid="key-1")
    token = forger.sign(BODY, issued_at=NOW)

    with pytest.raises(WebhookRejected, match="signature"):
        verify(token, BODY, plaid.jwk(), NOW)


def test_when_it_was_issued_more_than_five_minutes_ago_then_it_is_rejected():
    signer = WebhookSigner()
    token = signer.sign(BODY, issued_at=NOW - dt.timedelta(minutes=5, seconds=1))

    with pytest.raises(WebhookRejected, match="old"):
        verify(token, BODY, signer.jwk(), NOW)


def test_when_it_was_issued_just_under_five_minutes_ago_then_it_is_accepted():
    signer = WebhookSigner()
    token = signer.sign(BODY, issued_at=NOW - dt.timedelta(minutes=4, seconds=59))

    assert verify(token, BODY, signer.jwk(), NOW)


def test_when_the_body_hash_does_not_match_then_it_is_rejected():
    signer = WebhookSigner()
    token = signer.sign(BODY, issued_at=NOW)

    with pytest.raises(WebhookRejected, match="body"):
        verify(token, webhook_body(item_id="item-someone-else"), signer.jwk(), NOW)


def test_when_the_body_hash_is_missing_then_it_is_rejected():
    signer = WebhookSigner()
    token = jwt.encode({"iat": int(NOW.timestamp())}, signer._private_key, algorithm="ES256", headers={"kid": signer.kid})

    with pytest.raises(WebhookRejected):
        verify(token, BODY, signer.jwk(), NOW)
