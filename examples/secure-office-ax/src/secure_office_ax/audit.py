"""해시 체인 감사 로그. 원문은 저장하지 않고 해시와 건수만 남긴다."""

from __future__ import annotations

import hashlib
import json
import os
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

GENESIS = "0" * 64


def sha256_hex(data: str | bytes) -> str:
    return hashlib.sha256(data.encode("utf-8") if isinstance(data, str) else data).hexdigest()


def _canonical(rec: dict[str, Any]) -> str:
    return json.dumps(rec, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def _check_meta(meta: dict[str, Any]) -> None:
    """meta에는 건수·짧은 식별자만 허용한다. 긴 문자열은 원문 유입 가능성이 있어 거부한다."""
    for key, val in meta.items():
        if isinstance(val, dict):
            _check_meta(val)
        elif not (
            val is None or isinstance(val, (bool, int, float)) or (isinstance(val, str) and len(val) <= 64)
        ):
            raise ValueError(f"meta['{key}']에는 숫자나 64자 이하 문자열만 넣을 수 있다")


class AuditLog:
    """추가 전용 JSONL. 각 레코드의 hash = sha256(prev_hash + 정규화 JSON(hash 제외))."""

    def __init__(self, path: str | os.PathLike[str]) -> None:
        self.path = Path(path)

    def _last_hash(self) -> str:
        if not self.path.exists():
            return GENESIS
        lines = [ln for ln in self.path.read_text(encoding="utf-8").splitlines() if ln.strip()]
        return json.loads(lines[-1])["hash"] if lines else GENESIS

    def record(
        self,
        actor: str,
        action: str,
        input_data: str | bytes,
        output_data: str | bytes,
        model: str = "",
        meta: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        meta = meta or {}
        _check_meta(meta)
        rec: dict[str, Any] = {
            "ts": datetime.now(UTC).isoformat(timespec="seconds"),
            "actor": actor,
            "action": action,
            "input_sha256": sha256_hex(input_data),
            "output_sha256": sha256_hex(output_data),
            "model": model,
            "meta": meta,
            "prev_hash": self._last_hash(),
        }
        rec["hash"] = sha256_hex(rec["prev_hash"] + _canonical(rec))
        self.path.parent.mkdir(parents=True, exist_ok=True)
        fd = os.open(self.path, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
        with os.fdopen(fd, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, sort_keys=True, ensure_ascii=False) + "\n")
        return rec

    def verify(self) -> bool:
        """체인 무결성 검사. 수정·삽입·중간 삭제를 잡는다(꼬리 삭제는 외부 앵커가 필요하다)."""
        if not self.path.exists():
            return True
        prev = GENESIS
        for line in self.path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                rec = json.loads(line)
                claimed = rec.pop("hash")
            except (json.JSONDecodeError, KeyError, AttributeError):
                return False
            if rec.get("prev_hash") != prev or sha256_hex(prev + _canonical(rec)) != claimed:
                return False
            prev = claimed
        return True
