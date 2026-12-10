import json
from pathlib import Path

from secure_office_ax.cli import main

SAMPLES = Path(__file__).parent.parent / "samples"
CONTRACT = """용역계약서
주식회사 가나다테크(이하 "갑"이라 한다)와 홍길동(이하 '을'이라 함)은 다음과 같이 계약한다.
제1조 (대금) 갑은 2026년 3월 1일까지 금 150,000,000원을 을의 계좌 110-234-567890 로 지급한다.
제2조 (연락) 담당자 박서준(010-9876-5432, legal@ganada.co.kr)에게 통지한다.
제3조 (손해배상) 을의 귀책사유로 갑에게 손해가 발생한 경우 을은 그 손해를 전부 배상한다.
제4조 (관할) 서울특별시 강남구 테헤란로 123 소재 본점 관할 법원으로 한다.
"""


def test_secret_contract_sends_no_identifying_values(tmp_path, capsys):
    contract = tmp_path / "c.txt"
    contract.write_text(CONTRACT, encoding="utf-8")
    terms = tmp_path / "terms.txt"
    terms.write_text("박서준\n# 주석\n", encoding="utf-8")
    sent = tmp_path / "sent.txt"
    code = main(
        [
            "frontier-legal",
            str(contract),
            "--checklist",
            str(SAMPLES / "checklist.txt"),
            "--routes",
            str(SAMPLES / "frontier_routes.example.json"),
            "--route",
            "claude-global",
            "--class",
            "secret",
            "--dry-run",
            "--terms",
            str(terms),
            "--dump-sent",
            str(sent),
            "--vault",
            str(tmp_path / "v.json"),
            "--audit",
            str(tmp_path / "a.jsonl"),
        ]
    )
    assert code == 0
    body = sent.read_text(encoding="utf-8")
    assert "=== USER ===" in body
    for raw in [
        "가나다테크",
        "홍길동",
        "박서준",
        "150,000,000",
        "2026년 3월 1일",
        "110-234-567890",
        "010-9876-5432",
        "legal@ganada.co.kr",
        "ganada.co.kr",
        "테헤란로 123",
    ]:
        assert raw not in body, raw
    out = json.loads(capsys.readouterr().out)
    assert out["results"]


def test_terms_do_not_change_local_commands(tmp_path):
    # --terms/--dump-sent는 프런티어 명령에만 있다
    code = main(
        [
            "legal",
            str(SAMPLES / "contract_sample.txt"),
            "--checklist",
            str(SAMPLES / "checklist.txt"),
            "--dry-run",
            "--vault",
            str(tmp_path / "v.json"),
            "--audit",
            str(tmp_path / "a.jsonl"),
        ]
    )
    assert code == 0
