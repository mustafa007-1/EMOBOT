# EMOBOT

**A Streamlit chatbot that pays attention to how you feel as well as what you ask**

Type a message, and EMOBOT streams back a reply whose tone fits your mood: calm when you are upset, upbeat when you are happy, direct when you just want an answer.

[![tests](https://github.com/mustafa007-1/EMOBOT/actions/workflows/tests.yml/badge.svg)](https://github.com/mustafa007-1/EMOBOT/actions/workflows/tests.yml)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![OpenAI](https://img.shields.io/badge/Model-gpt--6--luna-412991)
![License](https://img.shields.io/badge/License-Apache%202.0-blue)

---

## Contents

- [What it does](#what-it-does)
- [Key results](#key-results)
- [Features](#features)
- [System architecture](#system-architecture)
- [How a reply is produced](#how-a-reply-is-produced)
- [Tech stack](#tech-stack)
- [Repository structure](#repository-structure)
- [Getting started](#getting-started)
- [Settings](#settings)
- [Testing](#testing)
- [Limitations](#limitations)
- [Author](#author)
- [Acknowledgements](#acknowledgements)
- [References](#references)

---

## What it does

Most simple chatbots answer every message in the same voice. EMOBOT sends the model a short set of instructions along with the conversation, asking it to notice the user's mood and adjust its tone.

| # | Question | How EMOBOT handles it |
|---|---|---|
| 1 | **How** does the user seem to feel? | The model reads it from the words of the conversation. There is no separate emotion classifier |
| 2 | **What** are they asking for? | The whole conversation is sent each time, so follow-up questions work |
| 3 | **What if** something goes wrong? | The app says what happened and what to do next, and the message can be sent again with one click |

![EMOBOT replying to a user who failed an exam](docs/chat.png)

*Sample conversation. The reply comes from a local test server, so the wording of real replies will differ.*

---

## Key results

EMOBOT started from Streamlit's chatbot template. This is how it behaves now compared with that version.

| Situation | Template | EMOBOT |
|---|---|---|
| **Sending any message** | Crashed: `gpt-3.5-turbo` was shut down on 23 October 2026 | Uses `gpt-6-luna`, and the model can be changed without editing code |
| **Wrong key, no credit, rate limit, no internet** | Showed a Python error | Explains the problem and offers **Try again** |
| **Message that failed** | Stayed in the history and was sent again with the next one | Removed from the history |
| **Key pasted with spaces around it** | Failed with "Connection error" | Spaces are trimmed |
| **Reply cut off midway** | Could look like a complete reply | The partial reply is kept and marked as cut off |
| **New message sent during a reply** | The partial reply was lost | The partial reply is kept |

| When a request fails |
|---|
| ![Error message with a Try again button](docs/error.png) |

---

## Features

| Feature | Details |
|---|---|
| Mood-aware replies | Set by `SYSTEM_PROMPT` in `streamlit_app.py` |
| Streaming | The reply appears as it is written |
| Conversation memory | Lasts until the page is refreshed or closed |
| **Clear chat** | In the sidebar; also works in the middle of a reply |
| **Try again** | Sends a failed message again without retyping it |
| Two ways to give a key | Type it in the app, or keep it in a settings file |

---

## System architecture

```mermaid
flowchart LR
    U(["User"]) <--> UI["Chat page<br/>Streamlit"]
    UI <--> S[("Session state<br/>conversation")]
    C["Settings<br/>environment or secrets.toml"] --> UI
    UI --> P["System prompt<br/>+ conversation"]
    P --> API["OpenAI<br/>Chat Completions API"]
    API -- "reply, piece by piece" --> UI
```

---

## How a reply is produced

```mermaid
flowchart TD
    A(["User sends a message"]) --> B["Store and show it"]
    B --> C["Send system prompt<br/>and conversation to OpenAI"]
    C --> D{"Did a reply start?"}
    D -- Yes --> E["Show and store<br/>each piece as it arrives"]
    E --> F{"Did it finish?"}
    F -- Yes --> G(["Done"])
    F -- No --> H["Keep the partial reply,<br/>say it was cut off"]
    D -- No --> I["Remove the message<br/>from the history"]
    I --> J["Explain the problem"]
    J --> K(["Try again button"])
    K --> A
```

---

## Tech stack

| Layer | Tools |
|---|---|
| Language | Python 3.11+ |
| Interface | Streamlit |
| Language model | OpenAI Chat Completions API, `gpt-6-luna` by default |
| Testing | pytest, Streamlit `AppTest`, a local stand-in for the OpenAI API |
| Code checks | Ruff, GitHub Actions |

---

## Repository structure

```text
EMOBOT/
├── streamlit_app.py              # the whole app: settings, prompt, API call, chat page
├── tests/
│   ├── conftest.py               # local stand-in for the OpenAI API
│   └── test_app.py               # tests of the chat page (23)
├── docs/                         # screenshots
├── .streamlit/
│   └── secrets.toml.example      # copy to secrets.toml to store your key
├── .github/workflows/tests.yml   # runs the checks on every push
├── .devcontainer/                # GitHub Codespaces setup
├── requirements.txt              # needed to run the app
├── requirements-dev.txt          # needed to run the tests
└── README.md
```

---

## Getting started

**Requirements:** Python 3.11+ and an [OpenAI API key](https://platform.openai.com/api-keys) on an account with credit.

```bash
git clone https://github.com/mustafa007-1/EMOBOT.git
cd EMOBOT
python -m venv .venv
# Windows: .venv\Scripts\activate    macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run streamlit_app.py
```

Open http://localhost:8501, enter your key and start chatting.

**Try it:** send *"I failed my exam even though I studied for weeks"*, then *"what is 15% of 240?"*, and compare the tone.

---

## Settings

To avoid typing the key every time, copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill it in. Git ignores that file. Environment variables with the same names also work and take priority.

| Setting | Default | What it does |
|---|---|---|
| `OPENAI_API_KEY` | none | Uses this key and hides the key box |
| `OPENAI_MODEL` | `gpt-6-luna` | The OpenAI chat model to use. Change it if this one is ever retired |

> **Before putting the app online:** if you set `OPENAI_API_KEY` on a public deployment, every visitor chats on your account. Leave it unset so that visitors enter their own key, or restrict who can open the app.

---

## Testing

```bash
pip install -r requirements-dev.txt
pytest
ruff check .
```

| What is tested | Tests |
|---|---|
| Chat, history, clearing, blank messages | 4 |
| Keys and settings | 6 |
| Failed requests and **Try again** | 10 |
| Replies cut off midway | 3 |
| **Total** | **23** |

The tests use a local stand-in for the OpenAI API, so they need no key and cost nothing. They do not judge how good the real model's replies are.

---

## Limitations

- Mood is judged by the language model from text alone, and it can be wrong. Its accuracy has not been measured.
- EMOBOT is not a therapist or a crisis service.
- Conversations are sent to OpenAI to produce replies. The app itself does not save them.
- The whole conversation is sent with every message, so long chats cost more.

---

## Author

**Mustafa Waheed** · [@mustafa007-1](https://github.com/mustafa007-1)

**Related project:** [EMOBOT-AI](https://github.com/mustafa007-1/EMOBOT-AI) recognises emotion from the voice as well as the words.

---

## Acknowledgements

Built from Streamlit's chatbot template. Released under the [Apache License 2.0](LICENSE).

---

## References

1. Streamlit, [Build a basic LLM chat app](https://docs.streamlit.io/develop/tutorials/chat-and-llm-apps/build-conversational-apps)
2. OpenAI, [GPT-6 Luna model page](https://developers.openai.com/api/docs/models/gpt-6-luna/)
3. OpenAI, [Deprecations](https://developers.openai.com/api/docs/deprecations)
