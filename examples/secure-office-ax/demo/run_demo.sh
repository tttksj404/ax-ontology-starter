#!/usr/bin/env bash
# 기밀 등급 계약서·엑셀을 실제 프런티어 모델(Claude CLI)로 처리하는 시연.
# claude CLI가 없으면 --dry-run(가짜 모델)으로 같은 파이프라인을 돌린다.
set -euo pipefail
cd "$(dirname "$0")"
VIA="--via-claude-cli"; command -v claude >/dev/null || VIA="--dry-run"
ROUTES=../samples/frontier_routes.example.json
python make_ledger.py
mkdir -p out

echo "== 1. 기밀 계약서 검토 (ABSTRACT 변환 후 프런티어) =="
soa frontier-legal 계약서_기밀.txt --checklist 체크리스트.txt --routes "$ROUTES" --route claude-global \
  --class secret $VIA --terms 이름목록.txt --dump-sent out/전송본_계약서.txt \
  --vault out/vault.json --audit out/audit.jsonl > out/계약서_검토결과.json
echo "결과: out/계약서_검토결과.json / 실제 전송본: out/전송본_계약서.txt"

echo "== 2. 기밀 엑셀 집계 (SCHEMA_ONLY: 프런티어는 코드만 작성, 실행은 사내) =="
soa frontier-excel 고객원장_기밀.xlsx out/집계결과.xlsx --sheet 원장 \
  --instruction "연체일수 30일 이상인 고객만 골라 지점별로 고객 수와 대출잔액 합계를 집계해라. 결과 행은 지점, 연체고객수, 연체잔액합계 열을 가진다." \
  --routes "$ROUTES" --route claude-global --class secret $VIA --dump-sent out/전송본_엑셀.txt \
  --vault out/vault.json --audit out/audit.jsonl
soa audit-verify out/audit.jsonl
