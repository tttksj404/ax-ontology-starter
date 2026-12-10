# 프런티어 AI의 방어(보안) 활용 2025-2026 + 한국 망분리 예외 리서치

작성일 2026-12-10. 표기: [확인]=1차 출처(공식 페이지·GitHub API)를 직접 열어 확인 / [검색]=검색 결과·언론 보도 수준(2차) / 미확인=근거 못 찾음 / [분석]=이 문서의 판단(출처 아님).
GitHub 스타는 2026-12-10 GitHub API 조회값이다.

## 0. 먼저 알아둘 정정 3가지
1. 금융위 문서에는 "프런티어 AI"라는 용어가 보이지 않고 "고성능 AI"로 표기한다. 2차 보도자료는 기사에서 "프런티어 AI"로 옮겼다 [검색]. 1차 비조치 기사(전자신문)에는 "프런티어 AI"와 "Mythos" 언급이 없다 [확인-기사 본문].
2. 2차는 "2026-09에 15개사 선정"이 아니다. 9/3에 세부방안을 확정(최대 15개사)했고, 10/7 선정 예정이던 것이 해킹 사고로 연기된 뒤 11월 초 13곳이 선정·통보됐다는 보도가 있다 [검색]. 비조치의견서 실제 발급일은 미확인.
3. 1차 10개사의 구체적 모델명(예: Claude Mythos 사용 여부)은 어떤 기사에도 없다 [확인]. 당국 문서는 "외부의 고성능 AI + 클라우드 보안 SaaS"라고만 쓴다.

## 1. 한국 규제 개방

### 1-1. 타임라인
| 날짜 | 사건 | 근거 |
|---|---|---|
| 2026-04-07 | Anthropic, Claude Mythos Preview·Project Glasswing 공개 | [확인] https://www.anthropic.com/research/mythos-preview |
| 2026-04 중순 | 과기정통부가 통신3사·네이버·카카오·쿠팡 CISO 소집 긴급회의, 금융위 권대영 부위원장 주재 긴급 점검회의 | [검색] https://www.koreatimes.co.kr/business/banking-finance/20260417/korean-financial-firms-brace-for-ai-driven-cyber-risks-from-mythos |
| 2026-05-22 | 금융위 "고성능 AI 관련 금융권 보안위협 대응 간담회"(보도자료 5/26 게시) | [확인] https://www.fsc.go.kr/po010103/86972?curPage=30 |
| 2026-06 | 1차 10개사 비조치의견서(1년) | [검색] https://www.etnews.com/20260623000315 |
| 2026-09-03 | 2차 세부방안: 신청 대상 75개사, 선정 최대 15개사 | [검색] https://www.segye.com/newsView/20260903512519 |
| 2026-10-03~07 | 금융권 해킹 사고 연속, 2차 선정(10/7) 연기. 1차 선정사 중 신한은행(약 2.5만 명 정보 유출)·하나은행(89명) 피해 보도 | [검색] https://biz.sbs.co.kr/amp/article/20000338520 , https://ceoscoredaily.com/page/view/2026100715555094544 |
| 2026-11-06 | 2차 13곳 선정·통보 보도(농협은행, 기업은행, 카카오페이, 토스페이, 삼성생명, 교보생명, 신한라이프, 토스증권, KB국민카드 등 9곳만 명단 확인, KB국민은행은 1·2차 모두 제외) | [검색] https://www.mt.co.kr/finance/2026/11/06/2026110615485430166 |

