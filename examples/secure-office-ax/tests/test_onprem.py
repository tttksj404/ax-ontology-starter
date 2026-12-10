"""온프레미스 로컬 모델 경로: 데이터가 PC 밖으로 나가지 않고, 비로컬 호스트는 차단된다."""

import json
import socket
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import ClassVar

import pytest
from openpyxl import Workbook, load_workbook

from secure_office_ax.cli import main

# 지점별 잔액 합계를 내는 변환 코드(실제 값이 아니라 스키마만 보고 만든 것처럼).
CODE = """```python
def transform(rows):
    out = {}
    for r in rows:
        out[r["지점"]] = out.get(r["지점"], 0) + int(r["잔액"])
    return [{"지점": k, "합계": v} for k, v in sorted(out.items())]
```"""


class _Handler(BaseHTTPRequestHandler):
    hits: ClassVar[list[dict]] = []

    def log_message(self, *a):  # 테스트 출력 조용히
        pass

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        body = json.loads(self.rfile.read(length) or b"{}")
        type(self).hits.append(body)
        system = next((m["content"] for m in body["messages"] if m["role"] == "system"), "")
        content = CODE if "코드 생성기" in system else "5"
        payload = json.dumps({"choices": [{"message": {"content": content}}]}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)


@pytest.fixture
def local_server():
    _Handler.hits = []
    srv = HTTPServer(("127.0.0.1", 0), _Handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}", _Handler
    srv.shutdown()


def _ledger_book(path, rows):
    wb = Workbook()
    ws = wb.active
    ws.title = "원장"
    ws.append(["이름", "지점", "잔액"])
    for name, branch, bal in rows:
        ws.append([name, branch, bal])
    wb.save(path)


def test_model_check_is_local_and_offline(local_server, capsys):
    base, _ = local_server
    assert main(["model-check", "--base-url", base, "--model", "qwen-test"]) == 0
    out = capsys.readouterr().out
    assert "로컬 모델 응답 OK" in out
    assert "qwen-test" in out
    assert "망연계" in out  # 외부 전송 없음을 명시


def test_model_check_rejects_nonlocal_host(capsys):
    # 서버를 띄우지 않아도 호스트 허용목록에서 먼저 차단된다(소켓을 열기 전).
    rc = main(["model-check", "--base-url", "http://api.openai.com", "--model", "x"])
    assert rc == 3
    assert "차단" in capsys.readouterr().err


def test_excel_codegen_onprem_and_recipe(local_server, tmp_path):
    base, handler = local_server
    _ledger_book(
        tmp_path / "in.xlsx", [("김철수", "강남", 100), ("이영희", "부산", 50), ("박민수", "강남", 30)]
    )
    rc = main(
        [
            "excel",
            str(tmp_path / "in.xlsx"),
            str(tmp_path / "out.xlsx"),
            "--sheet",
            "원장",
            "--mode",
            "codegen",
            "--instruction",
            "지점별 잔액 합계",
            "--base-url",
            base,
            "--model",
            "qwen-test",
            "--audit",
            str(tmp_path / "a.jsonl"),
        ]
    )
    assert rc == 0
    rows = list(load_workbook(tmp_path / "out.xlsx")["AI_변환결과"].iter_rows(values_only=True))
    assert rows == [("지점", "합계"), ("강남", 130), ("부산", 50)]

    # 로컬 모델에 보낸 프롬프트에 실제 이름·지점이 들어가지 않았다(스키마만).
    sent = json.dumps(handler.hits, ensure_ascii=False)
    assert not [v for v in ["김철수", "이영희", "박민수"] if v in sent]

    # 레시피에도 실제 값이 없고, 다음 달 데이터를 모델 호출 없이 오프라인 재실행한다.
    recipe = tmp_path / "out.recipe.json"
    assert "김철수" not in recipe.read_text(encoding="utf-8")
    _ledger_book(tmp_path / "next.xlsx", [("최가람", "대구", 7), ("정나래", "대구", 3)])
    rc = main(
        [
            "recipe-run",
            str(recipe),
            str(tmp_path / "next.xlsx"),
            str(tmp_path / "n.xlsx"),
            "--sheet",
            "원장",
            "--audit",
            str(tmp_path / "a2.jsonl"),
        ]
    )
    assert rc == 0
    rows = list(load_workbook(tmp_path / "n.xlsx")["AI_변환결과"].iter_rows(values_only=True))
    assert rows == [("지점", "합계"), ("대구", 10)]


def test_codegen_dry_run_opens_no_network(tmp_path, monkeypatch):
    def no_network(*a, **k):
        raise AssertionError("온프레미스 dry-run에서 네트워크 연결 시도")

    monkeypatch.setattr(socket.socket, "connect", no_network)
    monkeypatch.setattr(socket, "create_connection", no_network)
    _ledger_book(tmp_path / "in.xlsx", [("김철수", "강남", 100)])
    rc = main(
        [
            "excel",
            str(tmp_path / "in.xlsx"),
            str(tmp_path / "out.xlsx"),
            "--sheet",
            "원장",
            "--mode",
            "codegen",
            "--dry-run",
            "--instruction",
            "비고 길이 추가",
            "--audit",
            str(tmp_path / "a.jsonl"),
        ]
    )
    assert rc == 0
    assert (tmp_path / "out.xlsx").exists()


def test_rows_mode_requires_cols(tmp_path, capsys):
    _ledger_book(tmp_path / "in.xlsx", [("김철수", "강남", 100)])
    rc = main(
        [
            "excel",
            str(tmp_path / "in.xlsx"),
            str(tmp_path / "out.xlsx"),
            "--sheet",
            "원장",
            "--instruction",
            "요약",
            "--dry-run",
            "--audit",
            str(tmp_path / "a.jsonl"),
        ]
    )
    assert rc == 1
    assert "--cols" in capsys.readouterr().err
