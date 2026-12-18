# AAPF v2 복원·분할·재개 검증 보고서

검증일: 2026-12-11 (Asia/Seoul)

## 1. 전달한 내용

이전 기본 프롬프트 0~20장 전체와 Hook 추가본 15-A.1~15-A.15 전체를 복원했다. 기존 15장과 16장 사이에 Hook 추가본을 넣었다. 새 최초 1회 로딩 규칙은 별도 앞부분에 추가했으며, 기존 본문을 요약문으로 치환하지 않았다.

최초에는 전체 원문을 읽고 필요한 문서에 결과를 기록한다. 이후에는 짧은 시작 문서·상태·목차와 현재 업무의 원문 참조 부분만 읽는다. 참조 파일도 요약이 아니라 통합 원문의 정확한 구간이다.

## 2. 내용 보존 확인

| 항목 | 결과 |
|---|---:|
| 기본 프롬프트 장 | 21개: 0~20 |
| 기본 프롬프트 세부절 | 53개 |
| 기본 번호 제목 합계 | 74개 |
| Hook 세부절 | 15개 |
| Hook 이벤트 그룹 | 13개: A~M |
| 최초 초기화 Phase | 6개 |
| 생성된 장별 참조 파일 | 22개: 기본 21개 + Hook 전체 1개 |
| Hook 세부 참조 파일 | 15개 + 제목 보존 파일 1개 |
| 생성 문서·상태 파일 총수 | 45개 |
| 원문 구간 재조립 | UTF-8 바이트 일치 |
| Hook 구간 재조립 | UTF-8 바이트 일치 |

본문 검수에서는 목록·표·명령·실패 분기·예외 규칙을 포함해 누락을 발견하지 못했다. 사용량 수집 25항목, 보고 하단 추정치 16항목, 스킬 평가 기준, 사용자 명령 21단계, Hook 상태 11개·완료 절차 14단계·이벤트 데이터 20필드·테스트 14항목도 포함된다.

바이트 일치 검사는 **복원해 보존한 통합 원문과 생성된 참조 파일 사이**의 검사다. 과거 대화의 별도 원시 내보내기를 확보해 비교한 것은 아니며, 과거 원문과의 완전성은 제목·본문 기준과 복원 담당자의 대조로 검토했다. 상세 범위는 아래 원문 감사 기록에 남겼다.

## 3. 최초 읽기와 재개 검사

| 상황 | 의도한 처리 | 확인 결과 |
|---|---|---|
| 첫 문서 분할 | 원문을 읽어 손실 없이 분할하고 검증 | 통과 |
| `status` | manifest와 존재 여부만 확인 | 본문 읽기 0회 |
| 기존 프로젝트의 `materialize` | 상태를 반환하고 원문 재적재하지 않음 | 본문 읽기 0회 |
| 처음 `mark-read` | 실제 읽기 증거와 시간만 기록 | 본문 읽기 0회 |
| 읽기 완료 기록 | 초기화 완료와 분리 | `project_ready=false` 유지 |
| 기존 파일 충돌 | 내용 보존, 명확한 실패 | 통과 |
| 생성 중 충돌·검증 실패 | 성공/완료로 보고하지 않음 | 실패 코드 2, 완료 manifest 미생성 |
| 누락·손상된 manifest / SOURCE_MAP | 원문 재실행으로 덮어쓰지 않음 | 구조화된 실패 |
| 명시적 `verify` | 파일을 읽어 해시·재조립 확인 | 통과 |

최종 문서 도구의 최종 회귀 검사 32건이 통과했다. `verify`는 사용자가 요청한 무결성 확인을 위해 본문을 읽는 모드이며, 일반 재개 과정과 구분된다. 파일 해시를 계산하는 작업은 원문 전체를 모델 컨텍스트에 다시 넣는 것과도 구분한다.

## 4. 세 종류의 완료 상태

