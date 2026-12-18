---
name: aapf-execute
description: AAPF v3 승인 업무 실행 요청에 사용한다.
---

# 승인 업무 실행
MAIN은 현재 목표와 승인 범위를 확인한다. 지식이 필요하면 aapf-knowledge를 사용한다. 의존성과 비용에 따라 작업 방식을 선택하고 허용된 경우만 위임한다. 결과 테스트, 필요시 독립 검증, 상태 갱신과 aapf-usage 보고를 수행한다.

필요할 때만 references/ 아래에서 source-0.md source-6.md source- .md source-1.md source-1.md source- .md source-1.md source-2.md source- .md source-1.md source-3.md source- .md source-1.md source-4.md source- .md source-1.md source-7.md 참조.


현재 GUI 채팅을 유지한다. grill-me 기획, 실행 계획, 위임 범위·예산·검증 기준을 정한다. WORKER만 직접 지휘한다. QA와 Wiki 담당에게는 검증 또는 접수를 요청한다.

## 3.1 우선 규칙
MAIN 아래에만 WORKER를 둔다. PROJECT-QA와 WIKI-AGENT는 독립 역할이다. 중앙 QA는 AAPF 원본만 개선한다. Wiki 제출은 WIKI-AGENT에 요청한다. 버전 변경 전 GitHub 백업과 원격 SHA 검증은 필수다. v2 참조 중 충돌하는 역할 정책은 위 규칙으로 대체한다. 실행 증거가 없는 기능은 미검증으로 기록한다.
