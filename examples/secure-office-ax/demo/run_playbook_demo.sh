#!/usr/bin/env bash
# 계약 검토 플레이북 시연: 프런티어는 체크리스트만 보고 기준을 만들고, 폐쇄망 모델이 적용한다.
#
#   bash run_playbook_demo.sh            # claude CLI가 있으면 실제 프런티어로 작성, 없으면 --dry-run
#   SOA_MODEL=qwen3:8b bash run_playbook_demo.sh   # 사내 모델이 떠 있으면 그 모델로 적용
#   SOA_DRY_BUILD=1 bash run_playbook_demo.sh      # 네트워크 없이 흐름만 확인
#
# 합성 계약서 3종(기밀·균형·모범)을 검토한다. 실제 기관 문서는 쓰지 않는다.
set -euo pipefail
cd "$(dirname "$0")"

OUT=out/playbook_demo
MODEL="${SOA_MODEL:-qwen3:8b}"
BASE_URL="${SOA_BASE_URL:-http://127.0.0.1:11434}"
mkdir -p "$OUT"
say() { printf '\n== %s ==\n' "$1"; }

say "1) [인터넷 구간] 체크리스트만 보내 플레이북 작성"
if [ "${SOA_DRY_BUILD:-0}" != 1 ] && command -v claude >/dev/null 2>&1; then
  BUILD=(--via-claude-cli)
else
  BUILD=(--dry-run)
fi
soa playbook-build --checklist 체크리스트.txt --out "$OUT/플레이북.json" "${BUILD[@]}" | tee "$OUT/build.txt"
SHA="$(sed -n 's/^내용 sha256: //p' "$OUT/build.txt")"

say "2) 결재자 검토지(반입될 전문) 앞부분"
head -n 15 "$OUT/플레이북.review.txt"

say "3) [폐쇄망] 승인 해시 고정 후 사내 모델로 검토"
if soa model-check --base-url "$BASE_URL" --model "$MODEL" >/dev/null 2>&1; then
  APPLY=(--base-url "$BASE_URL" --model "$MODEL")
  echo "사내 모델 사용: $MODEL @ $BASE_URL"
else
  APPLY=(--dry-run)
  echo "사내 모델이 응답하지 않아 규칙 기반 가짜 모델로 흐름만 보인다(setup_onprem.sh 참고)."
fi
for c in 계약서_기밀.txt 계약서_균형.txt 계약서_모범.txt; do
  for mode in base playbook; do
    extra=()
    [ "$mode" = playbook ] && extra=(--playbook "$OUT/플레이북.json" --playbook-sha "${SHA:0:16}")
    soa legal "$c" --checklist 체크리스트.txt "${APPLY[@]}" ${extra[@]+"${extra[@]}"} \
      --vault "$OUT/vault.json" --audit "$OUT/audit.jsonl" 2>/dev/null \
      | python3 -c 'import json,sys; print(" ".join(r["risk"] for r in json.load(sys.stdin)["results"]))' \
      | sed "s/^/$c [$mode] /"
  done
done

say "4) 감사 로그 무결성"
soa audit-verify "$OUT/audit.jsonl"