### 1-2. 금융위 5/22 방안 핵심 [확인: 금융위 보도자료 요약 열람]
- 배경: Anthropic "미토스" 등 고성능 AI가 취약점 탐색·해킹에 악용될 우려와, 방어에 쓰면 보안 역량이 커진다는 의견. 금융사는 망분리가 AI 기반 보안체계 구축을 막는다고 지적. 근거 규제는 전자금융감독규정 제15조(망분리).
- 완화 범위: "보안 목적의 AI 활용"에 한정. 고성능 AI를 이용한 취약점 테스트, 보안 SaaS 솔루션 도입.
- 신청 자격(1차): 총자산 10조원 이상, 상시종업원 1,000명 이상, 전담 CISO 의무 대상 49개사. 2차는 총자산 2조원·종업원 300명 이상으로 완화, 전자금융업자(연 전자금융거래액 2조원 이상 등) 추가, 총 75개사(금융 59·전금업자 16) [검색: 세계일보 2차 기사].
- 절차·기간: 전문가 평가(보안관리 역량, AI 활용 능력) → 금융위 보고 → 비조치의견서, 1년 한시. 1회차 10개사 이내(6~7월), 2회차 10~20개사(8~9월), 3회차 4분기 예정이었으나 일정은 밀림.
- 조건: "보완적 보안 규율" 준수 + 테스트에서 확인된 AI 보안 위험성·악용 시 위험도·방어 요령을 정부에 의무 보고. 정부는 AI 가이드라인 개정에 활용.
- 1차 비조치 기사(전자신문)가 전하는 조건: 이용 SaaS는 국내외 클라우드 보안인증(SOC2, FedRAMP, ISO27017, CSAP, MTCS, ISMS-P) 보유 서비스로 한정, 개인신용정보 등 중요정보의 외부 전송·유출 여부 모니터링·통제 [검색].
- 지원책: 금융보안원 "금융 AI보안연구소"·"AI보안 지원센터" 신설, 민간 기술자문단, 상황대응반, 미신청사 대상 외부 공격표면 AI 취약점 점검 지원(7월까지 최대 17개사), 적법한 보안 패치 중 발생한 경미한 전산장애 제재 감경·면책 추진, 핀테크 점검 비용·도구 지원 [확인].
- 2단계: 고도 역량 입증 회사는 혁신금융서비스(기획형) 등으로 망분리 전면 해제 검토 [확인]. 2차 발표 시 디지털금융정책관이 "전면해제 방안 관계기관 논의 중" 발언 [검색].
- 데이터 범위·망 구성·대체통제의 세부 요건은 보도자료 본문에 없다. 별첨1 「고성능AI 관련 금융권 보안위협 대응방안」에 있을 수 있으나 이번 조사에서 열람하지 못했다. **미확인**.

### 1-3. 모델·용도 [검색]
- 용도: 소스코드 분석, 시스템 취약점 점검, 외부 클라우드 보안 솔루션을 주요 서버에 적용, 직원 PC·서버 이상행위 SaaS EDR 검토, FDS 투입 계획. https://koreafuture.co.kr/m/view.php?idx=30015&mcode= , https://www.mt.co.kr/finance/2026/11/06/2026110615485430166
- 로그 분석을 명시한 기사는 확인하지 못했다. 미확인.
- 1차 테스트 평가(2차 발표 시 논의): 프런티어 AI는 방대한 소스코드를 수 시간 내 분석하고 기존 취약점을 일관되게 찾는 데 강점. 금융권은 공격표면 관리 강화, 패치 신속화, AI 활용 대응체계가 필요하다고 제시 [검색: 세계일보].
- 선정 금융사가 Mythos Preview에 접근하는지(Glasswing 파트너 여부)는 근거 없음. 미확인. Glasswing 공식 파트너 목록에는 한국 기관이 없다 [확인].

### 1-4. 국정원·KISA·금융보안원 2026 발언
- 국정원장(이종석), 2026-09-17 사이버 서밋 코리아: 고성능 AI 출현으로 위협 수준 상승. 안전성 평가를 LLM에서 AI 에이전트로 확대, 결과를 NCTI에 게시. AI 레드티밍 가이드라인·AI 보안 플레이북 2026-12 배포 예정 [검색] https://biz.sbs.co.kr/amp/article/20000335356
- KISA, 2026-10-03 "최근 사이버공격 대비 기업 보안강화 권고": 웹·API 취약점·인증정보 노출 우선 점검, 관리자 MFA, SSRF류 외부 URL 요청 제한 등. 기사에 AI 에이전트 공격 여부는 없음 [확인-기사] https://news.mtn.co.kr/news-detail/2026100412104913447
- 금융보안원: AI Agent 기반 공격 시도를 실제 탐지했다고 밝힘, 금융당국이 AI 에이전트 의심 IP 28개를 500여 금융사에 공유 [검색: 보도 종합, 1차 원문 미확인]. 신한은행 사고에 AI 자동화 도구 가능성 제기는 추정 단계이며 단정 불가.
- 과기정통부·정부: 민관 합동 대응, "한국형 미토스"·국산 AI 기반 정보보호 전환 2027년 추진 보도 [검색] https://mobile.newsis.com/view/NISX20260529_0003649034
- 국정원이 Mythos 자체를 언급한 1차 자료는 못 찾았다. 미확인.

