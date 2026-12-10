"""프런티어가 만든 검토 기준(플레이북)을 한 번 반입해 사내 모델이 적용한다.

인터넷 구간에서는 체크리스트 항목만 프런티어에 보내 검토 기준과 지어낸 판정 예시를 받는다.
실제 계약서는 이 과정에 들어가지 않는다. 결재자가 검토지로 승인한 플레이북 파일 하나만
망연계로 들여오고, 폐쇄망에서는 해시를 확인한 뒤 사내 모델의 시스템 프롬프트에 붙인다.
결재는 문서마다가 아니라 플레이북 버전마다 한 번이다.
"""

from __future__ import annotations

import json
import os
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import Any

from .audit import sha256_hex
from .llm import json_chat_via
from .pii import find_pii
from .xlsx_guard import find_injection_phrases

FORMAT = "soa-playbook/1"
RISKS = ("high", "medium", "low")
MAX_ITEM, MAX_GUIDANCE, MAX_RULE, MAX_RULES = 100, 800, 200, 6
MAX_EXAMPLES, MAX_CLAUSE, MAX_COMMENT = 4, 400, 300

BUILD_SYSTEM = (
    "너는 한국 계약 검토 전문가다. 실제 계약서는 볼 수 없다. [점검 항목] 하나에 대해, "
    "사내 소형 모델이 계약서를 검토할 때 그대로 따를 판단 기준을 만든다. "
    "예시 조항은 모두 지어낸 것이다. 당사자는 '갑'과 '을'로만 쓰고 실제 회사명·사람 이름·계좌·"
    "주민등록번호·전화번호·이메일은 쓰지 않는다. "
    'JSON 형식: {"guidance": str, "high_if": [str], "medium_if": [str], "low_if": [str], '
    '"examples": [{"clause": str, "found": bool, "risk": "high|medium|low", "comment": str}]}. '
    "guidance는 무엇을 찾고 어떻게 판단할지 5문장 이내로 쓴다. 각 기준은 한 문장이다. "
    "examples는 위험도가 서로 다른 2~3개로, 항목에 해당하는 조항이 없는 경우(found=false)도 하나 넣는다."
)


class PlaybookError(Exception):
    """플레이북 형식·해시·내용 검사 실패. 사내 모델에 붙이지 않는다."""


def _text(value: Any, limit: int, field: str, clip: bool) -> str:
    if not isinstance(value, str):
        raise PlaybookError(f"{field}는 문자열이어야 한다")
    s = " ".join(value.split())
    if len(s) > limit:
        if not clip:
            raise PlaybookError(f"{field}가 {limit}자를 넘는다")
        s = s[:limit]
    return s


def _rules(value: Any, field: str, clip: bool) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise PlaybookError(f"{field}는 목록이어야 한다")
    if len(value) > MAX_RULES and not clip:
        raise PlaybookError(f"{field} 기준이 {MAX_RULES}개를 넘는다")
    return [_text(v, MAX_RULE, field, clip) for v in value[:MAX_RULES]]


