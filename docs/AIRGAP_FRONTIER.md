# 폐쇄망에서 프런티어 모델 쓰기: 망연계 왕복 패키지와 승인 레시피 (2026-12-10 실측)

폐쇄망 업무 PC는 외부와 연결하지 않습니다. 이 방식은 연결을 새로 만들지 않습니다. 대신 기관이 이미 운영하는 **승인된 망연계(망간 자료전송) 절차**에 "검토할 수 있는 파일"을 태워 보내고, 같은 절차로 답을 들여옵니다. 망연계 결재 없이 USB 같은 매체로 옮기면 규정 위반입니다. 이 도구는 그 절차를 대신하지 않습니다.

```mermaid
sequenceDiagram
    participant In as 폐쇄망 업무 PC<br/>(원문·대조표 보관, 네트워크 호출 없음)
    participant Sec as 보안 담당자<br/>(망연계 결재)
    participant Out as 인터넷 구간 PC<br/>(원문 없음)
    participant F as 프런티어 모델
    In->>In: 등급별 변환 → 잔여 검사 → 요청 패키지 + 검토지
    In->>Sec: req_*.json, req_*.review.txt
    Sec->>Out: 검토지 확인 후 승인·전송
    Out->>Out: 해시 재확인, 개인정보 패턴 재검사
    Out->>F: 패키지 속 프롬프트 그대로
    F-->>Out: 응답
    Out->>Sec: reply_*.json
    Sec->>In: 반입 승인
    In->>In: 장부 대조(대기·해시·1회용) → 프롬프트 재생성·해시 일치 확인<br/>→ 토큰 복원·인용 대조 / 코드 AST 검사·격리 실행
    In->>In: 승인 레시피로 다음 달부터는 반출 없이 반복 실행
```

## 1. 세 가지 방식과 고르는 기준

| 방식 | 프런티어 성능 | 반출 | 언제 쓰나 |
|---|---|---|---|
| [온프레미스 로컬 모델](ONPREM_FRONTIER.md)(오픈 모델을 vLLM·Ollama로 사내 GPU에, 또는 에어갭 Gemini) | 중간~높음 | 없음 | 대화형·대량 처리, 매번 승인이 싫을 때. `soa model-check`로 점검, `soa excel`·`soa legal`의 `--base-url`을 사내 주소로 |
| **망연계 왕복 패키지** (`--pouch`, `soa pouch-answer`) | 최고 | 변환된 프롬프트만, 건별 결재 | 사내 모델로 품질이 모자란 계약 검토, 복잡한 엑셀 변환 코드 작성 |
| **승인 레시피 재실행** (`soa recipe-run`) | 최고(한 번 받은 코드) | 없음 | 매달 같은 양식의 엑셀 작업. 코드 한 번 결재 → 이후 무반출 |
| **계약 검토 플레이북** (`soa playbook-build`, `--playbook`) | 기준은 프런티어, 적용은 사내 모델 | 체크리스트만, 버전당 1회 결재 | 계약서마다 결재하기 어려운 대량 검토. [FRONTIER_PLAYBOOK.md](FRONTIER_PLAYBOOK.md) |

## 2. 실행 순서

폐쇄망 PC에서 호출 대신 반출 패키지를 만듭니다. 기존 명령에 `--pouch 폴더`만 붙입니다.

```bash
soa frontier-legal 계약서.txt --checklist 체크리스트.txt --routes routes.json --route bedrock-seoul \
  --class secret --terms 이름목록.txt --pouch pouch
soa frontier-excel 원장.xlsx out/결과.xlsx --sheet 원장 --instruction "..." \
  --routes routes.json --route bedrock-seoul --class secret --pouch pouch
```

`pouch/outbox/`에 생기는 `req_*.json`과 `req_*.review.txt`를 망연계 결재에 올립니다. 검토지 첫머리는 다음과 같고, 그 아래에 반출되는 전문이 그대로 붙습니다.

```
[망연계 반출 검토지]
요청 ID: 299ef2046f324c2f93eb15226175d12e
패키지 sha256: f0302bffda3d8ce5bd9afa6dbc93c091797a318c3f4c50fdb0cd59649d3d6fe8
데이터 등급: secret / 변환 수준: SCHEMA_ONLY / 경로: claude-global
요청 수: 1 / 응답 형식: code
원문 값·대조표(vault)는 포함하지 않는다. 아래가 반출되는 전문이다.
```

인터넷 구간 PC에서는 승인된 경로(키는 환경변수)로 응답을 만듭니다.

```bash
soa pouch-answer req_299ef2046f32.json --out reply_299ef2046f32.json --routes routes.json --route bedrock-seoul
```

