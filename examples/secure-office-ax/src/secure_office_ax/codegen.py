"""데이터는 안에 두고 지능만 들여온다: 스키마만 보내 변환 코드를 받고, 실제 행에는 로컬에서만 돌린다."""

from __future__ import annotations

import ast
import json
import os
import random
import re
import subprocess
import sys
import tempfile
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from typing import Any

from openpyxl import load_workbook

from .audit import AuditLog, sha256_hex
from .llm import ChatModel
from .xlsx_guard import sanitize_cell_value

RESULT_SHEET = "AI_변환결과"
ALLOWED_IMPORTS = frozenset(
    {"math", "statistics", "re", "datetime", "decimal", "collections", "itertools", "functools", "string"}
)
FORBIDDEN_NAMES = frozenset(
    {
        "open",
        "exec",
        "eval",
        "compile",
        "__import__",
        "globals",
        "locals",
        "vars",
        "getattr",
        "setattr",
        "delattr",
        "input",
        "breakpoint",
        "help",
        "exit",
        "quit",
        "memoryview",
    }
)


class UnsafeCode(Exception):
    """모델이 만든 코드가 허용 규칙을 어겼다."""


class TransformError(Exception):
    """변환 코드 실행 실패."""


class LeakDetected(Exception):
    """프롬프트에 실제 셀 값이 섞여 있어 전송 전에 중단했다."""


@dataclass(frozen=True)
class ColumnInfo:
    name: str
    inferred_type: str  # int | float | str | date | bool | empty
    null_ratio: float
    example_shape: str


@dataclass(frozen=True)
class SheetSchema:
    sheet: str
    columns: list[ColumnInfo]
    rows: int = 0


@dataclass
class CodegenReport:
    rows_in: int
    rows_out: int
    code_sha256: str
    prompt_contained_real_values: bool
    code_path: Path = field(default_factory=Path)


def _shape(value: Any) -> str:
    """값의 형식 패턴(숫자 9, 영문 A, 한글 가, 문장부호 유지). 실제 문자는 담지 않는다."""
    text = value.isoformat() if isinstance(value, (datetime, date)) else str(value)
    out = []
    for ch in text:
        if ch.isdigit():
            out.append("9")
        elif "가" <= ch <= "힣":
            out.append("가")
        elif ch.isalpha():
            out.append("A")
        else:
            out.append(ch)
    return "".join(out)[:20]


def _type_of(value: Any) -> str:
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "float"
    if isinstance(value, (datetime, date)):
        return "date"
    return "str"


def _is_blank(v: Any) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())


def read_rows(path: str | os.PathLike[str], sheet: str, max_rows: int | None = None) -> list[dict[str, Any]]:
    """1행을 헤더로 보고 데이터 행을 dict 목록으로 읽는다(완전히 빈 행은 건너뛴다)."""
    wb = load_workbook(path, read_only=True, data_only=True)
    try:
        if sheet not in wb.sheetnames:
            raise ValueError(f"시트를 찾을 수 없다: {sheet} (있는 시트: {wb.sheetnames})")
        it = wb[sheet].iter_rows(values_only=True)
        header = next(it, ())
        names = [(i, str(h).strip()) for i, h in enumerate(header) if not _is_blank(h)]
        rows: list[dict[str, Any]] = []
        for raw in it:
            if max_rows is not None and len(rows) >= max_rows:
                break
            row = {n: (raw[i] if i < len(raw) else None) for i, n in names}
            if all(_is_blank(v) for v in row.values()):
                continue
            rows.append(row)
        return rows
    finally:
        wb.close()


def describe_sheet(path: str | os.PathLike[str], sheet: str, max_rows: int | None = None) -> SheetSchema:
    """열 이름·추정 타입·결측 비율·형식 패턴만 뽑는다. 실제 셀 값은 담지 않는다."""
    rows = read_rows(path, sheet, max_rows)
    wb = load_workbook(path, read_only=True)
    try:
        header = next(wb[sheet].iter_rows(values_only=True), ())
    finally:
        wb.close()
    cols: list[ColumnInfo] = []
    for h in header:
        if _is_blank(h):
            continue
        name = str(h).strip()
        vals = [r.get(name) for r in rows]
        present = [v for v in vals if not _is_blank(v)]
        types = {_type_of(v) for v in present}
        if not present:
            kind = "empty"
        elif types == {"int", "float"}:
            kind = "float"
        else:
            kind = types.pop() if len(types) == 1 else "str"
        ratio = round(1 - len(present) / len(vals), 3) if vals else 0.0
        cols.append(ColumnInfo(name, kind, ratio, _shape(present[0]) if present else ""))
    return SheetSchema(sheet, cols, len(rows))


_HANGUL, _LETTERS, _DIGITS = "가나다라마바사", "ABCDEFG", "0123456789"


