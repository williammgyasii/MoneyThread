from dataclasses import dataclass
from typing import Literal, get_args

from moneythread.banks.plaid_client import PlaidClient
from moneythread.platform.http import WorkersHttp
from moneythread.platform.token_cipher import TokenCipher

http = WorkersHttp()

# How hard gpt-oss thinks before it writes: harder is slower and costs more.
Thinking = Literal["low", "medium", "high"]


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
    # Whose accounts these are, and who else opens them with their own sign-in and every right he has.
    owner_email: str | None = None
    shared_emails: frozenset[str] = frozenset()
    # On for a laptop running against a copy of prod: its tokens are real, so linking and unlinking stay on the live site.
    bank_links_locked: bool = False
    # Where Plaid posts webhooks for banks linked from here; none on a laptop without a tunnel.
    plaid_webhook_url: str | None = None
    # Search by meaning: embeds rows into this Vectorize index and adds the Similar group to a search.
    ai_search_enabled: bool = False
    vectorize_index: str | None = None
    # The AI Gateway in front of both models (infra/ai_gateway.tf); none calls Workers AI directly.
    ai_gateway: str | None = None
    # Coin, the assistant: answers questions from the pages' own numbers.
    ai_coin_enabled: bool = False
    ai_coin_model: str = "@cf/openai/gpt-oss-120b"
    # Each question is a few billed model calls; this bounds a day's cost.
    ai_coin_daily_questions: int = 50
    ai_coin_thinking: Thinking = "low"


def _read(env, name: str) -> str | None:
    value = getattr(env, name, None)
    return value if isinstance(value, str) and value else None


def _thinking(value: str | None) -> Thinking:
    for level in get_args(Thinking):
        if (value or "low") == level:
            return level
    raise ValueError(f"AI_COIN_THINKING must be low, medium or high, not {value}")


def _emails(value: str | None) -> frozenset[str]:
    return frozenset(email.strip().lower() for email in (value or "").split(",") if email.strip())


def settings_from_env(env) -> Settings:
    """The Worker's vars and secrets (wrangler.jsonc, the release workflow, apps/api/.env locally)."""
    return Settings(
        plaid_client_id=_read(env, "PLAID_CLIENT_ID"),
        plaid_secret=_read(env, "PLAID_SECRET"),
        plaid_environment=_read(env, "PLAID_ENV") or "sandbox",
        plaid_redirect_uri=_read(env, "PLAID_REDIRECT_URI"),
        token_key=_read(env, "TOKEN_ENCRYPTION_KEY"),
        access_team_domain=_read(env, "ACCESS_TEAM_DOMAIN"),
        access_audience=_read(env, "ACCESS_AUD"),
        dev_user_email=_read(env, "DEV_USER_EMAIL"),
        owner_email=(_read(env, "OWNER_EMAIL") or "").lower() or None,
        shared_emails=_emails(_read(env, "SHARED_EMAILS")),
        bank_links_locked=_read(env, "LOCK_BANK_LINKS") == "1",
        plaid_webhook_url=_read(env, "PLAID_WEBHOOK_URL"),
        ai_search_enabled=_read(env, "AI_SEARCH_ENABLED") == "1",
        vectorize_index=_read(env, "VECTORIZE_INDEX"),
        ai_gateway=_read(env, "AI_GATEWAY"),
        ai_coin_enabled=_read(env, "AI_COIN_ENABLED") == "1",
        ai_coin_model=_read(env, "AI_COIN_MODEL") or "@cf/openai/gpt-oss-120b",
        ai_coin_daily_questions=int(_read(env, "AI_COIN_DAILY_QUESTIONS") or 50),
        ai_coin_thinking=_thinking(_read(env, "AI_COIN_THINKING")),
    )


def plaid_from_settings(settings: Settings) -> PlaidClient | None:
    if not settings.plaid_client_id or not settings.plaid_secret:
        return None
    return PlaidClient(
        client_id=settings.plaid_client_id,
        secret=settings.plaid_secret,
        environment=settings.plaid_environment,
        http=http,
        redirect_uri=settings.plaid_redirect_uri,
        webhook_url=settings.plaid_webhook_url,
    )


def cipher_from_settings(settings: Settings) -> TokenCipher | None:
    return TokenCipher.from_base64(settings.token_key) if settings.token_key else None
