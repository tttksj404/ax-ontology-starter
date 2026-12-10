"""soa 명령줄 도구."""

from __future__ import annotations

import argparse
import json
import socket
import sys
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from typing import TextIO

from .audit import AuditLog
from .codegen import (
    DryRunCodeModel,
    LeakDetected,
    TransformError,
    UnsafeCode,
    apply_codegen_to_workbook,
    describe_sheet,
    first_str_column,
)
from .excel_ax import UnsafeWorkbook, process_workbook
from .frontier import (
    ClaudeCliTransport,
    DataClass,
    FrontierChat,
    FrontierGateway,
    FrontierRoute,
    InjectionSuspected,
    MissingKey,
    ResidualPII,
    TransformLevel,
    choose_level,
    load_routes,
    workbook_level,
)
from .legal_ax import review_contract, verify_citations
from .llm import ChatModel, EgressBlocked, LLMError, LocalLLM, RuleBasedLLM
from .pii import PiiVault
from .xlsx_guard import Finding, scan_workbook

EGRESS_TARGETS = (("1.1.1.1", 443), ("8.8.8.8", 53), ("api.openai.com", 443))


def _print_findings(findings: list[Finding], file: TextIO = sys.stdout) -> None:
    if not findings:
        print("발견된 위험 없음", file=file)
        return
    print(f"{'등급':<7}{'코드':<22}{'위치':<18}상세", file=file)
    for f in findings:
        print(f"{f.severity:<7}{f.code:<22}{f.location:<18}{f.detail}", file=file)


def _model(args: argparse.Namespace) -> ChatModel:
    return RuleBasedLLM() if args.dry_run else LocalLLM(args.base_url, args.model)


def _vault(path: str) -> PiiVault:
    return PiiVault.load(path) if Path(path).exists() else PiiVault()


def cmd_scan(args: argparse.Namespace) -> int:
    findings = scan_workbook(args.file)
    _print_findings(findings)
    return 2 if any(f.severity == "high" for f in findings) else 0


def cmd_excel(args: argparse.Namespace) -> int:
    model = _model(args)  # 허용되지 않은 호스트면 여기서 바로 차단된다
    vault, audit = _vault(args.vault), AuditLog(args.audit)
    try:
        report = process_workbook(
            args.input,
            args.output,
            args.sheet,
            [c.strip() for c in args.cols.split(",") if c.strip()],
            args.instruction,
            model,
            vault,
            audit,
            block_on_high=not args.allow_risky,
        )
    finally:
        vault.save(args.vault)
    _print_findings(report.findings)
    print(f"처리 행 {report.rows}건, 가린 개인정보 {report.masked_counts} -> {args.output}")
    return 0


def cmd_legal(args: argparse.Namespace) -> int:
    model = _model(args)
    text = Path(args.contract).read_text(encoding="utf-8")
    checklist = [
        ln.strip()
        for ln in Path(args.checklist).read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.lstrip().startswith("#")
    ]
    vault, audit = _vault(args.vault), AuditLog(args.audit)
    try:
        results = review_contract(text, checklist, model, vault, audit)
    finally:
        vault.save(args.vault)
    out: dict[str, object] = {"results": [asdict(r) for r in results]}
    if args.corpus:
        corpus = [p.read_text(encoding="utf-8") for p in sorted(Path(args.corpus).glob("*.txt"))]
        answer = "\n".join(f"{r.quote}\n{r.comment}" for r in results)
        out["citations"] = verify_citations(answer, corpus)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


def _route(args: argparse.Namespace) -> FrontierRoute:
    routes = load_routes(args.routes)
    if args.route not in routes:
        raise ValueError(f"경로를 찾을 수 없다: {args.route} (있는 경로: {sorted(routes)})")
    return routes[args.route]


def _level_line(planned: TransformLevel, gateway: FrontierGateway) -> str:
    used = gateway.last_level
    extra = f" (잔여 검사로 {used}까지 상향)" if used is not None and used != planned else ""
    via = ""
    if isinstance(gateway.transport, ClaudeCliTransport) and gateway.transport.models_used:
        via = f" · 호출 모델: {', '.join(gateway.transport.models_used)}"
    return f"변환 수준: {planned}{extra}{via}"


def _frontier_gateway(
    args: argparse.Namespace,
    route: FrontierRoute,
    vault: PiiVault,
    audit: AuditLog,
    transport: Callable[[str, str], str] | None,
) -> FrontierGateway:
    if getattr(args, "via_claude_cli", False) and transport is None:
        transport = ClaudeCliTransport(model=args.cli_model)
    if args.terms:
        terms = [t.strip() for t in Path(args.terms).read_text(encoding="utf-8").splitlines()]
        vault.add_terms([t for t in terms if t and not t.startswith("#")])
    hook = None
    if args.dump_sent:
        sent_path = Path(args.dump_sent)
        sent_path.parent.mkdir(parents=True, exist_ok=True)
        sent_path.write_text("", encoding="utf-8")

        def hook(system: str, text: str) -> None:
            with sent_path.open("a", encoding="utf-8") as fh:
                fh.write(f"=== SYSTEM ===\n{system}\n=== USER ===\n{text}\n\n")

    return FrontierGateway(route, vault, audit, transport=transport, sent_hook=hook)


