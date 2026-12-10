# 보안 이슈가 있어도 프런티어 모델을 쓰는 방법 (2026-12 기준)

기준일 **2026-12-10**. 이 문서의 원칙은 하나입니다. **데이터 등급 때문에 프런티어 모델(Claude·GPT·Gemini 최신 모델) 사용을 포기하지 않는다. 등급이 높을수록 모델에 보내는 데이터 형태를 바꾼다.** 기밀 등급 엑셀도, 소송 비밀이 담긴 법률 문서도 프런티어 모델의 추론 능력을 씁니다. 바뀌는 것은 모델이 보는 데이터의 형태뿐입니다.

- 근거 원자료: [프런티어 보안 배포 경로 조사](research/2026-12/frontier_secure_deployment.md), [프런티어 AI 보안 업무 활용 조사](research/2026-12/frontier_ai_for_security.md)
- **실제 프런티어 모델 시연 기록**: [FRONTIER_DEMO.md](FRONTIER_DEMO.md) (claude-opus-5-5로 기밀 계약서·고객원장 처리, 전송본 원문 0건)
- 실행 코드: [examples/secure-office-ax](../examples/secure-office-ax/README.md)의 `soa frontier-excel`, `soa frontier-legal`, `soa route-check`
- 앞선 [엑셀·법무 AX 보안 도입 플레이북](KOREA_SECURE_AX_PLAYBOOK.md)의 등급·위협 정의를 그대로 씁니다.

## 0. 이 도구는 망분리를 우회하지 않습니다

이 게이트웨이는 **회사가 공식 승인한 외부 경로가 있을 때** 그 경로로 나가는 데이터를 줄이는 장치입니다. 폐쇄망이나 망분리 구간에서 인터넷으로 나가는 길을 만들지 않고, 터널·프록시·우회 기능도 없습니다.

| 환경 | 프런티어 사용 방법 | 이 도구의 역할 |
|---|---|---|
| 완전 폐쇄망(물리 분리) | 업무 PC는 외부 호출 없음. ① 온프레미스 로컬 모델(승인·전송 0회, 상세: [ONPREM_FRONTIER.md](ONPREM_FRONTIER.md)), 프런티어가 체크리스트만 보고 만든 검토 기준을 버전당 1회 결재해 붙이기([FRONTIER_PLAYBOOK.md](FRONTIER_PLAYBOOK.md)) ② 승인된 망연계로 변환된 요청 파일만 반출해 인터넷 구간에서 프런티어 응답을 받아 반입 ③ 한 번 결재한 변환 코드를 레시피로 무반출 재실행. ②③ 상세: [AIRGAP_FRONTIER.md](AIRGAP_FRONTIER.md) | `--base-url` 사내 모델, `--pouch` 반출 패키지·검토지, 반입 응답 장부·해시 검증, `recipe-run` |
| 망분리 + 승인된 예외 경로 | 금융권 SaaS 망분리 예외(2026-04-20 시행, 개인신용정보 처리 시 불가), 공공 N2SF 등급별 연결, 보안 목적 AI 예외 등 **정보보호부서 승인과 혁신금융·보안성 심의**를 거쳐 전용 게이트웨이(Bedrock PrivateLink, Azure Private Endpoint)를 연다 | 승인된 호스트만 허용, 전송본 기록, 해시 체인 감사 로그를 보안팀에 제공 |
| 개인 PC·인터넷 PC | 회사 데이터 반출 규정이 먼저 적용된다. 시연([FRONTIER_DEMO.md](FRONTIER_DEMO.md))은 합성 데이터로 개인 PC에서 했다 | 시연·검증용 |

승인 없이 업무망 PC에서 외부 AI로 데이터를 보내면 방화벽·프록시 로그, DLP, 엔드포인트 보안 제품에 그대로 남고 규정 위반입니다. 이 도구는 탐지를 피하는 기능이 없고, 오히려 `soa egress-check`로 업무 PC가 인터넷에 닿는지 점검하고(닿으면 종료코드 1), 전송 내역을 보안팀이 검토할 수 있게 남기는 쪽으로 설계했습니다. 도입 순서는 보안성 검토 요청 → 경로 승인 → 게이트웨이 호스트 등록 → `--dump-sent` 표본을 보안팀과 함께 검토입니다.