| 상태 | 뜻 | 자동으로 뜻하지 않는 것 |
|---|---|---|
| `document_materialization=complete` | 원문 참조 파일 생성·일치 확인 완료 | 에이전트가 본문을 실제로 읽음 |
| `full_source_consumed_at` 기록 | 실제 첫 전체 읽기 완료와 증거 기록 | 인터뷰 합의·프로젝트 초기화 완료 |
| `initialization_status=READY` | 실제 승인·기능·운영 검증이 완료된 프로젝트 상태 | 설정·Hook 등 미검증 기능의 자동 완료 |

전달한 파일 묶음은 새 프로젝트에 사용할 문서 구성이다. 읽기 시간과 증거는 미기록 상태로 제공하며, 새 프로젝트의 QA가 실제 읽기 후 기록한다. 다른 프로젝트의 읽기 기록을 복사해 새 프로젝트가 이미 초기화됐다고 처리하지 않는다.

## 5. 검증 범위의 한계

- 문서 도구는 Python 표준 라이브러리만 사용하며 Linux에서 검증했다. Windows와 macOS의 실제 실행은 수행하지 않았다.
- 실제 프로젝트의 모델 설정, QA/MAIN 생성, 외부 스킬 설치, Hook 활성화, 스케줄 등록 또는 사용량 계측이 이 문서 생성으로 완료된 것은 아니다.
- 기존 개인 스킬은 이전에 저장이 허용된 문서·기획 범위로 유지했다. 이번 작업에서 자동 실행 스킬을 재등록하거나 설치했다고 주장하지 않는다.
- 로컬 단일 작성자 문서 작업을 전제로 한다. 동일 권한의 다른 프로세스가 검사 직후 디렉터리를 악의적으로 바꾸는 환경의 보안 경계가 아니다.
- 과거 원문의 제품 기능·명령 예시는 보존했다. 실제 적용 시 공식 문서와 현재 설치 버전 확인 절차를 수행한다.

아래에 원문 검수와 문서 도구 검증의 상세 기록을 이어 붙인다.

---

# 원문 복원 범위 완전성 감사

- 감사일: 2026-12-11 (Asia/Seoul)
- 판정: **PASS_CONTENT_COVERAGE_WITH_PROVENANCE_LIMIT**
- 원문 범위: WritingBlock 82641의 0–20장, WritingBlock 82643의 15-A.1–15-A.15
- 감사 대상: `BASE_ORIGINAL_0_9.md`, `BASE_ORIGINAL_10_20.md`, `HOOK_ORIGINAL_15A.md`
- 기준: `expected_headings.json`, `completeness_acceptance.json`에 정리된 원문 제목·본문 보존 요구사항

## 1. 결과와 범위

**세 복원 파일에서 기준 대비 실질적인 본문 누락, 번호·제목 누락, 목록의 축약 또는 순서의 변경을 발견하지 못했다.** 코드 블록 내부의 INTENT 템플릿 제목을 본문 장·절로 잘못 세지 않도록 제외하여 제목을 기계적으로 비교했고, 세 파일의 본문 전체를 읽어 고위험 목록·표·예외·실패 처리 항목을 검토했다. 감사 대상은 총 2,485줄, 42,941문자, UTF-8 기준 86,105바이트이다.

감사 과정에서 원문 복원 파일은 수정하지 않았다. 새로 추가할 최초 1회 로딩 정책, 런타임 추출물, 설치 스킬, 실제 플랫폼 설정 및 Hook 구현의 동작 여부는 이번 감사의 대상이 아니다.

이 판정은 **원문에서 도출된 기준과 복원 본문 간 완전성 감사**이다. 독립된 원본 ChatGPT 내보내기 파일이나 WritingBlock 원시 바이트를 별도로 확보하여 해시 대조한 것이 아니므로, 원본과의 문자·바이트 단위 동일성을 인증하는 판정은 아니다. 아래 SHA-256은 이번에 검토한 복원 파일의 스냅샷을 식별한다.

## 2. 제목과 구조 비교

