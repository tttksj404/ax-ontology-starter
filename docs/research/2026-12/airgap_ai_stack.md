# 폐쇄망(air-gap) 한국어 사무·법무 AI 스택 카탈로그

- 측정일: **2026-12-10** (GitHub REST API 직접 측정, Hugging Face API 직접 조회). 표는 별(stars) 내림차순.
- 표기: `미측정/미확인` = 이번 조사에서 검증 못함. 라이선스 `NOASSERTION` = GitHub가 SPDX를 판정 못한 커스텀/혼합 라이선스(원문 확인 필요).
- 동시접속·VRAM 수치는 **벤더 보증이 아닌 경험적 추정**이며 반드시 현장 부하시험으로 확정한다(4장).

## 1. 도구 카탈로그

### 1-1. 추론 서버
| 도구 | 별 | 마지막 push | 라이선스 | 폐쇄망 메모 |
|---|---|---|---|---|
| ollama/ollama | 189,779 | 2026-12-10 | MIT | GGUF 즉시 서빙. `OLLAMA_NO_CLOUD=1` 또는 `~/.ollama/server.json`의 `disable_ollama_cloud` 로 클라우드 기능 차단(FAQ 확인). 모델 경로 `OLLAMA_MODELS` |
| ggml-org/llama.cpp | 138,468 | 2026-12-10 | MIT | 단일 바이너리, CPU/소형 GPU 폐쇄망에 최적. GGUF 직접 로드 |
| vllm-project/vllm | 98,576 | 2026-12-10 | Apache-2.0 | 다중 사용자 처리량 1순위. `VLLM_NO_USAGE_STATS=1`, `DO_NOT_TRACK=1` (공식 usage_stats 문서 확인) |
| mudler/LocalAI | 50,786 | 2026-12-10 | MIT | OpenAI 호환 올인원(이미지·음성 포함). 상세 오프라인 옵션 미확인 |
| sgl-project/sglang | 39,635 | 2026-12-10 | Apache-2.0 | 고처리량 서버. 텔레메트리 옵션 미확인 |
| kvcache-ai/ktransformers | 19,751 | 2026-12-07 | Apache-2.0 | GPU+대용량 RAM 하이브리드로 대형 MoE 구동. 안정성 현장검증 필요 |
| ml-explore/mlx-lm | 7,907 | 2026-12-04 | MIT | Apple Silicon(Mac) 전용 소규모 파일럿 |
| lmstudio-ai/lms (CLI) | 5,478 | 2026-12-03 | MIT | LM Studio 본체는 비공개. CLI/JS SDK만 OSS이므로 감사 불가 구성 요소로 취급 |
| huggingface/text-generation-inference | 10,871 | 2026-03-21 | Apache-2.0 | **아카이브됨(ARCHIVED)** - 신규 도입 비권장 |

### 1-2. 게이트웨이 / 라우팅 / 정책
| 도구 | 별 | 마지막 push | 라이선스 | 메모 |
|---|---|---|---|---|
| BerriAI/litellm | 64,874 | 2026-12-10 | NOASSERTION(MIT+enterprise 디렉터리 혼합) | 가상키·예산·로그. [확인] `LITELLM_LOCAL_MODEL_COST_MAP=True` 로 원격 가격표 fetch 차단(소스 litellm/litellm_core_utils/get_model_cost_map.py 의 주석·코드). 별도 '텔레메트리 끄기' 플래그는 config_settings 문서와 `litellm/__init__.py` 검색에서 **발견 못함** -> egress 차단 시험으로 실측 |
| Portkey-AI/gateway | 13,499 | 2026-11-20 | MIT | 가드레일·재시도 라우팅. 오프라인 세부 미확인 |

