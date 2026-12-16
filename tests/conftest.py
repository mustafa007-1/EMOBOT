"""Test setup: a local stand-in for the OpenAI API, so no key or network is needed.

The app talks to it through the real ``openai`` package over HTTP. The API key used
in a test picks how the server behaves, e.g. ``sk-quota`` answers "no credit left".
"""

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).parent.parent / "streamlit_app.py")
REPLY = ["Hello ", "from ", "EMOBOT."]

ERRORS = {
    "sk-bad": (401, "invalid_api_key"),
    "sk-quota": (429, "insufficient_quota"),
    "sk-busy": (429, "rate_limit_exceeded"),
    "sk-forbidden": (403, "forbidden"),
    "sk-rejected": (400, "context_length_exceeded"),
    "sk-down": (500, "server_error"),
}
RETIRED_MODELS = {"gpt-3.5-turbo"}


class FakeOpenAI(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *args):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.requests.append(body)
        key = self.headers["Authorization"].removeprefix("Bearer ")

        if key in ERRORS:
            return self.send_error_json(*ERRORS[key])
        if body["model"] in RETIRED_MODELS:
            return self.send_error_json(404, "model_not_found")

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Transfer-Encoding", "chunked")
        self.end_headers()
        self.send_event({"role": "assistant", "content": ""})
        if key != "sk-empty":
            for number, text in enumerate(REPLY):
                if number == 2 and key == "sk-drop":  # connection lost mid-reply
                    self.close_connection = True
                    return
                if number == 2 and key == "sk-cut":  # stream ends with no finish_reason
                    return self.send_chunk(b"")
                self.send_event({"content": text})
        self.send_event({}, finish_reason="length" if key == "sk-length" else "stop")
        self.send_chunk(b"data: [DONE]\n\n")
        self.send_chunk(b"")

    def send_error_json(self, status, code):
        data = json.dumps({"error": {"message": f"raw {code}", "code": code}}).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("x-should-retry", "false")  # keeps the tests fast
        self.end_headers()
        self.wfile.write(data)

    def send_event(self, delta, finish_reason=None):
        event = {
            "id": "chatcmpl-test",
            "object": "chat.completion.chunk",
            "created": 1,
            "model": "test",
            "choices": [{"index": 0, "delta": delta, "finish_reason": finish_reason}],
        }
        self.send_chunk(f"data: {json.dumps(event)}\n\n".encode())

    def send_chunk(self, data):
        self.wfile.write(f"{len(data):x}\r\n".encode() + data + b"\r\n")
        self.wfile.flush()


@pytest.fixture
def api(monkeypatch, tmp_path):
    """Start the fake API and point the app at it, away from any real settings."""
    server = ThreadingHTTPServer(("127.0.0.1", 0), FakeOpenAI)
    server.requests = []
    server.handle_error = lambda *args: None  # clients hanging up is expected
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_MODEL", raising=False)
    monkeypatch.setenv("OPENAI_BASE_URL", f"http://127.0.0.1:{server.server_port}/v1")
    yield server
    server.shutdown()
    server.server_close()


@pytest.fixture
def open_app(api):
    """Open the app, typing ``key`` into the key box when one is given."""

    def _open(key=None):
        app = AppTest.from_file(APP, default_timeout=30).run()
        if key is not None:
            app.text_input[0].set_value(key).run()
        return app

    return _open
