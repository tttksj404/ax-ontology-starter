"""로컬 LLM 클라이언트. 허용 호스트 밖으로는 소켓을 열기 전에 차단한다."""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from collections.abc import Callable
from typing import Any, Protocol
from urllib.parse import urlparse

DEFAULT_ALLOWED_HOSTS: frozenset[str] = frozenset({"localhost", "127.0.0.1", "::1"})


class EgressBlocked(Exception):
    """허용되지 않은 호스트로 나가려는 시도."""


class LLMError(Exception):
    """모델 서버 통신·응답 오류."""


class ChatModel(Protocol):
    model: str

    def chat(self, system: str, user: str, temperature: float = 0.0) -> str: ...

    def json_chat(self, system: str, user: str, temperature: float = 0.0) -> dict[str, Any]: ...


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


_THINK = re.compile(r"<think>.*?</think>", re.S)


def parse_json_object(text: str) -> dict[str, Any]:
    """모델 응답에서 JSON 객체 하나를 꺼낸다(코드펜스·잡설 허용)."""
    s = _THINK.sub("", text).strip()
    s = re.sub(r"^```(?:json)?\s*|\s*```$", "", s)
    candidates = [s]
    if "{" in s and "}" in s:
        candidates.append(s[s.index("{") : s.rindex("}") + 1])
    for c in candidates:
        try:
            obj = json.loads(c)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            return obj
    raise ValueError("JSON 객체로 해석할 수 없는 응답이다")


def _post_chat(
    url: str,
    model: str,
    system: str,
    user: str,
    headers: dict[str, str],
    timeout: float,
    temperature: float = 0.0,
) -> str:
    """OpenAI 호환 chat/completions POST. 프록시·리다이렉트를 쓰지 않는다. 호출자가 호스트를 먼저 검사한다."""
    body = json.dumps(
        {
            "model": model,
            "temperature": temperature,
            "stream": False,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
    ).encode()
    # 스킴·호스트는 호출자가 http/https와 허용 호스트로 이미 제한했다.
    req = urllib.request.Request(  # noqa: S310
        url,
        data=body,
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), _NoRedirect)
    try:
        with opener.open(req, timeout=timeout) as resp:
            data = json.load(resp)
        content = data["choices"][0]["message"]["content"]
    except (
        urllib.error.URLError,
        TimeoutError,
        OSError,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
    ) as e:
        raise LLMError(f"모델 서버 호출 실패: {type(e).__name__}") from e
    return _THINK.sub("", str(content)).strip()


JSON_RETRY_NOTE = "\n직전 응답이 올바른 JSON이 아니었다. 다시 JSON 객체만 출력하라."


def json_chat_via(
    chat: Callable[[str, str, float], str], system: str, user: str, temperature: float = 0.0
) -> dict[str, Any]:
    """chat 함수를 JSON 객체 응답으로 감싼다. 형식이 틀리면 한 번 다시 묻는다."""
    suffix = "\n\n반드시 JSON 객체 하나만 출력한다. 설명과 코드펜스는 쓰지 않는다."
    reply = chat(system + suffix, user, temperature)
    try:
        return parse_json_object(reply)
    except ValueError:
        retry = system + suffix + JSON_RETRY_NOTE
        return parse_json_object(chat(retry, user, temperature))


class LocalLLM:
    """OpenAI 호환 /v1/chat/completions 클라이언트(urllib). 허용 호스트만 접속한다."""

    def __init__(
        self,
        base_url: str,
        model: str,
        allowed_hosts: frozenset[str] = DEFAULT_ALLOWED_HOSTS,
        timeout: float = 60,
    ) -> None:
        extra = {h.strip().lower() for h in os.environ.get("SOA_ALLOWED_HOSTS", "").split(",") if h.strip()}
        self.allowed_hosts = frozenset(h.lower() for h in allowed_hosts) | extra
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout = timeout
        self._check_egress()

    def _check_egress(self) -> None:
        try:
            parsed = urlparse(self.base_url)
            host = parsed.hostname
            _ = parsed.port
        except ValueError as e:
            raise EgressBlocked(f"해석할 수 없는 주소라 차단했다: {self.base_url}") from e
        if parsed.scheme not in ("http", "https") or not host or host.lower() not in self.allowed_hosts:
            raise EgressBlocked(
                f"허용되지 않은 호스트라 차단했다: {host!r} (허용: {sorted(self.allowed_hosts)}). "
                "내부 GPU 서버는 환경변수 SOA_ALLOWED_HOSTS에 호스트명을 추가한다."
            )

    def chat(self, system: str, user: str, temperature: float = 0.0) -> str:
        self._check_egress()
        url = f"{self.base_url}/v1/chat/completions"
        return _post_chat(url, self.model, system, user, {}, self.timeout, temperature)

    def json_chat(self, system: str, user: str, temperature: float = 0.0) -> dict[str, Any]:
        return json_chat_via(self.chat, system, user, temperature)


_CATEGORIES = (
    ("환불", ("환불", "반품", "취소")),
    ("배송", ("배송", "택배", "도착", "송장")),
    ("결제", ("결제", "카드", "입금", "청구")),
    ("기술지원", ("오류", "장애", "접속", "로그인", "에러")),
)
_RISKY = ("무제한", "일체", "전부", "제한 없", "제한없")


class RuleBasedLLM:
    """결정적 오프라인 가짜 모델. 테스트와 --dry-run용."""

    model = "rule-based"

    def chat(self, system: str, user: str, temperature: float = 0.0) -> str:
        for name, words in _CATEGORIES:
            if any(w in user for w in words):
                return f"분류: {name}"
        return "분류: 기타"

    def json_chat(self, system: str, user: str, temperature: float = 0.0) -> dict[str, Any]:
        item_part, _, contract = user.partition("[계약서]\n")
        item = item_part.replace("[점검 항목]", "").strip()
        terms = [t for t in item.split() if len(t) >= 2] or [item]
        for line in contract.splitlines():
            if line.strip() and any(t in line for t in terms):
                risk = "high" if any(w in line for w in _RISKY) else "medium"
                return {
                    "found": True,
                    "quote": line.strip(),
                    "risk": risk,
                    "comment": "규칙 기반 판정(키워드 일치)",
                }
        return {"found": False, "quote": "", "risk": "low", "comment": "해당 조항을 찾지 못함"}