### 1-3. 채팅 UI / 워크스페이스 / RAG
| 도구 | 별 | push | 라이선스 | 메모 |
|---|---|---|---|---|
| langgenius/dify | 162,750 | 2026-12-10 | NOASSERTION(수정 Apache, 멀티테넌트 제한) | 워크플로 빌더. 상용 조건 원문 확인 |
| open-webui/open-webui | 160,680 | 2026-12-10 | NOASSERTION(브랜딩 조항 포함 커스텀) | `OFFLINE_MODE`, `HF_HUB_OFFLINE`, `RAG_EMBEDDING_MODEL_AUTO_UPDATE`, `ENABLE_VERSION_UPDATE_CHECK`, `ENABLE_COMMUNITY_SHARING`, `ENABLE_OPENAI_API` 환경변수 존재(공식 env 문서 확인). 별도 텔레메트리 변수는 문서에서 못 찾음 -> 미확인 |
| infiniflow/ragflow | 95,382 | 2026-12-10 | Apache-2.0 | 문서 파싱 강한 RAG. 이미지 큼(수 GB) |
| lobehub/lobehub (구 lobe-chat) | 86,566 | 2026-12-10 | NOASSERTION | 저장소명이 lobehub로 이동. 폐쇄망 적합성 미검증 |
| Mintplex-Labs/anything-llm | 69,051 | 2026-12-10 | MIT | 데스크톱·Docker. 소규모 팀 파일럿 용이 |
| LibreChat-AI/LibreChat | 48,043 | 2026-12-10 | MIT | 이전 danny-avila 경로는 301 이동(현 경로 측정) |
| onyx-dot-app/onyx | 33,736 | 2026-12-10 | NOASSERTION(MIT+EE 혼합) | 사내 검색·커넥터 중심 |

### 1-4. 문서 파싱 (HWP/PDF/DOCX/XLSX)
| 도구 | 별 | push | 라이선스 | 메모 |
|---|---|---|---|---|
| microsoft/markitdown | 200,646 | 2026-12-03 | MIT | Office/PDF -> Markdown. **HWP 미지원**(지원 포맷 목록 미재확인) |
| opendatalab/MinerU | 84,985 | 2026-12-10 | NOASSERTION(Apache-2.0 + 추가조건 [확인]: 계열 합산 MAU 1억 초과 또는 월매출 USD 2천만 초과 시 상용 라이선스 필요, 온라인 서비스 표기 의무(LICENSE.md 원문)) | 고품질 PDF 파싱. 모델 가중치 사전 다운로드 필요 |
| docling-project/docling | 71,757 | 2026-12-09 | MIT | PDF/DOCX/XLSX 등. 모델 artifacts 사전 다운로드 후 `artifacts_path` 지정 방식(상세 미확인) |
| datalab-to/marker | 41,226 | 2026-12-08 | Apache-2.0 (모델 가중치는 별도 라이선스 확인 필요) | PDF -> Markdown |
| Unstructured-IO/unstructured | 15,837 | 2026-12-09 | Apache-2.0 | 범용 파티셔닝 |
| **한국어 HWP/HWPX** | | | | |
| chrisryugj/kordoc | 3,291 | 2026-12-10 | MIT | HWP·HWPX·PDF·오피스·스캔 -> Markdown, 공문서 특화. **한국 폐쇄망 1순위 후보**(품질은 실문서 샘플로 검증) |
| edwardkim/rhwp | 4,218 | 2026-12-10 | MIT | Rust/WASM HWP 뷰어·편집기 |
| hahnlee/hwp.js | 1,305 | 2025-01-10 | Apache-2.0 | 유지보수 정체 |
| chrisryugj/Docufinder | 689 | 2026-11-30 | NOASSERTION | 로컬 본문 검색기 |
| Canine89/hwpxskill | 348 | 2026-06-27 | 없음 | 에이전트용 HWPX 스킬 |
| jkf87/hwpx-skill | 343 | 2026-12-09 | MIT | HWPX 문서 생성 스킬 |
| mete0r/pyhwp | 302 | 2026-05-19 | NOASSERTION -> [확인] 소스 헤더가 GNU AGPL v3 (네트워크 서비스 제공 시 소스 공개 의무 -> 법무 검토) | HWP v5 파서(Python) |
| hahnlee/hwp-rs | 230 | 2022-11-11 | Apache-2.0 | 정체 |
| Indosaram/hwpers | 190 | 2026-09-06 | MIT | Rust HWP 파서 |
| hyeonsang010716/OpenDocKit | 77 | 2026-12-10 | MIT | 다포맷 변환(HWP 포함) |
| hancom-io/hwpx-owpml-model | 40 | 2023-10-24 | Apache-2.0 | 한컴 공식 OWPML 모델(2023 이후 정체) |
| KimDaehyeon6873/hwp-hwpx-parser | 16 | 2026-01-29 | NOASSERTION | 순수 Python, JVM 불필요 |
| (참고) LibreOffice/core | 4,763 | 2026-12-09 | GPL-3.0 | 헤드리스 변환 `soffice --headless --convert-to`. HWP 가져오기 필터는 버전별 품질 편차 -> 샘플 검증 |

