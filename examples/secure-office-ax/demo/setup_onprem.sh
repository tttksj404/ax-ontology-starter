#!/usr/bin/env bash
# 온프레미스(폐쇄망 내부) 로컬 모델 준비 스크립트.
#
# 핵심: 모델을 폐쇄망 안에 두면 데이터가 이 PC 밖으로 나가지 않는다.
# 그래서 토큰화도, 망연계 반출도, 보안담당자 결재도 매 작업마다 필요 없다.
# 인터넷이 필요한 건 단 한 번, 모델 가중치 파일을 들여올 때뿐이다(정적 파일, 개인정보 없음).
#
# 사용:
#   bash setup_onprem.sh                      # 이미 받은 모델이 있을 때
#   bash setup_onprem.sh /path/to/model.gguf  # 망연계로 들여온 가중치 파일을 오프라인 등록
set -euo pipefail

MODEL="${SOA_MODEL:-qwen3:8b}"
BASE_URL="${SOA_BASE_URL:-http://127.0.0.1:11434}"
GGUF="${1:-}"

say() { printf '\n== %s ==\n' "$1"; }

say "1) ollama 설치 확인"
if ! command -v ollama >/dev/null 2>&1; then
  echo "ollama가 없다. 폐쇄망에서는 설치본을 승인된 경로로 들여와 먼저 설치한다."
  echo "  - 인터넷 구간: https://ollama.com/download 에서 설치본을 받아 반입"
  echo "  - 대안(OpenAI 호환 서버면 무엇이든): vLLM · LM Studio · llama.cpp 서버도"
  echo "    --base-url 로 그대로 연결된다(기본 http://127.0.0.1:11434)."
  exit 1
fi
echo "ollama: $(command -v ollama)"

say "2) 로컬 바인딩 확인(외부로 열지 않는다)"
echo "OLLAMA_HOST=${OLLAMA_HOST:-127.0.0.1:11434}  (127.0.0.1 로만 바인딩 권장)"
echo "내부 GPU 서버를 쓸 때만 그 호스트를 SOA_ALLOWED_HOSTS 에 추가한다."

say "3) 외부망 차단 확인"
soa egress-check || echo "주의: 외부 접속이 열려 있다. 폐쇄망 구성이 맞는지 확인하라."

say "4) 모델 준비"
if [ -n "$GGUF" ]; then
  [ -f "$GGUF" ] || { echo "가중치 파일을 찾을 수 없다: $GGUF"; exit 1; }
  modelfile="$(mktemp)"
  printf 'FROM %s\n' "$GGUF" >"$modelfile"
  ollama create "$MODEL" -f "$modelfile"
  rm -f "$modelfile"
  echo "오프라인 등록 완료(인터넷 불필요): $MODEL"
elif ollama list 2>/dev/null | grep -q "${MODEL%%:*}"; then
  echo "이미 설치된 모델을 쓴다: $MODEL"
else
  echo "모델이 없다. 둘 중 하나로 들여온다:"
  echo "  a) 인터넷 스테이징에서  ollama pull $MODEL  → 가중치를 승인된 망연계로 반입"
  echo "  b) 받은 .gguf 경로를 인자로:  bash setup_onprem.sh /path/to/model.gguf"
  exit 1
fi

say "5) 연결·호스트 점검"
soa model-check --base-url "$BASE_URL" --model "$MODEL"

say "완료 — 전송·승인 0회로 바로 쓴다"
cat <<EOF
엑셀(코드 생성 + 재사용 레시피, 값은 로컬에서만 실행):
  soa excel 원장.xlsx 결과.xlsx --sheet 원장 --mode codegen \\
      --instruction '지점별 잔액 합계' --model $MODEL
계약서 점검:
  soa legal 계약서.txt --checklist 체크리스트.txt --model $MODEL
다음 달부터는 모델 호출도 없이(완전 오프라인):
  soa recipe-run 결과.recipe.json 다음달.xlsx 다음결과.xlsx --sheet 원장
EOF
