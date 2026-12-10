"""일반화 토큰화: 금액·날짜·번호·주소를 거친 힌트가 붙은 복원 가능 토큰으로 바꾼다.

모델이 정확한 값 없이도 크기·선후 관계를 추론하도록 힌트를 남긴다. 원문은 PiiVault에만 있다.
"""

from __future__ import annotations

import re
from collections import Counter
from datetime import date
from enum import StrEnum
from typing import Any

from .pii import PiiVault


class RankedStrEnum(StrEnum):
    """정의 순서대로 크기를 비교하는 StrEnum."""

    @property
    def rank(self) -> int:
        return list(type(self)).index(self)

    def __lt__(self, other: Any) -> bool:
        return self.rank < type(self)(other).rank

    def __le__(self, other: Any) -> bool:
        return self.rank <= type(self)(other).rank

    def __gt__(self, other: Any) -> bool:
        return self.rank > type(self)(other).rank

    def __ge__(self, other: Any) -> bool:
        return self.rank >= type(self)(other).rank


class TransformLevel(RankedStrEnum):
    """변환 강도. RAW < MASK < GENERALIZE < ABSTRACT. SCHEMA_ONLY는 엑셀 코드 생성 전용(값을 아예 안 보냄)."""

    RAW = "RAW"
    MASK = "MASK"
    GENERALIZE = "GENERALIZE"
    ABSTRACT = "ABSTRACT"
    SCHEMA_ONLY = "SCHEMA_ONLY"


_NUM = r"(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?"
_AMOUNT = re.compile(rf"(?<![\d,.⟦_])({_NUM})\s?(천만|백만|억|만|천)?\s?(원)?")
_UNITS = {"천만": 1e7, "백만": 1e6, "억": 1e8, "만": 1e4, "천": 1e3}
_DATES = (
    re.compile(r"(?<!\d)((?:19|20)\d{2})[-./]\s?(\d{1,2})[-./]\s?(\d{1,2})(?!\d)"),
    re.compile(r"(?<!\d)((?:19|20)\d{2})\s?년\s?(\d{1,2})\s?월\s?(\d{1,2})\s?일"),
)
_LONG_NUM = re.compile(r"(?<!\d)\d{6,}(?!\d)")
_CASE = re.compile(r"(?<!\d)(?:19|20)\d{2}[가-힣]{1,3}\d{1,7}(?!\d)")
_ADDR = re.compile(
    r"(?<![가-힣])(?:[가-힣]{2,4}(?:특별시|광역시|특별자치시|특별자치도|도)\s?)?"
    r"[가-힣]{1,5}(?:시|군|구)\s?(?:[가-힣]{1,5}구\s?)?[가-힣0-9]{1,10}(?:로|길)\s?\d+(?:-\d+)?"
)
_QUOTED = re.compile(
    r"\"([^\"\n⟦⟧]{2,40})\"|“([^”\n⟦⟧]{2,40})”|(?<!\w)'([^'\n⟦⟧]{2,40})'(?!\w)|‘([^’\n⟦⟧]{2,40})’|「([^」\n⟦⟧]{2,40})」"
)
_DOMAIN = re.compile(r"@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)+")


def _bucket(v: float) -> str:
    for limit, name in ((1e8, "억원대"), (1e7, "천만원대"), (1e6, "백만원대"), (1e5, "십만원대")):
        if v >= limit:
            return name
    return "만원대" if v >= 1e4 else "천원대" if v >= 1e3 else "원대"


def _amount_value(m: re.Match[str]) -> float | None:
    """금액으로 볼 수 있으면 값을, 아니면 None. 쉼표 숫자·단위·'원' 중 하나가 있어야 한다."""
    num, unit, won = m.group(1), m.group(2), m.group(3)
    if "," not in num and not unit and not won:
        return None
    return float(num.replace(",", "")) * _UNITS.get(unit or "", 1.0)


def _to_date(m: re.Match[str]) -> date | None:
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def _is_statute(name: str) -> bool:
    return name.endswith(("법", "령", "규칙"))


def _quoted_sub(text: str, repl: Any) -> str:
    def inner(m: re.Match[str]) -> str:
        name = next(g for g in m.groups() if g is not None)
        return m.group(0) if len(name) < 2 or _is_statute(name) else repl(m)

    return _QUOTED.sub(inner, text)


def _sub_counted(rx: re.Pattern[str], text: str, fn: Any, counts: Counter[str], kind: str) -> str:
    def wrapped(m: re.Match[str]) -> str:
        out = fn(m)
        if out is not None:
            counts[kind] += 1
            return str(out)
        return m.group(0)

    return rx.sub(wrapped, text)


def generalize_text(text: str, vault: PiiVault, level: TransformLevel) -> tuple[str, dict[str, int]]:
    """level에 맞춰 텍스트를 변환한다. RAW는 그대로, MASK는 PII·등록 용어만 토큰화한다."""
    if level == TransformLevel.RAW:
        return text, {}
    if level == TransformLevel.SCHEMA_ONLY:
        level = TransformLevel.MASK
    out, hits = vault.mask_hits(text)
    counts: Counter[str] = Counter(h.kind for h in hits)
    if level == TransformLevel.MASK:
        return out, dict(counts)

    if level == TransformLevel.ABSTRACT:
        out = _sub_counted(_CASE, out, lambda m: vault.token("CASE", m.group(0)), counts, "CASE")
        out = _sub_counted(_ADDR, out, lambda m: vault.token("ADDR", m.group(0)), counts, "ADDR")
        out = _quoted_sub(out, lambda m: vault.token("QNAME", m.group(0)))
        out = _sub_counted(_DOMAIN, out, lambda m: vault.token("DOMAIN", m.group(0)), counts, "DOMAIN")

    found = [d for rx in _DATES for m in rx.finditer(out) if (d := _to_date(m))]
    base = min(found) if found else None

    def date_tok(m: re.Match[str]) -> str | None:
        d = _to_date(m)
        if d is None or base is None:
            return None
        return vault.hint_token("DATE", m.group(0), f"기준일+{(d - base).days}일", "=")

    for rx in _DATES:
        out = _sub_counted(rx, out, date_tok, counts, "DATE")

    def amount_tok(m: re.Match[str]) -> str | None:
        v = _amount_value(m)
        return None if v is None else vault.hint_token("AMT", m.group(0), _bucket(v))

    out = _sub_counted(_AMOUNT, out, amount_tok, counts, "AMT")
    out = _sub_counted(_LONG_NUM, out, lambda m: vault.token("NUM", m.group(0)), counts, "NUM")
    return out, dict(counts)


def residual_findings(text: str, level: TransformLevel) -> list[str]:
    """변환 후 텍스트에 level이 지웠어야 할 것이 남았는지 라벨만 돌려준다(원문 값은 담지 않는다)."""
    if level not in (TransformLevel.GENERALIZE, TransformLevel.ABSTRACT):
        return []
    labels: list[str] = []
    if any(_to_date(m) for rx in _DATES for m in rx.finditer(text)):
        labels.append("DATE")
    if any(_amount_value(m) is not None for m in _AMOUNT.finditer(text)):
        labels.append("AMT")
    if _LONG_NUM.search(text):
        labels.append("NUM")
    if level == TransformLevel.ABSTRACT:
        if _CASE.search(text):
            labels.append("CASE")
        if _ADDR.search(text):
            labels.append("ADDR")
        if _DOMAIN.search(text):
            labels.append("DOMAIN")
        if any(
            len(g) >= 2 and not _is_statute(g)
            for m in _QUOTED.finditer(text)
            for g in m.groups()
            if g is not None
        ):
            labels.append("QNAME")
    return labels