## 2. 벤더 보안 프로그램 2025-2026

### Anthropic
- **Claude Mythos Preview / Project Glasswing** (2026-04-07) [확인] https://anthropic.com/project/glasswing , https://www.anthropic.com/research/mythos-preview
  - 범용 모델이며 보안 특화 학습은 아니라고 설명. 일반 공개 계획 없음. "gated research preview".
  - 초기 파트너: AWS, Apple, Broadcom, Cisco, CrowdStrike, Google, JPMorganChase, Linux Foundation, Microsoft, NVIDIA, Palo Alto Networks + 핵심 SW 유지 조직 40여 곳 추가. 단가 $25/$125 per M 토큰(Claude API, Bedrock, Vertex, Foundry). 사용 크레딧 최대 $1억, 오픈소스 보안 단체 기부 $400만.
  - 주장 결과(Anthropic 자체 주장): 모든 주요 OS·브라우저에서 제로데이 발견·익스플로잇 가능, Firefox 147 JS 셸 익스플로잇 Opus 4.6은 수백 시도 중 2건 vs Mythos 181건. 27년 된 OpenBSD TCP SACK 버그(탐색 비용 약 $2만, 약 1,000회 실행), 16년 된 FFmpeg H.264 버그, FreeBSD NFS RCE CVE-2026-4747. 198건 수동 검토에서 전문가가 심각도 89% 정확 일치. 발견 취약점의 99% 이상이 미패치 상태이며 SHA-3 해시로 사후 공개 약속.
  - 방어자 권고: 이미 쓸 수 있는 모델(Opus 4.6 등)로 취약점 탐색·분류, 패치 주기 단축, 사고대응 자동화.
  - 2026-06-02 확대: 약 150개 조직·15개국 이상 추가, 접근 전 보안 요건 충족 필수, 초기 파트너가 고·치명 취약점 1만 건 이상 발견. 일반 공개는 오용 방지 안전장치 미비로 시기 미정. Cyber Verification Program 확대 의향 [확인] https://anthropic.com/news/expanding-project-glasswing
- **Claude Code Security Review**(GitHub Action + `/security-review` 명령) [확인] https://github.com/anthropics/claude-code-security-review : PR diff를 Claude로 분석해 라인별 코멘트, 오탐 필터. README 경고: 프롬프트 인젝션에 하드닝되지 않았으므로 신뢰할 수 있는 PR에만 사용, 외부 기여자 워크플로는 승인 필수.
- 오탐·일반화 리스크: Anthropic 수치는 자사 평가이며 독립 검증 아님 [분석].

### OpenAI
- **Aardvark → Codex Security** (2026-03-06 research preview) [확인] https://openai.com/index/codex-security-now-in-research-preview : 리포지토리 분석, 편집 가능한 위협모델 생성, 샌드박스에서 검증·PoC, 패치 제안. ChatGPT Pro/Enterprise/Business/Edu에 제공(처음 한 달 무료). 주장: 지난 30일간 외부 베타 리포 120만 커밋 스캔, 치명 792건·고위험 10,561건, 노이즈 84% 감소, 오탐 50% 이상 감소, OpenSSH·GnuTLS·PHP·Chromium 등에 보고해 CVE 14건.
- **Trusted Access for Cyber** (2026-02-05) [확인] https://openai.com/index/trusted-access-for-cyber/ : 신원·신뢰 기반 프레임워크. 개인은 chatgpt.com/cyber에서 신원 인증, 기업은 담당자 통해 팀 단위 신청, 더 허용적 모델은 초대제. 모델 GPT-5.3-Codex(자사 최고 사이버 역량). 사이버 방어 API 크레딧 $1,000만. 데이터 유출·악성코드·무단 테스트는 금지, 분류기 모니터링.
- 오픈소스 `openai/codex-security`(CLI·TS SDK)가 존재 [확인-GitHub API, 6항 참조].