### 1-5. PII / DLP / 가드레일
| 도구 | 별 | push | 라이선스 | 메모 |
|---|---|---|---|---|
| data-privacy-stack/presidio (구 microsoft/presidio) | 12,257 | 2026-12-07 | MIT | 한국어 기본 recognizer 없음 -> 주민등록번호·사업자번호·전화·계좌 정규식 + NER 커스텀 필요 |
| guardrails-ai/guardrails | 7,679 | 2026-12-08 | Apache-2.0 | 검증기 허브는 온라인 설치 -> 스테이징에서 사전 설치 |
| NVIDIA-NeMo/Guardrails | 7,672 | 2026-12-09 | NOASSERTION | Colang 정책 |
| protectai/llm-guard | 3,228 | 2026-07-08 | MIT | **아카이브됨**. 신규 도입 비권장(포크 상태 미확인) |
| skan0779/korean-pii | 4 | 2026-04-06 | Apache-2.0 | 한국어 PII 탐지·마스킹(별 4: 검증 필요) |
| ChungRyeung/korean-pii-redactor-komask | 0 | 2026-12-09 | NOASSERTION | 오프라인·CPU 한국어 PII(초기 프로젝트) |
| alsqud/korean-pii-guardrail | 1 | 2026-10-30 | 없음 | 라이선스 없음 -> 사용 불가 |

한국어 PII 저장소는 모두 성숙도가 낮다. 권고: Presidio + 자체 한국어 정규식(주민번호 체크섬, 사업자번호 체크섬 등)을 사내 자산으로 개발하고 실문서로 재현율을 측정한다.

### 1-6. 스프레드시트 AI / 데이터 에이전트
| 도구 | 별 | push | 라이선스 | 메모 |
|---|---|---|---|---|
| duckdb/duckdb | 43,919 | 2026-12-09 | MIT | xlsx/CSV 로컬 SQL. 확장(excel 등)은 사전 설치 필요, 오프라인 로드 방식 미확인 |
| sinaptik-ai/pandas-ai | 23,988 | 2025-10-28 | NOASSERTION | 최근 push 1년 전 -> 정체 가능. LLM이 생성한 코드 실행 -> 샌드박스 필수 |
| haris-musa/excel-mcp-server | 4,415 | 2026-12-09 | MIT | MCP로 xlsx 읽기·쓰기 |
| xlwings/xlwings | 3,438 | 2026-12-09 | NOASSERTION | 실제 Excel 설치 PC 자동화(Windows/Mac) |
| SylvianAI/sv-excel-agent | 307 | 2025-12-12 | MIT | MCP 기반 Excel 에이전트(정체) |
| harumiWeb/exstruct | 221 | 2026-12-09 | BSD-3-Clause | Excel -> 구조화 JSON(표·도형·차트) |
| openpyxl | 미측정 | - | MIT(알려진 바, 미재확인) | GitHub 미러가 아닌 Heptapod 호스팅이라 이번 API로 측정 못함 |

자연어 -> 수식/피벗 전용으로 검증된 OSS는 찾지 못했다(검색 결과 별 1 이하). 현실적 구성: LLM이 openpyxl/pandas/DuckDB **코드 또는 SQL을 생성** -> 샌드박스 실행 -> 결과 xlsx 저장 -> 사람이 원본과 대조.

### 1-7. 법무 AI
| 항목 | 별 | push | 라이선스 | 메모 |
|---|---|---|---|---|
| lawglance/lawglance | 344 | 2026-09-21 | Apache-2.0 | 인도 법률 RAG 챗. 한국법 무관, 구조 참고용 |
| lemos999/korea-law-index-light | 18 | 2026-04-01 | MIT | 한국 법령 인덱스(데이터 최신성 미확인) |
| lbox-kr/lbox-open | 109 | 2026-08-27 | NOASSERTION | LBox Open 한국 법률 데이터셋/벤치(조건 원문 확인) |
| lbox-kr/kbl | 19 | 2026-08-27 | 없음 | Korean Benchmark for Legal(KBL). 라이선스 명시 없음 -> 평가 용도만, 재배포 금지 |

모델 정확도를 믿지 말고 KBL류로 후보 모델을 사전 비교하고, 판례·법령 인용은 환각 위험이 높으므로 원문 대조를 절차화한다. 한국어 법률 전용 공개 가중치 모델은 이번 조사에서 확인하지 못했다(미확인).

