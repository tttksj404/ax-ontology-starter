"""폐쇄망용 프런티어 왕복 패키지(망연계 반출·반입).

폐쇄망 PC는 외부와 연결하지 않는다. 대신 게이트웨이가 변환을 마친 프롬프트를 요청 패키지 파일로
만들고, 회사의 승인된 망연계(자료전송) 절차로 인터넷 구간에 넘긴다. 인터넷 구간에서는
`pouch-answer`가 프런티어 모델을 호출해 응답 패키지를 만들고, 같은 절차로 들여온다.
폐쇄망 PC는 같은 입력으로 파이프라인을 다시 돌리며, 응답을 요청 해시로 찾아 쓴다.

- 반출물에는 변환된 프롬프트만 있다. 대조표(vault)와 원문은 폐쇄망 밖으로 나가지 않는다.
- 반입 시 요청 ID가 장부에 '대기'로 있어야 하고, 응답이 묶인 요청 패키지 해시가 장부와 같아야 하며,
  한 번 반입한 응답은 다시 쓸 수 없다. 프롬프트가 반출 때와 한 글자라도 다르면 응답을 쓰지 않는다.
- 응답 내용은 그 뒤 기존 검사(코드 AST 검사·격리 실행, 인용 원문 대조, 토큰 복원)를 그대로 거친다.
"""

from __future__ import annotations

import hashlib
import json
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .llm import JSON_RETRY_NOTE, parse_json_object

FORMAT = "soa-pouch/1"


class PouchError(Exception):
    """패키지 검증 실패(위조·재사용·불일치)."""


class PendingExport(Exception):
    """요청을 패키지에 담았고 응답은 아직 없다."""


def request_key(system: str, user: str) -> str:
    return hashlib.sha256(f"{system}\x00{user}".encode()).hexdigest()


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _file_sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@dataclass
class OutboxTransport:
    """반출 모드 transport. 호출 내용을 모으고, stub이 있으면 그 값을, 없으면 PendingExport를 낸다."""

    stub: str | None = None
    requests: list[dict[str, str]] = field(default_factory=list)

    def __call__(self, system: str, user: str) -> str:
        self.requests.append({"key": request_key(system, user), "system": system, "user": user})
        if self.stub is None:
            raise PendingExport("요청을 반출 패키지에 담았다")
        return self.stub


@dataclass
class ReplyTransport:
    """반입 모드 transport. 프롬프트 해시로 응답을 찾는다. 없으면 PouchError."""

    answers: dict[str, str]
    used: set[str] = field(default_factory=set)

    def __call__(self, system: str, user: str) -> str:
        key = request_key(system, user)
        if key not in self.answers:
            raise PouchError(
                "반출 때와 다른 프롬프트다(입력 파일·대조표·지시문이 바뀌었는지 확인). 응답을 쓰지 않았다."
            )
        self.used.add(key)
        return self.answers[key]


class Ledger:
    """폐쇄망 쪽 반출 장부(JSONL, 추가만). 요청 ID별 최신 상태를 본다."""

    def __init__(self, path: Path) -> None:
        self.path = path

    def _entries(self) -> list[dict[str, Any]]:
        if not self.path.exists():
            return []
        return [json.loads(ln) for ln in self.path.read_text(encoding="utf-8").splitlines() if ln.strip()]

    def state(self, request_id: str) -> dict[str, Any] | None:
        found = None
        for e in self._entries():
            if e.get("request_id") == request_id:
                found = {**(found or {}), **e}
        return found

    def append(self, entry: dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({**entry, "at": _now()}, ensure_ascii=False) + "\n")


