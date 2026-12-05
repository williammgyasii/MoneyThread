from types import SimpleNamespace

from moneythread.config import settings_from_env


def test_when_a_webhook_address_is_set_then_settings_carry_it():
    env = SimpleNamespace(PLAID_WEBHOOK_URL="https://app.moneythread.org/api/plaid/webhook")

    assert settings_from_env(env).plaid_webhook_url == "https://app.moneythread.org/api/plaid/webhook"


def test_when_no_webhook_address_is_set_then_there_is_none():
    assert settings_from_env(SimpleNamespace()).plaid_webhook_url is None
