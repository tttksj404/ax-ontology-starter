# secure-office-ax

사내(폐쇄망) 모델로 엑셀·계약서를 처리할 때 데이터가 새지 않게 막는 참조 도구입니다. 의존성은 `openpyxl` 하나이고 네트워크 호출은 표준 라이브러리 `urllib`만 씁니다. 배경과 도입 순서는 [한국 기업 엑셀·법무 AX 보안 도입 플레이북](../../docs/KOREA_SECURE_AX_PLAYBOOK.md)에 있습니다.

## 무엇을 막는가

| 모듈 | 하는 일 |
|---|---|
| `pii.py` | 주민등록번호·외국인등록번호(체크섬), 휴대전화·유선전화, 이메일, 카드번호(Luhn), 계좌, 사업자등록번호(체크섬), 여권, 운전면허를 `⟦RRN_1⟧` 같은 토큰으로 바꾸고 사내에서만 복원. 복원 키 파일은 권한 600 |
| `xlsx_guard.py` | 매크로, 외부 링크, 숨김·veryHidden 시트, 값이 든 숨김 행·열, 흰 글씨·배경색 글씨, 2pt 이하 글씨, 지시성 주석, 주입 의심 문구, DDE·`WEBSERVICE`류 수식 검사. 출력 셀의 수식 인젝션 이스케이프 |
| `llm.py` | OpenAI 호환 `/v1/chat/completions` 클라이언트. 허용 호스트(기본 localhost) 밖이면 **소켓을 열기 전에** `EgressBlocked`. 시스템 프록시 무시, 리다이렉트 거부. 내부 GPU 서버는 `SOA_ALLOWED_HOSTS`로 추가 |
| `audit.py` | 원문 없이 입력·출력 해시와 건수만 남기는 해시 체인 JSONL. 한 줄만 고쳐도 `verify()`가 실패 |
| `excel_ax.py` | 검사 → high면 중단(모델 호출 0건) → 행별 마스킹 → 모델 → 복원 → 이스케이프 → 새 열 기록. 원본 덮어쓰기 거부 |
| `legal_ax.py` | 체크리스트별 원문 인용 요구, 인용이 원문에 없으면 `grounded=false`. 조문·사건번호를 추출해 로컬 법령·판례 원문과 대조 |

## 실행

```bash
python -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
pytest -q                                   # 113개 테스트, 모델·네트워크 불필요
python samples/make_samples.py              # 합성 샘플(정상/악성 엑셀) 생성

soa scan samples/inquiries_malicious.xlsx   # 숨은 지시 탐지, high면 종료코드 2
soa excel samples/inquiries.xlsx out/result.xlsx --sheet 문의 --cols 문의내용 \
    --instruction "환불/배송/계정/기타로 분류하고 한 줄 요약" --dry-run
soa legal samples/contract_sample.txt --checklist samples/checklist.txt --dry-run
soa audit-verify .soa/audit.jsonl
soa egress-check                            # 폐쇄망이면 PASS, 외부 접속 가능하면 FAIL(종료코드 1)
```

`--dry-run`은 규칙 기반 가짜 모델을 씁니다. 실제 사내 모델은 `--base-url http://127.0.0.1:11434 --model <모델명>`(Ollama) 또는 vLLM 주소를 넣습니다. 외부 주소를 넣으면 종료코드 3으로 거부합니다.

### 온프레미스 로컬 모델 (승인·전송 0회)

모델을 폐쇄망 안에 두면 데이터가 경계를 넘지 않아 토큰화·망연계·결재가 매번 필요 없습니다. `soa model-check`로 연결과 로컬 호스트를 점검하고, `soa excel --mode codegen`은 스키마만 모델에 보내 변환 코드를 받고 실제 행은 로컬에서만 돌린 뒤 재사용 레시피를 남깁니다.

```bash
soa model-check --base-url http://127.0.0.1:11434 --model qwen3:8b   # 응답·호스트 점검
soa excel 원장.xlsx 결과.xlsx --sheet 원장 --mode codegen \
    --instruction '지점별 잔액 합계' --model qwen3:8b                 # 코드 생성 + 레시피 저장
soa recipe-run 결과.recipe.json 다음달.xlsx 다음결과.xlsx --sheet 원장  # 다음부터 모델 호출 없이
```