### 1-8. 관측·감사 / 공급망 보안
| 도구 | 별 | push | 라이선스 | 메모 |
|---|---|---|---|---|
| aquasecurity/trivy | 40,121 | 2026-12-09 | Apache-2.0 | 이미지·파일시스템 취약점 스캔 |
| langfuse/langfuse | 38,434 | 2026-12-10 | NOASSERTION(MIT+ee 혼합) | 셀프호스트 트레이싱. [확인] `TELEMETRY_ENABLED="false"` (web/src/env.mjs, 값 true/false) 로 차단 |
| anchore/grype | 13,439 | 2026-12-09 | Apache-2.0 | 취약점 DB 오프라인 import 지원(문서 재확인) |
| Arize-ai/phoenix | 12,609 | 2026-12-10 | NOASSERTION(Elastic 계열) | 로컬 트레이싱 |
| anchore/syft | 10,041 | 2026-12-04 | Apache-2.0 | SBOM 생성 |
| open-telemetry/opentelemetry-collector | 7,857 | 2026-12-09 | Apache-2.0 | 내부 전용 수집기 |

## 2. 오픈 웨이트 모델 후보 (Hugging Face 직접 조회, 2026-12-10)

**라이선스 경고(상용 여부)**
- **EXAONE 4.x (LGAI-EXAONE)**: 라이선스 `exaone`(other). 원문이 연구·교육 목적 한정이며 비상업적 맥락을 명시 -> **업무(상업) 사용은 LG AI Research와 별도 계약 없이는 불가로 간주**. 사내 업무 도입 시 법무 검토 필수.
- **Kanana 2 (kakaocorp)**: 자체 라이선스. API/클라우드 재판매, **SI·온프레미스 솔루션으로 제3자에게 제공**, 온디바이스 임베드는 별도 상용 라이선스 필요. 월간 사용자 1천만 초과도 별도 라이선스. 자사 내부 사용은 허용 취지이나 원문 확인. Kanana 1.5는 Apache-2.0.
- **HyperCLOVA X SEED Think**: 자체 라이선스(MAU 1천만 초과 시 추가 조건 + KCAB 중재). 상세 조항 법무 확인.
- **Solar Open (Upstage)**: Apache 2.0 기반 + 추가 조건(원문에 별도 조건 존재, 정확한 내용 미확인) -> 법무 확인.
- **SKT A.X 4.0**: 라이선스 `qwen`(MAU 1억 초과 시 별도 허가). **A.X 4.0 Light·A.X 3.1은 Apache-2.0**.
- **Gemma 3**: gemma 라이선스(게이트, 사용 제한 정책 조항). **Gemma 4는 Apache-2.0**(HF 태그 확인). **Llama 3.3**: llama3.3 커뮤니티 라이선스(게이트, MAU 조건).
- **SOLAR-10.7B**: cc-by-nc-4.0 -> 상업 사용 불가.