| 검사항목 | 기준 | 복원 결과 | 판정 |
|---|---:|---:|---|
| 기본 프롬프트 장 | 21개, 0–20 | 21개 | 일치 |
| 기본 프롬프트 번호 있는 소절 | 53개 | 53개 | 일치 |
| 기본 프롬프트 전체 번호 제목 | 74개 | 74개 | ID·제목·순서 일치 |
| 공급자·보고서·배포형태·Phase 보조 제목 | 15개 | 15개 | 모두 존재 |
| 최초 실행 Phase | 6개 | 6개 | 모두 존재 |
| Hook 번호 소절 | 15개 | 15개 | ID·제목·순서 일치 |
| Hook 이벤트 그룹 | 13개, A–M | 13개 | ID·제목·순서 일치 |

예상 기본·Hook 번호 제목의 누락 및 예상 외 번호 제목은 모두 0개이다. Markdown 코드 블록 안의 템플릿 제목은 이 집계에서 제외했다.

## 3. 본문 고위험 항목 검토

| 원문 범위 | 실제 확인한 본문 및 예외 | 결과 |
|---|---|---|
| 0–1 | 9개 기본 운영 영역, 환경 식별, 기존 설정 보존, TOML 1,000,000/900,000, macOS·PowerShell 명령, 변경 전 8단계, 실제 지원 한도와 설정값 구분, 미지원·전역 영향 처리 | 누락 발견 없음 |
| 2–3 | 원래 채팅의 QA 유지, 별도 MAIN 생성과 GUI 우선, 미지원 대안, QA·MAIN·WORKER 역할, 에이전트 범위·예산·결과물, 공식 조사 3그룹, 참조 URL, 출처 신뢰 순위·근거 기록·일반화 제한 | 누락 발견 없음 |
| 4 | 원본 grill-me 설치 명령과 대체 금지, 인터뷰 방식·질문 항목, 미결정 기록, INTENT 메타데이터와 11개 절, 확장 서식 구분, 승인·변경 이력, 기능별 Intent, 매 명령 사용 여부 확인과 중복 질문 예외 | 누락 발견 없음 |
| 5–6 | 기본 문서 표·전체 디렉터리 예시, 짧은 AGENTS/CLAUDE와 1,000토큰 초기 목표·필수 규칙 예외, SPEC/PLAN 항목, 11개 오케스트레이션 판단 기준·작업 유형 표·사용자 협의, 모델 역할 조정, 독립 검증, 쓰기 범위·Worktree 조건 | 누락 발견 없음 |
| 7 | find-skills 설치·검색 명령, 탐색 11단계, 레지스트리 20항목, 배점 30/20/15/10/10/10/5, 보안 별도 통과, S–D 등급·미측정 보류, 비교 12단계·미사용 기준선, 검토·승인 후 교체/삭제, 자체 스킬 11개·폴더 예시·SKILL 필드 | 누락 발견 없음 |
| 8 | QA·실패·중단 포함, 사용자 작업 단위 보고, 공급자별 표, 수집 25항목, 실제 값과 N/A, 추론·캐시·부모/자식 중복 방지, OpenAI 표의 전체 열·행, Claude 과금 처리, 최신 공식 단가·적용일·구독 실청구와 환산 구분 | 누락 발견 없음 |
| 9 | 모델·버전·추론 수준·서비스 등급 분류, 주간/단기/전용/공유 한도 구분, 시작−종료 %p, 반올림·지연·리셋·동시 사용 오염, 추정 기법, 관측/추정 분리, 이전 예측 보존과 정책 변경 재학습, 매 보고 하단 16항목, 누적 표, metrics 6개 파일, 공통 스키마·민감로그 보호 | 누락 발견 없음 |
| 10–15 | 컨텍스트 4구간, 미측정 수치 추측 금지, 체크포인트·복구 항목, 전체 과거 대화 재로드 금지, Quality Gate 10단계, 미실행 검증 처리, 보안·예산·사용자 지정 모델, 미커밋 변경 보존, Git 승인 정책, 프롬프트/스킬/스크립트/Hook 등 구현 수단 표 | 누락 발견 없음 |
| 16 | 정기 검토 시점 표, 스케줄러 미지원 대안, 채팅 유지와 자동 실행 구분, 최신 자료·정책·스킬 검토, 비교 평가 14항목, 연구→평가→보고→승인→적용→회귀, 정기 보고서 전체 항목 | 누락 발견 없음 |
| 17–20 | 사용자 명령 21단계, 간소화와 필수 예외, 범용 프롬프트와 재사용 스킬의 두 형태, 전체 패키지 트리와 플랫폼 Adapter, 이식성·버전 구분, 6개 Phase의 체크리스트, 완료 보고와 마지막 실행 지시문 | 누락 발견 없음 |
| 15-A.1–4 | 역할 분리, 공식 Hook 지원·버전 조사, 공통 엔진·Adapter·8개 Handler 트리, Dispatcher 역할, 기존 Orca Hook 보존, 프로젝트/전역 중복, 신뢰 승인, 미지원 환경의 대체 수단 | 누락 발견 없음 |
| 15-A.5 | A–M 각 이벤트의 상세 처리, grill 선택 전 구현 대기와 후속 대화 예외, 모델 데이터 미노출 처리, 하위 에이전트 중복 제거, 압축 전/후 최소 복구, Stop과 업무 완료 구분, 작업 상태 11개, 완료 절차 14단계, 잠정/확정 통계·후속 정산, 재시도 상한, 중단·비정상 종료 | 누락 발견 없음 |
| 15-A.6–9 | 조건부 독립 QA·요청 큐, QA 요청 필드와 7개 검토 상태, Dispatcher 내부 순서, 잠금·트랜잭션·단일 작성자, 재귀·중복 방지, 이벤트 데이터 20필드, 멱등성·스키마 버전, 실패 종류별 정책, 통계 실패로 실제 업무 재실행 금지, 오류 7필드, 비동기 취소·영속 큐 | 누락 발견 없음 |
| 15-A.10–15 | 성능 11항목, 추가 모델 호출·컨텍스트 제한, 보안 11항목, 주간 9·월간 7 검토 항목, 변경·삭제 승인, 최초 테스트 14항목, 설치/동작 검증 구분, Hook 운영 스킬 2개, Phase 1/2/4/5/6 연계, 완료 보고 9항목 | 누락 발견 없음 |