def _clean(entry: dict[str, Any], clip: bool) -> dict[str, Any]:
    """항목 하나를 정규화한다. clip=False(반입 검사)면 한도 초과를 변조로 보고 거부한다."""
    if not isinstance(entry, dict):
        raise PlaybookError("항목은 객체여야 한다")
    item = _text(entry.get("item"), MAX_ITEM, "item", clip=False)
    guidance = _text(entry.get("guidance"), MAX_GUIDANCE, "guidance", clip)
    if not item or not guidance:
        raise PlaybookError("item과 guidance는 비울 수 없다")
    examples_in = entry.get("examples") or []
    if not isinstance(examples_in, list):
        raise PlaybookError("examples는 목록이어야 한다")
    if len(examples_in) > MAX_EXAMPLES and not clip:
        raise PlaybookError(f"examples가 {MAX_EXAMPLES}개를 넘는다")
    examples = []
    for ex in examples_in[:MAX_EXAMPLES]:
        if not isinstance(ex, dict):
            raise PlaybookError("예시는 객체여야 한다")
        risk = str(ex.get("risk", "")).lower()
        if risk not in RISKS:
            raise PlaybookError(f"예시 risk가 허용값이 아니다: {risk!r}")
        examples.append(
            {
                "clause": _text(ex.get("clause"), MAX_CLAUSE, "clause", clip),
                "found": bool(ex.get("found")),
                "risk": risk,
                "comment": _text(ex.get("comment", ""), MAX_COMMENT, "comment", clip),
            }
        )
    out = {
        "item": item,
        "guidance": guidance,
        "high_if": _rules(entry.get("high_if"), "high_if", clip),
        "medium_if": _rules(entry.get("medium_if"), "medium_if", clip),
        "low_if": _rules(entry.get("low_if"), "low_if", clip),
        "examples": examples,
    }
    _screen(out)
    return out


def _screen(entry: dict[str, Any]) -> None:
    """플레이북에는 실제 식별정보와 프롬프트 주입 문구가 없어야 한다."""
    blob = json.dumps(entry, ensure_ascii=False)
    pii = sorted({h.kind for h in find_pii(blob)})
    if pii:
        raise PlaybookError(f"'{entry['item']}' 항목에 개인정보 패턴이 있다: {pii}")
    phrases = find_injection_phrases(blob)
    if phrases:
        raise PlaybookError(f"'{entry['item']}' 항목에 주입 의심 문구가 있다({len(phrases)}종)")


def _digest(items: list[dict[str, Any]]) -> str:
    return sha256_hex(json.dumps(items, ensure_ascii=False, sort_keys=True, separators=(",", ":")))


def build_playbook(checklist: list[str], call: Callable[[str, str], str], model_label: str) -> dict[str, Any]:
    """[인터넷 구간] 체크리스트 항목만 보내 항목별 기준과 지어낸 예시를 받는다(계약서 없음)."""
    if not checklist:
        raise PlaybookError("체크리스트가 비었다")
    items = []
    for item in checklist:
        data = json_chat_via(lambda s, u, _t: call(s, u), BUILD_SYSTEM, f"[점검 항목]\n{item}")
        items.append(_clean({**data, "item": item}, clip=True))
    return {
        "format": FORMAT,
        "model": model_label[:64],
        "created": datetime.now().astimezone().isoformat(timespec="seconds"),
        "items": items,
        "sha256": _digest(items),
    }