| 모델 ID | 파라미터(safetensors 합) | 라이선스 | 한국어 능력 | 최종 수정 |
|---|---|---|---|---|
| Qwen/Qwen3.6-27B | 27.8B | Apache-2.0 | 다국어 강함(한국어 벤치 수치 미측정) | 2026-11-20 |
| google/gemma-4-31B-it | 31.3B | Apache-2.0 | 다국어(미측정) | 2026-07-20 |
| google/gemma-4-26B-A4B-it | 25.8B(MoE, 활성 약 4B) | Apache-2.0 | 상동 | 2026-07-20 |
| openai/gpt-oss-120b | 116.8B(MoE) | Apache-2.0 | 한국어 가능하나 한국어 특화 아님(미측정) | 2025-08-26 |
| openai/gpt-oss-20b | 20.9B(MoE) | Apache-2.0 | 상동 | 2025-08-26 |
| Qwen/Qwen3.5-9B | 9.7B | Apache-2.0 | 소형 사무용 | 2026-03-02 |
| Qwen/Qwen3-32B, Qwen3-30B-A3B-Instruct-2507 | 32.8B / 30.5B | Apache-2.0 | 다국어 | 2025 |
| deepseek-ai/DeepSeek-V4-Flash | 290.9B | MIT | 대형 클러스터용 | 2026-06-22 |
| mistralai/Mistral-Small-3.2-24B-Instruct-2506 | 24.0B | Apache-2.0 | 한국어 보통(미측정) | 2025-12-22 |
| skt/A.X-4.0-Light | 7.3B | Apache-2.0 | 한국어 특화 | 2025-07-23 |
| skt/A.X-4.0 | 71.9B | qwen 라이선스 | 한국어 특화 | 2025-07-17 |
| skt/A.X-3.1 | 34.7B | Apache-2.0 | 한국어 특화 | 2025-07-23 |
| K-intelligence/Midm-2.0-Base-Instruct (KT 믿:음) | 11.5B | MIT | 한국어 특화 | 2025-10-29 |
| K-intelligence/Midm-2.0-Mini-Instruct | 2.3B | MIT | 한국어 특화 | 2025-10-29 |
| kakaocorp/kanana-1.5-8b-instruct-2505 | 8.0B | Apache-2.0 | 한국어 특화 | 2025-05-22 |
| kakaocorp/kanana-2-30b-a3b-instruct | 30.7B(MoE) | kanana 라이선스(위 경고) | 한국어 특화 | 2026-07-29 |
| naver-hyperclovax/HyperCLOVAX-SEED-Think-32B / 14B | 33.3B / 14.7B | hyperclovax(위 경고) | 한국어 특화 | 2026-09-10 / 2026-05-28 |
| upstage/Solar-Open-100B / Solar-Open2-250B | 102.7B / 250.3B | upstage-solar(위 경고) | 한국어 특화 | 2026-01-30 / 2026-07-31 |
| LGAI-EXAONE/EXAONE-4.5-33B (4.0-32B, 4.0-1.2B 포함) | 34.4B / 32.0B / 1.3B | **exaone(비상업)** | 한국어 특화 | 2026-07-06 |
| google/gemma-3-27b-it | 27.4B | gemma(게이트) | 다국어 | 2025-03-21 |
| meta-llama/Llama-3.3-70B-Instruct | 70.6B | llama3.3(게이트) | 한국어 보통(미측정) | 2024-12-21 |

벤치마크 점수는 이번 조사에서 측정하지 않았다. 도입 전 사내 실문서 50~100건으로 자체 평가셋을 만들어 비교한다.

양자화 확인(HF 검색 결과): EXAONE-4.5-33B-GGUF(공식), gpt-oss-20b/120b GGUF(ggml-org, unsloth), gemma-4-26B-A4B GGUF(unsloth), Qwen3.5-9B GGUF(unsloth), Solar-Open-100B GGUF(mradermacher), Solar-Open2-250B INT4(nota-ai). 그 외 모델의 AWQ/GGUF 존재는 모델별 미확인.

**VRAM 대략 가이드(가중치 기준, KV 캐시·동시접속은 추가)**: 파라미터 B x 약 2GB(BF16), x 약 1GB(8bit), x 약 0.5~0.6GB(4bit). 예) 32B 4bit 약 18~20GB, 27B 4bit 약 16GB, 120B(gpt-oss) MXFP4 약 60GB대. 정확값은 직접 로드해 측정할 것(미측정).

### 임베딩 / 리랭커
| 모델 | 파라미터 | 라이선스 | 메모 |
|---|---|---|---|
| BAAI/bge-m3 | 약 0.57B(미확인 표기) | MIT | 다국어 dense+sparse, 다운로드 3,773만 |
| intfloat/multilingual-e5-large | 0.6B | MIT | 다국어 기본기 |
| Qwen/Qwen3-Embedding-0.6B / 4B / 8B | 0.6 / 4.0 / 7.6B | Apache-2.0 | GGUF 있음(0.6B) |
| nlpai-lab/KURE-v1 | 0.6B | MIT | 한국어 검색 특화(bge-m3 파인튜닝) |
| nlpai-lab/KURE-v3 | 1.1B | Apache-2.0 | 2026-11-16 갱신 |
| dragonkue/BGE-m3-ko | 0.6B | Apache-2.0 | 한국어 파인튜닝 |
| BAAI/bge-reranker-v2-m3 | 0.6B | Apache-2.0 | 리랭커 |
| dragonkue/bge-reranker-v2-m3-ko | 0.6B | 미확인 | 한국어 리랭커 |
| Qwen/Qwen3-Reranker-0.6B | 0.6B | Apache-2.0 | 리랭커 |
| nlpai-lab/KURE-Reranker-nano | 0.15B | 미확인 | 경량 |

## 3. 폐쇄망 반입 절차

