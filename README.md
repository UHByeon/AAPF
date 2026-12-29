# AAPF

**Adaptive Agent Project Framework** · `3.5.0` · Codex / Claude Code · Python 3.9+

AI 에이전트와 함께하는 프로젝트에서 **무엇을 결정했고, 어디까지 진행했으며, 다음에 무엇을 검증할지** 기록하는 운영 프레임워크입니다. Orca에서 여러 프로젝트를 관리할 때 프로젝트마다 다른 스킬 버전과 작업 상태를 유지할 수 있습니다.

[새 PC에서 시작](00_SETUP/STARTER.md) · [기존 프로젝트 업데이트](00_SETUP/UPDATE.md) · [CENTRAL-QA 운영](00_SETUP/CENTRAL_QA.md) · [변경 이력](CHANGELOG.md) · [13개 스킬](skills/)

## 어디서 시작하면 되나요?

| 현재 상황 | 첫 단계 |
| --- | --- |
| 빈 프로젝트에 처음 설치합니다 | [신규 설치](00_SETUP/FIRST_RUN.md) 또는 아래 빠른 시작 |
| 다른 컴퓨터에서 작업을 이어갑니다 | 업무 저장소도 복제하고 [기기 이관 및 복원](00_SETUP/DEVICE_TRANSFER.md) 실행 |
| 같은 기기에서 기존 작업을 이어갑니다 | 잠금과 STATE/HANDOFF를 확인하고 필요한 스킬로 재개 |
| 기존 프로젝트의 AAPF 버전을 바꿉니다 | [업데이트](00_SETUP/UPDATE.md)에서 버전과 변경 파일 비교 |
| 사용자 공통 스킬을 직접 수정했거나 잠금 파일이 없습니다 | [기존 설치본 이관](00_SETUP/MIGRATION.md)으로 사용자 수정 사항 보존 |

## 빠른 시작

Git과 Python 3.9 이상을 준비하세요. 아래 예제는 새 실습 폴더에 Codex용 스킬을 설치합니다. 명령은 빈 작업 디렉터리에서 실행하세요.

```bash
git clone https://github.com/UHByeon/AAPF.git
mkdir aapf-demo
cd AAPF
python3 00_SETUP/install.py check codex --project ../aapf-demo
python3 00_SETUP/install.py install codex --project ../aapf-demo
python3 00_SETUP/install.py verify codex --project ../aapf-demo
```

Claude Code는 세 명령의 `codex`를 `claude`로 바꾸세요. Windows에서 Python 실행기가 설치돼 있다면 `python3` 대신 `py -3`을 사용하세요.

**다음으로 `aapf-demo` 폴더를 새 에이전트 세션에서 엽니다.** `aapf-project-init`이 목록에 보이는지 확인한 뒤 아래 요청을 입력하세요.

> aapf-project-init으로 이 프로젝트를 시작해 줘. 현재 채팅을 MAIN으로 유지하고 기존 기록부터 확인해. 목표가 비어 있으면 첫 기획 질문을 하나만 해 줘.

`verify`는 설치 파일과 잠금 정보를 검사합니다. 실제 스킬 호출, 역할별 채팅 생성, Hook 등록, 사용량 수집, Wiki 연결 및 예약 실행은 사용 중인 호스트에서 따로 확인해야 합니다.

## 프로젝트는 어떻게 운영되나요?

```text
일반 프로젝트
├── MAIN              기획 · 실행 계획 · 결과 통합
│   └── WORKER × N    필요할 때만 배정하는 작업자
├── PROJECT-QA        독립 검증 · 프로젝트별 업데이트
└── WIKI-AGENT        자료 선별 · 지식 누락 및 보완 요청
```

[AAPF 관리 프로젝트의 CENTRAL-QA](agents/CENTRAL-QA.md)는 공식 발표와 연구를 검토하고 공통 스킬을 개선합니다. 각 프로젝트의 적용 시점은 해당 PROJECT-QA가 관리합니다.

