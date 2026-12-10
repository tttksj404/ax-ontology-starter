# 한국 기업의 프런티어 모델(Claude·GPT·Gemini) 보안 활용 방안: Excel·법률 데이터 기준

조사일 2026-12-10. 모델명·리전·정책은 아래 URL을 직접 열어 읽은 시점 기준이다.

표기 규칙
- [확인] 해당 URL을 직접 열어 문구를 읽었다. 별도 표시가 없으면 전문이 아니라 요약 도구를 거쳐 읽은 것이다.
- [확인-부분] 페이지는 열었으나 핵심 셀·표를 읽지 못했거나 일부만 읽었다.
- [검색] 검색 결과 요약만 봤다. 원문을 열지 않았다. 의사결정 전에 원문을 열어 확인해야 한다.
- 미확인: 근거를 찾지 못했다. 추정하지 않았다.

## 0. 결론 요약

1. 한국 안에서 처리가 끝나는 프런티어 상용 경로는 현재 두 가지만 확인된다.
   - Bedrock 서울 리전의 Claude Opus 5·Sonnet 5 in-region 추론. [확인]
   - Azure Korea Central의 GPT 계열 Regional Provisioned 배포. 모델 폭이 좁다(5.2/5.4/5.4-mini까지, GPT-5.6 이상 없음). [확인]
2. 최신 모델은 한국 밖에서 처리될 가능성이 크다.
   - Bedrock의 Opus 5.5, Sonnet 5.5, Fable 5.x, Mythos, Haiku 5.5는 서울에서 global 프로파일로만 호출된다. 이 프로파일은 전 세계 상용 리전으로 라우팅될 수 있다. [확인-요약 경유]
   - Azure Korea Central은 GPT-6.2까지 Global Standard로 제공한다. 처리 위치는 어느 Azure 리전이든 될 수 있다. [확인]
   - Vertex Gemini 3.5 Flash의 지역 ML 처리 목록에는 서울(asia-northeast3)이 없다. [확인]
3. 최상위 모델은 보존 의무가 붙는다. Claude Fable·Mythos 5.x 계열은 30일 보존이 필수다. 제로 보존(ZDR)을 쓰려면 Anthropic의 EFS(Enterprise Frontier Safeguards) 승인이 필요하다. [확인] Bedrock에서도 retention 모드를 `aws_review`로 두어야 호출된다. [확인]
4. Azure의 abuse monitoring 예외(Modified Abuse Monitoring, 제로 보존 유사)에 중요한 변경이 있다. 2026-11-01 이후 출시 모델은 향후 일정 미정이나 MAM이 종료된다. [확인] 2026-11-17 출시 GPT-6.2도 해당한다.
5. 민감 Excel·법률 데이터의 원문을 프런티어 모델에 직접 넣으면, 클라우드 설정(KMS·VPC·ZDR)으로 줄일 수 있는 위험에 한계가 있다. 설정은 보존·접근·위치를 통제할 뿐 처리 중 평문 노출은 막지 못한다. 그래서 4장의 아키텍처(스키마만 전송, 코드는 로컬 실행, 가명처리 게이트웨이)를 기본으로 하고, 1장의 클라우드 사설 배포를 방어 2선으로 두는 구성이 근거상 안전하다. 이 결론은 문서 근거를 종합한 판단이다.

---

## 1. 클라우드 사업자 경유 배포 (한국·인근)

### 1-1. 옵션 비교표