## 4. 기준 파일의 계수 차이 두 건

복원 파일의 누락으로 판정할 사항은 없으나, `completeness_acceptance.json`의 설명에 적힌 수와 복원 본문의 항목 수가 다른 곳이 두 군데 있다. 항목을 줄여 기준의 숫자에 맞추면 내용이 삭제되므로 그렇게 수정해서는 안 된다.

| 기준 문구 | 복원 본문에서 확인한 항목 | 판단 |
|---|---|---|
| `일반 ChatGPT 대체수단 네 가지` | 공통 실행 스킬, 사용자 명령 처리 체크리스트, 지원되는 워크플로 자동화, 외부 스케줄러 또는 연결된 도구, 수동 실행 명령: **5개** | 기준의 계수 한계. 복원 본문 항목을 보존한다. |
| `QA 요청 10개 필드` | Request ID, Task ID, Intent ID, 요청 에이전트, 검증 목적, 검증 대상 파일, 적용할 수용 기준, 테스트 결과, 사용량 기록, 필요한 검증 수준, 현재 위험 및 제한 사항: **11개** | 기준의 계수 한계. 복원 본문 필드를 보존한다. |

위 두 건은 본문 축약을 발견한 결과가 아니다. 항목별 본문 보존 여부를 우선해 검토했으며, 문자 단위 원문 동일성을 별도로 주장하려면 독립된 원본 내보내기 자료와 대조해야 한다.

## 5. 감사 대상 스냅샷

