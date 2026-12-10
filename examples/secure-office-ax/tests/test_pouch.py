import json
import socket
from pathlib import Path

import pytest
from openpyxl import Workbook, load_workbook

from secure_office_ax.cli import main
from secure_office_ax.pouch import FORMAT, PouchError, answer_request, request_key

SAMPLES = Path(__file__).parent.parent / "samples"
ROUTES = str(SAMPLES / "frontier_routes.example.json")
CONTRACT = """용역계약서
주식회사 가나다테크(이하 "갑"이라 한다)와 주식회사 라마바(이하 "을"이라 한다)는 다음과 같이 계약한다.
제1조 (대금) 갑은 2026년 3월 1일까지 금 150,000,000원을 을의 계좌 110-234-567890 로 지급한다.
제3조 (손해배상) 을의 귀책사유로 갑에게 손해가 발생한 경우 을은 그 손해를 전부 배상한다.
"""
RAW_VALUES = ["가나다테크", "라마바", "150,000,000", "110-234-567890", "2026년 3월 1일"]
CODE = """def transform(rows):
    out = {}
    for r in rows:
        out[r["지점"]] = out.get(r["지점"], 0) + int(r["잔액"])
    return [{"지점": k, "합계": v} for k, v in sorted(out.items())]
"""


def _legal(tmp_path, *extra):
    return main(
        [
            "frontier-legal",
            str(tmp_path / "c.txt"),
            "--checklist",
            str(SAMPLES / "checklist.txt"),
            "--routes",
            ROUTES,
            "--route",
            "claude-global",
            "--class",
            "secret",
            "--vault",
            str(tmp_path / "v.json"),
            "--audit",
            str(tmp_path / "a.jsonl"),
            "--pouch",
            str(tmp_path / "pouch"),
            *extra,
        ]
    )


def _legal_reply(tmp_path):
    req = next((tmp_path / "pouch" / "outbox").glob("req_*.json"))

    def frontier(system, user):
        line = next(ln for ln in user.splitlines() if ln.startswith("제3조"))
        return json.dumps({"found": True, "quote": line, "risk": "high", "comment": "배상 범위 무제한"})

    reply = answer_request(req, frontier, "fake-frontier")
    path = tmp_path / "reply.json"
    path.write_text(json.dumps(reply, ensure_ascii=False), encoding="utf-8")
    return req, path


def test_legal_round_trip_ships_no_raw_values_and_restores_inside(tmp_path, capsys):
    (tmp_path / "c.txt").write_text(CONTRACT, encoding="utf-8")
    assert _legal(tmp_path) == 0
    req, reply = _legal_reply(tmp_path)
    shipped = req.read_text(encoding="utf-8") + req.with_suffix(".review.txt").read_text(encoding="utf-8")
    assert not [v for v in RAW_VALUES if v in shipped]
    assert "vault" not in json.loads(req.read_text(encoding="utf-8"))
    capsys.readouterr()
    assert _legal(tmp_path, "--pouch-reply", str(reply)) == 0
    results = json.loads(capsys.readouterr().out)["results"]
    assert results and all(r["grounded"] and r["risk"] == "high" for r in results)
    assert "을의 귀책사유" in results[0]["quote"]


def test_reply_cannot_be_reused(tmp_path):
    (tmp_path / "c.txt").write_text(CONTRACT, encoding="utf-8")
    _legal(tmp_path)
    _, reply = _legal_reply(tmp_path)
    assert _legal(tmp_path, "--pouch-reply", str(reply)) == 0
    assert _legal(tmp_path, "--pouch-reply", str(reply)) == 4


def test_tampered_or_foreign_reply_is_rejected(tmp_path):
    (tmp_path / "c.txt").write_text(CONTRACT, encoding="utf-8")
    _legal(tmp_path)
    _, reply = _legal_reply(tmp_path)
    data = json.loads(reply.read_text(encoding="utf-8"))
    bad = dict(data, request_sha256="0" * 64)
    (tmp_path / "bad.json").write_text(json.dumps(bad), encoding="utf-8")
    assert _legal(tmp_path, "--pouch-reply", str(tmp_path / "bad.json")) == 4
    foreign = dict(data, request_id="f" * 32)
    (tmp_path / "foreign.json").write_text(json.dumps(foreign), encoding="utf-8")
    assert _legal(tmp_path, "--pouch-reply", str(tmp_path / "foreign.json")) == 4


def test_changed_input_after_export_does_not_use_reply(tmp_path):
    (tmp_path / "c.txt").write_text(CONTRACT, encoding="utf-8")
    _legal(tmp_path)
    _, reply = _legal_reply(tmp_path)
    (tmp_path / "c.txt").write_text(CONTRACT.replace("전부", "일부"), encoding="utf-8")
    assert _legal(tmp_path, "--pouch-reply", str(reply)) == 4


def test_answer_side_refuses_raw_pii(tmp_path):
    user = "주민등록번호 900101-1234568 검토"
    system = "s"
    pkg = {
        "format": FORMAT,
        "request_id": "x" * 32,
        "expect": "json",
        "meta": {"level": "MASK"},
        "requests": [{"key": request_key(system, user), "system": system, "user": user}],
    }
    path = tmp_path / "req.json"
    path.write_text(json.dumps(pkg, ensure_ascii=False), encoding="utf-8")
    called = []
    with pytest.raises(PouchError):
        answer_request(
            path, lambda s, u: called.append(1) or "{}", "m", lambda t: ["RRN"] if "900101" in t else []
        )
    assert not called