| 옵션 | 한국 데이터 처리 위치 | 보존·학습 | 사설망·키 | 확인 수준 | URL |
|---|---|---|---|---|---|
| Bedrock 서울 in-region: Claude Opus 5, Sonnet 5 | 서울 리전 안. 모델 카드에서 Opus 5는 ap-northeast-2 In-Region 지원, Geo 미지원, Global 지원. | 모델 제공사에 공유 안 함. Opus 5 등 비Fable 모델은 `none`(ZDR) 선택 가능한 구조. 모델별 `allowed_modes`로 확인 필요. | PrivateLink(bedrock-runtime, bedrock-mantle), KMS, CloudTrail, Guardrails(bedrock-runtime만) | [확인] | https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-opus-5.html |
| Bedrock 서울에서 global 프로파일: Opus 5.5, Sonnet 5.5, Fable 5.x, Mythos 5.x, Haiku 5.5 | 서울에서 호출해도 처리는 전 세계 상용 리전 어디든 가능. | Fable 5.x는 `aws_review` 필수: 입출력을 AWS 경계 안에서 최대 30일 보존, 신고 건은 AWS가 사람 검토. 제공사 공유는 없다고 명시. | 동일. 단 SCP로 Region 제한 시 global 프로파일 예외 필요. | [확인-요약 경유] | https://docs.aws.amazon.com/bedrock/latest/userguide/models-region-compatibility.html |
| Bedrock geo(APAC) 프로파일 | Opus 5 카드에 geo ID는 us, eu, au, in만 존재하고 APAC·KR 없음. 서울은 geo 소스 아님. | 해당 없음 | - | [확인] | https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-opus-5.html |
| Azure Foundry, Korea Central, Global Standard (GPT-5~6.2) | 처리: Azure 어느 리전이든 가능. 저장(at rest)은 지정 geography. | 프롬프트·응답은 OpenAI·타사에 비공개, 학습 미사용. abuse monitoring 데이터 저장소 존재(아래 1-3). | Private Endpoint, CMK | [확인] | https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability |
| Azure Foundry, Data Zone Standard (APAC) | APAC 데이터존 안(표상 australiaeast, japaneast, koreacentral, southeastasia, southindia). 한국 한정이 아니라 APAC 한정. Microsoft가 사전 통지 없이 리전을 추가할 수 있다고 명시. | 동일 | 동일 | [확인] 리전 목록은 표 열에서 추론 | https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/deployment-types |
| Azure Foundry, Regional Provisioned (Korea Central) | 처리: 지정 geography 안(운영상 리전 간 이동 가능성 명시). Korea Central 표에서 gpt-4.1, 4o, 5, 5-mini, 5.2, 5.4, 5.4-mini 가능, gpt-5.1·5.6-sol은 불가. | 동일 | 동일 | [확인] | https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/models-sold-directly-by-azure-region-availability |
| Azure Foundry, Standard(regional, 종량) | Korea Central 표에서 확인한 것은 text-embedding-3-large뿐. gpt-5.6-sol 등은 불가. | 동일 | 동일 | [확인] | 위와 동일 |
| Vertex AI, Gemini | 지역 ML 처리 보장은 모델별. 확인한 Gemini 3.5 Flash는 ML 처리 지역 목록에 asia-northeast1, asia-south1, asia-southeast1, australia-southeast1 등이 있고 asia-northeast3(서울)은 없음. Gemini 4 Neon은 global, us, eu만. 아시아 지역 ML 처리는 Single Zone Provisioned Throughput 필요(문서 문구). | 학습 미사용(허락 없이는). 로깅·캐시 조건은 1-4 | VPC-SC, CMEK(배치·캐시 등 기능별), PSC | [확인] | https://docs.cloud.google.com/gemini/platform/models/gemini/3-5-flash.md.txt , https://docs.cloud.google.com/gemini/platform/resources/data-residency.md.txt |
| Vertex AI, Claude(Google 관리형) | 서울 컬럼은 locations 표 헤더에 있으나 셀의 가용 표시를 텍스트로 읽지 못함. 모델별 서울 가용성 미확인. | CVP·Fable·Mythos는 최대 30일 로깅, ZDR은 프로젝트별 EFS 등록 필요. Opus·Sonnet·Haiku(CVP 아님)는 30일 abuse 로깅 없음. | VPC-SC, PSC | 서울 가용성 미확인. 보존은 [확인] | https://docs.cloud.google.com/gemini/platform/resources/locations.md.txt , https://docs.cloud.google.com/vertex-ai/generative-ai/docs/data-governance |
| Anthropic 직접 API | `inference_geo`는 `us`, `global`만. workspace geo도 `us`만. 한국 지정 불가. us 고정 시 1.1배 가격. | 기본: 대화 내용 미보존(Covered Models 제외). Legacy ZDR 가능(별도 계약). Fable·Mythos 5.x는 30일 보존 필수. 신고된 건은 최대 2년 보존 가능. | 별도 사설망 문서는 이번에 확인 못함 | [확인] | https://platform.claude.com/docs/en/manage-claude/data-residency , https://platform.claude.com/docs/en/manage-claude/api-and-data-retention |
| OpenAI 직접 API | API의 한국 리전 지정은 문서에서 확인 못함(미확인). ChatGPT Enterprise·Edu 기준: 한국은 data residency(저장)만, inference residency(GPU 처리)는 EU, US, UAE만. | 학습 미사용(옵트인 제외). abuse 로그 최대 30일. ZDR은 사전 승인 필요. EKM(AWS KMS, GCP, Azure Key Vault BYOK) 지원. | EKM | 보존·EKM [확인]. 한국 API 리전 미확인. 검색 결과는 아시아 data residency 발표에 한국 포함이라 함 [검색] | https://developers.openai.com/api/docs/guides/your-data , https://help.openai.com/en/articles/9903489-data-residency-and-inference-residency-for-chatgpt , https://openai.com/index/introducing-data-residency-in-asia/ |
| Gemini Developer API(AI Studio) 유료 | 로그가 Google 시설이 있는 어느 나라에서든 일시 저장·캐시될 수 있다고 명시. | 유료: 제품 개선에 미사용, 오남용 탐지용 로그 한시 보존. 무료: 제품 개선에 사용, 사람이 읽을 수 있음, 민감정보 입력 금지 문구. | - | [확인] | https://aistudio.google.com/docs/terms |