| 파일 | 줄 | 문자 | UTF-8 바이트 | SHA-256 |
|---|---:|---:|---:|---|
| `BASE_ORIGINAL_0_9.md` | 1,246 | 21,879 | 43,406 | `e0188dd734564ba7f73c2c7f95872df95f6994836dd8daada0f51018e03cfb35` |
| `BASE_ORIGINAL_10_20.md` | 579 | 9,858 | 20,344 | `dd2cf80c2258b402199c56b65ecfd1415b84c3b36552f18437e31231be3e303a` |
| `HOOK_ORIGINAL_15A.md` | 660 | 11,204 | 22,355 | `f5cd31e7c5b4ef2646255708d27d2e582bc90f10bff724df2025100d31f6a0bf` |

## 6. 이 판정이 보장하지 않는 것

- 신규 1회 로딩 계층이나 런타임 분할 파일의 완전성·해시 일치·실제 로딩 동작은 검토하지 않았다.
- 과거 원문의 기술적 주장과 설치 명령이 현재 모든 플랫폼에서 유효하다는 검증은 하지 않았다. 이번 목적은 과거 원문의 보존이므로 최신 사실에 맞춘 무단 수정도 하지 않았다.
- 스킬 설치, Hook 등록, 설정 변경, QA/MAIN 생성, 스케줄 등록 또는 사용량 수집이 실제 수행되었다고 판정하지 않았다.
- 독립된 원본 내보내기 파일이 없는 상태에서 원본과의 바이트 단위 동일성을 인증하지 않았다.

후속 통합 시에는 위 세 스냅샷의 본문을 보존하고, 새 로딩 정책 및 현재 환경에서의 보정 사항을 별도 추가 계층으로 구분해야 한다.


---

# AAPF 문서 분할 도구 독립 검토

검토 대상: `deliverables_v2/aapf_materialize.py`  
최종 검토 시각: 2026-12-10T16:30:59+00:00  
검토자: QA `/root/exercise_project_init` — 읽기 전용 검토 보조 에이전트 포함

## 최종 판정

**최종 수정본의 요청 범위 내 핵심 검사 32건이 모두 통과했다.** 이번 최종 회귀에서 미해결 기능 오류는 재현되지 않았다. 아래 초기 발견 사항은 구현 담당자에게 먼저 전달했으며, 수정 후 실제 `AAPF_v2_FULL.md`로 다시 확인했다.

검토자는 도구 코드와 원본 문서를 수정하지 않았다. 임시 폴더에서 문서 생성·상태 변경·오류 주입을 실행하고 이 검토 보고서만 프로젝트에 작성했다. 이 도구는 문서 추출 도구로 검토했으며, 앞서 사용한 실행형 project-init 스킬을 다시 실행하거나 설치하지 않았다.

### 검토 대상 식별

| 항목 | 값 |
|---|---|
| 최종 코드 SHA-256 | `19819af0b37bd40e5b452b31a2ed00fe3679d9c1c81751c4466d572fca79d7fa` |
| 실제 FULL SHA-256 | `ddf50621acb986a7ba19853028026ac44626d2f186b0bc7274269e31b01be1e5` |
| 실제 FULL 크기 | 96,495 bytes |
| FULL의 보존 블록 크기 | 86,112 bytes |
| 보존 블록 SHA-256 | `68f656bbd7cfcc63b280afbbe60633f84510cd69003d19bed1894c0f90beac57` |
| 실행 환경 | Python 3.12.16, Linux-6.18.64-x86_64-with-glibc2.41 |
| 코드/원본 유지 | 테스트 전후 동일 SHA-256 확인 |

## 발견한 버그와 수정 후 결과

### 1. P1 — 검증 실패인데 성공 종료 및 complete 기록

초기 코드에서 모든 충돌 사전 검사가 끝난 뒤 첫 파일 저장 시점에 다른 파일이 생기는 상황을 메모리 패치로 주입했다. 저장 루프가 새로 생긴 `runtime/01.md`를 내용 확인 없이 건너뛰었다. 최종 검증은 불일치를 발견했지만, CLI가 중첩된 `validation.verified`를 반영하지 않아 종료 코드 0과 `document_materialization: complete`를 반환했다. 기존 사용자 파일 자체는 보존되었다.

