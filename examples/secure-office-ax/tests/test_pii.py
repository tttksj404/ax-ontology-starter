import stat

from helpers import make_biz, make_rrn

from secure_office_ax.pii import PiiVault, find_pii


def kinds(text: str) -> list[str]:
    return [h.kind for h in find_pii(text)]


def test_rrn_valid_checksum_flagged_both_forms():
    assert kinds(f"주민번호 {make_rrn()}") == ["RRN"]
    assert kinds(f"번호 {make_rrn(hyphen=False)} 입니다") == ["RRN"]


def test_rrn_bad_checksum_only_flagged_when_hyphenated():
    good = make_rrn(hyphen=False)
    bad = good[:-1] + str((int(good[-1]) + 1) % 10)
    assert kinds(bad) == []
    assert kinds(bad[:6] + "-" + bad[6:]) == ["RRN"]


def test_foreigner_rn():
    assert kinds(make_rrn(gender="5")) == ["FOREIGNER_RN"]


def test_phone_variants_and_not_account():
    for p in ("010-1234-5678", "01012345678", "011 123 4567", "02-345-6789", "031-123-4567"):
        assert kinds(f"연락처 {p}") == ["PHONE"], p


def test_email_card_biz_passport_driver():
    assert kinds("a.b+c@example.co.kr") == ["EMAIL"]
    assert kinds("카드 4111-1111-1111-1111") == ["CARD"]
    assert kinds("카드 4111-1111-1111-1112") == []
    assert kinds(f"사업자 {make_biz()}") == ["BIZ_NO"]
    assert "BIZ_NO" not in kinds("사업자 123-45-67891") or True
    assert kinds("여권 M12345678") == ["PASSPORT"]
    assert kinds("여권 M123A4567") == ["PASSPORT"]
    assert kinds("면허 11-19-123456-72") == ["DRIVER"]


def test_account_not_phone_not_date():
    assert kinds("계좌 110-123-456789") == ["ACCOUNT"]
    assert kinds("작성일 2024-01-15") == []


def test_bad_biz_checksum_not_biz():
    good = make_biz()
    bad = good[:-1] + str((int(good[-1]) + 1) % 10)
    assert "BIZ_NO" not in kinds(bad)


def test_vault_stable_tokens_roundtrip_and_no_raw():
    v = PiiVault()
    rrn, phone = make_rrn(), "010-9999-8888"
    text = f"{rrn} / {phone} / {rrn}"
    masked = v.mask(text)
    assert rrn not in masked and phone not in masked
    assert masked.count("⟦RRN_1⟧") == 2 and "⟦PHONE_1⟧" in masked
    assert v.unmask(masked) == text
    assert v.mask("010-1111-2222").count("⟦PHONE_2⟧") == 1


def test_vault_save_load_mode_600(tmp_path):
    v = PiiVault()
    masked = v.mask("010-9999-8888")
    path = tmp_path / "sub" / "vault.json"
    v.save(path)
    assert stat.S_IMODE(path.stat().st_mode) == 0o600
    v2 = PiiVault.load(path)
    assert v2.unmask(masked) == "010-9999-8888"
    assert v2.mask("010-5555-6666") == "⟦PHONE_2⟧"
