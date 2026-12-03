import time
from typing import Any

import jwt

from moneythread.adapters.http import Http

KEYS_MAX_AGE_SECONDS = 3600


class AccessDenied(Exception):
    pass


class AccessVerifier:
    """Checks the Cf-Access-Jwt-Assertion that Cloudflare Access adds to each request it lets through."""

    def __init__(self, *, team_domain: str, audience: str, http: Http):
        self._issuer = f"https://{team_domain}"
        self._certs_url = f"{self._issuer}/cdn-cgi/access/certs"
        self._audience = audience
        self._http = http
        self._keys: dict[str, Any] = {}
        self._keys_fetched_at = 0.0

    async def verify(self, token: str) -> str:
        try:
            kid = jwt.get_unverified_header(token).get("kid")
            key = await self._key(kid)
            claims = jwt.decode(token, key, algorithms=["RS256"], audience=self._audience, issuer=self._issuer)
        except jwt.PyJWTError as error:
            raise AccessDenied(str(error)) from error
        email = claims.get("email")
        if not email:
            raise AccessDenied("The token belongs to a service, not a person")
        return email

    async def _key(self, kid: str | None) -> Any:
        stale = time.monotonic() - self._keys_fetched_at > KEYS_MAX_AGE_SECONDS
        if stale or kid not in self._keys:
            await self._fetch_keys()
        if kid not in self._keys:
            raise AccessDenied("The token is signed by an unknown key")
        return self._keys[kid]

    async def _fetch_keys(self) -> None:
        response = await self._http.get_json(self._certs_url)
        self._keys = {jwk["kid"]: jwt.PyJWK(jwk).key for jwk in response.body["keys"]}
        self._keys_fetched_at = time.monotonic()