### 1-2. AWS Bedrock 세부 [확인]

- 보존 모드 4가지: `none`(제로 보존), `default`(모델 기본), `aws_review`, 레거시 `provider_data_share`. 계정 또는 프로젝트 단위로, **리전별로** 설정한다. 다른 리전으로 전파되지 않는다. 문서는 "Bedrock은 모델 제공사에 콘텐츠를 공유하지 않는다"고 명시한다. https://docs.aws.amazon.com/bedrock/latest/userguide/data-retention.html
- SCP로 조직 전체에 `none`만 허용하도록 강제하는 예시가 문서에 있다(`bedrock-mantle:DataRetentionMode` 조건 키). 같은 문서에 Fable 5.x는 `aws_review` 필수이므로 이 SCP와 충돌해 모델이 unavailable이 된다고 적혀 있다. 즉 최상위 Claude를 쓰면서 ZDR을 강제하는 것은 EFS ZDR 승인 없이는 불가능하다.
- ZDR은 AWS 계정팀을 통해 계정·모델별로 평가한다. Claude는 EFS 자격이 있으면 ZDR 가능. EFS/EDC는 현재 **프리뷰**이고, 프리뷰에 참여하면 해당 계정의 ZDR이 꺼지고 입출력이 보존된다(EFS는 고객 S3+KMS, EDC는 Amazon 관리 저장소). 자동 검토는 us-east-1과 eu-west-1에서 실행된다고 문서에 명시되어 있다. 따라서 이 경로는 한국 내 처리 요건과 충돌할 수 있다. https://docs.aws.amazon.com/bedrock/latest/userguide/anthropic-efs-enterprise-data-controls.html
- Cross-Region 규칙: geo 프로파일은 지역 안에서만 라우팅, global은 전 세계 상용 리전. 데이터는 AWS 네트워크 안에서 암호화되어 이동하고, CloudTrail에 소스 리전 기준으로 기록되며 `additionalEventData.inferenceRegion`으로 실제 처리 리전을 볼 수 있다. 문서는 데이터 거주 요건이 있으면 호출하려는 모든 소스 리전에서 `GetInferenceProfile`로 목적지 리전을 직접 확인하라고 한다. 오픈인(opt-in) 리전에서는 abuse 탐지를 위해 입출력이 저장될 수 있다고도 적혀 있다. https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles-support.html , https://docs.aws.amazon.com/bedrock/latest/userguide/cross-region-inference.html
- 모델 제공사는 Model Deployment Account에 접근할 수 없어 프롬프트·응답과 Bedrock 로그를 볼 수 없다. https://docs.aws.amazon.com/bedrock/latest/userguide/data-protection.html
- PrivateLink 서비스 이름: `com.amazonaws.{region}.bedrock-runtime`, `bedrock-mantle` 등. 엔드포인트 정책으로 호출 가능한 액션을 제한할 수 있다. https://docs.aws.amazon.com/bedrock/latest/userguide/vpc-interface-endpoints.html
- KMS 고객 관리형 키 적용 대상은 문서에 나열된 자원(모델 커스터마이즈, Agents, KB 수집, 평가 작업, S3 SSE-KMS 등)이다. 단순 온디맨드 추론 요청 자체에 대한 CMK 항목은 해당 페이지에 없었다. https://docs.aws.amazon.com/bedrock/latest/userguide/data-encryption.html
- Guardrails PII 필터: 확률적 ML 기반. 기본 엔티티는 미국·캐나다·영국 신분번호 등이며 **한국 주민등록번호 등 한국 전용 유형은 목록에 없다**. 사용자 정의 정규식으로 보완해야 하고 lookaround는 미지원. 툴 호출 인자·결과·정의에 포함된 PII는 필터가 평가하지 않는다. 마스킹은 모델 호출 로그(CloudWatch, S3)에 적용되지 않아 로그에는 원문이 남는다. bedrock-mantle 엔드포인트는 Guardrails 미지원(Opus 5 카드). https://docs.aws.amazon.com/bedrock/latest/userguide/guardrails-sensitive-filters.html
- Anthropic 한국 소식: 서울 사무소 개소는 2026-06-17 [검색, https://www.anthropic.com/news/seoul-office-partnerships-korean-ai-ecosystem]. 서울경제 2026-06-23 보도는 Opus 4.8을 AWS 서울 리전 in-region으로 "수 주 내" 제공 예정이라고 적었다 [확인, https://en.sedaily.com/news/2026/06/23/anthropic-to-run-claude-in-korea-targeting-finance-and]. 이후 AWS 문서상 서울 in-region은 Opus 5·Sonnet 5로 확인되며, Opus 4.8의 서울 in-region 출시 여부는 이번에 확인하지 못했다.

### 1-3. Azure OpenAI / Foundry 세부 [확인]

- 배포 유형별 처리 위치: Global은 어느 Azure 리전이든, Data Zone은 US/EU/APAC 존 안, Standard·Regional Provisioned는 지정 geography 안(운영상 geography 내 리전 간 이동 가능). 저장은 모든 유형에서 지정 geography. https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/deployment-types
- 신모델은 Global 먼저, 다음 Data Zone, geography 기반은 마지막이며 일정 보장이 없다고 문서에 적혀 있다. 한국 한정 처리를 원하면 신모델 지연을 감수해야 한다.
- 정책: 프롬프트·응답·임베딩·학습 데이터는 타 고객, OpenAI, 타 제공사에 제공되지 않고 모델 개선에 쓰이지 않는다. 모델은 stateless. https://learn.microsoft.com/en-us/azure/ai-foundry/responsible-ai/openai/data-privacy
- abuse monitoring 기본값: 오남용 징후가 탐지되면 프롬프트·응답 샘플이 검토 대상이 된다. 기본은 자동 검토(LLM 포함)이고 필요 시 Microsoft 직원이 사람 검토한다. 데이터 저장소는 고객 리소스가 속한 geography에 있다. 승인된 고객(managed customer)은 **modified abuse monitoring**을 신청해 저장·사람 검토를 끌 수 있고, 이때도 자동 검토는 남는다.
- **변경 사항(2026-11-17 갱신)**: 2026-11-01 이전 출시 모델에 대해 기존 승인 고객의 MAM은 유지된다. 2026-11-01 이후 출시 모델에는 향후 공지될 날짜부터 MAM이 제공되지 않으며, 기존 승인 고객도 새 데이터 보존·접근·안전 모니터링 방식을 따른다. 최소 30일 전 통지. 이 날짜 이후 모델(예: gpt-6.2-astra, 2026-11-17 출시)로 제로 보존을 전제하면 안 된다. 새 방식의 구체 보존 기간은 해당 페이지에 없었다(미확인).
- 확인 방법: 승인되면 리소스 JSON의 `ContentLogging=false` 또는 `az cognitiveservices account show`로 검증 가능.
- 사설망: 리소스 네트워크를 Disabled로 두고 Private Endpoint(`Microsoft.CognitiveServices/accounts`, sub-resource `account`, `privatelink-openai-azure-com` 영역)로만 접근. 이 문서는 Foundry classic 포털용이다. https://learn.microsoft.com/en-us/azure/ai-foundry/openai/how-to/network 새 포털용 문서와 OpenAI 호환 v1 엔드포인트의 사설망 지원은 이번에 확인하지 못했다(미확인).
- CMK: Azure Key Vault/Managed HSM 키. Responses API 저장, 파인튜닝, 배치, 평가 등 **저장 데이터**에 적용. 추론 런타임은 CMK 풀린 상태로 처리되며 "부분" 적용이라고 문서가 명시한다. 일부 에이전트 기능은 CMK 미지원. https://learn.microsoft.com/en-us/azure/foundry/concepts/customer-managed-keys
- Claude in Foundry: Anthropic 문서에 "Azure 호스팅 배포는 US Data Zone Standard 유형 가능"이라고 되어 있고, 한국 처리 옵션은 확인하지 못함(미확인). https://platform.claude.com/docs/en/manage-claude/data-residency

### 1-4. Google Vertex AI 세부 [확인]

- ZDR 조건: 학습에는 미사용. Google 모델 abuse 로깅은 Cloud ToS 하 고객에 한함. "일부 고급 AI 기능에서는 ZDR 불가" 명시. 요청-응답 로깅은 기본 꺼짐 유지. Interactions API는 `store` 기본 true(명시적 false 필요). Google Search 그라운딩은 쿼리 로그 최대 3일, Google Maps 그라운딩은 30일 저장이며 끌 수 없다. 캐싱은 24시간 내 삭제, 끌 수 있음(`roles/aiplatform.admin`). https://docs.cloud.google.com/vertex-ai/generative-ai/docs/data-governance
- 같은 페이지는 CMEK, VPC-SC, Access Transparency는 다루지 않는다고 명시했다. 별도 페이지에서 VPC-SC는 Gemini 포함 지원, Private Service Connect for Google APIs 또는 restricted VIP로 비공개 접근 가능, 요청·응답 로깅은 VPC-SC 환경에서 불가, URL context 실시간 fetch 비활성 등이 확인된다. https://docs.cloud.google.com/vertex-ai/docs/general/vpc-service-controls
- 모델 페이지(Gemini 3.5 Flash)는 배치·튜닝·컨텍스트 캐싱에 data residency, CMEK, VPC-SC, AXT 지원을 표기한다. Standard PayGo는 global, us, eu만.
- 글로벌 엔드포인트는 ML 처리 요건이 있으면 쓰지 말라고 명시. https://docs.cloud.google.com/vertex-ai/generative-ai/docs/learn/locations

### 1-5. 이 장의 핵심 리스크 3가지

1. "서울 리전에서 호출"이라는 사실만으로 처리 위치가 서울이라고 볼 수 없다. Bedrock global 프로파일, Azure Global·Data Zone, Vertex global은 모두 한국 밖 처리가 가능하다. 배포 유형과 프로파일 ID를 SCP·Azure Policy로 고정해야 한다. Azure는 정책으로 특정 배포 유형(`GlobalStandard` 등)을 막는 예시가 문서에 있다. https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/deployment-types
2. 최신·최상위 모델일수록 보존 의무가 붙는다(Claude Fable·Mythos, Azure 2026-11-01 이후 모델). 제로 보존과 최신 모델은 동시에 얻기 어렵다.
3. 가드레일·로그 함정: Bedrock 호출 로그와 Guardrails trace에 원문이 남고, Guardrails는 한국 신분번호를 기본 지원하지 않는다.

---

## 2. 에어갭·소버린 프런티어 옵션

| 옵션 | 한국 데이터 처리 위치 | 보존·학습 | 사설망 | 확인 수준 | URL |
|---|---|---|---|---|---|
| Google Distributed Cloud(GDC) air-gapped + Gemini | 고객·파트너 데이터센터 안(Gemini 엔드포인트가 고객 환경에서 동작). | 고객 환경 내 감사 로그·접근 제어. CPU(Intel TDX)·GPU(NVIDIA) confidential computing 지원. | 에어갭 | GA 발표 2025-08-28: Gemini 2.5 Flash/Pro, [확인]. Gemini 3.5 Flash GA 및 B300 GA는 IT Brief(2026-10-30) 보도 [검색]. 한국 내 공급·가격·국내 파트너는 미확인 | https://cloud.google.com/blog/topics/hybrid-cloud/gemini-is-now-available-anywhere , https://itbrief.com.au/story/google-adds-ai-partner-tools-to-air-gapped-cloud |
| Azure 소버린·정부 클라우드 + OpenAI | Azure Government는 별도 소버린 클라우드. 한국 기업 대상 여부는 미확인. | - | - | 검색 결과 [검색]. 에어갭에서 GPT 상용 모델을 구동하는 공식 근거는 못 찾음(미확인). gpt-oss(오픈웨이트)를 Azure Local·Foundry Local에서 돌린다는 답변은 Q&A 수준 [검색] | https://azure.microsoft.com/en-us/blog/unlock-new-insights-with-azure-openai-service-for-government/ |
| AWS GovCloud의 Claude | Opus 5 카드에서 us-gov-west-1, us-gov-east-1에 geo 프로파일 지원 및 mantle 엔드포인트 in-region 지원. 미국 정부 전용 리전이라 한국 기업 자격은 미확인. | - | - | [확인] 가용성만. 자격 미확인. AWS secret 리전의 Claude는 미확인 | https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-opus-5.html |
| OpenAI 한국 인프라(Stargate Korea) | 계획 단계. SK텔레콤·삼성 파트너 MOU(2025-10), 2026-03 착공 예정 보도(2026-02). 착공 이행 확인 못함. 한국 GPU 사용 보도. | 소버린·데이터 거주 조건은 해당 자료에 없음. | - | [검색] 계획만. 서비스 제공 아님 | https://openai.com/index/samsung-and-sk-join-stargate , https://www.asiae.co.kr/en/article/2026021115561476013 |
| 삼성SDS | 삼성클라우드플랫폼(SCP)은 CSAP 상등급, 대구 국가정보자원관리원 존에서 FabriX SaaS 제공 보도. ChatGPT Enterprise 리셀러 계약(2025-12) 체결. | - | 공공 범정부 AI 공통기반에 FabriX·네이버 클로바 스튜디오 탑재 | [검색]. 공공 망분리에서 OpenAI 모델 사용 가능 여부는 못 찾음(미확인) | https://www.hankyung.com/article/2025122317431 , https://zdnet.co.kr/view/?no=20260908160644 |
| KT + Microsoft | 2024-09 5년 파트너십, GPT-4o 한국형·소버린 클라우드 협력 발표. 2026년 서비스·CSAP 현황은 확인 못함. | - | - | [검색] 2024년 자료. 현재 상태 미확인 | https://news.microsoft.com/source/2024/09/29/kt-corporation-and-microsoft-take-giant-step-to-accelerate-ai-innovation-in-korea/ |
| 네이버클라우드 | 자체 하이퍼클로바X 중심. 외산 프런티어 모델 제공 근거를 못 찾음. | - | - | [검색]. 미확인 | https://www.ddaily.co.kr/page/view/2025042313315249435 |

해석: 한국 CSAP·소버린 존에서 Claude·GPT·Gemini 최신 모델을 그대로 제공한다는 근거는 이번 조사에서 확인되지 않았다. 확인된 에어갭 프런티어는 Google GDC의 Gemini뿐이고 최신 Gemini의 GA 시점은 공식 릴리스 노트로 재확인해야 한다. 미국 정부 리전(GovCloud) 같은 경로는 한국 기업의 자격 요건을 확인하기 전에는 선택지로 볼 수 없다.

---

## 3. 기밀 컴퓨팅(Confidential computing) 추론: 실제 보장 범위

| 기술 | 보장하는 것 | 보장하지 않는 것·한계 | 확인 수준 | URL |
|---|---|---|---|---|
| Azure Confidential AI | 하드웨어 TEE(CPU·GPU)로 사용 중 데이터와 모델 IP 보호. Confidential Inferencing은 프롬프트·응답을 추론 중 보호하고 원격 증명(attestation)으로 요청이 승인된 용도로만 처리됨을 검증 가능하다고 기술. Confidential VM(SNP, TDX), ACI Confidential Containers 제공. | 해당 페이지의 GPU VM(AMD SEV-SNP+A100)은 limited preview로 적혀 있다(페이지 갱신 2026-10-28이나 문구가 낡았을 수 있음). Azure의 GPT 프런티어 모델이 기밀 추론으로 제공되는지는 페이지에 없음(미확인). 문서는 de-identification만으로는 취약하다고 한계를 인정. | [확인] | https://learn.microsoft.com/en-us/azure/confidential-computing/confidential-ai |
| NVIDIA Confidential Computing(H100, Blackwell) | GPU·CPU 기반 사용 중 워크로드 보호, 비밀 해제 전 하드웨어·보안 구성 증명. 신뢰 경계는 배포 방식(베어메탈, VM, 컨테이너)에 따라 다름. | 이 페이지에서 H100·Blackwell 개별 사양, 사이드채널·물리 공격 범위는 읽지 못함(미확인). 베어메탈에서는 테넌트 호스트 소프트웨어·관리자는 여전히 신뢰 대상. | [확인-부분] | https://docs.nvidia.com/confidential-computing/ |
| Google Confidential GKE Nodes | AMD SEV, SEV-SNP, Intel TDX 지원. GDC air-gapped 블로그는 CPU(TDX)·GPU(NVIDIA) 기밀 컴퓨팅 지원을 언급. | GPU 기밀 노드 상세·GA 여부는 읽지 못함(미확인). | [확인-부분] | https://docs.cloud.google.com/kubernetes-engine/docs/how-to/confidential-gke-nodes |
| Apple Private Cloud Compute | stateless 처리, 보안 부팅·코드 서명으로 허가된 코드만 실행, 원격 셸 없는 노드, 요청 비표적화, 투명성 로그. | Apple 기기용이며 타사 프런티어 API로 쓸 수 없다. 노드에서 데이터는 평문 처리. 공격 위험을 줄이는 것이지 제거하는 것이 아니라고 명시. | [확인] | https://security.apple.com/blog/private-cloud-compute/ |
| Anthropic Confidential Inference(2025-06 연구) | 프롬프트·가중치를 암호화 상태로 두고 격리 VM의 소형 로더에서만 복호화, TPM 증명 후 키 서버가 키 해제하는 설계안. | 스스로 "대화를 시작하기 위한 스케치"이고 예측하기 이르다고 명시. 고객 대상 제품 약속이 아님("designed to", "help ensure"). 가속기 기밀 컴퓨팅 미성숙, 당시에는 컴퓨트 제공사의 물리·하이퍼바이저 보안에 의존. Opaque Systems 기술 라이선스·인력 영입 보도(2026-10)는 [검색]. | [확인] 연구 글. 제품화는 미확인 | https://www.anthropic.com/research/confidential-inference-trusted-vms , https://thenewstack.io/anthropic-opaque-confidential-computing/ |

실제 보장 범위 정리(문서 기반 판단)
- 기밀 컴퓨팅이 막는 것: 클라우드 운영자·하이퍼바이저·루트 관리자가 처리 중 메모리를 읽는 경로. 증명으로 "어떤 코드가 돌고 있는지" 검증 가능.
- 막지 못하는 것: 모델 제공사가 정책상 로그·보존을 남기는 경로, 애플리케이션 버그, 프롬프트에 든 정보가 출력에 새는 문제, 사이드채널.
- 현재 Claude·GPT·Gemini 상용 API를 고객이 증명을 받아 기밀 추론으로 호출한다는 공개 근거는 이번 조사에서 확인되지 않았다. 따라서 이 장의 기술은 자체 호스팅(오픈웨이트·GDC 등) 또는 장래 옵션으로 분류한다.

---

## 4. 원문을 보내지 않는 아키텍처 패턴

중요: 아래 패턴 중 "스키마만 전송", "로컬 소형 모델이 마스킹하고 프런티어가 추론"은 벤더 공식 문서에 이름 붙은 레퍼런스 아키텍처를 찾지 못했다(미확인). 근거는 벤더 문서의 개별 기능 설명이며, 조합은 이 보고서의 설계 판단이다.

| 패턴 | 구성 | 근거(문서가 보장하는 부분) | 한계 | 확인 수준 | URL |
|---|---|---|---|---|---|
| A. 코드 생성형(스키마·메타만 전송, 코드는 로컬 실행) | 모델에 컬럼명·타입·가짜 샘플 몇 행만 주고 pandas 등 코드를 작성시킨다. 코드는 사내에서 실제 Excel에 실행하고 집계 결과만 사람이 검토. | Claude의 bash, text editor, computer use, memory 도구는 고객 환경에서 실행되는 클라이언트 측 도구이고 ZDR 적격. 서버 측 code execution 도구는 컨테이너 데이터 최대 30일 보존, ZDR 부적격. 자체 호스팅 Managed Agents 샌드박스는 도구 실행·파일시스템이 고객 인프라에 남는다. | 컬럼명·시트명 자체가 민감할 수 있다(코드 자동 생성 시 프롬프트에 포함). 서버 측 code execution·Files API·Batch는 ZDR 대상이 아니므로 쓰지 말 것. Claude for Excel은 ZDR 비적격으로 명시. 구조화 출력의 JSON 스키마는 서버에 24시간 캐시되므로 스키마에 개인정보를 넣지 말 것(PHI 지침). | [확인] | https://platform.claude.com/docs/en/manage-claude/api-and-data-retention |
| B. 가명처리 게이트웨이(Presidio anonymize → 프런티어 → deanonymize) | 사내 프록시에서 PII 탐지 후 replace, hash, mask 또는 encrypt로 치환하고, 응답에서 매핑·복호화로 복원. | Presidio는 analyzer와 anonymizer로 구성. 연산자는 replace, redact, mask, hash(솔트 지정 시 참조 무결성 유지), encrypt(키 필요), deanonymize는 decrypt. | 공식 페이지에 "모든 민감정보를 찾는다는 보장은 없다"고 명시. 한국어 주민번호 등 인식기 지원은 이번에 확인 못함(미확인): 사용자 정의 인식기 작성·검증 필요. 모델이 문맥으로 재식별 가능. | [확인] | https://presidio.dataprivacystack.org/ , https://presidio.dataprivacystack.org/anonymizer/ |
| C. 로컬+프런티어 분업 | 사내 소형·오픈웨이트 모델이 마스킹·요약·청킹하고, 프런티어는 정제본만 추론. | 벤더 문서 근거 없음(미확인). 설계 판단. | 로컬 모델 요약 품질이 병목. 요약에 원문이 섞일 수 있음. | 미확인 | - |
| D. 합성 데이터(SDV) | 실데이터로 합성기를 학습해 통계 구조가 같은 합성 표를 만들고 이를 프런티어에 전달해 코드·분석을 개발한 뒤 실데이터에 적용. | SDV는 단일·시퀀스·다중 테이블 합성, 로컬 CPU 실행, 유사도 평가 도구, anonymization 옵션 제공. Community와 Enterprise 라이선스 구분. | 해당 페이지는 차등 프라이버시를 언급하지 않았다(미확인). 합성 데이터가 원본 개인을 재식별시키지 않는다는 보장은 문서에 없음. 법률 서술형 문서에는 부적합(표 형식 데이터용). | [확인] | https://docs.sdv.dev/sdv |
| E. 설정 방어 2선 | 위 패턴을 쓰더라도 클라우드는 1장의 사설망·ZDR·키 설정 적용. | 1장 참조 | 가드레일은 툴 호출 인자를 검사하지 않는다(Bedrock). | [확인] | 1장 URL |

---

## 5. 권고 구성 (근거 종합, 설계 판단)

데이터 민감도별 단순 규칙

| 데이터 등급 | 권고 | 이유(근거 장) |
|---|---|---|
| 상: 주민번호·계좌 포함 Excel, 소송 비밀 법률문서 | 프런티어 클라우드에 원문 미전송. 패턴 A(스키마+로컬 코드 실행)와 패턴 D. 서술 분석이 꼭 필요하면 GDC air-gapped Gemini 또는 사내 오픈웨이트 검토. | 상용 API는 보존·검토 경로가 남고(1장), 기밀 추론 상용 근거 없음(3장) |
| 중: 가명처리 가능한 업무 데이터 | 패턴 B + Bedrock 서울 in-region(Opus 5/Sonnet 5, retention `none`) + PrivateLink + SCP로 global 프로파일 차단. | 서울 in-region 확인(1-1), ZDR 구조 확인(1-2) |
| 하: 공개·비식별 데이터 | 직접 API 또는 global 프로파일 허용. 비용 최적화. | - |

운영 체크리스트
1. SCP로 허용 프로파일 ID와 리전을 고정(Bedrock), Azure Policy로 `GlobalStandard` 차단, 배포 유형 점검. [확인 근거: 1-2, 1-1]
2. 호출 전 `GetInferenceProfile`과 CloudTrail `inferenceRegion`으로 실제 처리 리전을 검증. [확인]
3. 모델 호출 로그·트레이스에 원문이 남는 설정(CloudWatch, S3 로깅)을 끄거나 별도 보호. [확인]
4. Azure는 2026-11-01 이후 출시 모델에서 MAM이 종료될 예정임을 계약·DPA에 반영. [확인]
5. Anthropic Fable·Mythos 계열을 쓰려면 30일 보존 또는 EFS ZDR 승인 경로와, 그 자동 검토가 한국 밖(us-east-1, eu-west-1)에서 이뤄진다는 점을 법무와 확인. [확인]
6. Excel 특화: 숨김 시트, 셀 주석, 문서 속성, 외부 링크에도 개인정보가 있을 수 있으므로 업로드 전 제거(이 항목은 설계 판단이며 벤더 문서 근거를 찾지 않았다).

## 6. 남은 미확인 항목 (직접 확인 필요)

- Vertex AI 서울(asia-northeast3)의 모델별 가용 표시: locations 표의 셀 마크를 텍스트로 읽지 못했다. 콘솔 또는 `gcloud`로 직접 확인.
- OpenAI API(비 ChatGPT)의 한국 data residency 리전 지원: developers.openai.com의 residency 하위 페이지가 404. 계정팀 확인.
- Azure OpenAI v1 엔드포인트의 Private Endpoint 지원, 새 Foundry 포털 기준 네트워크 문서.
- Azure MAM 종료 후 새 보존 방식의 구체 기간.
- Bedrock의 OpenAI·Gemini급 타사 프런티어 모델의 서울 가용성(이번에 Claude 외 모델 페이지를 읽지 못했다).
- CSAP 인증 범위에 Claude·GPT·Gemini 최신 모델이 포함되는지(삼성SDS, KT, 네이버).
- Anthropic Opus 4.8 서울 in-region 출시 여부(서울경제 보도는 예정으로만 확인).
