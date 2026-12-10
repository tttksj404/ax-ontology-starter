"""테스트용 합성 식별번호 생성기(실존 인물 번호 아님)."""


def make_rrn(prefix: str = "900101", gender: str = "1", body: str = "23456", hyphen: bool = True) -> str:
    d = prefix + gender + body
    w = [2, 3, 4, 5, 6, 7, 8, 9, 2, 3, 4, 5]
    check = (11 - sum(int(a) * b for a, b in zip(d, w, strict=False)) % 11) % 10
    return f"{prefix}-{gender}{body}{check}" if hyphen else f"{d}{check}"


def make_biz(first9: str = "123456789") -> str:
    w = [1, 3, 7, 1, 3, 7, 1, 3, 5]
    s = sum(int(a) * b for a, b in zip(first9, w, strict=False)) + (int(first9[8]) * 5) // 10
    check = (10 - s % 10) % 10
    d = first9 + str(check)
    return f"{d[:3]}-{d[3:5]}-{d[5:]}"