**최종 수정본 재검증:** 저장 직전의 내용 재확인이 충돌을 감지한다. 종료 코드 2, 기존 파일 보존, `manifest.json` 미생성을 확인했다. 별도로 검증 실패를 주입한 경우에도 complete manifest를 기록하지 않고 종료 코드 2로 끝났다. 관련 최종 코드: 저장 직전 검사 308행, manifest 게시 전 검증 314행, 종료 코드 조건 357행.

### 2. P2 — SOURCE_MAP에서 15-A가 없으면 처리되지 않은 StopIteration

초기 코드에서 정상 생성한 `SOURCE_MAP.json`의 chapters에서 `id == "15-A"`만 제거했다. `next(...)`가 예외를 일으켜 종료 코드 1과 traceback이 발생하고 JSON 검증 보고가 없어졌다.

**최종 수정본 재검증:** 종료 코드 2와 `verified: false`인 JSON을 반환한다. 기존 변경 감지와 재조립 불일치에 더해 `source map is missing chapter 15-A`를 issues에 기록한다. stderr traceback은 없다. 관련 최종 코드: `verify()` 214행부터.

### 3. P2 — 불완전한 manifest를 정상 기존 상태로 수용

초기 코드에서는 `{"schema_version": 1, "files": {}}`만 있는 폴더의 status가 종료 코드 0, state null, missing 빈 배열을 반환했다. 실제 문서와 필수 상태가 없는데도 기존 materialization으로 취급되었다.

**최종 수정본 재검증:** 최소 manifest는 종료 코드 2로 거부된다. 완전한 manifest에서 읽기 시각/증거 쌍을 불일치하게 만든 경우, 파일 SHA를 잘못 만든 경우, 지원하지 않는 framework version을 설정한 경우도 각각 명시적 오류로 거부되었다. 관련 최종 코드: `load()` 170행부터.

### 4. 수정 중 발견한 회귀 — mark-read가 암묵적으로 전체 검증 수행

중간 수정본의 최초 mark-read가 `verify()`를 호출하여 FULL 보관본과 모든 runtime 문서를 다시 읽으면서, 반환한 상태에서는 `source_reloaded: false`라고 표시했다. 메타데이터 기록과 명시적 전체 검증이 섞였다.

**최종 수정본 재검증:** `Path.read_text`와 `Path.read_bytes` 호출을 계측했다. status, 기본 모드의 기존 문서 재개, 기존 materialize, 최초 mark-read 모두 manifest 외 본문 읽기가 **0회**였다. 최초 생성과 명시적인 verify에서만 전체 내용 검증이 실행된다. mark-read는 상태 기록만 갱신한다. 관련 최종 코드: `main()` 323행부터.

## 핵심 계약별 확인

### 정확한 재조립

실제 FULL의 BEGIN/END 마커 사이 바이트를 독립적으로 추출한 뒤, SOURCE_MAP 순서대로 runtime 파일을 이어 붙였다. **22개 장의 결합 결과가 보존 블록 86,112 bytes와 바이트 단위로 일치했다.** Hook header와 15개 하위절의 결합 결과도 runtime/15-A.md의 22,361 bytes와 정확히 일치했다. LF 형식의 FULL 보관본은 입력 FULL 96,495 bytes와 동일했다.

이는 FULL의 보존 블록과 분할 결과 사이의 검증이다. 역사적 원문의 전체 내용이 FULL에 모두 들어 있는지에 대한 별도 원문 완전성 검토를 대신하지 않는다. `expected_headings.json`이 허용한 줄바꿈 정규화 자체는 오류로 분류하지 않았다.

### 원문 미재독

미리 생성된 유효한 manifest에 대해 status, 기본 재개, 명시 materialize 재호출, 최초 mark-read를 실행했다. 존재하지 않는 source 경로를 주어도 기존 문서 재개가 성공했다. 읽기 계측에서 manifest 이외의 원문·보관본·runtime 내용 읽기가 없음을 확인했다. 명시 verify는 전체 문서 무결성 검사를 수행하며, 이는 의도된 별도 모드다.

### 기존 파일과 경로

