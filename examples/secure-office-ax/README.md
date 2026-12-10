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
pytest -q                                   # 48개 테스트, 모델·네트워크 불필요
python samples/make_samples.py              # 합성 샘플(정상/악성 엑셀) 생성

soa scan samples/inquiries_malicious.xlsx   # 숨은 지시 탐지, high면 종료코드 2
soa excel samples/inquiries.xlsx out/result.xlsx --sheet 문의 --cols 문의내용 \
    --instruction "환불/배송/계정/기타로 분류하고 한 줄 요약" --dry-run
soa legal samples/contract_sample.txt --checklist samples/checklist.txt --dry-run
soa audit-verify .soa/audit.jsonl
soa egress-check                            # 폐쇄망이면 PASS, 외부 접속 가능하면 FAIL(종료코드 1)
```

`--dry-run`은 규칙 기반 가짜 모델을 씁니다. 실제 사내 모델은 `--base-url http://127.0.0.1:11434 --model <모델명>`(Ollama) 또는 vLLM 주소를 넣습니다. 외부 주소를 넣으면 종료코드 3으로 거부합니다.

## 종료 코드

| 코드 | 의미 |
|---|---|
| 0 | 정상 |
| 1 | egress-check FAIL, 감사 로그 변조 |
| 2 | 위험한 통합 문서(high) |
| 3 | 허용되지 않은 모델 호스트 |

## 2026-12-10 검증 기록

- `pytest -q`: 48 passed (Python 3.14, openpyxl 3.1)
- 새 가상환경에 `pip install -e '.[dev]'` 후 `soa` 명령 6개 실행: 정상 파일 scan 0, 악성 파일 scan·excel 2(출력 파일 미생성), 외부 base-url 3(출력 파일 미생성), 감사 로그 한 줄 변조 시 1, 인터넷 연결된 PC의 egress-check 1

## 한계

이름·주소는 정규식으로 잡지 못합니다. 허용 호스트 검사는 첫 연결만 막으며, 모델 서버가 다시 외부로 보내는지는 방화벽과 패킷 검사로 확인합니다. 원문 인용 검사는 지어낸 인용을 줄일 뿐 법률 판단의 정확성을 보증하지 않습니다.