def _fake_from_shape(shape: str, rng: random.Random) -> str:
    out = []
    for ch in shape:
        if ch == "9":
            out.append(rng.choice(_DIGITS))
        elif ch == "가":
            out.append(rng.choice(_HANGUL))
        elif ch == "A":
            out.append(rng.choice(_LETTERS))
        else:
            out.append(ch)
    return "".join(out)


def synthetic_rows(schema: SheetSchema, n: int = 3, seed: int = 0) -> list[dict[str, Any]]:
    """스키마에 맞춘 가짜 행. 같은 seed면 항상 같은 결과다."""
    rng = random.Random(seed)  # noqa: S311
    rows: list[dict[str, Any]] = []
    for _ in range(n):
        row: dict[str, Any] = {}
        for c in schema.columns:
            shape = c.example_shape or "가가가"
            if c.inferred_type == "empty":
                row[c.name] = None
            elif c.inferred_type == "bool":
                row[c.name] = rng.choice([True, False])
            elif c.inferred_type == "int":
                row[c.name] = (
                    int(_fake_from_shape(shape, rng).replace("-", "") or 0)
                    if shape.isdigit()
                    else rng.randrange(1, 1000)
                )
            elif c.inferred_type == "float":
                row[c.name] = round(rng.uniform(1, 1000), 2)
            elif c.inferred_type == "date":
                row[c.name] = (date(2020, 1, 1) + timedelta(days=rng.randrange(0, 1500))).isoformat()
            else:
                row[c.name] = _fake_from_shape(shape, rng)
        rows.append(row)
    return rows


CODEGEN_SYSTEM = (
    "너는 파이썬 코드 생성기다. 실제 데이터는 볼 수 없고 열 스키마와 가짜 예시 행만 받는다. "
    "정확히 `def transform(rows: list[dict]) -> list[dict]:` 함수 하나만 파이썬 코드로 출력한다. "
    f"허용 모듈: {', '.join(sorted(ALLOWED_IMPORTS))}. "
    "파일·네트워크·eval/exec·밑줄로 시작하는 속성은 쓰지 않는다. "
    "각 행은 열 이름을 키로 하는 dict이며 값은 None일 수 있다. 설명은 쓰지 않는다."
)


def build_prompt(schema: SheetSchema, instruction: str, seed: int = 0) -> tuple[str, str]:
    cols = "\n".join(
        f"- {c.name}: type={c.inferred_type}, null_ratio={c.null_ratio}, shape={c.example_shape!r}"
        for c in schema.columns
    )
    sample = json.dumps(synthetic_rows(schema, 3, seed), ensure_ascii=False, indent=1)
    user = (
        f"[작업 지시]\n{instruction}\n\n[열 스키마] (총 {schema.rows}행)\n{cols}\n\n[가짜 예시 행]\n{sample}"
    )
    return CODEGEN_SYSTEM, user


_FENCE = re.compile(r"```(?:python|py)?[ \t]*\n(.*?)```", re.S)


def extract_code(reply: str) -> str:
    m = _FENCE.search(reply)
    return (m.group(1) if m else reply).strip()


def request_transform_code(
    schema: SheetSchema,
    instruction: str,
    model: ChatModel,
    seed: int = 0,
    guard: Callable[[str], None] | None = None,
) -> str:
    """스키마+가짜 행만 보내 변환 코드를 받는다. guard가 있으면 전송 직전에 프롬프트를 검사한다."""
    system, user = build_prompt(schema, instruction, seed)
    if guard is not None:
        guard(system + "\n" + user)
    return extract_code(model.chat(system, user))


def validate_code(code: str) -> None:
    """ast로 허용 규칙을 검사한다. 위반하면 UnsafeCode."""
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        raise UnsafeCode(f"구문 오류: {e.msg}") from e
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] not in ALLOWED_IMPORTS:
                    raise UnsafeCode(f"허용되지 않은 import: {a.name}")
        elif isinstance(node, ast.ImportFrom):
            if node.level or (node.module or "").split(".")[0] not in ALLOWED_IMPORTS:
                raise UnsafeCode(f"허용되지 않은 import: {node.module}")
        elif isinstance(node, ast.Name):
            if node.id in FORBIDDEN_NAMES or node.id.startswith("__"):
                raise UnsafeCode(f"금지된 이름: {node.id}")
        elif isinstance(node, ast.Attribute):
            if node.attr.startswith("_"):
                raise UnsafeCode(f"밑줄로 시작하는 속성 금지: {node.attr}")
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            raise UnsafeCode("global/nonlocal 금지")
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and "__" in node.value:
            raise UnsafeCode("문자열에 '__'를 쓸 수 없다")
    if not any(isinstance(n, ast.FunctionDef) and n.name == "transform" for n in tree.body):
        raise UnsafeCode("최상위 함수 transform이 없다")