### 3-0. 원칙
1. 인터넷 스테이징 PC(반입 전용, 업무망과 분리)에서만 다운로드. 2. safetensors/GGUF만 허용, `.bin/.pt/.pkl` 거부. 3. 버전 핀(revision commit hash) + sha256 매니페스트. 4. SBOM + 취약점 스캔 통과 후 반입. 5. 반입은 보안정책의 망연계 솔루션/승인된 이동매체로만.

### 3-1. 파이썬 패키지 wheelhouse
```bash
python3 -m venv stage && . stage/bin/activate
pip download -r requirements.txt -d wheelhouse/ --only-binary=:all:   # 대상 OS/파이썬 버전과 일치시킬 것
# 대상 플랫폼이 다르면: --platform manylinux2014_x86_64 --python-version 3.11 --implementation cp
# 폐쇄망 설치
pip install --no-index --find-links=wheelhouse/ -r requirements.txt
```
### 3-2. 컨테이너
```bash
docker pull ghcr.io/open-webui/open-webui@sha256:<digest>      # 태그 대신 digest 고정
docker save -o images.tar ghcr.io/open-webui/open-webui@sha256:<digest> vllm/vllm-openai:<ver> docker.litellm.ai/berriai/litellm:<ver>
sha256sum images.tar >> MANIFEST.sha256
# 폐쇄망
docker load -i images.tar
```
(이미지 경로·태그는 예시이며 반입 시점의 실제 값을 확인.)

### 3-3. 모델 (Hugging Face)
```bash
export HF_HUB_DISABLE_TELEMETRY=1
huggingface-cli download Qwen/Qwen3.6-27B --revision <commit_sha> \
  --include "*.safetensors" "*.json" "tokenizer*" "*.txt" "*.jinja" --local-dir models/Qwen3.6-27B
# 임베딩도 동일. 커밋 sha는 모델 페이지 History 또는 API: https://huggingface.co/api/models/<id>
```
`trust_remote_code`를 쓰는 모델(일부 한국 모델)은 커스텀 .py 코드를 **반입 전 사람이 코드 리뷰**하고, 가능하면 vLLM/transformers 내장 아키텍처를 사용한다.

pickle 점검 예: `find models -name "*.bin" -o -name "*.pt" -o -name "*.pkl" -o -name "*.ckpt"` 결과가 비어야 반입. 필요하면 `picklescan`으로 추가 검사(도구 성숙도 미확인).

### 3-4. Ollama 모델
```bash
# 스테이징
ollama pull <model>              # 기본 저장소 ~/.ollama/models (blobs/ + manifests/)
tar -C ~/.ollama -cf ollama_models.tar models
# 폐쇄망(서버 사용자 홈 또는 OLLAMA_MODELS 경로에 풀기)
tar -C /srv/ollama -xf ollama_models.tar  && export OLLAMA_MODELS=/srv/ollama/models
# 또는 GGUF 직접: Modelfile 에 `FROM ./model.gguf` 후 `ollama create name -f Modelfile`
```
`OLLAMA_MODELS`, `OLLAMA_HOST` 는 공식 FAQ에서 확인. 클라우드 차단: `OLLAMA_NO_CLOUD=1`.

### 3-5. 체크섬·SBOM·취약점
```bash
find . -type f ! -name MANIFEST.sha256 -print0 | xargs -0 sha256sum > MANIFEST.sha256
syft dir:./stage -o cyclonedx-json > sbom.cdx.json
syft images.tar -o spdx-json > sbom.images.spdx.json
grype sbom:./sbom.cdx.json --fail-on high
trivy image --input images.tar --severity HIGH,CRITICAL --exit-code 1
# 폐쇄망에서 재검증
sha256sum -c MANIFEST.sha256
```
취약점 DB도 스테이징에서 받아 함께 반입해야 폐쇄망 내 재스캔 가능.
- trivy [확인]: 플래그 `--skip-db-update`, `--skip-java-db-update`, `--db-repository`(db_flags.go), `--offline-scan`(scan_flags.go; Maven Central 접속 차단, 공식 air-gap 문서). 문서: https://trivy.dev/latest/docs/advanced/air-gap/ . DB는 스테이징에서 `trivy image --download-db-only` 등으로 받은 캐시 디렉터리를 반입(해당 명령 세부는 문서에서 재확인).
- grype [확인]: `grype db import FILE|URL`(cmd/grype/cli/commands/db_import.go), DB 자동 갱신은 설정 키 `db.auto-update`(기본 true, options/database.go) -> 폐쇄망에서는 `GRYPE_DB_AUTO_UPDATE=false`(환경변수명은 GRYPE_ 접두 규칙에서 추정, 실행 검증 필요). 스테이징에서 `grype db list`/다운로드한 아카이브를 반입.

