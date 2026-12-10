import pytest

from secure_office_ax.audit import AuditLog


def test_chain_verifies_and_persists(tmp_path):
    p = tmp_path / "a.jsonl"
    AuditLog(p).record("t", "a", "in1", "out1", model="m", meta={"n": 1})
    log = AuditLog(p)  # 새 인스턴스가 체인을 이어받는다
    log.record("t", "b", "in2", "out2")
    assert log.verify()
    assert len(p.read_text().splitlines()) == 2


def test_tamper_detected(tmp_path):
    p = tmp_path / "a.jsonl"
    log = AuditLog(p)
    for i in range(3):
        log.record("t", "a", f"in{i}", f"out{i}")
    lines = p.read_text().splitlines()
    p.write_text("\n".join([lines[0], lines[1].replace('"actor": "t"', '"actor": "x"'), lines[2]]) + "\n")
    assert not log.verify()


def test_deleted_middle_line_detected(tmp_path):
    p = tmp_path / "a.jsonl"
    log = AuditLog(p)
    for i in range(3):
        log.record("t", "a", f"in{i}", "o")
    lines = p.read_text().splitlines()
    p.write_text(lines[0] + "\n" + lines[2] + "\n")
    assert not log.verify()


def test_never_stores_raw_content(tmp_path):
    p = tmp_path / "a.jsonl"
    AuditLog(p).record("t", "a", "비밀 원문 010-1234-5678", "응답 원문", meta={"pii": {"PHONE": 1}})
    raw = p.read_text()
    assert "010-1234-5678" not in raw and "비밀" not in raw and "응답 원문" not in raw


def test_long_meta_string_rejected(tmp_path):
    with pytest.raises(ValueError):
        AuditLog(tmp_path / "a.jsonl").record("t", "a", "i", "o", meta={"leak": "x" * 200})