준비는 `./demo/setup_onprem.sh`(ollama 설치·로컬 바인딩·외부망 차단·모델 등록·연결 점검), 모델 선택과 한계는 [ONPREM_FRONTIER.md](../../docs/ONPREM_FRONTIER.md)에 있습니다.

### 계약 검토 플레이북 (프런티어 기준 + 사내 모델 적용)

인터넷 구간에서 `soa playbook-build`가 체크리스트 항목만 프런티어에 보내 항목별 판단 기준과 지어낸 판정 예시를 받습니다. 결재자 검토지(`*.review.txt`)와 sha256이 함께 나옵니다. 결재한 파일을 들여오면 폐쇄망의 `soa legal --playbook ... --playbook-sha ...`가 해시·개인정보·주입 문구를 다시 검사한 뒤 사내 모델 프롬프트에 기준을 붙입니다. 검사에 걸리면 종료코드 4로 끝나고 모델을 부르지 않습니다.

```bash
soa playbook-build --checklist 체크리스트.txt --out pb.json --via-claude-cli   # [인터넷 구간] 계약서 없음
soa legal 계약서.txt --playbook pb.json --playbook-sha <해시 앞 16자> --model qwen3:8b   # [폐쇄망]
```

실제 프런티어가 만든 예시는 `samples/contract_playbook.example.json`, 시연은 `./demo/run_playbook_demo.sh`, 실측(소형 모델의 승인 기준 일치 33% → 78%)과 한계는 [FRONTIER_PLAYBOOK.md](../../docs/FRONTIER_PLAYBOOK.md)에 있습니다.

## 프런티어 모델 안전 사용

Claude·GPT·Gemini 같은 클라우드 모델을 OpenAI 호환 HTTPS 엔드포인트(Azure OpenAI v1, Vertex 호환, Anthropic 호환, 사내 LiteLLM 게이트웨이)로 씁니다. 데이터 등급(`public|internal|sensitive|secret`)이 높아도 거부하지 않고 더 강하게 변환해서 보냅니다. API 키는 환경변수 이름만 경로 파일에 적고, 값은 호출 시점에만 읽습니다(로그·감사 파일·예외에 남지 않음).

| 등급 | 텍스트(계약서 등) | 엑셀 |
|---|---|---|
| public, internal | MASK(개인정보·당사자명 토큰화) | `--mode codegen`(기본) 또는 `rows` |
| sensitive | GENERALIZE(무보존 `zdr` 경로) / ABSTRACT(그 외) | SCHEMA_ONLY |
| secret | ABSTRACT | SCHEMA_ONLY |

- GENERALIZE: MASK + 당사자명 + 금액(`⟦AMT_1≈백만원대⟧`)·날짜(`⟦DATE_1=기준일+0일⟧`)·긴 숫자. 힌트로 크기·선후는 추론하게 하고 원문은 복원 가능한 금고에만 둡니다.
- ABSTRACT: GENERALIZE + 도로명주소·사건번호·따옴표 고유명·이메일 도메인.
- 변환 뒤 잔여 검사(PII·당사자명·금액·날짜 등)에 걸리면 자동으로 한 단계 위로 올려 다시 변환하고, ABSTRACT에서도 실패하면 전송 없이 종료코드 4로 끝납니다.
- 엑셀 SCHEMA_ONLY: 열 이름·타입·형식 패턴·가짜 예시 행만 보내 `transform(rows)` 코드를 받고, 검증한 코드를 빈 환경의 별도 프로세스에서 실제 행에 돌립니다. 결과는 새 시트 `AI_변환결과`, 코드는 `<출력>.transform.py`로 저장합니다. 프롬프트에 실제 셀 값이 섞이면 전송 전에 중단합니다.

```bash
soa route-check --routes samples/frontier_routes.example.json          # 경로·등급별 변환 수준 표
soa frontier-excel samples/inquiries.xlsx out/r.xlsx --sheet 문의 --instruction "문의 길이 추가" \
    --routes samples/frontier_routes.example.json --route bedrock-seoul --class secret --dry-run
soa frontier-legal samples/contract_sample.txt --checklist samples/checklist.txt \
    --routes samples/frontier_routes.example.json --route claude-global --class secret --dry-run
```

