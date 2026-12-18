---
name: aapf-project-init
description: AAPF v3 프로젝트 초기화·재개 요청에 사용한다.
---

# 프로젝트 초기화·재개
현재 GUI 채팅을 MAIN으로 유지한다. 기존 manifest, START, INDEX, STATE, TASKS, Intent와 읽기 증거를 먼저 확인한다. 처음에만 assets/AAPF_v2_FULL.md를 읽되 아래 v3 운영 규칙을 우선한다. 실제 완료된 읽기만 시각·해시와 함께 프로젝트에 기록한다. 기존 상태는 병합한다. 가벼운 AGENTS.md와 CLAUDE.md에 관련 스킬만 연결한다. 공통 준비 중 INITIALIZING, 완료 후 목적 미정이면 AWAITING_INTENT, 승인 전 project_ready=false. aapf-intent로 인터뷰한다. Wiki 권한과 중앙 등록 여부를 합의한다. 

필요할 때만 references/ 아래에서 source-0.md source-1.md source- .md source-0.md source-2.md source- .md source-0.md source-4.md source- .md source-0.md source-5.md source- .md source-1.md source-9.md 참조.


기존 상설 QA는 PROJECT-QA로 재사용한다. GUI 우선으로 MAIN, PROJECT-QA, WIKI-AGENT를 독립 배정하고 AAPF 개발 프로젝트에만 CENTRAL-QA를 추가한다. 등록된 에이전트와 실제 세션을 대조하고 중복 생성을 막는다. 이전 승인이나 읽기 기록을 초기화하지 않는다.

## 3.1 우선 규칙
MAIN 아래에만 WORKER를 둔다. PROJECT-QA와 WIKI-AGENT는 독립 역할이다. 중앙 QA는 AAPF 원본만 개선한다. Wiki 제출은 WIKI-AGENT에 요청한다. 버전 변경 전 GitHub 백업과 원격 SHA 검증은 필수다. v2 참조 중 충돌하는 역할 정책은 위 규칙으로 대체한다. 실행 증거가 없는 기능은 미검증으로 기록한다.