## 1. 등급별 변환 수준: 모든 등급에서 프런티어 사용

| 데이터 등급 | 프런티어에 가는 것 | 변환 수준 | 프런티어가 하는 일 | 원문 복원 위치 |
|---|---|---|---|---|
| 공개 | 원문(개인정보만 토큰) | `MASK` | 요약·분류·초안 전부 | 사내 |
| 내부 | 개인정보 토큰화 텍스트 | `MASK` | 요약·분류·초안·검토 | 사내 |
| 민감, 무보존(ZDR) 경로 | 개인정보·당사자명 토큰, 금액·날짜를 **크기·상대 시점 힌트가 붙은 토큰**으로 | `GENERALIZE` | 계약 검토, 쟁점 정리, 리스크 판단 | 사내 |
| 민감, 보존이 있는 경로 | 위에 더해 주소·사건번호·고유명사까지 토큰 | `ABSTRACT` | 같은 추론을 추상화된 사실관계 위에서 | 사내 |
| 기밀(텍스트) | `ABSTRACT` 수준 텍스트 | `ABSTRACT` | 추상 사례 기반 법률 추론 | 사내 |
| 민감·기밀(엑셀) | 열 이름·타입·형식 패턴·**가짜 샘플 행**만 | `SCHEMA_ONLY` | 변환·집계 코드 작성 | 코드는 사내에서 실제 데이터에 실행 |

`GENERALIZE`가 보내는 토큰 예시는 다음과 같습니다.

```
원문:  주식회사 가나다(이하 "갑")는 2026년 3월 1일 홍길동에게 1,500,000,000원을 지급한다.
전송:  ⟦NAME_1⟧(이하 "갑")는 ⟦DATE_1=기준일+0일⟧ ⟦NAME_2⟧에게 ⟦AMT_1≈십억원대⟧을 지급한다.
```

모델은 "갑이 기준일에 십억 원대를 지급한다"는 구조로 추론합니다. 손해배상 상한이 계약금의 몇 배인지, 해지 통지 기간이 며칠인지 같은 판단에는 이 정도 정보로 충분합니다. 정확한 값은 응답을 받은 뒤 사내에서 되돌립니다.

엑셀의 `SCHEMA_ONLY`는 "데이터는 안에, 지능은 밖에서 들여온다"는 방식입니다. 모델은 `계좌번호: 999-99-999999 형식, 문자열, 결측 2%` 같은 설명과 가짜 행 3개만 보고 `transform(rows)` 함수를 씁니다. 코드는 허용 모듈만 쓰는지 AST로 검사한 뒤 사내에서 별도 프로세스로 실행합니다. 이때 환경변수는 비우고, CPU 시간·파일 쓰기·메모리를 제한하고, 시간 제한을 겁니다. 실제 값은 한 글자도 나가지 않으므로 금융회사의 개인신용정보 SaaS 금지 조건과도 충돌하지 않습니다.

변환 후에도 개인정보 검출기가 남은 값을 찾으면 다음 수준으로 **자동 상향**하고 다시 검사합니다(`MASK`→`GENERALIZE`→`ABSTRACT`). 요청을 거부하는 대신 더 강하게 변환합니다.

## 2. 경로(route) 고르기: 최신 모델과 무보존을 같이 얻기 어렵다

2026-12 확인 결과, 가장 최신 모델일수록 보존 의무가 붙거나 한국 밖에서 처리됩니다. 그래서 경로마다 `zdr`·`region`·`private_network` 속성을 적어 두고, 게이트웨이가 속성에 맞춰 변환 수준을 정합니다.