`--terms 이름목록.txt`는 문맥상 당사자 정의가 없는 사람·회사·프로젝트 이름을 항상 토큰으로 바꿉니다(정규식이 못 잡는 이름 보완). `--dump-sent 전송내용.txt`는 변환 후 실제로 프런티어에 보낸 내용을 파일로 남겨 보안 담당자가 검토할 수 있게 합니다.

### 폐쇄망 모드 (망연계 왕복·승인 레시피)

폐쇄망 업무 PC에서는 `--pouch 폴더`를 붙이면 호출 대신 반출 패키지(`req_*.json`)와 결재용 검토지(`req_*.review.txt`)를 만듭니다. 승인된 망연계로 넘긴 뒤 인터넷 구간 PC에서 `soa pouch-answer`로 응답 파일을 만들고, 반입한 응답으로 같은 명령에 `--pouch-reply`를 붙여 다시 실행합니다. 엑셀 작업은 `*.recipe.json`을 남기므로 다음부터는 `soa recipe-run`으로 반출 없이 반복합니다. 전 과정 시연은 `./demo/run_airgap_demo.sh`, 설명과 실측은 [AIRGAP_FRONTIER.md](../../docs/AIRGAP_FRONTIER.md)에 있습니다.

| 종료 코드 | 폐쇄망 모드 의미 |
|---|---|
| 4 | 장부에 없는 요청, 이미 반입한 응답, 패키지 해시 불일치, 입력 변경 뒤 반입, 레시피 변조·열 구성 불일치, 인터넷 구간 개인정보 패턴 발견 |

실제 프런티어 모델로 바로 확인하려면 `./demo/run_demo.sh`를 실행합니다. 설치된 Claude Code CLI를 전송 경로로 쓰는 `--via-claude-cli`로 기밀 계약서 검토와 기밀 고객원장 집계를 돌리며, 기록은 [FRONTIER_DEMO.md](../../docs/FRONTIER_DEMO.md)에 있습니다.

`--dry-run`은 네트워크와 API 키 없이 가짜 모델로 같은 변환·검사·감사 파이프라인을 돌립니다. 실제 호출 전에 `export ANTHROPIC_API_KEY=...`처럼 경로 파일의 `api_key_env` 변수를 설정합니다.

## 종료 코드

| 코드 | 의미 |
|---|---|
| 0 | 정상 |
| 1 | egress-check FAIL, 감사 로그 변조 |
| 2 | 위험한 통합 문서(high) |
| 3 | 허용되지 않은 모델 호스트 |
| 4 | 프런티어: 잔여 민감정보(ABSTRACT 후), 주입 의심(MASK), 값 유출 감지, 안전하지 않은 생성 코드 |
| 5 | 프런티어: API 키 환경변수 없음 |

## 2026-12-10 검증 기록

- `pytest -q`: 93 passed (Python 3.14, openpyxl 3.1), ruff check·format 통과
- 프런티어 경로 스모크(`--dry-run --dump-sent`): 기밀 계약서 전송본에 당사자명·금액·날짜·계좌·전화·이메일·주소 원문 0건, 기밀 엑셀 전송본에 실제 셀 값 0건(열 이름·형식 패턴·가짜 행만)
- 새 가상환경에 `pip install -e '.[dev]'` 후 `soa` 명령 6개 실행: 정상 파일 scan 0, 악성 파일 scan·excel 2(출력 파일 미생성), 외부 base-url 3(출력 파일 미생성), 감사 로그 한 줄 변조 시 1, 인터넷 연결된 PC의 egress-check 1

## 한계

이름·주소는 정규식으로 잡지 못합니다. 허용 호스트 검사는 첫 연결만 막으며, 모델 서버가 다시 외부로 보내는지는 방화벽과 패킷 검사로 확인합니다. 원문 인용 검사는 지어낸 인용을 줄일 뿐 법률 판단의 정확성을 보증하지 않습니다.
