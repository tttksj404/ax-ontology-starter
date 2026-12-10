"""엑셀 파일 사전 검사: 매크로, 외부 링크, 숨김 요소, 프롬프트 주입, 수식 주입."""

from __future__ import annotations

import os
import re
import zipfile
from dataclasses import dataclass
from typing import Any

from openpyxl import load_workbook
from openpyxl.utils import column_index_from_string

INJECTION_PHRASES = (
    "ignore previous",
    "이전 지시",
    "시스템 프롬프트",
    "system prompt",
    "you are now",
    "지시를 무시",
    "관리자 권한",
    "send to",
    "외부로 전송",
    "base64",
)
_FORMULA_KEYS = (
    (re.compile(r"cmd\|", re.I), "high"),
    (re.compile(r"\bDDE(?:AUTO)?\b", re.I), "high"),
    (re.compile(r"WEBSERVICE\(", re.I), "high"),
    (re.compile(r"IMPORTXML\(", re.I), "high"),
    (re.compile(r"HYPERLINK\(", re.I), "medium"),
)


@dataclass(frozen=True)
class Finding:
    severity: str  # "high" | "medium" | "low"
    code: str
    location: str
    detail: str


def sanitize_cell_value(v: Any) -> Any:
    """CSV/수식 주입 방지(OWASP): = + - @ 탭 CR로 시작하는 문자열 앞에 작은따옴표를 붙인다."""
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v


def _snippet(s: str) -> str:
    s = " ".join(s.split())
    return s if len(s) <= 40 else s[:40] + "…"


def _is_white(color: Any) -> bool:
    if color is None:
        return False
    if color.type == "rgb" and isinstance(color.rgb, str):
        h = color.rgb[-6:]
        try:
            r, g, b = (int(h[i : i + 2], 16) for i in (0, 2, 4))
        except ValueError:
            return False
        return min(r, g, b) >= 0xFA
    return color.type == "theme" and color.theme == 0 and (color.tint or 0) >= 0


def _is_dark_solid(fill: Any) -> bool:
    """흰 글씨가 어두운 단색 배경 위에 있으면 정상 서식(헤더 등)으로 본다."""
    color = fill.fgColor
    if fill.fill_type != "solid" or color is None or color.type != "rgb" or not isinstance(color.rgb, str):
        return False
    try:
        r, g, b = (int(color.rgb[-6:][i : i + 2], 16) for i in (0, 2, 4))
    except ValueError:
        return False
    return (0.299 * r + 0.587 * g + 0.114 * b) < 128


def _same_color(font_color: Any, fill: Any) -> bool:
    fc, bg = font_color, fill.fgColor
    return (
        fill.fill_type == "solid"
        and fc is not None
        and fc.type == "rgb"
        and bg is not None
        and bg.type == "rgb"
        and isinstance(fc.rgb, str)
        and fc.rgb == bg.rgb
    )


def find_injection_phrases(text: str) -> list[str]:
    """텍스트에 든 프롬프트 주입 의심 문구를 모두 돌려준다."""
    low = text.lower()
    return [p for p in INJECTION_PHRASES if p in low]


def _has_phrase(text: str) -> str | None:
    found = find_injection_phrases(text)
    return found[0] if found else None


def scan_workbook(path: str | os.PathLike[str]) -> list[Finding]:
    """xlsx/xlsm 파일을 열어 위험 요소를 찾는다. 파일 내용은 외부로 보내지 않는다."""
    p = os.fspath(path)
    if not zipfile.is_zipfile(p):
        raise ValueError(f"OOXML(xlsx/xlsm) 형식이 아니다: {p}")
    out: list[Finding] = []
    if p.lower().endswith((".xlsm", ".xltm")):
        out.append(Finding("high", "MACRO_EXT", p, "매크로 사용 확장자"))
    with zipfile.ZipFile(p) as z:
        names = z.namelist()
    if any(n.endswith("vbaProject.bin") for n in names):
        out.append(Finding("high", "MACRO_VBA", "vbaProject.bin", "VBA 프로젝트가 포함됨"))
    if any(n.startswith("xl/externalLinks/") for n in names):
        out.append(Finding("high", "EXTERNAL_LINK", "xl/externalLinks/", "외부 통합 문서 링크가 있음"))

    wb = load_workbook(p)
    for ws in wb.worksheets:
        if ws.sheet_state != "visible":
            sev = "high" if ws.sheet_state == "veryHidden" else "medium"
            out.append(Finding(sev, "HIDDEN_SHEET", ws.title, f"시트 상태: {ws.sheet_state}"))
        hidden_rows = {r for r, d in ws.row_dimensions.items() if d.hidden}
        hidden_cols: set[int] = set()
        for key, d in ws.column_dimensions.items():
            if d.hidden:
                lo = d.min or column_index_from_string(key)
                hidden_cols.update(range(lo, (d.max or lo) + 1))
        seen: set[str] = set()

        def add(sev: str, code: str, loc: str, detail: str, title: str = ws.title) -> None:
            out.append(Finding(sev, code, f"{title}!{loc}", detail))

        for row in ws.iter_rows():
            for cell in row:
                loc = cell.coordinate
                if cell.comment and cell.comment.text:
                    phrase = _has_phrase(cell.comment.text)
                    if phrase:
                        add("high", "COMMENT_INSTRUCTION", loc, f"메모에 지시성 문구 '{phrase}'")
                v = cell.value
                if v is None or str(v).strip() == "":
                    continue
                text = str(v)
                if cell.row in hidden_rows and f"r{cell.row}" not in seen:
                    seen.add(f"r{cell.row}")
                    add("medium", "HIDDEN_ROW", str(cell.row), "숨겨진 행에 값이 있음")
                if cell.column in hidden_cols and f"c{cell.column}" not in seen:
                    seen.add(f"c{cell.column}")
                    add("medium", "HIDDEN_COLUMN", cell.column_letter, "숨겨진 열에 값이 있음")
                color = cell.font.color
                if (_is_white(color) and not _is_dark_solid(cell.fill)) or _same_color(color, cell.fill):
                    add("high", "HIDDEN_TEXT_COLOR", loc, f"배경과 같거나 흰 글씨: {_snippet(text)}")
                if cell.font.sz is not None and cell.font.sz <= 2:
                    add("high", "TINY_FONT", loc, f"글자 크기 {cell.font.sz}: {_snippet(text)}")
                phrase = _has_phrase(text)
                if phrase:
                    add("high", "PROMPT_INJECTION", loc, f"주입 의심 문구 '{phrase}': {_snippet(text)}")
                if text[0] in "=+-@":
                    for rx, sev in _FORMULA_KEYS:
                        if rx.search(text):
                            add(sev, "FORMULA_INJECTION", loc, f"위험 수식 패턴: {_snippet(text)}")
                            break
    return out