def cmd_frontier_excel(args: argparse.Namespace) -> int:
    route, dc = _route(args), DataClass(args.data_class)
    level = workbook_level(dc, args.mode)
    vault, audit = _vault(args.vault), AuditLog(args.audit)
    transport = None
    if args.dry_run:
        schema = describe_sheet(args.input, args.sheet)
        dry = (
            DryRunCodeModel(first_str_column(schema))
            if level == TransformLevel.SCHEMA_ONLY
            else RuleBasedLLM()
        )
        transport = dry.chat
    gateway = _frontier_gateway(args, route, vault, audit, transport)
    model = FrontierChat(gateway, dc, level if level == TransformLevel.SCHEMA_ONLY else None)
    try:
        if level == TransformLevel.SCHEMA_ONLY:
            rep = apply_codegen_to_workbook(
                args.input, args.output, args.sheet, args.instruction, model, audit
            )
            print(f"입력 {rep.rows_in}행 -> 출력 {rep.rows_out}행, 코드 sha256 {rep.code_sha256[:16]}…")
            print(f"프롬프트에 실제 값 포함: {rep.prompt_contained_real_values}")
            print(f"변환 코드 저장: {rep.code_path}")
        else:
            cols = [c.strip() for c in (args.cols or "").split(",") if c.strip()]
            if not cols:
                raise ValueError("--mode rows에는 --cols가 필요하다")
            rep2 = process_workbook(
                args.input, args.output, args.sheet, cols, args.instruction, model, vault, audit
            )
            print(f"처리 행 {rep2.rows}건, 가린 개인정보 {rep2.masked_counts} -> {args.output}")
    finally:
        vault.save(args.vault)
    print(_level_line(level, gateway))
    return 0


def cmd_frontier_legal(args: argparse.Namespace) -> int:
    route, dc = _route(args), DataClass(args.data_class)
    text = Path(args.contract).read_text(encoding="utf-8")
    checklist = [
        ln.strip()
        for ln in Path(args.checklist).read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.lstrip().startswith("#")
    ]
    vault, audit = _vault(args.vault), AuditLog(args.audit)
    transport = None
    if args.dry_run:
        dry = RuleBasedLLM()
        transport = lambda system, user: json.dumps(dry.json_chat(system, user), ensure_ascii=False)  # noqa: E731
    gateway = _frontier_gateway(args, route, vault, audit, transport)
    try:
        results = review_contract(text, checklist, FrontierChat(gateway, dc), vault, audit)
    finally:
        vault.save(args.vault)
    out: dict[str, object] = {"results": [asdict(r) for r in results]}
    if args.corpus:
        corpus = [p.read_text(encoding="utf-8") for p in sorted(Path(args.corpus).glob("*.txt"))]
        answer = "\n".join(f"{r.quote}\n{r.comment}" for r in results)
        out["citations"] = verify_citations(answer, corpus)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    print(_level_line(choose_level(dc, route), gateway), file=sys.stderr)
    return 0


def cmd_route_check(args: argparse.Namespace) -> int:
    classes = [DataClass(args.data_class)] if args.data_class else list(DataClass)
    print(f"{'경로':<28}{'zdr':<6}" + "".join(f"{c.value:<12}" for c in classes))
    for r in load_routes(args.routes).values():
        levels = "".join(f"{choose_level(c, r).value:<12}" for c in classes)
        print(f"{r.name:<28}{'Y' if r.zdr else 'N':<6}{levels}")
    print("엑셀: sensitive/secret은 항상 SCHEMA_ONLY(코드 생성, 값 미전송). public/internal은 --mode로 선택")
    return 0


def cmd_egress_check(args: argparse.Namespace) -> int:
    reached = []
    for host, port in EGRESS_TARGETS:
        try:
            with socket.create_connection((host, port), timeout=2):
                reached.append(f"{host}:{port}")
        except OSError:
            pass
    if reached:
        print(f"FAIL: 외부 접속이 가능하다 -> {', '.join(reached)}")
        return 1
    print("PASS: 외부 3곳 모두 접속 실패(폐쇄망으로 확인)")
    return 0