| 경로 | 처리 위치 | 보존 | 권장 `zdr` | 이 경로에서 민감 데이터 수준 |
|---|---|---|---|---|
| AWS Bedrock 서울 in-region: Claude Opus 5, Sonnet 5 | 서울(ap-northeast-2) | retention `none` 선택 가능 | true | `GENERALIZE` |
| Bedrock global 프로파일: Opus 5.5, Sonnet 5.5, Fable 5.x | 전 세계 상용 리전 | Fable 5.x는 `aws_review`(최대 30일) 필수 | false | `ABSTRACT` |
| Azure Foundry Korea Central Regional Provisioned: GPT-5.x 일부 | 한국 geography | 기본 abuse monitoring 저장, 승인 시 MAM | MAM 승인 시 true | `GENERALIZE` 또는 `ABSTRACT` |
| Azure Global Standard: 최신 GPT(6.2 등) | 어느 Azure 리전이든 | 2026-11-01 이후 출시 모델은 MAM 종료 예정 | false | `ABSTRACT` |
| Vertex AI Gemini(global/us/eu) | 한국 밖 | 로깅 끄기 가능, 일부 기능 ZDR 불가 | 조건부 | `ABSTRACT` |
| Anthropic 직접 API | us/global만 | 기본 미보존, Fable·Mythos 30일 필수 | ZDR 계약 시 true | 계약에 따라 |
| Google Distributed Cloud air-gapped + Gemini | 고객 데이터센터(에어갭) | 고객 통제 | true | `GENERALIZE`(폐쇄망 안이라 더 낮춰도 됨) |

필수 설정은 다음과 같습니다.

1. Bedrock: SCP로 허용 inference profile ID와 리전을 고정합니다. 호출 뒤 CloudTrail `additionalEventData.inferenceRegion`으로 실제 처리 리전을 확인합니다. PrivateLink(`com.amazonaws.ap-northeast-2.bedrock-runtime`)를 쓰고, 모델 호출 로깅(CloudWatch·S3)은 원문이 남으므로 끄거나 따로 보호합니다. Bedrock Guardrails PII 필터는 한국 주민번호를 기본 지원하지 않으므로 이 도구의 마스킹을 앞단에 둡니다.
2. Azure: Azure Policy로 `GlobalStandard` 배포를 막고 Private Endpoint만 엽니다. MAM 승인 여부는 리소스의 `ContentLogging=false`로 확인합니다.
3. 공통: 회사 조직 API 키만 쓰고 개인 계정은 막습니다. 키는 환경변수로만 주입하며 이 도구는 키를 로그·예외 메시지에 남기지 않습니다. 서버 측 code execution, Files API, Batch, Claude for Excel은 ZDR 대상이 아니라고 문서에 명시돼 있으므로 민감 데이터 경로에서 쓰지 않습니다.

## 3. 바로 실행

```bash
cd examples/secure-office-ax && pip install -e '.[dev]'
cp samples/frontier_routes.example.json routes.json      # 회사 엔드포인트·모델·키 환경변수 이름으로 수정
export FRONTIER_KEY_BEDROCK_SEOUL=...                    # 키는 파일이 아닌 환경변수
soa route-check --routes routes.json                     # 경로×등급별 변환 수준 표

# 기밀 엑셀: 프런티어가 코드만 쓰고, 실제 데이터 처리는 사내에서
soa frontier-excel 고객원장.xlsx out/결과.xlsx --sheet 원장 \
  --instruction "연체 30일 이상 고객을 지점별로 집계" \
  --routes routes.json --route bedrock-seoul --class secret
# 생성된 코드는 out/결과.transform.py 로 남아 사람이 검토할 수 있음

# 소송 비밀 계약서: 추상화 후 최신 프런티어 모델로 검토, 사내에서 복원
soa frontier-legal 계약서.txt --checklist checklist.txt \
  --routes routes.json --route claude-global --class secret --corpus ./law_corpus
```

정규식이 못 잡는 사람·회사·프로젝트 이름은 `--terms 이름목록.txt`로 항상 토큰화합니다. `--dump-sent 전송내용.txt`를 붙이면 변환 후 실제로 나간 내용이 파일로 남아 보안 담당자가 전송 전후를 대조할 수 있습니다.

