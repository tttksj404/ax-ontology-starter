"""soa 명령줄 도구."""

from __future__ import annotations

import argparse
import json
import socket
import sys
from dataclasses import asdict
from pathlib import Path
from typing import TextIO

from .audit import AuditLog
from .excel_ax import UnsafeWorkbook, process_workbook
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
    except (ValueError, OSError, LLMError) as e:
        print(f"[오류] {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
