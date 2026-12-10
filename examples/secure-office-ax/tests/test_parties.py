from secure_office_ax.audit import AuditLog
from secure_office_ax.generalize import TransformLevel, generalize_text
from secure_office_ax.legal_ax import review_contract
from secure_office_ax.pii import PiiVault, extract_contract_parties

TEXT = (
    "주식회사 가나다(이하 \"갑\"이라 한다)와 홍길동 (이하 '을'이라 함)은 계약한다.\n"
    'ABC Corp. ("회사")는 위 계약에 동의한다. 제1조 (목적) 갑은 을에게 용역을 의뢰한다.'
)


def test_extract_three_formats():
    names = extract_contract_parties(TEXT)
    assert names == ["주식회사 가나다", "홍길동", "ABC Corp."]


def test_other_party_forms():
    t = '(주)다라마(이하 "을"이라 한다) 한국전력공사(이하 “한전”이라 한다)'
    assert extract_contract_parties(t) == ["(주)다라마", "한국전력공사"]
    assert extract_contract_parties("제1조 (목적) 갑은 을에게") == []


def test_add_terms_longest_first_and_roundtrip():
    v = PiiVault()
    v.add_terms(["주식회사 가나", "주식회사 가나다"])
    masked = v.mask("주식회사 가나다와 주식회사 가나")
    assert "가나" not in masked
    assert masked.count("⟦NAME_") == 2
    assert v.unmask(masked) == "주식회사 가나다와 주식회사 가나"


def test_masked_contract_has_no_party_names():
    v = PiiVault()
    v.add_terms(extract_contract_parties(TEXT))
    masked = v.mask(TEXT)
    for name in ("가나다", "홍길동", "ABC Corp."):
        assert name not in masked
    assert v.unmask(masked) == TEXT


class Stub:
    model = "stub"

    def __init__(self):
        self.calls = []

    def chat(self, *a, **k):
        raise NotImplementedError

    def json_chat(self, system, user, temperature=0.0):
        self.calls.append(user)
        return {"found": False, "quote": "", "risk": "low", "comment": ""}


def test_review_contract_masks_parties(tmp_path):
    stub = Stub()
    review_contract(TEXT, ["손해배상"], stub, PiiVault(), AuditLog(tmp_path / "a.jsonl"))
    assert stub.calls
    for name in ("가나다", "홍길동", "ABC Corp."):
        assert name not in stub.calls[0]


def test_generalize_amount_date_hints_and_exact_restore():
    v = PiiVault()
    text = "대금 1,500,000원과 3억 원, 2천만원. 계약일 2026-03-01, 종료 2026년 4월 1일. 번호 12345678."
    out, counts = generalize_text(text, v, TransformLevel.GENERALIZE)
    assert "≈백만원대" in out
    assert "≈억원대" in out
    assert "≈천만원대" in out
    assert "=기준일+0일" in out
    assert "=기준일+31일" in out
    for original in ("1,500,000", "2026-03-01", "12345678", "3억"):
        assert original not in out
    assert counts["AMT"] == 3
    assert v.unmask(out) == text
    # 모델이 힌트를 떼어도 복원된다
    assert v.unmask(out.replace("≈백만원대", "")).startswith("대금 1,500,000원")


def test_abstract_covers_address_case_quotes_domain():
    v = PiiVault()
    text = (
        '서울특별시 강남구 테헤란로 123 에서 2019다12345 사건. "은하수 프로젝트"와 「민법」, '
        '"갑" 담당 @corp.co.kr 계정.'
    )
    out, _ = generalize_text(text, v, TransformLevel.ABSTRACT)
    for original in ("테헤란로", "2019다12345", "은하수", "corp.co.kr"):
        assert original not in out
    assert "「민법」" in out
    assert '"갑"' in out
    assert v.unmask(out) == text