### Google
- **Big Sleep**(DeepMind+Project Zero): 2025-07 SQLite CVE-2025-6965를 공격 직전 발견·차단했다는 Google 주장 [확인] https://cloud.google.com/blog/products/identity-security/cloud-ciso-perspectives-our-big-sleep-agent-makes-big-leap . 2025-08 FFmpeg·ImageMagick 등 20건 보고, 사람이 보고서 검토 후 제출 [검색] https://techcrunch.com/2025/08/04/google-says-its-ai-based-bug-hunter-found-20-security-vulnerabilities/
- **CodeMender**(2025-10-06): 오픈소스에 보안 패치 72건 업스트림, 모든 패치는 사람이 검토 후 제출 [검색] https://deepmind.google/discover/blog/introducing-codemender-an-ai-agent-for-code-security/
- **Sec-Gemini**: Timesketch의 에이전트형 로그 분석에 사용 [검색]. 2026 업데이트 1차 자료는 못 찾았다. 미확인. Google SecOps 에이전트(2026-06 블로그) 존재 [검색].

### Microsoft Security Copilot
- 에이전트(피싱 트리아지, 알럿 트리아지, 위협헌팅 어시스턴트, 취약점 복구 등), Azure OpenAI 모델 사용, 고객 데이터로 모델 학습 안 함, 에이전트별 관리형 ID·RBAC, 일부 에이전트 프리뷰, 승인 필요 행위 존재, ISO 42001. 정부·소버린 클라우드 미지원 [확인] https://learn.microsoft.com/copilot/security/rai-faqs-security-copilot-agents (카드 갱신 2026-10-09). M365 E5/E7에 포함 보도 [검색] https://techcommunity.microsoft.com/t5/microsoft-security-copilot-blog/from-alert-overload-to-decisive-action-how-security-copilot/ba-p/4504213

## 3. 오픈소스 도구 (스타: 2026-12-10 GitHub API)

### 3-1. AI 보안 리뷰·침투 에이전트
| 저장소 | 스타 | 마지막 push | 라이선스 | 용도 |
|---|---|---|---|---|
| anthropics/claude-code-security-review | 7,317 | 2026-02-11 | MIT | PR 보안 리뷰 Action |
| openai/codex-security | 14,647 | 2026-12-10 | Apache-2.0 | Codex Security CLI·SDK, 취약점 탐색·검증·수정 (생성 2026-07-13) |
| usestrix/strix | 79,806 | 2026-12-10 | Apache-2.0 | 오픈소스 AI 침투 테스트 에이전트 |
| KeygraphHQ/shannon | 52,838 | 2026-12-02 | AGPL-3.0 | 웹앱·API 화이트박스 AI 펜터스터(소스 분석 후 익스플로잇) |
| GreyDGL/PentestGPT | 16,812 | 2026-07-14 | MIT | LLM 침투 테스트 에이전트 프레임워크 |
| 0x4m4/hexstrike-ai | 14,335 | 2026-08-03 | MIT | AI 에이전트용 MCP 서버(보안 도구 다수 연결). 공격 자동화 성격이 강해 주의 |
| aliasrobotics/cai | 9,899 | 2026-08-22 | NOASSERTION | Cybersecurity AI 프레임워크. **아카이브됨** |
| BitterSecurity/Decepticon | 10,116 | 2026-12-09 | Apache-2.0 | 레드팀 자율 해킹 에이전트 |
| GH05TCREW/pentestagent | 3,366 | 2026-12-07 | MIT | 블랙박스 보안 테스트 에이전트 |
| Tencent/AI-Infra-Guard | 7,922 | 2026-12-10 | Apache-2.0 | AI 인프라·MCP·스킬 스캔 레드팀 플랫폼 |
| projectdiscovery/nuclei | 33,666 | 2026-12-09 | MIT | 템플릿 기반 취약점 스캐너(비AI. AI 템플릿 생성 기능 여부는 미확인) |
| google/oss-fuzz-gen | 1,453 | 2026-11-10 | Apache-2.0 | LLM 퍼징 하니스 생성 |

