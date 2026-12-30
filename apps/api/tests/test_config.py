from types import SimpleNamespace

import pytest

from moneythread.config import settings_from_env


def test_when_a_webhook_address_is_set_then_settings_carry_it():
    env = SimpleNamespace(PLAID_WEBHOOK_URL="https://app.moneythread.org/api/plaid/webhook")

    assert settings_from_env(env).plaid_webhook_url == "https://app.moneythread.org/api/plaid/webhook"


def test_when_no_webhook_address_is_set_then_there_is_none():
    assert settings_from_env(SimpleNamespace()).plaid_webhook_url is None


def test_when_search_by_meaning_is_switched_on_then_settings_carry_it_and_the_index():
    env = SimpleNamespace(AI_SEARCH_ENABLED="1", VECTORIZE_INDEX="moneythread-transactions-local")

    settings = settings_from_env(env)

    assert settings.ai_search_enabled is True
    assert settings.vectorize_index == "moneythread-transactions-local"


def test_when_nothing_says_otherwise_then_search_by_meaning_is_off():
    settings = settings_from_env(SimpleNamespace())

    assert settings.ai_search_enabled is False
    assert settings.vectorize_index is None
    assert settings.ai_gateway is None


def test_when_an_ai_gateway_is_named_then_settings_carry_it():
    assert settings_from_env(SimpleNamespace(AI_GATEWAY="moneythread-local")).ai_gateway == "moneythread-local"


def test_when_coin_is_switched_on_then_settings_carry_it_and_its_model():
    settings = settings_from_env(SimpleNamespace(AI_COIN_ENABLED="1", AI_COIN_MODEL="@cf/some/other-model"))

    assert (settings.ai_coin_enabled, settings.ai_coin_model) == (True, "@cf/some/other-model")


def test_when_nothing_says_otherwise_then_coin_is_off_and_uses_gpt_oss_120b():
    settings = settings_from_env(SimpleNamespace())

    assert (settings.ai_coin_enabled, settings.ai_coin_model) == (False, "@cf/openai/gpt-oss-120b")


def test_when_a_daily_limit_is_set_then_coin_uses_it_and_otherwise_it_is_50():
    assert settings_from_env(SimpleNamespace(AI_COIN_DAILY_QUESTIONS="500")).ai_coin_daily_questions == 500
    assert settings_from_env(SimpleNamespace()).ai_coin_daily_questions == 50


def test_when_a_thinking_level_is_set_then_coin_uses_it_and_otherwise_it_is_low():
    assert settings_from_env(SimpleNamespace(AI_COIN_THINKING="medium")).ai_coin_thinking == "medium"
    assert settings_from_env(SimpleNamespace()).ai_coin_thinking == "low"


def test_when_the_thinking_level_is_not_one_the_model_has_then_the_settings_are_refused():
    with pytest.raises(ValueError, match="AI_COIN_THINKING must be low, medium or high"):
        settings_from_env(SimpleNamespace(AI_COIN_THINKING="hard"))


def test_when_the_switch_holds_anything_but_1_then_search_by_meaning_is_off():
    assert settings_from_env(SimpleNamespace(AI_SEARCH_ENABLED="yes")).ai_search_enabled is False


def test_when_the_account_is_shared_then_settings_carry_the_owner_and_everyone_it_is_shared_with():
    settings = settings_from_env(SimpleNamespace(OWNER_EMAIL="Owner@example.com", SHARED_EMAILS="Ama@example.com, kofi@example.com,"))

    assert settings.owner_email == "owner@example.com"
    assert settings.shared_emails == {"ama@example.com", "kofi@example.com"}


def test_when_nothing_says_otherwise_then_the_account_is_shared_with_nobody():
    settings = settings_from_env(SimpleNamespace())

    assert (settings.owner_email, settings.shared_emails) == (None, frozenset())
