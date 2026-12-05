import json
import time

from cryptography.hazmat.primitives.asymmetric import rsa
import jwt
from jwt.algorithms import RSAAlgorithm
import pytest

from moneythread.platform.access_identity import AccessDenied, AccessVerifier
from tests.fakes import FakeHttp

pytestmark = pytest.mark.anyio

TEAM = "moneythread.cloudflareaccess.com"
CERTS = f"https://{TEAM}/cdn-cgi/access/certs"
AUDIENCE = "aud-123"


class SigningKey:
    def __init__(self, kid: str):
        self.kid = kid
        self._private = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    def jwk(self) -> dict:
        public = json.loads(RSAAlgorithm.to_jwk(self._private.public_key()))
        return {**public, "kid": self.kid, "alg": "RS256", "use": "sig"}

    def sign(self, **overrides) -> str:
        claims = {
            "aud": [AUDIENCE],
            "iss": f"https://{TEAM}",
            "email": "williammgyasii@gmail.com",
            "exp": int(time.time()) + 600,
            "iat": int(time.time()),
            **overrides,
        }
        return jwt.encode(claims, self._private, algorithm="RS256", headers={"kid": self.kid})


def verifier_with(*keys: SigningKey) -> tuple[AccessVerifier, FakeHttp]:
    http = FakeHttp().answer(CERTS, {"keys": [key.jwk() for key in keys]})
    return AccessVerifier(team_domain=TEAM, audience=AUDIENCE, http=http), http


async def test_when_the_token_is_valid_then_the_email_comes_back():
    key = SigningKey("k1")
    verifier, _ = verifier_with(key)

    assert await verifier.verify(key.sign()) == "williammgyasii@gmail.com"


async def test_when_the_token_is_for_another_application_then_it_is_refused():
    key = SigningKey("k1")
    verifier, _ = verifier_with(key)

    with pytest.raises(AccessDenied):
        await verifier.verify(key.sign(aud=["someone-elses-app"]))


async def test_when_the_token_has_expired_then_it_is_refused():
    key = SigningKey("k1")
    verifier, _ = verifier_with(key)

    with pytest.raises(AccessDenied):
        await verifier.verify(key.sign(exp=int(time.time()) - 60))


async def test_when_the_token_is_signed_by_an_unknown_key_then_it_is_refused():
    verifier, _ = verifier_with(SigningKey("k1"))

    with pytest.raises(AccessDenied):
        await verifier.verify(SigningKey("k2").sign())


async def test_when_the_token_has_no_email_then_it_is_refused():
    key = SigningKey("k1")
    verifier, _ = verifier_with(key)

    with pytest.raises(AccessDenied):
        await verifier.verify(key.sign(email=None, common_name="smoke-check.access"))


async def test_when_the_token_is_garbage_then_it_is_refused():
    verifier, _ = verifier_with(SigningKey("k1"))

    with pytest.raises(AccessDenied):
        await verifier.verify("not-a-jwt")


async def test_when_two_tokens_are_verified_then_the_keys_are_fetched_once():
    key = SigningKey("k1")
    verifier, http = verifier_with(key)

    await verifier.verify(key.sign())
    await verifier.verify(key.sign())

    assert len(http.requests) == 1