def cmd_audit_verify(args: argparse.Namespace) -> int:
    ok = AuditLog(args.path).verify()
    print("OK: 감사 로그 무결성 확인" if ok else "FAIL: 감사 로그가 변조되었거나 손상됨")
    return 0 if ok else 1


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="soa", description="폐쇄망 로컬 LLM용 엑셀·법률 문서 보안 툴킷")
    sub = p.add_subparsers(dest="command", required=True)

    def llm_opts(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--base-url", default="http://127.0.0.1:11434")
        sp.add_argument("--model", default="qwen3:8b")
        sp.add_argument("--dry-run", action="store_true", help="규칙 기반 가짜 모델 사용(네트워크 없음)")
        sp.add_argument("--vault", default=".soa/vault.json")
        sp.add_argument("--audit", default=".soa/audit.jsonl")

    sp = sub.add_parser("scan", help="엑셀 위험 요소 검사(high가 있으면 종료 코드 2)")
    sp.add_argument("file")
    sp.set_defaults(func=cmd_scan)

    sp = sub.add_parser("excel", help="엑셀 열을 로컬 모델로 처리")
    sp.add_argument("input")
    sp.add_argument("output")
    sp.add_argument("--sheet", required=True)
    sp.add_argument("--cols", required=True, help="처리할 헤더 이름(쉼표 구분)")
    sp.add_argument("--instruction", required=True)
    sp.add_argument("--allow-risky", action="store_true", help="high 위험이 있어도 진행")
    llm_opts(sp)
    sp.set_defaults(func=cmd_excel)

    sp = sub.add_parser("legal", help="계약서를 체크리스트로 점검")
    sp.add_argument("contract")
    sp.add_argument("--checklist", required=True)
    sp.add_argument("--corpus", help="법령·판례 원문 txt 폴더(인용 검증용)")
    llm_opts(sp)
    sp.set_defaults(func=cmd_legal)

    def frontier_opts(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--routes", required=True, help="프런티어 경로 JSON 파일")
        sp.add_argument("--route", required=True, help="사용할 경로 이름")
        sp.add_argument(
            "--class",
            dest="data_class",
            default="internal",
            choices=[c.value for c in DataClass],
            help="데이터 등급(높을수록 더 강하게 변환한다. 거부하지 않는다)",
        )
        sp.add_argument(
            "--dry-run", action="store_true", help="네트워크·API 키 없이 가짜 모델로 파이프라인만 실행"
        )
        sp.add_argument("--vault", default=".soa/vault.json")
        sp.add_argument("--audit", default=".soa/audit.jsonl")
        sp.add_argument(
            "--via-claude-cli",
            action="store_true",
            help="HTTPS API 대신 설치된 claude CLI로 프런티어 호출(시연·개인 검증용)",
        )
        sp.add_argument("--cli-model", help="--via-claude-cli에서 쓸 모델(생략 시 CLI 기본값)")
        sp.add_argument("--terms", help="항상 토큰으로 바꿀 이름·회사명·프로젝트명 목록(한 줄에 하나)")
        sp.add_argument("--dump-sent", help="변환 후 프런티어로 실제 보낸 내용을 이 파일에 저장(검토용)")

    sp = sub.add_parser("frontier-excel", help="프런티어 모델로 엑셀 처리(코드 생성 또는 행 단위)")
    sp.add_argument("input")
    sp.add_argument("output")
    sp.add_argument("--sheet", required=True)
    sp.add_argument("--instruction", required=True)
    sp.add_argument("--mode", choices=["codegen", "rows"], default="codegen")
    sp.add_argument("--cols", help="--mode rows에서 처리할 헤더 이름(쉼표 구분)")
    frontier_opts(sp)
    sp.set_defaults(func=cmd_frontier_excel)

    sp = sub.add_parser("frontier-legal", help="프런티어 모델로 계약서 점검(등급별 변환)")
    sp.add_argument("contract")
    sp.add_argument("--checklist", required=True)
    sp.add_argument("--corpus", help="법령·판례 원문 txt 폴더(인용 검증용)")
    frontier_opts(sp)
    sp.set_defaults(func=cmd_frontier_legal)

    sp = sub.add_parser("route-check", help="경로별·등급별 적용 변환 수준 표")
    sp.add_argument("--routes", required=True)
    sp.add_argument("--class", dest="data_class", choices=[c.value for c in DataClass])
    sp.set_defaults(func=cmd_route_check)

    sp = sub.add_parser("egress-check", help="외부망 차단 여부 점검")
    sp.set_defaults(func=cmd_egress_check)

    sp = sub.add_parser("audit-verify", help="감사 로그 해시 체인 검증")
    sp.add_argument("path")
    sp.set_defaults(func=cmd_audit_verify)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except EgressBlocked as e:
        print(f"[차단] {e}", file=sys.stderr)
        return 3
    except UnsafeWorkbook as e:
        print(f"[중단] {e}", file=sys.stderr)
        _print_findings(e.findings, file=sys.stderr)
        return 2
    except (ResidualPII, InjectionSuspected, LeakDetected, UnsafeCode) as e:
        print(f"[차단] {e}", file=sys.stderr)
        return 4
    except MissingKey as e:
        print(f"[키 없음] {e}", file=sys.stderr)
        return 5
    except (ValueError, TypeError, OSError, LLMError, TransformError) as e:
        print(f"[오류] {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