- 비고: "nuclei-ai", "xbow 오픈 파트"는 별도 저장소를 확인하지 못했다. 미확인. Big Sleep은 비공개.
- 검색에서 상위에 뜬 BaaRai/ARTEX(35,825), affaan-m/ECC(320,361), mukul975/Anthropic-Cybersecurity-Skills(37,343), elementalsouls/Claude-BugHunter(37,103) 등은 내용·신뢰성을 검증하지 못했다. 스타 수가 비정상적으로 보일 수 있으니 도입 전 코드 직접 검토 필요 [분석].
- NVIDIA/SkillSpector(29,323, Apache-2.0, 2026-12-10)는 AI 에이전트 스킬 스캐너 [확인-GitHub API 설명].

### 3-2. LLM 앱 레드팀·방어
| 저장소 | 스타 | push | 라이선스 | 용도 |
|---|---|---|---|---|
| promptfoo/promptfoo | 28,206 | 2026-12-10 | MIT | 프롬프트·에이전트·RAG 평가 + 레드팀 |
| NVIDIA/garak | 10,380 | 2026-12-09 | Apache-2.0 | LLM 취약점 스캐너 |
| microsoft/PyRIT | 5,319 | 2026-12-10 | MIT | 생성형 AI 위험 식별 프레임워크 (구 Azure/PyRIT는 아카이브 스텁, 131★) |
| meta-llama/PurpleLlama | 4,511 | 2026-12-08 | NOASSERTION | Llama Guard, Prompt Guard, Code Shield, CyberSecEval 모음. 코드 MIT, 모델은 Llama 커뮤니티 라이선스 [확인-README] |
| NVIDIA-NeMo/Guardrails | 7,672 | 2026-12-09 | NOASSERTION | 프로그래머블 가드레일 |
| confident-ai/deepteam | 3,144 | 2026-11-25 | Apache-2.0 | LLM·에이전트 레드팀 |
| invariantlabs-ai/invariant | 480 | 2026-01-12 | Apache-2.0 | 에이전트 가드레일 |
| protectai/llm-guard | 3,228 | 2026-07-08 | MIT | 입출력 스캐너. **아카이브됨** |
| protectai/rebuff | 1,535 | 2024-08-07 | Apache-2.0 | 프롬프트 인젝션 탐지. **아카이브됨** |
| OWASP/www-project-top-10-for-large-language-model-applications | 1,530 | 2026-08-05 | NOASSERTION | OWASP LLM Top 10 문서 |

- LlamaFirewall은 PurpleLlama 하위 디렉터리로만 확인했고 별도 스타·설명은 못 봤다 [확인-README].
- Lakera 대체제는 별도 조사하지 않았다. 미확인.

### 3-3. 시크릿 스캐너(6절 전처리용)
- gitleaks/gitleaks 31,695★ MIT, push 2026-12-09 / trufflesecurity/trufflehog 29,969★ AGPL-3.0, push 2026-12-09 [확인-GitHub API].

### 3-4. 안전 실행 원칙 [분석]
1. 인가된 대상만(서면 범위·기간·IP). 외부 서비스·제3자 클라우드 대상 금지.
2. 전용 VM/컨테이너, 이그레스 허용 목록, 일회용 크리덴셜, 운영망·운영 DB 미연결, 스테이징 복제본 사용.
3. 에이전트의 파괴적 도구(쉘, exploit, 쓰기 API)는 사람 승인 게이트. AGPL(Shannon·TruffleHog)은 사내 사용·배포 의무를 법무 확인.
4. 도구 자체가 공급망 리스크: 핀 고정, 해시 검증, 코드 검토 후 도입. 아카이브된 저장소(CAI, llm-guard, rebuff)는 신규 도입 비권장.
5. claude-code-security-review는 외부 PR 대상 자동 실행 금지(README 경고).

## 4. 규제 대상 한국 기업 SOC·보안팀의 실무 패턴 [분석, 공식 요건 아님]
금융위 세부 대체통제 요건은 미확인이므로, 아래는 공개 사실(1차 비조치 조건, 벤더 문서)에서 도출한 설계안이다. 실제 적용 전 자사 비조치의견서·내부 법무·금융보안원 가이드와 대조해야 한다.