기존 `runtime/01.md`에 서로 다른 사용자 내용을 저장한 뒤 materialize를 실행했다. 종료 코드 2로 중단했고 기존 내용은 그대로였으며 다른 문서 파일은 새로 생기지 않았다. 출력 루트 또는 runtime 디렉터리가 처음부터 심볼릭 링크인 경우 모두 거부했다. 완전한 manifest에 `../outside` 경로를 추가한 검사에서도 `Unsafe relative path`로 거부했다.

도구의 writer lock을 유지하는 동안 두 번째 프로세스를 실행하면 종료 코드 2로 거부되고 첫 작성자의 lock은 유지된다. 정상 종료 뒤 lock 제거도 확인했다. 사전 검사 이후 뒤늦게 생긴 충돌 파일과 최종 검증 실패는 메모리 패치로 결정적으로 재현했다. 수정된 실제 코드가 이 상황을 실패로 보고하는지 검사했으며, 생산 코드를 패치하지 않았다.

### 읽기 완료와 READY 분리

문서 생성 직후 `full_source_consumed_at`은 null, `project_ready`는 false, 상태는 INITIALIZING이었다. mark-read 뒤에도 READY로 바뀌지 않았다. 별도로 현재 단계를 `planning_question_3`, 상태를 AWAITING_INTENT로 설정한 임시 문서에서 mark-read를 실행했을 때 그 두 값이 유지되고 `project_ready`도 false였다. mark-read 재호출은 첫 읽기 증거를 덮어쓰지 않았다. 이 임시 테스트의 read evidence는 테스트용 문자열이며, 실제 프로젝트의 사용자 승인이나 에이전트 원문 독해 기록이 아니다.

## 보장 범위와 미검증 사항

- **의도적인 디렉터리 교체 경쟁은 지원 범위 밖이다.** 초기 코드에서 경로 검사와 생성 사이에 디렉터리를 심볼릭 링크로 바꾸면 출력 루트 밖에 쓰기가 가능함을 주입 테스트로 재현했다. 최종 코드는 협조적인 도구 인스턴스 사이의 writer lock과 직전 경로 검사를 제공한다. 이 검토는 이를 악의적인 동시 파일시스템 조작에 완전한 sandbox라고 판정하지 않는다. 이 한계는 수정 담당자가 명시적으로 인정한 지원 범위다.
- **Windows/macOS에서 실행하지 않았다.** 최종 코드의 Windows reparse attribute 검사는 정적으로 확인했지만, 실제 junction·reparse point·Windows rename 동작을 실행 검증한 것으로 표시하지 않는다. Linux Python 3.12.16에서의 결과다.
- 호스트 설정, 외부 설치, Hook·스케줄 등록, MAIN 생성은 실행하지 않았다. 검토한 도구 코드에도 그 자동화 실행 경로는 없었다. 문서 안의 명령 예시는 문자열로 분할·저장될 뿐 실행되지 않는다.

## 검사 목록