모든 호출은 해시 체인 감사 로그에 경로 이름, 등급, 변환 수준, zdr·region, 마스킹 건수를 남깁니다. 원문과 API 키는 남기지 않습니다.

## 4. 프런티어 모델을 보안 업무 자체에 쓰기

금융위원회는 2026-05-22 「고성능 AI 관련 금융권 보안위협 대응」 간담회 뒤, **보안 목적**에 한해 외부 고성능 AI와 클라우드 보안 SaaS를 망분리 예외로 쓰게 하는 비조치의견서(1년)를 내기로 했습니다. 1차 10개사(2026-06), 2차 13개사 선정 보도(2026-11)가 있습니다. 배경에는 Anthropic Claude Mythos Preview(2026-04)처럼 취약점 탐색 능력이 큰 모델이 공격에 쓰일 수 있다는 우려가 있습니다.

| 할 일 | 보낼 수 있는 데이터 | 막아야 할 것 | 도구 예 |
|---|---|---|---|
| 소스코드 취약점 리뷰 | 비밀값을 뺀 diff, 비핵심 코드 | 크리덴셜, 운영 DB 덤프 | Claude Code security review, Codex Security, gitleaks로 사전 스캔 |
| 패치 우선순위·N-day 분석 | 공개 CVE, 자산 목록의 구조 | 미공개 PoC 원본 | 프런티어 모델 + 내부 자산 DB 읽기 전용 커넥터 |
| 공격표면 점검 | 외부 노출 URL·API 목록 | 허가 없는 대상 스캔 | 승인된 범위만, 샌드박스 |
| 알럿 트리아지 | 마스킹한 로그 샘플 | 원문 로그 전체 | 이 도구의 `MASK`/`GENERALIZE` |
| 자사 LLM 앱 레드팀 | 테스트 프롬프트 | 운영 데이터 | promptfoo redteam, NVIDIA garak, PyRIT |

운영 원칙은 다음과 같습니다. AI 결과는 후보로만 다룹니다. 차단·격리·패치·계정 정지는 담당자가 승인합니다. 로그·코드·티켓은 신뢰할 수 없는 입력이므로 에이전트 지시로 해석되지 않게 도구 권한을 나눕니다. 비조치 조건에 있는 "테스트에서 확인된 AI 위험·방어 요령 보고"에 대비해 프롬프트·응답·승인 로그를 남깁니다. 도구별 별 수와 실행 방법은 [보안 업무 활용 조사 3장](research/2026-12/frontier_ai_for_security.md)에 있습니다.

## 5. 이 방식의 한계

- 당사자 정의(`이하 "갑"`)가 없는 사람 이름은 정규식이 잡지 못합니다. `--terms`에 등록하거나 Presidio 등 한국어 NER을 앞단에 추가합니다.
- `GENERALIZE`·`ABSTRACT`는 문맥으로 재식별될 가능성을 줄일 뿐 없애지 못합니다. 같은 사건을 여러 번 보내면 조각이 모일 수 있으므로 기밀 사건은 ZDR 경로나 에어갭 경로를 우선합니다.
- 가명처리한 텍스트는 개인정보보호법상 여전히 가명정보입니다. 개인정보가 아예 나가지 않는 수준은 `SCHEMA_ONLY`뿐입니다.
- `SCHEMA_ONLY`에서도 열 이름과 시트 이름은 나갑니다. 열 이름 자체가 민감하면 `열1`, `열2`로 바꾼 사본을 씁니다.
- 생성 코드 실행은 AST 검사와 프로세스 제한으로 위험을 줄이지만 완전한 샌드박스는 아닙니다. 운영에서는 네트워크가 없는 컨테이너(`docker run --network none`)에서 실행합니다.
- 클라우드 문서(리전·보존 정책)는 자주 바뀝니다. 2026-11 Azure MAM 변경처럼 계약 전 원문을 다시 확인합니다.