def write_playbook(path: Path, playbook: dict[str, Any]) -> Path:
    """플레이북과 결재자용 검토지(.review.txt)를 쓴다. 검토지 경로를 돌려준다."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(playbook, ensure_ascii=False, indent=1), encoding="utf-8")
    lines = [
        "[플레이북 반입 검토지]",
        f"내용 sha256: {playbook['sha256']}",
        f"작성 모델: {playbook['model']} / 작성: {playbook['created']} / 항목 {len(playbook['items'])}개",
        "계약서 원문은 작성에 쓰이지 않았다. 예시 조항은 모두 지어낸 것이다.",
        "승인하면 폐쇄망에서 --playbook-sha 로 위 해시를 고정해 쓴다. 아래가 반입되는 전문이다.",
        "",
    ]
    for e in playbook["items"]:
        lines += [f"=== {e['item']} ===", e["guidance"]]
        for key in ("high_if", "medium_if", "low_if"):
            lines += [f"  [{key}] {r}" for r in e[key]]
        for ex in e["examples"]:
            lines.append(f"  예시({ex['risk']}, found={ex['found']}): {ex['clause']} → {ex['comment']}")
        lines.append("")
    review = path.with_suffix(".review.txt")
    review.write_text("\n".join(lines), encoding="utf-8")
    return review


def load_playbook(path: str | os.PathLike[str], expect_sha: str | None = None) -> dict[str, Any]:
    """[폐쇄망] 형식·해시·승인 해시·내용(개인정보·주입·한도)을 다시 검사한다."""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise PlaybookError(f"플레이북을 읽을 수 없다: {type(e).__name__}") from e
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise PlaybookError("플레이북 형식이 아니다")
    raw = data.get("items")
    if not isinstance(raw, list) or not raw:
        raise PlaybookError("플레이북 항목이 없다")
    items = [_clean(e, clip=False) for e in raw]
    if items != raw:
        raise PlaybookError("플레이북 항목이 정규화 형식과 다르다(변조 의심)")
    digest = _digest(items)
    if digest != data.get("sha256"):
        raise PlaybookError("플레이북 내용과 기록된 해시가 다르다(변조 의심)")
    if expect_sha and not digest.startswith(expect_sha.lower()):
        raise PlaybookError("승인된 해시와 플레이북 해시가 다르다")
    if len({e["item"] for e in items}) != len(items):
        raise PlaybookError("플레이북 항목 이름이 중복됐다")
    return data


def guide_text(entry: dict[str, Any]) -> str:
    """사내 모델 시스템 프롬프트에 덧붙일 기준·예시 문단."""
    lines = ["", "", "[검토 기준: 승인된 플레이북]", entry["guidance"]]
    for key, label in (("high_if", "high"), ("medium_if", "medium"), ("low_if", "low")):
        lines += [f"- {label}: {r}" for r in entry[key]]
    if entry["examples"]:
        lines += ["", "[판정 예시: 지어낸 조항이며 실제 계약서가 아니다]"]
        for ex in entry["examples"]:
            answer = {
                "found": ex["found"],
                "quote": ex["clause"] if ex["found"] else "",
                "risk": ex["risk"],
                "comment": ex["comment"],
            }
            lines += [f"조항: {ex['clause']}", f"판정: {json.dumps(answer, ensure_ascii=False)}"]
    lines.append("예시는 형식과 판단 기준을 보여 줄 뿐이다. quote는 반드시 [계약서]에서 그대로 옮긴다.")
    return "\n".join(lines)


def guides_for(playbook: dict[str, Any], checklist: list[str]) -> tuple[dict[str, str], list[str]]:
    """체크리스트 항목별 덧붙일 기준과, 플레이북에 없는 항목 목록."""
    by_item = {e["item"]: e for e in playbook["items"]}
    guides, missing = {}, []
    for item in checklist:
        key = " ".join(item.split())
        if key in by_item:
            guides[item] = guide_text(by_item[key])
        else:
            missing.append(item)
    return guides, missing


class DryRunPlaybookModel:
    """--dry-run용 결정적 작성기. 항목 이름으로 일반 기준과 지어낸 예시를 만든다."""

    model = "dry-run-playbook"

    def __call__(self, system: str, user: str) -> str:
        item = user.replace("[점검 항목]", "").strip()
        return json.dumps(
            {
                "guidance": f"'{item}'에 해당하는 조항을 찾고, 한쪽에 일방적으로 불리한지 본다.",
                "high_if": ["상한·기간·예외 없이 한쪽에만 책임이나 권리를 준다"],
                "medium_if": ["상한이나 기간은 있으나 통상 수준보다 불리하다"],
                "low_if": ["양쪽에 대등하게 적용되고 상한·기간이 명시돼 있다"],
                "examples": [
                    {
                        "clause": f"을은 {item}에 관하여 갑에게 제한 없이 책임을 진다.",
                        "found": True,
                        "risk": "high",
                        "comment": "상한 없는 일방 책임",
                    },
                    {
                        "clause": "본 계약은 서명일에 효력이 발생한다.",
                        "found": False,
                        "risk": "low",
                        "comment": "해당 없음",
                    },
                ],
            },
            ensure_ascii=False,
        )
