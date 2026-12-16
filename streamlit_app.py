"""EMOBOT: a small Streamlit chatbot that replies with the user's mood in mind."""

import os
import re

import openai
import streamlit as st
from streamlit.errors import StreamlitSecretNotFoundError

DEFAULT_MODEL = "gpt-6-luna"
REQUEST_TIMEOUT_SECONDS = 60

SYSTEM_PROMPT = """\
You are EMOBOT, a friendly and attentive chatbot.
Notice how the user seems to feel from what they write and let that shape your tone:
be calm with someone who is upset, upbeat with someone who is happy, and direct with
someone who just wants an answer. Always deal with what they actually asked.
Do not diagnose the user or claim to be a person or a therapist.
If someone may be in danger, gently encourage them to contact local emergency services
or a person they trust.
"""


class ReplyCutOff(Exception):
    """The reply stopped before the model had finished it."""


def get_setting(name, default=""):
    """Read a setting from the environment, then from .streamlit/secrets.toml."""
    value = os.environ.get(name, "")
    if not value:
        try:
            value = st.secrets.get(name, "")
        except StreamlitSecretNotFoundError:
            pass
    return str(value).strip() or default


def stream_reply(client, model, messages):
    """Yield the reply piece by piece. Raise ReplyCutOff if it ends early."""
    finish_reason = None
    with client.chat.completions.create(
        model=model,
        messages=[{"role": "system", "content": SYSTEM_PROMPT}, *messages],
        stream=True,
    ) as stream:
        for chunk in stream:
            if not chunk.choices:
                continue
            choice = chunk.choices[0]
            finish_reason = choice.finish_reason or finish_reason
            if choice.delta.content:
                yield choice.delta.content
    if finish_reason != "stop":
        raise ReplyCutOff


def explain(error, model):
    """Turn an API error into something the user can act on."""
    if isinstance(error, openai.AuthenticationError):
        return "OpenAI did not accept this API key. Check that you copied all of it."
    if isinstance(error, openai.PermissionDeniedError):
        return f"This API key is not allowed to use the model `{model}`."
    if isinstance(error, openai.NotFoundError):
        return (
            f"The model `{model}` is not available. It may have been retired, or your "
            "account may not have access. Set `OPENAI_MODEL` to a different model."
        )
    if isinstance(error, openai.RateLimitError):
        if error.code == "insufficient_quota":
            return "This OpenAI account has no credit left. Add some, then try again."
        return "Too many requests right now. Wait a few seconds, then try again."
    if isinstance(error, openai.BadRequestError):
        return (
            "OpenAI rejected this request. The chat may have grown too long: "
            "try a shorter message, or use **Clear chat** to start again."
        )
    if isinstance(error, openai.APIConnectionError):
        return "Could not reach OpenAI. Check your internet connection, then try again."
    return "OpenAI is having trouble right now. Try again in a moment."


def show_message(role, text):
    with st.chat_message(role):
        st.markdown(text)


def answer(client, model, prompt):
    """Show and store ``prompt`` and its reply.

    Sending another message mid-reply starts a new run of this script before this one
    has stopped, so each piece is stored as soon as it has been shown, not at the end.
    """
    history = st.session_state.messages
    question = {"role": "user", "content": prompt}
    reply = {"role": "assistant", "content": ""}
    history.append(question)
    show_message("user", prompt)

    with st.chat_message("assistant"):
        box = st.empty()
        box.caption("Thinking…")
        try:
            for text in stream_reply(client, model, list(history)):
                box.markdown(reply["content"] + text)
                if not reply["content"]:
                    history.append(reply)
                reply["content"] += text
            problem = None if reply["content"] else "OpenAI sent back an empty reply."
        except (openai.OpenAIError, ReplyCutOff) as error:
            problem = explain(error, model)

        if problem and reply["content"]:
            st.error(
                "The reply was cut off. Ask EMOBOT to continue if you want the rest."
            )
        elif problem:
            box.empty()
            # Drop the question, or it would be sent again with every later message.
            history[:] = [message for message in history if message is not question]
            st.error(problem)
            st.button("Try again", on_click=retry, args=[prompt])


def retry(prompt):
    st.session_state.retry = prompt


def clear_chat():
    st.session_state.messages = []


def main():
    st.set_page_config(page_title="EMOBOT", page_icon="💬")
    st.title("💬 EMOBOT")
    st.write("A chatbot that pays attention to how you feel as well as what you ask.")

    st.session_state.setdefault("messages", [])
    model = get_setting("OPENAI_MODEL", DEFAULT_MODEL)

    api_key = get_setting("OPENAI_API_KEY")
    if not api_key:
        api_key = st.text_input(
            "OpenAI API key",
            type="password",
            help="Used only for this session and never saved by EMOBOT.",
        ).strip()
    if not api_key:
        st.info(
            "Enter your OpenAI API key to start. You can create one on the "
            "[API keys page](https://platform.openai.com/api-keys).",
            icon="🗝️",
        )
        st.stop()
    if not re.fullmatch(r"[!-~]+", api_key):
        st.error("This API key has spaces or unusual characters in it. Copy it again.")
        st.stop()

    with st.sidebar:
        st.button("Clear chat", on_click=clear_chat, width="stretch")
        st.caption(f"Model: `{model}`")

    for message in st.session_state.messages:
        show_message(message["role"], message["content"])

    resend = st.session_state.pop("retry", None)
    prompt = st.chat_input("Message EMOBOT") or resend
    if prompt and prompt.strip():
        client = openai.OpenAI(api_key=api_key, timeout=REQUEST_TIMEOUT_SECONDS)
        answer(client, model, prompt)


main()