예를 들어 기능 개발을 중단했다가 다시 시작하면 MAIN이 저장한 결정과 남은 작업을 확인합니다. PROJECT-QA는 완료 기준에 맞춰 결과를 검증하고, WIKI-AGENT는 다른 프로젝트에서 재사용할 만한 교훈을 선별합니다. Wiki 쓰기 권한이 없는 프로젝트에서는 보완 요청만 남깁니다.

[Wiki 자동 선별 설정과 예시](skills/aapf-knowledge/RAW.md) · 프로젝트 결정과 생산 지식을 분리합니다. 기본은 로컬 검사이며 승인된 비공개 Vault에만 접수 PR을 생성합니다.

## 작업별 스킬

| 작업 | 사용할 스킬 |
| --- | --- |
| 초기화와 요구사항 합의 | `aapf-project-init` · `aapf-intent` |
| 실행과 세션 복구 | `aapf-execute` · `aapf-recover` |
| 독립 검증과 공통 정책 개선 | `aapf-qa` · `aapf-central` |
| 사용량 분석과 이벤트 처리 | `aapf-usage` · `aapf-hooks` |
| 완료 응답의 남은 주간 한도와 작업별 추정 | `aapf-usage-report` |
| 스킬 평가와 Wiki 연동 | `aapf-skill-management` · `aapf-knowledge` |
| 버전 관리와 업데이트 | `aapf-version-control` · `aapf-update` |

## 업데이트와 복구

설치 대상은 Codex의 `.agents/skills/` 또는 Claude Code의 `.claude/skills/`입니다. 프로젝트마다 공급자별 잠금 파일을 두므로 AAPF 소스를 내려받아도 다른 프로젝트의 설치본은 그대로 유지됩니다.

1. 대상 프로젝트의 변경 사항을 검토하고 인증정보와 민감한 파일을 제외합니다.
2. **해당 프로젝트의 GitHub 저장소**에 변경 전 커밋을 보존하고 [복구 태그 도구](scripts/snapshot.py)로 원격 SHA를 확인합니다. 검증에 실패하면 업데이트를 멈춥니다.
3. [업데이트 지침](00_SETUP/UPDATE.md)에 따라 변경분을 적용합니다. 로컬 수정과 충돌하면 [이관 절차](00_SETUP/MIGRATION.md)로 전환합니다.
4. 기존 기능과 새 스킬을 확인하고 결과를 커밋합니다.

## 저장소 관리

[역할 지침](agents/) · [서식](templates/) · [3.1.1 이관 기록](migrations/3.1.1.md) · [이전 배포본](archive/installed-1.0.0/README.md)

배포 관리자는 README를 포함한 관리 파일을 수정한 뒤 변경 내역을 검토하고 아래 명령으로 체크섬을 갱신하고 설치를 테스트합니다.

```bash
python3 00_SETUP/install.py manifest
python3 tests/smoke.py
```

설치 중 해시 오류가 발생했다면 원본과 먼저 비교하세요. 검증을 통과하기 위해 로컬에서 체크섬을 다시 만들면 손상이나 변경을 놓칠 수 있습니다.

## 3.4.0 프로젝트별 검증 및 실행 최적화

- [프로젝트별 검증 스킬](skills/aapf-qa/QUALITY.md): 승인된 목적에서 수용 기준 생성, committed fixture 검사, 실패·수정·회귀 증거 관리.
- [TEST-QA](agents/TEST-QA.md): 필요한 프로젝트에 독립 검증 세션으로 추가. WORKER는 계속 MAIN 하위.
- [운영 제안 도구](skills/aapf-execute/OPERATIONS.md): 의존성·권한·예산·경로 충돌·로컬/클라우드 능력 확인, 기존 정기 슬롯 활용.
- 중앙 품질 관측은 기존 익명화 메트릭으로 전달. Wiki/raw 전송은 승인·검토 경로 유지.
- Docker 격리 테스트, Orca 세션·Hook·예약·실제 공급자/클라우드 실행은 각 환경에서 확인 필요.
- [이관 안내](migrations/3.4.0.md).