def write_request(
    pouch_dir: Path,
    requests: list[dict[str, str]],
    meta: dict[str, Any],
    expect: str,
) -> Path:
    """요청 패키지와 승인자용 검토지를 쓰고 장부에 '대기'로 올린다."""
    if not requests:
        raise PouchError("반출할 요청이 없다")
    rid = uuid.uuid4().hex
    out = pouch_dir / "outbox"
    out.mkdir(parents=True, exist_ok=True)
    pkg = {
        "format": FORMAT,
        "request_id": rid,
        "created": _now(),
        "expect": expect,
        "meta": meta,
        "requests": requests,
    }
    path = out / f"req_{rid[:12]}.json"
    path.write_text(json.dumps(pkg, ensure_ascii=False, indent=1), encoding="utf-8")
    sha = _file_sha(path)
    review = [
        "[망연계 반출 검토지]",
        f"요청 ID: {rid}",
        f"패키지 sha256: {sha}",
        f"데이터 등급: {meta.get('data_class')} / 변환 수준: {meta.get('level')} / 경로: {meta.get('route')}",
        f"요청 수: {len(requests)} / 응답 형식: {expect}",
        "원문 값·대조표(vault)는 포함하지 않는다. 아래가 반출되는 전문이다.",
        "",
    ]
    for i, r in enumerate(requests, 1):
        review += [f"--- 요청 {i} SYSTEM ---", r["system"], f"--- 요청 {i} USER ---", r["user"], ""]
    path.with_suffix(".review.txt").write_text("\n".join(review), encoding="utf-8")
    Ledger(pouch_dir / "ledger.jsonl").append(
        {
            "request_id": rid,
            "status": "pending",
            "package_sha256": sha,
            "keys": [r["key"] for r in requests],
            "meta": meta,
        }
    )
    return path


def answer_request(
    req_path: Path,
    call: Callable[[str, str], str],
    model_label: str,
    pii_check: Callable[[str], list[str]] | None = None,
) -> dict[str, Any]:
    """인터넷 구간에서 실행: 요청 패키지의 프롬프트를 그대로 프런티어에 보내 응답 패키지를 만든다."""
    pkg = json.loads(req_path.read_text(encoding="utf-8"))
    if pkg.get("format") != FORMAT:
        raise PouchError("요청 패키지 형식이 아니다")
    answers: dict[str, str] = {}
    for r in pkg["requests"]:
        if request_key(r["system"], r["user"]) != r["key"]:
            raise PouchError("요청 내용과 해시가 다르다(전송 중 변조)")
        if pii_check is not None:
            hits = pii_check(r["user"])
            if hits:
                raise PouchError(f"반출본에서 개인정보 패턴이 발견돼 호출하지 않았다: {sorted(set(hits))}")
        reply = call(r["system"], r["user"])
        answers[r["key"]] = reply
        if pkg.get("expect") == "json":
            try:
                parse_json_object(reply)
            except ValueError:
                retry_system = r["system"] + JSON_RETRY_NOTE
                answers[request_key(retry_system, r["user"])] = call(retry_system, r["user"])
    return {
        "format": FORMAT,
        "request_id": pkg["request_id"],
        "request_sha256": _file_sha(req_path),
        "answered": _now(),
        "model": model_label,
        "answers": answers,
    }


def load_reply(pouch_dir: Path, reply_path: Path) -> tuple[ReplyTransport, dict[str, Any]]:
    """반입 검증: 장부 대기 상태·패키지 해시 일치·재사용 금지."""
    reply = json.loads(reply_path.read_text(encoding="utf-8"))
    if reply.get("format") != FORMAT:
        raise PouchError("응답 패키지 형식이 아니다")
    st = Ledger(pouch_dir / "ledger.jsonl").state(str(reply.get("request_id")))
    if st is None:
        raise PouchError("장부에 없는 요청 ID다. 이 PC에서 반출한 요청의 응답만 받는다.")
    if st.get("status") != "pending":
        raise PouchError(f"이미 처리된 요청이다(상태: {st.get('status')}). 응답 재사용을 막았다.")
    if reply.get("request_sha256") != st.get("package_sha256"):
        raise PouchError("응답이 묶인 요청 패키지 해시가 장부와 다르다")
    answers = reply.get("answers") or {}
    if not set(st.get("keys", [])) <= set(answers):
        raise PouchError("응답 패키지에 빠진 요청이 있다")
    return ReplyTransport({str(k): str(v) for k, v in answers.items()}), reply


def mark_done(pouch_dir: Path, request_id: str, model: str) -> None:
    Ledger(pouch_dir / "ledger.jsonl").append(
        {"request_id": request_id, "status": "imported", "model": model}
    )
