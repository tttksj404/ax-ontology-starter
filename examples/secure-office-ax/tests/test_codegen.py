import hashlib
import json

import pytest
from openpyxl import Workbook, load_workbook

from secure_office_ax.audit import AuditLog
from secure_office_ax.codegen import (
    LeakDetected,
    TransformError,
    UnsafeCode,
    apply_codegen_to_workbook,
    describe_sheet,
    request_transform_code,
    run_transform,
    synthetic_rows,
    validate_code,
)
from secure_office_ax.frontier import DataClass, FrontierChat, FrontierGateway, FrontierRoute, TransformLevel
from secure_office_ax.pii import PiiVault

REAL = ["홍길동고객님", "010-1234-5678", "배송이 많이 늦어지고 있습니다"]


@pytest.fixture
def book(tmp_path):
    wb = Workbook()
    ws = wb.active
    ws.title = "문의"
    ws.append(["이름", "연락처", "내용", "금액"])
    ws.append([REAL[0], REAL[1], REAL[2], 15000])
    ws.append(["김영희고객님", "02-345-6789", "환불 요청드립니다 빠르게", 7000])
    ws.append(["박민수고객님", None, "로그인 오류가 계속 발생", 12000])
    p = tmp_path / "in.xlsx"
    wb.save(p)
    return p


CODE = """```python
def transform(rows):
    return [dict(r, 길이=len(r["내용"] or "")) for r in rows]
```"""


class FakeModel:
    model = "fake"

    def __init__(self, reply=CODE):
        self.reply, self.prompts = reply, []

    def chat(self, system, user, temperature=0.0):
        self.prompts.append(system + "\n" + user)
        return self.reply

    def json_chat(self, *a, **k):
        raise NotImplementedError


def test_describe_sheet_has_no_real_values(book):
    schema = describe_sheet(book, "문의")
    text = repr(schema)
    for v in [*REAL, "김영희고객님", "02-345-6789"]:
        assert v not in text
    cols = {c.name: c for c in schema.columns}
    assert cols["금액"].inferred_type == "int"
    assert cols["연락처"].example_shape == "999-9999-9999"
    assert cols["이름"].example_shape == "가가가가가가"
    assert cols["연락처"].null_ratio == pytest.approx(0.333, abs=0.001)
    assert schema.rows == 3


def test_synthetic_rows_deterministic(book):
    schema = describe_sheet(book, "문의")
    assert synthetic_rows(schema, 3, seed=1) == synthetic_rows(schema, 3, seed=1)
    assert synthetic_rows(schema, 3, seed=1) != synthetic_rows(schema, 3, seed=2)
    assert len(synthetic_rows(schema, 5)) == 5


@pytest.mark.parametrize(
    "code",
    [
        "import os\ndef transform(rows):\n    return rows",
        "def transform(rows):\n    open('x')\n    return rows",
        "def transform(rows):\n    return rows[0].__class__",
        "def transform(rows):\n    return eval('1')",
        "x = 1",
        "def transform(rows):\n    global g\n    return rows",
        "from subprocess import run\ndef transform(rows):\n    return rows",
    ],
)
def test_validate_rejects(code):
    with pytest.raises(UnsafeCode):
        validate_code(code)


def test_run_transform_ok_and_timeout():
    code = "import math\ndef transform(rows):\n    return [dict(r, s=math.sqrt(r['n'])) for r in rows]"
    assert run_transform(code, [{"n": 4}]) == [{"n": 4, "s": 2.0}]
    with pytest.raises(TransformError):
        run_transform("def transform(rows):\n    while True:\n        pass", [{"n": 1}], timeout=2)
    with pytest.raises(TransformError):
        run_transform("def transform(rows):\n    return 1", [])


def test_request_extracts_fenced_code(book):
    schema = describe_sheet(book, "문의")
    assert request_transform_code(schema, "길이", FakeModel()).startswith("def transform")


def test_apply_end_to_end_prompt_has_no_real_values(book, tmp_path):
    before = hashlib.sha256(book.read_bytes()).hexdigest()
    model = FakeModel()
    out = tmp_path / "out" / "o.xlsx"
    rep = apply_codegen_to_workbook(
        book, out, "문의", "내용 길이 추가", model, AuditLog(tmp_path / "a.jsonl")
    )
    assert rep.rows_in == rep.rows_out == 3
    assert rep.prompt_contained_real_values is False
    assert hashlib.sha256(book.read_bytes()).hexdigest() == before
    for v in [*REAL, "김영희고객님"]:
        assert all(v not in p for p in model.prompts)
    ws = load_workbook(out)["AI_변환결과"]
    assert [c.value for c in ws[1]] == ["이름", "연락처", "내용", "금액", "길이"]
    assert ws.cell(2, 1).value == REAL[0]
    assert out.with_suffix(".transform.py").read_text().startswith("def transform")
    assert len(rep.code_sha256) == 64


def test_leak_detected_before_sending(book, tmp_path):
    model = FakeModel()
    with pytest.raises(LeakDetected):
        apply_codegen_to_workbook(
            book, tmp_path / "o.xlsx", "문의", f"{REAL[0]} 만 남겨라", model, AuditLog(tmp_path / "a.jsonl")
        )
    assert model.prompts == []


def test_unsafe_model_code_is_rejected(book, tmp_path):
    with pytest.raises(UnsafeCode):
        apply_codegen_to_workbook(
            book,
            tmp_path / "o.xlsx",
            "문의",
            "x",
            FakeModel("import os\ndef transform(r):\n    return r"),
            AuditLog(tmp_path / "a.jsonl"),
        )
    assert not (tmp_path / "o.xlsx").exists()


def test_secret_workbook_goes_schema_only_through_gateway(book, tmp_path):
    sent = []

    def transport(system, user):
        sent.append(system + user)
        return CODE

    route = FrontierRoute("r", "https://a.example.com/v1", "m", "K")
    audit = AuditLog(tmp_path / "a.jsonl")
    gw = FrontierGateway(route, PiiVault(), audit, transport=transport)
    chat = FrontierChat(gw, DataClass.SECRET, TransformLevel.SCHEMA_ONLY)
    rep = apply_codegen_to_workbook(book, tmp_path / "o.xlsx", "문의", "내용 길이 추가", chat, audit)
    assert rep.rows_out == 3
    assert gw.last_level == TransformLevel.SCHEMA_ONLY
    for v in [*REAL, "김영희고객님", "02-345-6789"]:
        assert all(v not in s for s in sent)
    assert json.loads((tmp_path / "a.jsonl").read_text().splitlines()[0])["meta"]["level"] == "SCHEMA_ONLY"


def test_schema_only_keeps_format_patterns_readable(book, tmp_path):
    sent = []

    def transport(system, user):
        sent.append(user)
        return CODE

    route = FrontierRoute("r", "https://a.example.com/v1", "m", "K")
    audit = AuditLog(tmp_path / "a.jsonl")
    gw = FrontierGateway(route, PiiVault(), audit, transport=transport)
    chat = FrontierChat(gw, DataClass.SECRET, TransformLevel.SCHEMA_ONLY)
    apply_codegen_to_workbook(book, tmp_path / "o.xlsx", "문의", "x", chat, audit)
    assert sent and "⟦" not in sent[0]  # 형식 패턴과 가짜 행은 토큰으로 가리지 않는다
