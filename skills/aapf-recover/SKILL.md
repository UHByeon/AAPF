---
name: aapf-recover
description: AAPF v3 프로젝트 상태 복구 요청에 사용한다.
---

# 프로젝트 상태 복구
STATE, TASKS, HANDOFF, DECISIONS와 실제 변경을 대조해 마지막 미완료 지점부터 재개한다. 원문 재독 및 중복 초기화를 피한다.

필요할 때만 references/ 아래에서 source-1.md source-0.md source- .md source-1.md source-4.md 참조.

## 3.1 우선 규칙
MAIN 아래에만 WORKER를 둔다. PROJECT-QA와 WIKI-AGENT는 독립 역할이다. 중앙 QA는 AAPF 원본만 개선한다. Wiki 제출은 WIKI-AGENT에 요청한다. 버전 변경 전 GitHub 백업과 원격 SHA 검증은 필수다. v2 참조 중 충돌하는 역할 정책은 위 규칙으로 대체한다. 실행 증거가 없는 기능은 미검증으로 기록한다.
