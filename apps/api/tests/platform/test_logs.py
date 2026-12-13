import json

from moneythread.platform.logs import bind, log, request_fields


def lines(capsys) -> list[dict]:
    return [json.loads(line) for line in capsys.readouterr().out.splitlines() if line.strip()]


def test_when_an_event_is_logged_then_its_line_says_the_level_the_event_and_its_fields(capsys):
    log("plaid_webhook_synced", upserted=3)
    log("plaid_webhook_sync_failed", level="error", plaid_error="ITEM_LOGIN_REQUIRED")

    assert lines(capsys) == [
        {"level": "info", "event": "plaid_webhook_synced", "upserted": 3},
        {"level": "error", "event": "plaid_webhook_sync_failed", "plaid_error": "ITEM_LOGIN_REQUIRED"},
    ]


def test_when_inside_a_request_then_every_line_carries_its_fields_and_what_was_bound_later(capsys):
    with request_fields(request_id="8f2a-IAD"):
        log("before_sign_in")
        bind(user_id="u-1")
        log("ai_call", model="m")

    assert lines(capsys) == [
        {"level": "info", "event": "before_sign_in", "request_id": "8f2a-IAD"},
        {"level": "info", "event": "ai_call", "request_id": "8f2a-IAD", "user_id": "u-1", "model": "m"},
    ]


def test_when_the_request_is_over_then_its_fields_are_gone_and_bind_outside_one_does_nothing(capsys):
    with request_fields(request_id="8f2a-IAD"):
        bind(user_id="u-1")
    bind(user_id="u-2")
    log("embeddings_caught_up")

    assert lines(capsys) == [{"level": "info", "event": "embeddings_caught_up"}]


def test_when_a_field_is_given_on_the_line_then_it_wins_over_the_bound_one(capsys):
    with request_fields(request_id="8f2a-IAD", user_id="u-1"):
        log("embeddings_caught_up", user_id="u-9")

    assert lines(capsys)[0]["user_id"] == "u-9"