_RUNNER = """
import io, json, sys
payload = json.loads(sys.stdin.read())
real_out = sys.stdout
sys.stdout = io.StringIO()
ns = {"__name__": "sandbox"}
exec(compile(payload["code"], "transform.py", "exec"), ns)
result = ns["transform"](payload["rows"])
real_out.write(json.dumps(result, ensure_ascii=False, default=str))
"""


def _json_default(o: Any) -> str:
    if isinstance(o, (datetime, date)):
        return o.isoformat()
    if isinstance(o, Decimal):
        return str(o)
    return str(o)


def _limits(timeout: int) -> Callable[[], None]:
    def apply() -> None:
        import resource  # noqa: PLC0415

        for name, value in (
            ("RLIMIT_CPU", (timeout, timeout)),
            ("RLIMIT_AS", (1 << 30, 1 << 30)),
            ("RLIMIT_NOFILE", (16, 16)),
            ("RLIMIT_FSIZE", (0, 0)),
        ):
            try:
                resource.setrlimit(getattr(resource, name), value)
            except (ValueError, OSError, AttributeError):
                continue  # macOS 등에서 지원하지 않는 한도는 건너뛴다

    return apply


def run_transform(code: str, rows: list[dict[str, Any]], timeout: int = 20) -> list[dict[str, Any]]:
    """검증한 코드를 별도 프로세스에서 실행한다(빈 환경, 임시 폴더, 자원 제한, 시간 제한)."""
    validate_code(code)
    payload = json.dumps({"code": code, "rows": rows}, ensure_ascii=False, default=_json_default)
    with tempfile.TemporaryDirectory() as tmp:
        try:
            proc = subprocess.run(  # noqa: S603
                [sys.executable, "-I", "-S", "-c", _RUNNER],
                input=payload,
                capture_output=True,
                text=True,
                encoding="utf-8",
                timeout=timeout,
                cwd=tmp,
                env={"PYTHONIOENCODING": "utf-8"},
                preexec_fn=_limits(timeout) if os.name == "posix" else None,
                check=False,
            )
        except subprocess.TimeoutExpired as e:
            raise TransformError(f"변환 코드가 {timeout}초 안에 끝나지 않았다") from e
    if proc.returncode != 0:
        raise TransformError(f"변환 코드 실행 실패: {proc.stderr[-500:]}")
    try:
        result = json.loads(proc.stdout)
    except json.JSONDecodeError as e:
        raise TransformError("변환 결과가 JSON이 아니다") from e
    if not isinstance(result, list) or not all(isinstance(r, dict) for r in result):
        raise TransformError("transform은 list[dict]를 돌려줘야 한다")
    return result


def _real_strings(rows: list[dict[str, Any]]) -> set[str]:
    return {v.strip() for r in rows for v in r.values() if isinstance(v, str) and len(v.strip()) >= 4}


def apply_codegen_to_workbook(
    in_path: str | os.PathLike[str],
    out_path: str | os.PathLike[str],
    sheet: str,
    instruction: str,
    model: ChatModel,
    audit: AuditLog,
    timeout: int = 20,
) -> CodegenReport:
    """스키마만 보내 코드를 받고, 실제 행에는 로컬에서만 실행해 새 시트 AI_변환결과에 쓴다."""
    src, dst = Path(in_path).resolve(), Path(out_path).resolve()
    if src == dst:
        raise ValueError("입력과 출력 경로가 같다. 원본은 덮어쓰지 않는다.")
    schema = describe_sheet(src, sheet)
    rows = read_rows(src, sheet)
    real = _real_strings(rows)

    def guard(prompt: str) -> None:
        if any(s in prompt for s in real):
            raise LeakDetected("프롬프트에 실제 셀 값이 들어 있어 전송을 중단했다")

    code = ""
    for seed in range(10):  # 가짜 값이 우연히 실제 값과 겹치면 seed를 바꿔 다시 만든다
        try:
            code = request_transform_code(schema, instruction, model, seed, guard)
            break
        except LeakDetected:
            if seed == 9:
                raise
    system, user = build_prompt(schema, instruction, seed)
    audit.record(
        "codegen", "request_code", system + "\n" + user, code, model=model.model, meta={"rows_in": len(rows)}
    )
    validate_code(code)
    report = _execute_and_write(src, dst, rows, code, model.model, audit, timeout)
    save_recipe(dst.with_suffix(".recipe.json"), schema, instruction, code, model.model)
    return report