1. **전송 가능 데이터 등급**
   - 가능(예): 비밀·고객정보 제거된 소스 diff, 오픈소스·자사 비핵심 코드, 마스킹된 로그 샘플, 공개 CVE·위협정보, 설정 파일의 구조(값 제거).
   - 금지(기본): 개인신용정보·고유식별정보, 크리덴셜·키, 운영 DB 덤프, 미공개 취약점 상세 PoC 원본, 망분리 대상 핵심 설계서. 금융위가 중요정보의 외부 전송 모니터링·통제를 조건으로 둔 것은 확인됨(전자신문 [검색]).
2. **전송 전 시크릿 스캔**: gitleaks(pre-commit/CI) + trufflehog(검증 모드는 외부 호출이므로 오프라인 정책 확인)를 프록시 앞단 게이트로 두고, 탐지 시 전송 차단·마스킹. 로그는 PII 마스킹(주민번호·카드·계좌 정규식) 후 샘플링.
3. **테넌트·보존**: 상용 API 키 기반 조직 계정만 사용(개인 소비자 플랜 금지). Anthropic ZDR은 승인 필요, API·Claude Code Enterprise에 적용되고 소비자 플랜에는 적용 안 됨, 안전 분류 결과는 보관됨 [확인] https://privacy.claude.com/en/articles/8956058-i-have-a-zero-data-retention-agreement-with-anthropic-what-products-does-it-apply-to . 클라우드 경유 시 Bedrock/Vertex/Foundry 리전·계약 확인. Microsoft Security Copilot은 고객 데이터를 모델 학습에 쓰지 않는다고 명시 [확인]. 국내 클라우드 보안인증(CSAP, ISMS-P 등) 보유 여부는 1차 비조치 조건과 일치시킬 것 [검색].
4. **망 구성**: 전용 보안 분석 구간(DMZ 성격)에서 아웃바운드를 AI 엔드포인트 도메인으로만 허용, 프록시에서 DLP·로깅, 인바운드 차단. 에이전트가 사내 시스템을 직접 호출하지 않도록 읽기 전용 커넥터만 허용.
5. **사람 승인**: AI 결과는 "후보"로만 취급. 차단·격리·패치·계정 정지 같은 변경 행위는 담당자 승인(Microsoft도 승인 요구·최소 비가역 행위를 설계 원칙으로 명시 [확인]). 에이전트 ID·권한은 최소 권한(RBAC).
6. **프롬프트 인젝션 방어**: 로그·코드·티켓 내용은 신뢰할 수 없는 입력. 외부 PR·공격자 제어 문자열이 에이전트 지시로 해석되지 않게 도구 권한을 분리. Prompt Guard·Llama Guard 등 입력 필터와 출력 검증 병행.
7. **평가**: 도입 전 자사 과거 취약점·사고 티켓으로 골든셋을 만들고 재현율·오탐률·분류 시간을 측정(Codex Security·Anthropic 수치는 각 사 주장이므로 자체 검증). 분기별 회귀 평가, 모델 교체 시 재측정. promptfoo/garak로 자체 LLM 앱 레드팀 정기 실행.
8. **감사·보고**: 프롬프트·응답·승인 로그를 불변 저장, 테스트에서 확인된 AI 위험·방어 요령을 정리해 당국 보고 의무에 대응(비조치 조건 [확인]). 사고 시 KISA 신고·증적 보존(KISA 권고 [확인-기사]).
9. **우선 투입 영역(공개 근거와 정합)**: 소스코드 취약점 리뷰, 패치 우선순위·N-day 분석, 공격표면 점검(KISA 권고 항목: 웹·API·SSRF·인증정보), 알럿 트리아지.

## 5. 한계
- 금융위 비조치의견서 원문과 별첨 대체통제 요건, 2차 비조치 발급 사실, 1차 사용 모델명은 확인하지 못했다.
- 국정원·금융보안원 1차 원문 대신 언론 보도를 사용한 항목은 [검색]으로 표시했다.
- 벤더 성과 수치는 전부 자사 주장이다.