| # | 검사 | 결과 | 핵심 관측 |
|---|---|---|---|
| 1 | actual FULL materializes | PASS | exit=0 |
| 2 | all chapters exact bytes | PASS | {"source_bytes": 86112, "sha256": "68f656bbd7cfcc63b280afbbe60633f84510cd69003d19bed1894c0f90beac57", "chapter_count": 22} |
| 3 | all Hook subsections exact bytes | PASS | {"bytes": 22361, "subsections": 15} |
| 4 | full archive exact bytes | PASS | {"source_sha256": "ddf50621acb986a7ba19853028026ac44626d2f186b0bc7274269e31b01be1e5", "bytes": 96495} |
| 5 | creation is neither read nor READY | PASS | {"state": "INITIALIZING", "project_ready": false} |
| 6 | status metadata-only read | PASS | 본문 읽기 0회; source_reloaded=False |
| 7 | default resume metadata-only read | PASS | 본문 읽기 0회; source_reloaded=False |
| 8 | existing materialize metadata-only read | PASS | 본문 읽기 0회; source_reloaded=False |
| 9 | first mark-read metadata-only read | PASS | 본문 읽기 0회; source_reloaded=False |
| 10 | mark-read separate from READY | PASS | {"state": "INITIALIZING", "project_ready": false} |
| 11 | repeat mark-read preserves evidence | PASS | exit=0 |
| 12 | explicit verify | PASS | exit=0 |
| 13 | preexisting conflict preserved with no new files | PASS | Existing files differ; nothing was overwritten: runtime/01.md |
| 14 | preexisting symlink output refused | PASS | exit=2 |
| 15 | preexisting symlink child refused | PASS | exit=2 |
| 16 | traversal rejected '../escape' | PASS | exit=2 |
| 17 | traversal rejected '/absolute' | PASS | exit=2 |
| 18 | traversal rejected 'C:\\escape' | PASS | exit=2 |
| 19 | traversal rejected 'runtime/../../escape' | PASS | exit=2 |
| 20 | traversal rejected '' | PASS | exit=2 |
| 21 | traversal rejected '.' | PASS | exit=2 |
| 22 | cooperative concurrent writer refused | PASS | [Errno 17] File exists: '/tmp/aapf_materializer_regression_01cz0dlz/locked/.document-writer.lock' |
| 23 | lock removed after owner exits | PASS | {} |
| 24 | late conflict aborts before complete manifest | PASS | Existing file changed during creation; it was preserved: runtime/01.md |
| 25 | verification failure aborts before complete manifest | PASS | exit=2; manifest_exists=False |
| 26 | missing 15-A map entry handled | PASS | exit=2 |
| 27 | malformed minimal manifest rejected | PASS | exit=2 |
| 28 | mark-read preserves saved stage and non-READY state | PASS | exit=0 |
| 29 | traversal in otherwise complete manifest | PASS | Unsafe relative path |
| 30 | inconsistent read time/evidence pair | PASS | First-read time and evidence must be recorded together |
| 31 | invalid SHA metadata | PASS | Invalid file hash entry: START.md |
| 32 | unsupported framework version | PASS | Framework version differs; review migration before reuse |

## 재현 방법 개요

일반 검사는 임시 출력 폴더를 사용해 다음 모드를 순서대로 실행했다. 기존 실제 프로젝트를 출력 경로로 사용하지 않았다.

```sh
python deliverables_v2/aapf_materialize.py --output TEMP_OUTPUT --source deliverables_v2/AAPF_v2_FULL.md --mode materialize
python deliverables_v2/aapf_materialize.py --output TEMP_OUTPUT --mode status
python deliverables_v2/aapf_materialize.py --output TEMP_OUTPUT --mode mark-read --evidence test:source-reconstruction
python deliverables_v2/aapf_materialize.py --output TEMP_OUTPUT --mode verify
```

테스트는 검토 시작 시점의 도구 스냅샷을 임시 디렉터리에 두고 실행하여, 수정 중인 생산 파일과 혼동하지 않도록 했다. 최종 코드와 스냅샷의 SHA-256 일치도 확인했다. 오류 주입은 스냅샷의 함수 바인딩만 메모리에서 교체했다. 임시 테스트 기록은 `/tmp/aapf_materializer_regression_01cz0dlz/results.json`에 있으며, 이 보고서에 최종 결과를 모두 옮겼다.


---

## 전달 파일 식별 정보

| 파일 | UTF-8 바이트 | SHA-256 |
|---|---:|---|
| `AAPF_v2_FULL.md` | 96,495 | `ddf50621acb986a7ba19853028026ac44626d2f186b0bc7274269e31b01be1e5` |
| `aapf_materialize.py` | 18,618 | `19819af0b37bd40e5b452b31a2ed00fe3679d9c1c81751c4466d572fca79d7fa` |
| `AAPF_v2_START_RESUME.md` | 9,060 | `620649c6a974f633440924a984e6e98720fff25e684a8960161eae56c459d0a1` |
| `AAPF_v2_REFERENCE_BUNDLE.json` | 241,913 | `ad4d95bab3e40af0a12cf37a5a49a4f705bef5e6237f8afc1de7a5bd87b85344` |
