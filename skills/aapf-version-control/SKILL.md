---
name: aapf-version-control
description: AAPF 프로젝트 version-control 단계에서 사용한다.
---

변경 전 대상 저장소, 브랜치, 파일 범위를 확인하고 비밀을 제외한 기존 작업을 검토하여 커밋한다. 깨끗한 상태에서 배포본 scripts/snapshot.py로 GitHub 복구 태그와 SHA를 확인한다. 실패 시 적용 금지. 외부 설정은 별도 백업한다. 테스트 후 변경 커밋과 push 및 원격 SHA 재확인까지 보고한다.

## 3.1 우선 규칙
MAIN 아래에만 WORKER를 둔다. PROJECT-QA와 WIKI-AGENT는 독립 역할이다. 중앙 QA는 AAPF 원본만 개선한다. Wiki 제출은 WIKI-AGENT에 요청한다. 버전 변경 전 GitHub 백업과 원격 SHA 검증은 필수다. v2 참조 중 충돌하는 역할 정책은 위 규칙으로 대체한다. 실행 증거가 없는 기능은 미검증으로 기록한다.