### 3-6. 오프라인 환경변수·플래그
| 대상 | 설정 | 근거 |
|---|---|---|
| huggingface_hub / transformers | `HF_HUB_OFFLINE=1` (허브 HTTP 호출 차단), `HF_HOME`, `HF_HUB_CACHE`, `HF_HUB_DISABLE_TELEMETRY=1`, `HF_HUB_DISABLE_XET` | https://huggingface.co/docs/huggingface_hub/package_reference/environment_variables , https://huggingface.co/docs/transformers/installation (Offline mode) |
| `TRANSFORMERS_OFFLINE` | 구버전 호환용. 현행 transformers 문서는 `HF_HUB_OFFLINE=1` 만 명시 -> 둘 다 설정해도 무해하나 근거는 HF_HUB_OFFLINE | 위 transformers 문서 |
| vLLM | `VLLM_NO_USAGE_STATS=1`, `DO_NOT_TRACK=1` | https://docs.vllm.ai/en/latest/usage/usage_stats.html |
| Open WebUI | `OFFLINE_MODE=true`, `HF_HUB_OFFLINE=1`, `RAG_EMBEDDING_MODEL_AUTO_UPDATE=false`, `ENABLE_VERSION_UPDATE_CHECK=false`, `ENABLE_COMMUNITY_SHARING=false`, `ENABLE_OPENAI_API=false`(Ollama만 쓸 때) | https://docs.openwebui.com/reference/env-configuration (변수명 존재 확인, 기본값은 문서 재확인) |
| Ollama | `OLLAMA_NO_CLOUD=1`, `OLLAMA_MODELS`, `OLLAMA_HOST` | https://github.com/ollama/ollama/blob/main/docs/faq.mdx |
| LiteLLM | `LITELLM_LOCAL_MODEL_COST_MAP=True` [확인], 텔레메트리 전용 플래그 미발견 | https://github.com/BerriAI/litellm/blob/main/litellm/litellm_core_utils/get_model_cost_map.py , https://docs.litellm.ai/docs/proxy/config_settings |
| Langfuse | `TELEMETRY_ENABLED=false` [확인] | https://github.com/langfuse/langfuse/blob/main/web/src/env.mjs |
| AnythingLLM | `DISABLE_TELEMETRY="true"` [확인] | https://github.com/Mintplex-Labs/anything-llm/blob/master/docker/.env.example (422행, 기본 주석 처리된 false) |
| Dify | [확인] `CHECK_UPDATE_URL`(기본 `https://updates.dify.ai`)을 빈 값/내부 주소로 변경, `MARKETPLACE_ENABLED=false`, `SENTRY_DSN=` 비움 | https://github.com/langgenius/dify/blob/main/api/configs/feature/__init__.py , docker/.env.example |
| RAGFlow | 전용 텔레메트리 변수 미발견. docker/.env 에서 `HF_ENDPOINT` 는 주석 처리(미러 지정용)만 확인 -> 3-7 실측 | https://github.com/infiniflow/ragflow/blob/main/docker/.env |
| LibreChat | 전용 텔레메트리 off 변수 미발견(.env.example 에 OpenTelemetry 설정은 자체 트레이싱용) -> 3-7 실측 | https://github.com/danny-avila/LibreChat/blob/main/.env.example |

### 3-7. Egress 차단 검증 (환경변수보다 우선)
```bash
# 호스트: 기본 deny, 내부 대역만 허용 (nftables 예)
nft add table inet ai; nft 'add chain inet ai out { type filter hook output priority 0; policy drop; }'
nft add rule inet ai out ct state established,related accept
nft add rule inet ai out ip daddr 10.0.0.0/8 accept     # 사내 대역만(예시, 실제 대역 대입)
# 검증 1: 외부 도달 불가
curl -m 5 -sS https://huggingface.co >/dev/null && echo "FAIL: egress open" || echo "OK: blocked"
# 검증 2: 서비스 기동·추론 중 외부 시도 포착 (30분 부하 + 기동 포함)
sudo tcpdump -i any -nn 'not (dst net 10.0.0.0/8 or dst net 127.0.0.0/8)' -w egress.pcap -G 1800 -W 1
# 검증 3: 컨테이너 단위
docker network create --internal ai-net      # 외부 라우팅 없는 내부 네트워크
```
통과 기준: pcap에 외부 목적지 패킷 0건, DNS 질의 0건. 외부 호출 시도 로그가 있으면 해당 앱 설정을 보완한 뒤 재시험.

