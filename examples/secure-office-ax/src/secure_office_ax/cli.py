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
from urllib.parse import urlparse

from .audit import AuditLog
from .codegen import (
    DryRunCodeModel,
    LeakDetected,
    RecipeMismatch,
    TransformError,
    UnsafeCode,
    apply_codegen_to_workbook,
    describe_sheet,
    first_str_column,
    run_recipe,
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
    route_caller,
    workbook_level,
)
from .legal_ax import review_contract, verify_citations
from .llm import ChatModel, EgressBlocked, LLMError, LocalLLM, RuleBasedLLM
from .pii import PiiVault, find_pii
from .playbook import (
    DryRunPlaybookModel,
    PlaybookError,
    build_playbook,
    guides_for,
    load_playbook,
    write_playbook,
)
from .pouch import (
    OutboxTransport,
    PendingExport,
    PouchError,
    answer_request,
    load_reply,
    mark_done,
    write_request,
)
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
    audit = AuditLog(args.audit)
    if args.mode == "codegen":
        # 온프레미스: 스키마만 로컬 모델에 보내 변환 코드를 받고, 실제 행은 로컬에서만 돌린 뒤
        # 재사용 레시피를 남긴다. 데이터는 이 PC 밖으로 나가지 않는다.
        model = (
            DryRunCodeModel(first_str_column(describe_sheet(args.input, args.sheet)))
            if args.dry_run
            else LocalLLM(args.base_url, args.model)  # 비로컬 호스트면 여기서 바로 차단된다
        )
        rep = apply_codegen_to_workbook(args.input, args.output, args.sheet, args.instruction, model, audit)
        print(f"입력 {rep.rows_in}행 -> 출력 {rep.rows_out}행, 코드 sha256 {rep.code_sha256[:16]}…")
        print(f"변환 코드 저장: {rep.code_path}")
        print(
            f"재사용 레시피: {Path(args.output).with_suffix('.recipe.json')} "
            "(soa recipe-run으로 모델 호출 없이 반복 실행)"
        )
        return 0
    cols = [c.strip() for c in (args.cols or "").split(",") if c.strip()]
    if not cols:
        raise ValueError("--mode rows에는 --cols가 필요하다")
    model = _model(args)  # 허용되지 않은 호스트면 여기서 바로 차단된다
    vault = _vault(args.vault)
    try:
        report = process_workbook(
            args.input,
            args.output,
            args.sheet,
            cols,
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


def cmd_model_check(args: argparse.Namespace) -> int:
    """온프레미스: 로컬 모델 엔드포인트가 응답하는지, 호스트가 로컬인지 확인한다."""
    llm = LocalLLM(args.base_url, args.model)  # 비로컬 호스트면 EgressBlocked
    reply = llm.chat("너는 한국어로 한 문장만 답한다.", "확인용: 숫자 2 더하기 3의 값만 써라.")
    host = urlparse(llm.base_url).hostname
    print(f"로컬 모델 응답 OK · 엔드포인트 {llm.base_url} (호스트 {host}) · 모델 {llm.model}")
    print(f"응답 미리보기: {reply[:80]}")
    print("이 호출은 로컬 구간에서만 이뤄진다(인터넷·망연계·승인·외부 전송 없음).")
    return 0


def _read_checklist(path: str) -> list[str]:
    return [
        ln.strip()
        for ln in Path(path).read_text(encoding="utf-8").splitlines()
        if ln.strip() and not ln.lstrip().startswith("#")
    ]


def _checklist_and_guides(args: argparse.Namespace) -> tuple[list[str], dict[str, str] | None]:
    """체크리스트와, --playbook이 있으면 해시를 검사한 항목별 검토 기준."""
    if args.playbook_sha and not args.playbook:
        raise ValueError("--playbook-sha에는 --playbook이 필요하다")
    pb = load_playbook(args.playbook, args.playbook_sha) if args.playbook else None
    if args.checklist:
        checklist = _read_checklist(args.checklist)
    elif pb is not None:
        checklist = [e["item"] for e in pb["items"]]
    else:
        raise ValueError("--checklist 또는 --playbook이 필요하다")
    if pb is None:
        return checklist, None
    guides, missing = guides_for(pb, checklist)
    print(
        f"플레이북 적용: sha256 {pb['sha256'][:16]}… · 기준 있는 항목 {len(guides)}/{len(checklist)}",
        file=sys.stderr,
    )
    if missing:
        print(f"[알림] 플레이북에 없는 항목은 기준 없이 검토한다: {missing}", file=sys.stderr)
    if not args.playbook_sha:
        print("[알림] 운영에서는 결재한 해시를 --playbook-sha로 고정한다", file=sys.stderr)
    return checklist, guides


def cmd_legal(args: argparse.Namespace) -> int:
    model = _model(args)
    text = Path(args.contract).read_text(encoding="utf-8")
    checklist, guides = _checklist_and_guides(args)
    vault, audit = _vault(args.vault), AuditLog(args.audit)
    try:
        results = review_contract(text, checklist, model, vault, audit, guides)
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


def _pouch_mode(args: argparse.Namespace) -> str:
    if getattr(args, "pouch_reply", None):
        if not args.pouch:
            raise ValueError("--pouch-reply에는 반출 때 쓴 --pouch 폴더(장부)가 필요하다")
        return "import"
    return "export" if getattr(args, "pouch", None) else ""


def _pouch_meta(args: argparse.Namespace, route: FrontierRoute, level: TransformLevel, task: str) -> dict:
    return {
        "task": task,
        "data_class": args.data_class,
        "level": str(level),
        "route": route.name,
        "route_model": route.model,
    }


def cmd_frontier_excel(args: argparse.Namespace) -> int:
    route, dc = _route(args), DataClass(args.data_class)
    level = workbook_level(dc, args.mode)
    vault, audit = _vault(args.vault), AuditLog(args.audit)
    transport: Callable[[str, str], str] | None = None
    mode, reply = _pouch_mode(args), None
    if mode and level != TransformLevel.SCHEMA_ONLY:
        raise ValueError("망연계 반출은 코드 생성(SCHEMA_ONLY) 모드만 지원한다. --mode codegen을 쓴다.")
    if mode == "export":
        transport = OutboxTransport()
    elif mode == "import":
        transport, reply = load_reply(Path(args.pouch), Path(args.pouch_reply))
    elif args.dry_run:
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
            try:
                rep = apply_codegen_to_workbook(
                    args.input, args.output, args.sheet, args.instruction, model, audit
                )
            except PendingExport:
                if not isinstance(transport, OutboxTransport):
                    raise
                pkg = write_request(
                    Path(args.pouch),
                    transport.requests,
                    _pouch_meta(args, route, level, "excel-codegen"),
                    "code",
                )
                print(f"반출 패키지: {pkg}")
                print(f"승인자 검토지: {pkg.with_suffix('.review.txt')}")
                print(
                    "승인된 망연계로 반출 → 인터넷 구간에서 soa pouch-answer → "
                    "응답 파일 반입 후 --pouch-reply로 재실행"
                )
                return 0
            if reply is not None:
                mark_done(Path(args.pouch), reply["request_id"], str(reply.get("model")))
                print(f"반입 응답 사용: 요청 {reply['request_id'][:12]} · 응답 모델 {reply.get('model')}")
            print(f"입력 {rep.rows_in}행 -> 출력 {rep.rows_out}행, 코드 sha256 {rep.code_sha256[:16]}…")
            print(f"프롬프트에 실제 값 포함: {rep.prompt_contained_real_values}")
            print(f"변환 코드 저장: {rep.code_path}")
            print(
                f"재사용 레시피: {Path(args.output).with_suffix('.recipe.json')} "
                "(soa recipe-run으로 오프라인 반복 실행)"
            )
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
    checklist, guides = _checklist_and_guides(args)
    vault, audit = _vault(args.vault), AuditLog(args.audit)
    transport: Callable[[str, str], str] | None = None
    mode, reply = _pouch_mode(args), None
    if mode == "export":
        transport = OutboxTransport(stub=_PENDING_STUB)
    elif mode == "import":
        transport, reply = load_reply(Path(args.pouch), Path(args.pouch_reply))
    elif args.dry_run:
        dry = RuleBasedLLM()
        transport = lambda system, user: json.dumps(dry.json_chat(system, user), ensure_ascii=False)  # noqa: E731
    gateway = _frontier_gateway(args, route, vault, audit, transport)
    try:
        results = review_contract(text, checklist, FrontierChat(gateway, dc), vault, audit, guides)
    finally:
        vault.save(args.vault)
    if mode == "export":
        if not isinstance(transport, OutboxTransport):
            raise TypeError("반출 모드 transport가 아니다")
        level = gateway.last_level or choose_level(dc, route)
        pkg = write_request(
            Path(args.pouch), transport.requests, _pouch_meta(args, route, level, "legal"), "json"
        )
        print(f"반출 패키지: {pkg}", file=sys.stderr)
        print(f"승인자 검토지: {pkg.with_suffix('.review.txt')}", file=sys.stderr)
        return 0
    if reply is not None:
        mark_done(Path(args.pouch), reply["request_id"], str(reply.get("model")))
    out: dict[str, object] = {"results": [asdict(r) for r in results]}
    if args.corpus:
        corpus = [p.read_text(encoding="utf-8") for p in sorted(Path(args.corpus).glob("*.txt"))]
        answer = "\n".join(f"{r.quote}\n{r.comment}" for r in results)
        out["citations"] = verify_citations(answer, corpus)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    print(_level_line(choose_level(dc, route), gateway), file=sys.stderr)
    return 0


_PENDING_STUB = json.dumps(
    {"found": False, "quote": "", "risk": "pending", "comment": "반출 대기"}, ensure_ascii=False
)


def cmd_pouch_answer(args: argparse.Namespace) -> int:
    """인터넷 구간 전용: 반입된 요청 패키지를 프런티어로 보내 응답 패키지를 만든다."""
    req = Path(args.request)
    pkg = json.loads(req.read_text(encoding="utf-8"))
    level = str((pkg.get("meta") or {}).get("level", ""))
    if args.via_claude_cli:
        call: Callable[[str, str], str] = ClaudeCliTransport(model=args.cli_model)
    elif args.dry_run:
        call = lambda system, user: _PENDING_STUB  # noqa: E731
    else:
        if not (args.routes and args.route):
            raise ValueError("--routes와 --route, 또는 --via-claude-cli가 필요하다")
        call = route_caller(_route(args))

    def pii_check(text: str) -> list[str]:
        # 스키마 전용 요청은 일부러 만든 가짜 값(형식 예시)이 들어 있어 검사하지 않는다.
        return [] if level == str(TransformLevel.SCHEMA_ONLY) else [h.kind for h in find_pii(text)]

    label = args.cli_model or (
        "claude-cli" if args.via_claude_cli else "dry-run" if args.dry_run else args.route
    )
    reply = answer_request(req, call, label, pii_check)
    if isinstance(call, ClaudeCliTransport) and call.models_used:
        reply["model"] = ",".join(call.models_used)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(reply, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"응답 패키지: {out} · 요청 {len(pkg['requests'])}건 · 모델 {reply['model']}")
    return 0


def cmd_playbook_build(args: argparse.Namespace) -> int:
    """인터넷 구간 전용: 체크리스트 항목만 프런티어에 보내 플레이북과 결재자 검토지를 만든다."""
    checklist = _read_checklist(args.checklist)
    call: Callable[[str, str], str]
    if args.via_claude_cli:
        call, label = ClaudeCliTransport(model=args.cli_model), args.cli_model or "claude-cli"
    elif args.dry_run:
        call, label = DryRunPlaybookModel(), DryRunPlaybookModel.model
    else:
        if not (args.routes and args.route):
            raise ValueError("--routes와 --route, 또는 --via-claude-cli, --dry-run 중 하나가 필요하다")
        route = _route(args)
        call, label = route_caller(route), route.model
    pb = build_playbook(checklist, call, label)
    if isinstance(call, ClaudeCliTransport) and call.models_used:
        pb["model"] = ",".join(call.models_used)[:64]
    review = write_playbook(Path(args.out), pb)
    print(f"플레이북: {args.out} · 항목 {len(pb['items'])}개 · 작성 모델 {pb['model']}")
    print(f"결재자 검토지: {review}")
    print(f"내용 sha256: {pb['sha256']}")
    print(
        "승인된 망연계로 반입 → 폐쇄망: soa legal 계약서.txt --playbook <파일> --playbook-sha <해시 앞 16자>"
    )
    return 0


def cmd_recipe_run(args: argparse.Namespace) -> int:
    rep = run_recipe(args.recipe, args.input, args.output, args.sheet, AuditLog(args.audit), args.expect_sha)
    print(
        f"레시피 실행(모델 호출 없음): 입력 {rep.rows_in}행 -> 출력 {rep.rows_out}행, "
        f"코드 sha256 {rep.code_sha256[:16]}…"
    )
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

    sp = sub.add_parser("excel", help="엑셀을 온프레미스 로컬 모델로 처리(행 단위 또는 코드 생성)")
    sp.add_argument("input")
    sp.add_argument("output")
    sp.add_argument("--sheet", required=True)
    sp.add_argument(
        "--mode",
        choices=["rows", "codegen"],
        default="rows",
        help="rows: 열 값을 모델로 처리 / codegen: 스키마로 변환 코드를 받아 로컬 실행+레시피 저장",
    )
    sp.add_argument("--cols", help="--mode rows에서 처리할 헤더 이름(쉼표 구분)")
    sp.add_argument("--instruction", required=True)
    sp.add_argument("--allow-risky", action="store_true", help="high 위험이 있어도 진행")
    llm_opts(sp)
    sp.set_defaults(func=cmd_excel)

    sp = sub.add_parser("model-check", help="온프레미스 로컬 모델 연결·호스트 점검")
    sp.add_argument("--base-url", default="http://127.0.0.1:11434")
    sp.add_argument("--model", default="qwen3:8b")
    sp.set_defaults(func=cmd_model_check)

    def playbook_opts(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("--playbook", help="반입·승인된 검토 플레이북(soa playbook-build로 작성)")
        sp.add_argument("--playbook-sha", help="결재한 플레이북 sha256(앞부분 일치 확인)")

    sp = sub.add_parser("legal", help="계약서를 체크리스트로 점검(온프레미스 모델)")
    sp.add_argument("contract")
    sp.add_argument("--checklist", help="점검 항목 txt(생략하면 플레이북 항목 사용)")
    playbook_opts(sp)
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
        sp.add_argument(
            "--pouch", help="폐쇄망 모드: 호출 대신 망연계 반출 패키지를 이 폴더에 만든다(장부 포함)"
        )
        sp.add_argument("--pouch-reply", help="폐쇄망 모드: 반입한 응답 패키지로 실행(--pouch와 함께)")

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
    sp.add_argument("--checklist", help="점검 항목 txt(생략하면 플레이북 항목 사용)")
    playbook_opts(sp)
    sp.add_argument("--corpus", help="법령·판례 원문 txt 폴더(인용 검증용)")
    frontier_opts(sp)
    sp.set_defaults(func=cmd_frontier_legal)

    sp = sub.add_parser("pouch-answer", help="[인터넷 구간] 망연계 요청 패키지에 프런티어 응답을 만든다")
    sp.add_argument("request")
    sp.add_argument("--out", required=True)
    sp.add_argument("--routes")
    sp.add_argument("--route")
    sp.add_argument("--via-claude-cli", action="store_true")
    sp.add_argument("--cli-model")
    sp.add_argument("--dry-run", action="store_true")
    sp.set_defaults(func=cmd_pouch_answer)

    sp = sub.add_parser(
        "playbook-build", help="[인터넷 구간] 체크리스트만 보내 계약 검토 플레이북을 만든다(계약서 없음)"
    )
    sp.add_argument("--checklist", required=True)
    sp.add_argument("--out", required=True)
    sp.add_argument("--routes")
    sp.add_argument("--route")
    sp.add_argument("--via-claude-cli", action="store_true")
    sp.add_argument("--cli-model")
    sp.add_argument("--dry-run", action="store_true")
    sp.set_defaults(func=cmd_playbook_build)

    sp = sub.add_parser("recipe-run", help="승인된 변환 레시피를 모델 호출 없이 새 엑셀에 적용")
    sp.add_argument("recipe")
    sp.add_argument("input")
    sp.add_argument("output")
    sp.add_argument("--sheet", required=True)
    sp.add_argument("--expect-sha", help="보안팀이 승인한 코드 sha256(앞부분 일치 확인)")
    sp.add_argument("--audit", default=".soa/audit.jsonl")
    sp.set_defaults(func=cmd_recipe_run)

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
    except (
        ResidualPII,
        InjectionSuspected,
        LeakDetected,
        UnsafeCode,
        PouchError,
        RecipeMismatch,
        PlaybookError,
    ) as e:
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
