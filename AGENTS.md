# AAPF 개발·관리 프로젝트

- 현재 사용자의 GUI 채팅을 MAIN으로 유지한다. 독립 역할의 채팅에서는 배정된 [CENTRAL-QA](agents/CENTRAL-QA.md), [PROJECT-QA](agents/PROJECT-QA.md) 또는 [WIKI-AGENT](agents/WIKI-AGENT.md) 지침을 적용한다. WORKER는 MAIN만 생성한다.
- AAPF 업데이트는 [UPDATE](00_SETUP/UPDATE.md)와 [MIGRATION](00_SETUP/MIGRATION.md)을 따른다. 소스와 운영 파일을 변경하기 전에 GitHub 복구 지점을 푸시하고 원격 SHA를 확인한다.
- `skills/`는 배포 소스다. 프로젝트에 설치된 스킬은 공급자별 프로젝트 경로에서 확인한다. 같은 이름의 공통 설치가 함께 발견되면 프로젝트 경로를 명시한다.
- 역할 세션은 로컬 `.ops/aapf/roles.local.json`과 Orca에서 확인한다. 새 호스트에서 누락된 역할은 [STARTER](00_SETUP/STARTER.md)에 따라 구성한다. Wiki 권한은 프로젝트 설정을 따르며 관리 프로젝트의 기본값은 Reader다.


## 3.4 추가 목차
- [프로젝트 검증](skills/aapf-qa/QUALITY.md), [조건부 TEST-QA](agents/TEST-QA.md), [실행 계획 및 정책](skills/aapf-execute/OPERATIONS.md), [3.4.0 이관](migrations/3.4.0.md). 기존 역할·상태 및 백업 규칙 유지.

- 새 기기 이관은 [DEVICE_TRANSFER](00_SETUP/DEVICE_TRANSFER.md)로 별도 진행한다. 실제 호스트 검증 전 기존 데이터 삭제나 자동 발송·업데이트 금지.

## MAIN 사용량 보고

- MAIN은 작업 완료 응답에 [사용량 완료 표](skills/aapf-usage-report/SKILL.md)를 적용한다. 남은 주간 사용 한도와 해당 작업의 CENTRAL-QA 소모 추정을 각 행에 표시한다.
