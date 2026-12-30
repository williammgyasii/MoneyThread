from fastapi import Depends, HTTPException, Request

from moneythread.banks.plaid_client import PlaidClient
from moneythread.config import Settings, cipher_from_settings, http, plaid_from_settings, settings_from_env
from moneythread.platform import logs, users_store
from moneythread.platform.access_identity import AccessDenied, AccessVerifier
from moneythread.platform.database import Database
from moneythread.platform.models import User
from moneythread.platform.token_cipher import TokenCipher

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


def get_account_email(email: str = Depends(get_email), settings: Settings = Depends(get_settings)) -> str:
    """Whose accounts this sign-in opens: the owner's for someone he shares them with, their own for anyone else."""
    if settings.owner_email and email.lower() in settings.shared_emails:
        return settings.owner_email
    return email


async def get_current_user(request: Request, email: str = Depends(get_account_email), database: Database = Depends(get_database)) -> User:
    normalized = email.lower()
    if normalized not in _users:
        _users[normalized] = await database.run(lambda connection: users_store.get_or_create(connection, normalized))
    # For what runs after the answer, outside any route (meaning.routes.catch_up_after_writes).
    request.state.user = _users[normalized]
    logs.bind(user_id=str(_users[normalized].id))
    return _users[normalized]