def _ledger_book(path, rows):
    wb = Workbook()
    ws = wb.active
    ws.title = "원장"
    ws.append(["고객명", "지점", "잔액"])
    for r in rows:
        ws.append(list(r))
    wb.save(path)


def _excel(tmp_path, *extra):
    return main(
        [
            "frontier-excel",
            str(tmp_path / "in.xlsx"),
            str(tmp_path / "out" / "r.xlsx"),
            "--sheet",
            "원장",
            "--instruction",
            "지점별 잔액 합계",
            "--routes",
            ROUTES,
            "--route",
            "claude-global",
            "--class",
            "secret",
            "--vault",
            str(tmp_path / "v.json"),
            "--audit",
            str(tmp_path / "a.jsonl"),
            "--pouch",
            str(tmp_path / "pouch"),
            *extra,
        ]
    )


def test_excel_round_trip_and_offline_recipe(tmp_path):
    _ledger_book(
        tmp_path / "in.xlsx", [("김철수", "강남", 100), ("이영희", "부산", 50), ("박민수", "강남", 30)]
    )
    assert _excel(tmp_path) == 0
    req = next((tmp_path / "pouch" / "outbox").glob("req_*.json"))
    shipped = req.read_text(encoding="utf-8")
    assert not [v for v in ["김철수", "이영희", "박민수", "강남", "부산"] if v in shipped]
    reply = answer_request(req, lambda s, u: f"```python\n{CODE}```", "fake-frontier")
    (tmp_path / "reply.json").write_text(json.dumps(reply, ensure_ascii=False), encoding="utf-8")
    assert _excel(tmp_path, "--pouch-reply", str(tmp_path / "reply.json")) == 0
    rows = list(load_workbook(tmp_path / "out" / "r.xlsx")["AI_변환결과"].iter_rows(values_only=True))
    assert rows == [("지점", "합계"), ("강남", 130), ("부산", 50)]

    recipe = tmp_path / "out" / "r.recipe.json"
    assert "김철수" not in recipe.read_text(encoding="utf-8")
    _ledger_book(tmp_path / "next.xlsx", [("최가람", "대구", 7), ("정나래", "대구", 3)])
    args = [
        "recipe-run",
        str(recipe),
        str(tmp_path / "next.xlsx"),
        str(tmp_path / "n.xlsx"),
        "--sheet",
        "원장",
    ]
    assert main([*args, "--audit", str(tmp_path / "a2.jsonl")]) == 0
    rows = list(load_workbook(tmp_path / "n.xlsx")["AI_변환결과"].iter_rows(values_only=True))
    assert rows == [("지점", "합계"), ("대구", 10)]
    assert main([*args, "--expect-sha", "deadbeef", "--audit", str(tmp_path / "a3.jsonl")]) == 4


def test_recipe_rejects_tampering_and_other_columns(tmp_path):
    _ledger_book(tmp_path / "in.xlsx", [("김철수", "강남", 100)])
    _excel(tmp_path)
    req = next((tmp_path / "pouch" / "outbox").glob("req_*.json"))
    reply = answer_request(req, lambda s, u: CODE, "fake-frontier")
    (tmp_path / "reply.json").write_text(json.dumps(reply, ensure_ascii=False), encoding="utf-8")
    _excel(tmp_path, "--pouch-reply", str(tmp_path / "reply.json"))
    recipe = tmp_path / "out" / "r.recipe.json"

    data = json.loads(recipe.read_text(encoding="utf-8"))
    data["code"] = data["code"].replace("int(", "float(")
    (tmp_path / "evil.json").write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    common = [
        str(tmp_path / "in.xlsx"),
        str(tmp_path / "x.xlsx"),
        "--sheet",
        "원장",
        "--audit",
        str(tmp_path / "b"),
    ]
    assert main(["recipe-run", str(tmp_path / "evil.json"), *common]) == 4

    wb = Workbook()
    wb.active.title = "원장"
    wb.active.append(["이름", "금액"])
    wb.active.append(["가", 1])
    wb.save(tmp_path / "other.xlsx")
    other = [
        str(tmp_path / "other.xlsx"),
        str(tmp_path / "y.xlsx"),
        "--sheet",
        "원장",
        "--audit",
        str(tmp_path / "c"),
    ]
    assert main(["recipe-run", str(recipe), *other]) == 4


def test_inside_steps_open_no_network_connection(tmp_path, monkeypatch):
    def no_network(*a, **k):
        raise AssertionError("폐쇄망 단계에서 네트워크 연결 시도")

    (tmp_path / "c.txt").write_text(CONTRACT, encoding="utf-8")
    monkeypatch.setattr(socket.socket, "connect", no_network)
    monkeypatch.setattr(socket, "create_connection", no_network)
    assert _legal(tmp_path) == 0
    _, reply = _legal_reply(tmp_path)
    assert _legal(tmp_path, "--pouch-reply", str(reply)) == 0
