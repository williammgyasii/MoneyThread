from dataclasses import dataclass

from fastapi import Depends, HTTPException, Request

from moneythread.adapters import users_store
from moneythread.adapters.access_identity import AccessDenied, AccessVerifier
from moneythread.adapters.database import Database
from moneythread.adapters.http import WorkersHttp
from moneythread.adapters.plaid_client import PlaidClient
from moneythread.adapters.token_cipher import TokenCipher
from moneythread.domain import User

LOCAL_HOSTS = {"localhost", "127.0.0.1"}

_http = WorkersHttp()
_verifiers: dict[tuple[str, str], AccessVerifier] = {}
# A user's id never changes, so each Worker looks a person up once.
_users: dict[str, User] = {}


@dataclass(frozen=True)
class Settings:
    plaid_client_id: str | None
    plaid_secret: str | None
    plaid_environment: str
    plaid_redirect_uri: str | None
    token_key: str | None
    access_team_domain: str | None
    access_audience: str | None
    dev_user_email: str | None


def _read(env, name: str) -> str | None:
    value = getattr(env, name, None)
    return value if isinstance(value, str) and value else None


def get_settings(request: Request) -> Settings:
    env = request.scope["env"]
    return Settings(
        plaid_client_id=_read(env, "PLAID_CLIENT_ID"),
        plaid_secret=_read(env, "PLAID_SECRET"),
        plaid_environment=_read(env, "PLAID_ENV") or "sandbox",
        plaid_redirect_uri=_read(env, "PLAID_REDIRECT_URI"),
        token_key=_read(env, "TOKEN_ENCRYPTION_KEY"),
        access_team_domain=_read(env, "ACCESS_TEAM_DOMAIN"),
        access_audience=_read(env, "ACCESS_AUD"),
        dev_user_email=_read(env, "DEV_USER_EMAIL"),
    )


def get_database(request: Request) -> Database:
    return Database.from_hyperdrive(request.scope["env"].HYPERDRIVE)


def get_plaid(settings: Settings = Depends(get_settings)) -> PlaidClient:
    if not settings.plaid_client_id or not settings.plaid_secret:
        raise HTTPException(503, "Plaid is not configured")
    return PlaidClient(
        client_id=settings.plaid_client_id,
        secret=settings.plaid_secret,
        environment=settings.plaid_environment,
        http=_http,
        redirect_uri=settings.plaid_redirect_uri,
    )


def get_cipher(settings: Settings = Depends(get_settings)) -> TokenCipher:
    if not settings.token_key:
        raise HTTPException(503, "Token encryption is not configured")
    return TokenCipher.from_base64(settings.token_key)


def get_access_verifier(settings: Settings = Depends(get_settings)) -> AccessVerifier | None:
    if not settings.access_team_domain or not settings.access_audience:
        return None
    key = (settings.access_team_domain, settings.access_audience)
    if key not in _verifiers:
        _verifiers[key] = AccessVerifier(team_domain=key[0], audience=key[1], http=_http)
    return _verifiers[key]


async def get_email(
    request: Request,
    settings: Settings = Depends(get_settings),
    verifier: AccessVerifier | None = Depends(get_access_verifier),
) -> str:
    # Only the laptop has no Access in front of it, so only localhost may use the dev email.
    if settings.dev_user_email and request.url.hostname in LOCAL_HOSTS:
        return settings.dev_user_email
    token = request.headers.get("cf-access-jwt-assertion")
    if not token or verifier is None:
        raise HTTPException(401, "Sign in through Cloudflare Access")
    try:
        return await verifier.verify(token)
    except AccessDenied as error:
        raise HTTPException(401, "Sign in through Cloudflare Access") from error


async def get_current_user(email: str = Depends(get_email), database: Database = Depends(get_database)) -> User:
    normalized = email.lower()
    if normalized not in _users:
        _users[normalized] = await database.run(lambda connection: users_store.get_or_create(connection, normalized))
    return _users[normalized]
