---
name: aapf-update
description: AAPF 프로젝트 update 단계에서 사용한다.
---

PROJECT-QA가 사용자 명령으로 실행한다. 먼저 aapf-version-control 수행 후 배포본 00_SETUP/UPDATE.md 및 MIGRATION.md에 따라 변경 항목만 적용한다. 불명확한 차이는 보존하고 충돌로 보고한다. 다른 프로젝트나 공유본을 일괄 덮어쓰지 않는다.

## 3.1 우선 규칙
MAIN 아래에만 WORKER를 둔다. PROJECT-QA와 WIKI-AGENT는 독립 역할이다. 중앙 QA는 AAPF 원본만 개선한다. Wiki 제출은 WIKI-AGENT에 요청한다. 버전 변경 전 GitHub 백업과 원격 SHA 검증은 필수다. v2 참조 중 충돌하는 역할 정책은 위 규칙으로 대체한다. 실행 증거가 없는 기능은 미검증으로 기록한다.


## 3.4 마이그레이션
3.4.0은 조건부 독립 TEST-QA, 프로젝트별 검증, 운영 결정 도구를 추가한다. 먼저 원격 복구 지점 및 해시를 확인하고 기존 스킬과 상태/사용자 수정 보존. 역할 자동 생성/예약 변경/테스트 실행은 호스트에서 확인 후 승인 범위만.
