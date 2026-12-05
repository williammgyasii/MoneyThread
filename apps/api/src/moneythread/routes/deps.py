from fastapi import Depends, HTTPException, Request

from moneythread.adapters import users_store
from moneythread.adapters.access_identity import AccessDenied, AccessVerifier
from moneythread.adapters.database import Database
from moneythread.adapters.plaid_client import PlaidClient
from moneythread.adapters.token_cipher import TokenCipher
from moneythread.config import Settings, cipher_from_settings, http, plaid_from_settings, settings_from_env
from moneythread.domain import User

LOCAL_HOSTS = {"localhost", "127.0.0.1"}

_verifiers: dict[tuple[str, str], AccessVerifier] = {}
# A user's id never changes, so each Worker looks a person up once.
_users: dict[str, User] = {}


def get_settings(request: Request) -> Settings:
    return settings_from_env(request.scope["env"])


def get_database(request: Request) -> Database:
    return Database.from_hyperdrive(request.scope["env"].HYPERDRIVE)


def get_plaid(settings: Settings = Depends(get_settings)) -> PlaidClient:
    plaid = plaid_from_settings(settings)
    if plaid is None:
        raise HTTPException(503, "Plaid is not configured")
    return plaid


def get_cipher(settings: Settings = Depends(get_settings)) -> TokenCipher:
    cipher = cipher_from_settings(settings)
    if cipher is None:
        raise HTTPException(503, "Token encryption is not configured")
    return cipher


def get_access_verifier(settings: Settings = Depends(get_settings)) -> AccessVerifier | None:
    if not settings.access_team_domain or not settings.access_audience:
        return None
    key = (settings.access_team_domain, settings.access_audience)
    if key not in _verifiers:
        _verifiers[key] = AccessVerifier(team_domain=key[0], audience=key[1], http=http)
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


def refuse_when_bank_links_locked(settings: Settings = Depends(get_settings)) -> None:
    """Runs before Plaid or the database is reached, so a copy of prod can never remove or add a real bank."""
    if settings.bank_links_locked:
        raise HTTPException(409, "Banks are linked and unlinked on app.moneythread.org; this is a copy of its data.")
