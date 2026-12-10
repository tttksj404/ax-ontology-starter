"""시연용 합성 고객원장(실존 인물 아님). 주민등록번호는 체크섬만 맞춘 가짜 값이다."""

import random
from pathlib import Path

from openpyxl import Workbook

NAMES = [
    "김민준",
    "이서연",
    "박지후",
    "최하은",
    "정도현",
    "강서윤",
    "조예준",
    "윤지아",
    "장시우",
    "임하린",
    "한준서",
    "오채원",
]
BRANCHES = ["강남지점", "여의도지점", "부산지점"]
WEIGHTS = [2, 3, 4, 5, 6, 7, 8, 9, 2, 3, 4, 5]


def fake_rrn(rng: random.Random) -> str:
    body = f"{rng.randint(60, 99):02d}{rng.randint(1, 12):02d}{rng.randint(1, 28):02d}{rng.choice([1, 2])}"
    body += "".join(str(rng.randint(0, 9)) for _ in range(5))
    check = (11 - sum(int(a) * b for a, b in zip(body, WEIGHTS, strict=True)) % 11) % 10
    return f"{body[:6]}-{body[6:]}{check}"


def main() -> None:
    rng = random.Random(7)  # noqa: S311 - 합성 데이터
    wb = Workbook()
    ws = wb.active
    ws.title = "원장"
    ws.append(["고객명", "주민등록번호", "계좌번호", "지점", "대출잔액", "연체일수"])
    for n in NAMES:
        acct = f"{rng.randint(100, 999)}-{rng.randint(10, 99)}-{rng.randint(100000, 999999)}"
        ws.append(
            [
                n,
                fake_rrn(rng),
                acct,
                rng.choice(BRANCHES),
                rng.randint(5, 300) * 100000,
                rng.choice([0, 0, 5, 12, 31, 45, 60, 90]),
            ]
        )
    wb.save(Path(__file__).parent / "고객원장_기밀.xlsx")


if __name__ == "__main__":
    main()