### 3-8. 반입 후 운영 체크
- 모델·이미지 sha256 대조 로그 보관, 반입 승인 기록.
- 업데이트도 동일 절차(월 단위 반입 윈도우 등 정책화).
- 프롬프트·응답 감사로그 보관 기간·접근권한, PII 마스킹 전후 로그 분리.

## 4. 참조 아키텍처 (동시접속은 경험적 추정, 현장 측정 필수)

### (a) 1대 PC / GPU 1장 24GB, 팀 파일럿(약 5~10명 문서·엑셀 보조)
- 구성: Ollama(또는 llama.cpp) + Open WebUI(또는 AnythingLLM) + bge-m3/KURE-v1 임베딩 + kordoc/markitdown/docling 파싱 + DuckDB/openpyxl 코드 실행 샌드박스.
- 모델: 4bit 약 27~32B급 단일 모델 1개(후보: Qwen3.6-27B, gemma-4-26B-A4B, gpt-oss-20b; 한국어 특화는 라이선스 허용 모델 중 A.X-4.0-Light 7B, Midm-2.0, Kanana-1.5-8B). EXAONE은 비상업 라이선스라 업무 투입 제외.
- 동시접속: 활성 요청 2~4건 수준으로 가정(미측정). 긴 문서는 큐잉.
- 검증: 24GB에서 컨텍스트 길이별 OOM 여부, HWP 변환 정확도, 엑셀 결과 대조, egress 차단 시험.

### (b) 부서 서버, GPU 2~4장
- 구성: vLLM(텐서 병렬) + LiteLLM 게이트웨이(가상키·쿼터) + Open WebUI 또는 Dify/RAGFlow + 벡터DB(예: Qdrant/pgvector, 별도 검증) + Presidio 전처리 + Langfuse/Phoenix 감사 + OTel.
- 모델: 30B급 BF16/8bit 또는 gpt-oss-120b 단일, 임베딩·리랭커는 별도 소형 GPU/CPU. 용도별 소형(7~9B)+대형 라우팅.
- 동시접속: 수십 명 사용 가정, 동시 생성 10~30건(미측정).
- 검증: vLLM 처리량·지연 부하시험(실제 프롬프트 길이 분포), 장애 시 재시작·모델 롤백, 역할별 접근권한, 로그 보존, 취약점 재스캔.

### (c) 전사 클러스터
- 구성: Kubernetes + vLLM/SGLang 다중 레플리카 + 게이트웨이(LiteLLM 또는 동급) + SSO·RBAC + 중앙 DLP(Presidio+자체 한국어 규칙) + 관측(Langfuse/OTel) + 오프라인 레지스트리(Harbor 등)·미러(PyPI/모델 저장소 내부 미러) + 망연계 반입 파이프라인(SBOM/스캔 자동화).
- 모델: 대형 MoE(예: gpt-oss-120b, Solar-Open, DeepSeek-V4-Flash 후보) + 소형 라우팅 모델, 도메인 파인튜닝은 라이선스 허용 모델만.
- 동시접속: 수백 명 가정 가능하나 GPU 수·모델에 따라 달라짐(미측정).
- 검증: 용량산정 부하시험, DR·백업, 이중화, 라이선스 법무 승인, 정기 반입·패치 절차 리허설, 레드팀(프롬프트 인젝션·데이터 유출).

## 5. 한계와 후속 검증 목록
- 한국어 성능·법률 정확도 벤치 수치는 미측정 -> 사내 평가셋 구축.
- 미확인 항목(LiteLLM/Langfuse/Dify/RAGFlow 텔레메트리 차단 변수, Solar Open 추가 조건 세부, 일부 모델 AWQ 존재, MinerU·pyhwp 라이선스 세부)은 도입 전 원문 확인.
- 스타 수는 인기도일 뿐 보안·품질 증거가 아님. 포크·아카이브 상태(TGI, llm-guard 아카이브 확인)를 매 반입 시 재확인.
