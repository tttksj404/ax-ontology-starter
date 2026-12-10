"""한국형 개인정보(PII) 탐지와 가역 토큰화.

탐지는 정규식과 체크섬 검증을 함께 쓴다. 토큰화 금고(PiiVault)는 로컬 파일에만 저장한다.
"""

from __future__ import annotations

import json
import os
import re
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PiiHit:
    kind: str
    start: int
    end: int
    value: str


def _digits(s: str) -> str:
    return re.sub(r"\D", "", s)


def rrn_checksum_ok(d: str, foreigner: bool = False) -> bool:
    """주민등록번호 13자리 체크섬. 외국인등록번호는 구·신 방식을 모두 허용한다."""
    if len(d) != 13 or not d.isdigit():
        return False
    weights = [2, 3, 4, 5, 6, 7, 8, 9, 2, 3, 4, 5]
    check = (11 - sum(int(a) * w for a, w in zip(d[:12], weights, strict=False)) % 11) % 10
    last = int(d[12])
    return check == last or (foreigner and (check + 2) % 10 == last)


def biz_checksum_ok(d: str) -> bool:
    """사업자등록번호 10자리 체크섬."""
    if len(d) != 10 or not d.isdigit():
        return False
    weights = [1, 3, 7, 1, 3, 7, 1, 3, 5]
    total = sum(int(a) * w for a, w in zip(d[:9], weights, strict=False)) + (int(d[8]) * 5) // 10
    return (10 - total % 10) % 10 == int(d[9])


def luhn_ok(d: str) -> bool:
    if not d.isdigit() or not 13 <= len(d) <= 19:
        return False
    total = 0
    for i, ch in enumerate(reversed(d)):
        n = int(ch)
        if i % 2 == 1:
            n = n * 2 - 9 if n * 2 > 9 else n * 2
        total += n
    return total % 10 == 0


_PHONE = re.compile(r"(?<![\d-])(?:01[016-9]|02|0[3-7]\d)[- ]?\d{3,4}[- ]?\d{4}(?!\d)")
_DATE = re.compile(r"(?:19|20)\d{2}-\d{1,2}-\d{1,2}")


def _rrn_validator(foreigner: bool) -> Callable[[re.Match[str]], bool]:
    def check(m: re.Match[str]) -> bool:
        d = _digits(m.group(0))
        if not (1 <= int(d[2:4]) <= 12 and 1 <= int(d[4:6]) <= 31):
            return False
        return "-" in m.group(0) or rrn_checksum_ok(d, foreigner)

    return check


def _account_validator(m: re.Match[str]) -> bool:
    v = m.group(0)
    return not (_PHONE.fullmatch(v) or _DATE.fullmatch(v))


# 우선순위 순서: RRN, FOREIGNER_RN, CARD, BIZ_NO, DRIVER, ACCOUNT, PHONE, PASSPORT, EMAIL
_DETECTORS: tuple[tuple[str, re.Pattern[str], Callable[[re.Match[str]], bool]], ...] = (
    ("RRN", re.compile(r"(?<!\d)\d{6}-?[1-4]\d{6}(?!\d)"), _rrn_validator(False)),
    ("FOREIGNER_RN", re.compile(r"(?<!\d)\d{6}-?[5-8]\d{6}(?!\d)"), _rrn_validator(True)),
    (
        "CARD",
        re.compile(r"(?<![\d-])\d{4}([- ]?)\d{4}\1\d{4}\1\d{1,7}(?!\d)"),
        lambda m: luhn_ok(_digits(m.group(0))),
    ),
    (
        "BIZ_NO",
        re.compile(r"(?<![\d-])\d{3}-\d{2}-\d{5}(?!\d)"),
        lambda m: biz_checksum_ok(_digits(m.group(0))),
    ),
    ("DRIVER", re.compile(r"(?<![\d-])\d{2}-\d{2}-\d{6}-\d{2}(?!\d)"), lambda m: True),
    (
        "ACCOUNT",
        re.compile(r"(?<![\d-])\d{2,6}-\d{2,6}-\d{2,7}(?:-\d{1,3})?(?!\d|-\d)"),
        _account_validator,
    ),
    ("PHONE", _PHONE, lambda m: True),
    (
        "PASSPORT",
        re.compile(r"(?<![A-Za-z0-9])[MSRGD](?:\d{8}|\d{3}[A-Z]\d{4})(?![A-Za-z0-9])"),
        lambda m: True,
    ),
    ("EMAIL", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+"), lambda m: True),
)


def find_pii(text: str) -> list[PiiHit]:
    """텍스트에서 PII를 찾는다. 겹치면 앞선 것, 길이가 같은 시작이면 긴 것, 그다음 탐지기 순서가 이긴다."""
    cands = []
    for prio, (kind, rx, valid) in enumerate(_DETECTORS):
        for m in rx.finditer(text):
            if valid(m):
                cands.append((m.start(), -(m.end() - m.start()), prio, kind, m))
    cands.sort(key=lambda c: c[:3])
    hits: list[PiiHit] = []
    last_end = 0
    for start, _neg_len, _prio, kind, m in cands:
        if start >= last_end:
            hits.append(PiiHit(kind, start, m.end(), m.group(0)))
            last_end = m.end()
    return hits


_TOKEN = re.compile(r"⟦[A-Z_]+_\d+⟧")


class PiiVault:
    """PII를 안정적인 토큰(예: ⟦RRN_1⟧)으로 바꾸고 되돌리는 금고. 파일은 이 기계를 떠나지 않는다."""

    def __init__(self) -> None:
        self._token_of: dict[tuple[str, str], str] = {}
        self._value_of: dict[str, str] = {}
        self._counter: dict[str, int] = {}

    def _token(self, kind: str, value: str) -> str:
        tok = self._token_of.get((kind, value))
        if tok is None:
            n = self._counter.get(kind, 0) + 1
            self._counter[kind] = n
            tok = f"⟦{kind}_{n}⟧"
            self._token_of[(kind, value)] = tok
            self._value_of[tok] = value
        return tok

    def mask_hits(self, text: str) -> tuple[str, list[PiiHit]]:
        out: list[str] = []
        pos = 0
        hits = find_pii(text)
        for h in hits:
            out.append(text[pos : h.start])
            out.append(self._token(h.kind, h.value))
            pos = h.end
        out.append(text[pos:])
        return "".join(out), hits

    def mask(self, text: str) -> str:
        return self.mask_hits(text)[0]

    def unmask(self, text: str) -> str:
        return _TOKEN.sub(lambda m: self._value_of.get(m.group(0), m.group(0)), text)

    def save(self, path: str | os.PathLike[str]) -> None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            os.fchmod(f.fileno(), 0o600)
            json.dump({"version": 1, "tokens": self._value_of}, f, ensure_ascii=False, indent=1)

    @classmethod
    def load(cls, path: str | os.PathLike[str]) -> PiiVault:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        vault = cls()
        for tok, value in data["tokens"].items():
            kind, _, num = tok[1:-1].rpartition("_")
            vault._value_of[tok] = value
            vault._token_of[(kind, value)] = tok
            vault._counter[kind] = max(vault._counter.get(kind, 0), int(num))
        return vault