응답 파일을 반입한 뒤, 폐쇄망 PC에서 **처음과 같은 명령**에 `--pouch-reply`를 붙여 다시 실행합니다.

```bash
soa frontier-excel 원장.xlsx out/결과.xlsx --sheet 원장 --instruction "..." \
  --routes routes.json --route bedrock-seoul --class secret --pouch pouch --pouch-reply reply_299ef2046f32.json
```

엑셀 작업이 끝나면 `out/결과.recipe.json`(열 이름·타입·코드·sha256, 실제 값 없음)이 남습니다. 보안팀이 코드 해시를 승인하면 다음부터는 반출 없이 돌립니다.

```bash
soa recipe-run out/결과.recipe.json 원장_다음달.xlsx out/다음달.xlsx --sheet 원장 --expect-sha 8524104501d5907b
```

## 3. 각 단계가 막는 것

| 위협 | 막는 장치 | 위치 |
|---|---|---|
| 원문·개인정보 반출 | 등급별 변환과 잔여 검사(남으면 상향), 엑셀은 스키마·가짜 행만, 실제 셀 값이 프롬프트에 있으면 `LeakDetected` | 폐쇄망 |
| 대조표 반출 | vault는 패키지에 넣지 않는다. 토큰 복원은 반입 후 폐쇄망에서만 | 폐쇄망 |
| 결재자가 내용을 모르고 승인 | 검토지에 반출 전문, 등급, 변환 수준, sha256 | 망연계 |
| 운반 중 변조 | 요청마다 내용 해시를 다시 계산해 다르면 호출 거부 | 인터넷 구간 |
| 변환 누락 | 반출본에서 개인정보 패턴이 보이면 호출 거부(스키마 전용 요청 제외) | 인터넷 구간 |
| 남의 응답·위조 응답 | 장부에 없는 요청 ID, 장부와 다른 패키지 해시는 거부 | 폐쇄망 |
| 응답 재사용 | 장부 상태가 `imported`면 거부 | 폐쇄망 |
| 입력이 바뀐 뒤 옛 응답 적용 | 같은 입력으로 프롬프트를 다시 만들어 해시가 반출 때와 다르면 응답을 쓰지 않음 | 폐쇄망 |
| 악성 코드 응답 | import 허용 목록·금지 이름 AST 검사, `python -I -S`·빈 환경변수·메모리·파일쓰기 0바이트 제한 | 폐쇄망 |
| 지어낸 인용 | 인용문이 원문에 글자 그대로 없으면 `unverified` | 폐쇄망 |
| 레시피 변조·다른 양식 적용 | 코드 sha256 재계산, 승인 해시 앞부분 비교, 열 구성 비교 | 폐쇄망 |

## 4. 실측 (2026-12-10)

`examples/secure-office-ax/demo/run_airgap_demo.sh`가 `inside/`(폐쇄망)와 `outside/`(인터넷 구간) 폴더로 두 PC를 흉내 냅니다. 폴더 사이 복사가 망연계 자리입니다. 응답 모델은 claude-opus-5-5였습니다.

| 항목 | 결과 |
|---|---|
| 망연계를 오간 파일 속 계약서 원문 값 10종 | 0건 |
| 망연계를 오간 파일 속 원장 셀 값(3자 이상) | 0 / 60 |
| 대조표(vault) 반출 | 없음 |
| 계약서 검토 4개 항목 | 모두 high, 인용 원문 대조 통과 |
| 고객원장 지점별 집계(반입 응답) | 독립 검산 일치 |
| 같은 레시피로 다음 달 원장 재실행(모델 호출 없음) | 독립 검산 일치 |
| 감사 로그 해시 체인 | 무결성 확인 |

자동 테스트 8건(`tests/test_pouch.py`)도 같은 성질을 확인합니다. 폐쇄망 단계에서 소켓 연결을 막아도 반출·반입이 끝나는지, 응답 재사용·위조 해시·장부에 없는 ID·입력 변경 뒤 적용을 거부하는지, 인터넷 구간이 개인정보가 섞인 요청을 호출 없이 거부하는지, 레시피 변조와 다른 열 구성을 거부하는지 검사합니다.

## 5. 한계

- 건마다 결재가 필요해 대화형 작업에는 느립니다. 대화형은 사내 설치 모델을 쓰고, 이 방식은 품질이 중요한 건과 레시피를 만드는 첫 회에 씁니다.
- 계약서 경로는 조항 문장 자체를 반출합니다. 문구까지 기밀인 문서는 사내 모델로 처리하거나 결재자가 반려해야 합니다.
- 망연계 전송 대상(파일 형식·크기)과 결재선은 기관 규정을 따릅니다. 이 도구는 JSON·TXT만 만듭니다.
