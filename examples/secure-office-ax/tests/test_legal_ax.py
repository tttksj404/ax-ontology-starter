from helpers import make_rrn

from secure_office_ax.audit import AuditLog
from secure_office_ax.legal_ax import extract_citations, review_contract, verify_citations
from secure_office_ax.llm import RuleBasedLLM
from secure_office_ax.pii import PiiVault

CONTRACT = f"""용역계약서
제1조 (목적) 갑은 을에게 개발 용역을 의뢰한다. 담당자 주민번호 {make_rrn()}
제5조 (손해배상) 을은 갑에게 발생한 손해를 전부 배상한다.
제8조 (비밀유지) 양 당사자는 업무상 알게 된 비밀을 제3자에게 누설하지 아니한다.
"""


class Stub:
    model = "stub"

    def __init__(self, data):
        self.data, self.calls = data, []

    def chat(self, *a, **k):
        raise NotImplementedError

    def json_chat(self, system, user, temperature=0.0):
        self.calls.append(user)
        return self.data


def test_review_grounded_with_rule_model(tmp_path):
    res = review_contract(
        CONTRACT, ["손해배상", "비밀유지", "위약벌"], RuleBasedLLM(), PiiVault(), AuditLog(tmp_path / "a")
    )
    by = {r.item: r for r in res}
    assert by["손해배상"].found and by["손해배상"].grounded and by["손해배상"].risk == "high"
    assert by["비밀유지"].grounded and "제8조" in by["비밀유지"].quote
    assert not by["위약벌"].found and by["위약벌"].grounded


def test_fabricated_quote_is_ungrounded(tmp_path):
    stub = Stub({"found": True, "quote": "을은 손해액의 10배를 배상한다", "risk": "high", "comment": "c"})
    (r,) = review_contract(CONTRACT, ["손해배상"], stub, PiiVault(), AuditLog(tmp_path / "a"))
    assert r.found and not r.grounded and r.risk == "unverified"


def test_whitespace_normalized_quote_is_grounded(tmp_path):
    stub = Stub({"found": True, "quote": "제5조  (손해배상)\n을은 갑에게", "risk": "low", "comment": ""})
    (r,) = review_contract(CONTRACT, ["손해배상"], stub, PiiVault(), AuditLog(tmp_path / "a"))
    assert r.grounded and r.risk == "low"


def test_masked_contract_sent_and_quote_unmasked(tmp_path):
    stub = Stub({"found": True, "quote": "담당자 주민번호 ⟦RRN_1⟧", "risk": "medium", "comment": ""})
    audit = AuditLog(tmp_path / "a")
    (r,) = review_contract(CONTRACT, ["개인정보"], stub, PiiVault(), audit)
    assert make_rrn() not in stub.calls[0] and "⟦RRN_1⟧" in stub.calls[0]
    assert make_rrn() in r.quote and r.grounded
    assert make_rrn() not in audit.path.read_text(encoding="utf-8") and audit.verify()


def test_model_format_error_is_unverified(tmp_path):
    class Bad(Stub):
        def json_chat(self, *a, **k):
            raise ValueError("x")

    (r,) = review_contract(CONTRACT, ["손해배상"], Bad({}), PiiVault(), AuditLog(tmp_path / "a"))
    assert not r.grounded and r.risk == "unverified"


def test_extract_citations():
    text = (
        "민법 제750조와 「개인정보 보호법」 제15조제1항, 제3조의2를 본다. "
        "대법원 2018. 10. 30. 선고 2014다61654 판결, 2019다12345, 2020도1234, 2021두56789."
    )
    got = extract_citations(text)
    for c in (
        "민법 제750조",
        "「개인정보 보호법」 제15조제1항",
        "제3조의2",
        "2019다12345",
        "2020도1234",
        "2021두56789",
    ):
        assert c in got, c
    assert "대법원 2018. 10. 30. 선고 2014다61654 판결" in got
    assert "2014다61654" not in got


def test_verify_citations():
    corpus = ["민법\n제750조(불법행위의 내용) 고의 또는 과실로...", "대법원 2014다61654 판결 전문"]
    ans = "민법 제750조, 민법 제75조, 형법 제750조, 대법원 2018. 10. 30. 선고 2014다61654 판결, 2019다99999"
    r = verify_citations(ans, corpus)
    assert r["민법 제750조"] is True
    assert r["민법 제75조"] is False
    assert r["형법 제750조"] is False
    assert r["대법원 2018. 10. 30. 선고 2014다61654 판결"] is True
    assert r["2019다99999"] is False
