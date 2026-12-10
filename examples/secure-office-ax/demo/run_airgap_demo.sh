#!/usr/bin/env bash
# 폐쇄망 왕복 시연. 두 폴더로 두 PC를 흉내 낸다.
#   inside/  = 폐쇄망 업무 PC (네트워크 호출 없음, 원문·대조표 보관)
#   outside/ = 인터넷 구간 PC (프런티어 호출, 원문 없음)
# 폴더 사이 cp는 회사의 승인된 망연계(자료전송) 절차 자리다. 실제로는 결재 후 전송한다.
set -euo pipefail
cd "$(dirname "$0")"
VIA="--via-claude-cli"; command -v claude >/dev/null || VIA="--dry-run"
ROUTES=../samples/frontier_routes.example.json
python make_ledger.py
rm -rf airgap && mkdir -p airgap/inside airgap/outside airgap/transfer_in airgap/transfer_out
IN=airgap/inside; OUT=airgap/outside
cp 계약서_기밀.txt 체크리스트.txt 이름목록.txt 고객원장_기밀.xlsx "$IN/"

echo "== [폐쇄망] 1. 기밀 계약서·고객원장 반출 패키지 생성 (호출 없음) =="
soa frontier-legal "$IN/계약서_기밀.txt" --checklist "$IN/체크리스트.txt" --routes "$ROUTES" --route claude-global \
  --class secret --terms "$IN/이름목록.txt" --vault "$IN/vault.json" --audit "$IN/audit.jsonl" --pouch "$IN/pouch"
soa frontier-excel "$IN/고객원장_기밀.xlsx" "$IN/out/집계결과.xlsx" --sheet 원장 \
  --instruction "연체일수 30일 이상인 고객만 골라 지점별로 고객 수와 대출잔액 합계를 집계해라. 결과 행은 지점, 연체고객수, 연체잔액합계 열을 가진다." \
  --routes "$ROUTES" --route claude-global --class secret --vault "$IN/vault.json" --audit "$IN/audit.jsonl" --pouch "$IN/pouch"

echo "== [망연계 반출] 보안 담당자가 *.review.txt 검토 후 승인 =="
cp "$IN"/pouch/outbox/req_*.json airgap/transfer_out/

echo "== [인터넷 구간] 2. 프런티어 응답 생성 =="
for r in airgap/transfer_out/req_*.json; do
  soa pouch-answer "$r" --out "airgap/transfer_in/$(basename "${r/req_/reply_}")" $VIA
done

echo "== [망연계 반입] 3. 응답 반입 후 폐쇄망에서 검증·복원·실행 =="
LEGAL_REQ=$(grep -l '"task": "legal"' "$IN"/pouch/outbox/req_*.json | grep -v review)
EXCEL_REQ=$(grep -l '"task": "excel-codegen"' "$IN"/pouch/outbox/req_*.json | grep -v review)
soa frontier-legal "$IN/계약서_기밀.txt" --checklist "$IN/체크리스트.txt" --routes "$ROUTES" --route claude-global \
  --class secret --terms "$IN/이름목록.txt" --vault "$IN/vault.json" --audit "$IN/audit.jsonl" --pouch "$IN/pouch" \
  --pouch-reply "airgap/transfer_in/$(basename "${LEGAL_REQ/req_/reply_}")" > "$IN/계약서_검토결과.json"
echo "계약서 검토 결과: $IN/계약서_검토결과.json"
soa frontier-excel "$IN/고객원장_기밀.xlsx" "$IN/out/집계결과.xlsx" --sheet 원장 \
  --instruction "연체일수 30일 이상인 고객만 골라 지점별로 고객 수와 대출잔액 합계를 집계해라. 결과 행은 지점, 연체고객수, 연체잔액합계 열을 가진다." \
  --routes "$ROUTES" --route claude-global --class secret --vault "$IN/vault.json" --audit "$IN/audit.jsonl" --pouch "$IN/pouch" \
  --pouch-reply "airgap/transfer_in/$(basename "${EXCEL_REQ/req_/reply_}")"

echo "== [폐쇄망] 4. 다음 달 원장에 승인 레시피 재사용 (모델·망연계 없음) =="
cp "$IN/고객원장_기밀.xlsx" "$IN/고객원장_다음달.xlsx"
soa recipe-run "$IN/out/집계결과.recipe.json" "$IN/고객원장_다음달.xlsx" "$IN/out/다음달_집계.xlsx" --sheet 원장 \
  --audit "$IN/audit.jsonl"
soa audit-verify "$IN/audit.jsonl"