def _execute_and_write(
    src: Path,
    dst: Path,
    rows: list[dict[str, Any]],
    code: str,
    model_name: str,
    audit: AuditLog,
    timeout: int,
) -> CodegenReport:
    out_rows = run_transform(code, rows, timeout)
    wb = load_workbook(src)
    if RESULT_SHEET in wb.sheetnames:
        del wb[RESULT_SHEET]
    ws = wb.create_sheet(RESULT_SHEET)
    headers: list[str] = []
    for r in out_rows:
        headers += [k for k in r if k not in headers]
    ws.append(headers)
    for r in out_rows:
        ws.append([sanitize_cell_value(_cell(r.get(h))) for h in headers])
    dst.parent.mkdir(parents=True, exist_ok=True)
    wb.save(dst)
    code_path = dst.with_suffix(".transform.py")
    code_path.write_text(code + "\n", encoding="utf-8")
    digest = sha256_hex(code)
    audit.record(
        "codegen",
        "run_transform",
        code,
        json.dumps(out_rows, ensure_ascii=False, default=str),
        model=model_name,
        meta={"rows_in": len(rows), "rows_out": len(out_rows)},
    )
    return CodegenReport(len(rows), len(out_rows), digest, False, code_path)


class RecipeMismatch(Exception):
    """레시피가 변조됐거나 입력 시트 구조가 레시피와 다르다."""


def _columns(schema: SheetSchema) -> list[list[str]]:
    return [[c.name, c.inferred_type] for c in schema.columns]


def save_recipe(path: Path, schema: SheetSchema, instruction: str, code: str, model_name: str) -> None:
    """검증을 통과한 변환 코드를 재사용 레시피로 남긴다(실제 값 없음: 열 이름·타입·코드만)."""
    recipe = {
        "format": "soa-recipe/1",
        "instruction": instruction,
        "columns": _columns(schema),
        "code": code,
        "code_sha256": sha256_hex(code),
        "model": model_name,
        "created": datetime.now().astimezone().isoformat(timespec="seconds"),
    }
    path.write_text(json.dumps(recipe, ensure_ascii=False, indent=1), encoding="utf-8")


def run_recipe(
    recipe_path: str | os.PathLike[str],
    in_path: str | os.PathLike[str],
    out_path: str | os.PathLike[str],
    sheet: str,
    audit: AuditLog,
    expect_sha: str | None = None,
    timeout: int = 20,
) -> CodegenReport:
    """모델 호출 없이 승인된 레시피를 새 파일에 다시 적용한다(완전 오프라인)."""
    recipe = json.loads(Path(recipe_path).read_text(encoding="utf-8"))
    code = str(recipe.get("code", ""))
    digest = sha256_hex(code)
    if recipe.get("format") != "soa-recipe/1" or digest != recipe.get("code_sha256"):
        raise RecipeMismatch("레시피 코드와 기록된 해시가 다르다(변조 의심)")
    if expect_sha and not digest.startswith(expect_sha.lower()):
        raise RecipeMismatch("승인된 해시와 레시피 코드 해시가 다르다")
    src, dst = Path(in_path).resolve(), Path(out_path).resolve()
    if src == dst:
        raise ValueError("입력과 출력 경로가 같다. 원본은 덮어쓰지 않는다.")
    schema = describe_sheet(src, sheet)
    got, want = _columns(schema), recipe.get("columns")
    if [c[0] for c in got] != [c[0] for c in want]:
        raise RecipeMismatch(
            f"열 구성이 레시피와 다르다: 레시피 {[c[0] for c in want]} / 입력 {[c[0] for c in got]}"
        )
    validate_code(code)
    rows = read_rows(src, sheet)
    return _execute_and_write(src, dst, rows, code, f"recipe:{digest[:12]}", audit, timeout)


def _cell(v: Any) -> Any:
    return v if v is None or isinstance(v, (str, int, float, bool)) else json.dumps(v, ensure_ascii=False)


class DryRunCodeModel:
    """--dry-run용 가짜 모델: 첫 문자열 열의 길이를 '비고_길이'로 붙이는 변환 코드를 돌려준다."""

    model = "dry-run-codegen"

    def __init__(self, column: str) -> None:
        self.column = column

    def chat(self, system: str, user: str, temperature: float = 0.0) -> str:
        return (
            "```python\n"
            "def transform(rows):\n"
            "    out = []\n"
            "    for r in rows:\n"
            "        r = dict(r)\n"
            f"        v = r.get({self.column!r})\n"
            '        r["비고_길이"] = len(v) if isinstance(v, str) else 0\n'
            "        out.append(r)\n"
            "    return out\n"
            "```"
        )

    def json_chat(self, system: str, user: str, temperature: float = 0.0) -> dict[str, Any]:
        raise NotImplementedError


def first_str_column(schema: SheetSchema) -> str:
    return next((c.name for c in schema.columns if c.inferred_type == "str"), schema.columns[0].name)
