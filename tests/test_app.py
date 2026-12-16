"""End-to-end tests of the chat page, run against the fake API in conftest.py."""

import pytest

ANSWER = {"role": "assistant", "content": "Hello from EMOBOT."}


def user(text):
    return {"role": "user", "content": text}


def say(app, text):
    return app.chat_input[0].set_value(text).run()


def history(app):
    return list(app.session_state["messages"])


def button(app, label):
    return next(b for b in app.button if b.label == label)


def test_asks_for_a_key_before_showing_the_chat(open_app):
    app = open_app()
    assert not app.exception
    assert app.info and not app.chat_input


def test_a_message_gets_a_reply(open_app):
    app = say(open_app("sk-ok"), "hi")
    assert not app.exception and not app.error
    assert history(app) == [user("hi"), ANSWER]


def test_earlier_turns_are_sent_with_the_next_message(open_app, api):
    app = say(say(open_app("sk-ok"), "one"), "two")
    sent = api.requests[-1]["messages"]
    assert sent[0]["role"] == "system"
    assert sent[1:] == [user("one"), ANSWER, user("two")]
    assert len(history(app)) == 4


def test_key_pasted_with_spaces_still_works(open_app):
    app = say(open_app("  sk-ok "), "hi")
    assert history(app) == [user("hi"), ANSWER]


@pytest.mark.parametrize("key", ["sk-“ok”", "sk ok"])
def test_garbled_key_is_reported_before_any_request(open_app, api, key):
    app = open_app(key)
    assert not app.exception
    assert app.error and not app.chat_input
    assert not api.requests


def test_key_and_model_can_come_from_the_environment(open_app, api, monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "sk-ok")
    monkeypatch.setenv("OPENAI_MODEL", "my-model")
    app = open_app()
    assert not app.text_input
    say(app, "hi")
    assert api.requests[-1]["model"] == "my-model"


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        ("sk-bad", "API key"),
        ("sk-quota", "credit"),
        ("sk-busy", "Too many requests"),
        ("sk-forbidden", "not allowed"),
        ("sk-rejected", "Clear chat"),
        ("sk-down", "having trouble"),
        ("sk-empty", "empty reply"),
    ],
)
def test_failures_are_explained_and_leave_the_history_clean(open_app, key, expected):
    app = say(open_app(key), "hi")
    assert not app.exception, "the user should never see a traceback"
    assert expected in app.error[0].value
    assert history(app) == []


def test_unreachable_api_is_explained(open_app, monkeypatch):
    monkeypatch.setenv("OPENAI_BASE_URL", "http://127.0.0.1:9/v1")
    app = say(open_app("sk-ok"), "hi")
    assert not app.exception
    assert "reach OpenAI" in app.error[0].value


def test_retired_model_is_explained(open_app, monkeypatch):
    monkeypatch.setenv("OPENAI_MODEL", "gpt-3.5-turbo")
    app = say(open_app("sk-ok"), "hi")
    assert not app.exception
    assert (
        "gpt-3.5-turbo" in app.error[0].value and "OPENAI_MODEL" in app.error[0].value
    )


def test_try_again_resends_the_failed_message_once(open_app):
    app = say(open_app("sk-down"), "hi")
    button(app, "Try again").click()
    app.text_input[0].set_value("sk-ok").run()
    assert history(app) == [user("hi"), ANSWER]
    app.run()
    assert len(history(app)) == 2


@pytest.mark.parametrize("key", ["sk-drop", "sk-cut"])
def test_a_reply_cut_off_midway_is_kept_and_flagged(open_app, key):
    app = say(open_app(key), "hi")
    assert not app.exception
    assert "cut off" in app.error[0].value
    assert history(app) == [user("hi"), {"role": "assistant", "content": "Hello from "}]


def test_a_reply_that_hits_the_length_limit_is_flagged(open_app):
    app = say(open_app("sk-length"), "hi")
    assert "cut off" in app.error[0].value
    assert history(app) == [user("hi"), ANSWER]


def test_blank_message_is_ignored(open_app, api):
    say(open_app("sk-ok"), "   ")
    assert not api.requests


def test_clear_chat(open_app):
    app = say(open_app("sk-ok"), "hi")
    button(app, "Clear chat").click().run()
    assert history(app) == []


def test_key_can_come_from_the_secrets_file(open_app, tmp_path):
    secrets = tmp_path / ".streamlit" / "secrets.toml"
    secrets.parent.mkdir()
    secrets.write_text('OPENAI_API_KEY = "sk-ok"\n')
    app = open_app()
    assert not app.text_input
    assert history(say(app, "hi")) == [user("hi"), ANSWER]
