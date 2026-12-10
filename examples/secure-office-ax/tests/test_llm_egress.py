import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from secure_office_ax.llm import EgressBlocked, LocalLLM, RuleBasedLLM, parse_json_object


@pytest.fixture
def no_network(monkeypatch):
    def boom(*a, **k):
        raise AssertionError("소켓/DNS가 열렸다")

    for name in ("socket", "create_connection", "getaddrinfo"):
        monkeypatch.setattr(socket, name, boom)


@pytest.mark.parametrize(
    "url",
    [
        "https://api.openai.com",
        "http://localhost@evil.com:11434",
        "http://127.0.0.1.evil.com",
        "ftp://localhost",
        "http://10.0.0.5:8000",
    ],
)
def test_blocked_before_any_socket(no_network, url):
    with pytest.raises(EgressBlocked):
        LocalLLM(url, "m")


def test_local_hosts_allowed_without_network(no_network):
    for url in ("http://127.0.0.1:11434", "http://localhost:11434", "http://[::1]:11434"):
        LocalLLM(url, "m")


def test_env_extends_allowed_hosts(monkeypatch, no_network):
    with pytest.raises(EgressBlocked):
        LocalLLM("http://gpu.corp.local:8000", "m")
    monkeypatch.setenv("SOA_ALLOWED_HOSTS", "gpu.corp.local, other.local")
    assert LocalLLM("http://gpu.corp.local:8000", "m").model == "m"


def test_chat_roundtrip_against_local_server():
    seen = {}

    class H(BaseHTTPRequestHandler):
        def do_POST(self):
            seen["path"] = self.path
            seen["body"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            out = json.dumps({"choices": [{"message": {"content": "<think>x</think>안녕"}}]}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *a):
            pass

    srv = HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        llm = LocalLLM(f"http://127.0.0.1:{srv.server_port}", "m")
        assert llm.chat("sys", "usr") == "안녕"
    finally:
        srv.shutdown()
    assert seen["path"] == "/v1/chat/completions"
    assert seen["body"]["messages"][1]["content"] == "usr"


def test_json_chat_retries_once():
    replies = iter(["설명입니다", '```json\n{"a": 1}\n```'])

    class Fake(LocalLLM):
        def chat(self, system, user, temperature=0.0):
            return next(replies)

    assert Fake("http://127.0.0.1:1", "m").json_chat("s", "u") == {"a": 1}


def test_json_chat_gives_up_after_retry():
    class Fake(LocalLLM):
        def chat(self, system, user, temperature=0.0):
            return "계속 JSON 아님"

    with pytest.raises(ValueError):
        Fake("http://127.0.0.1:1", "m").json_chat("s", "u")


def test_parse_json_object_and_rule_model():
    assert parse_json_object('앞말 {"x": [1]} 뒷말') == {"x": [1]}
    m = RuleBasedLLM()
    assert m.chat("s", "택배가 안 와요") == "분류: 배송"
    assert m.chat("s", "그냥 인사") == "분류: 기타"
