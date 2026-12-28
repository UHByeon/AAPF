---
name: aapf-execute
description: AAPF MAIN이 사용자 명령을 계획·실행·검증하고 결과를 통합할 때 사용한다. 작업 의존성, 모델·추론 설정, 단일 및 멀티 에이전트, 파일 충돌, Budget Controller, Git·Rollback 및 종료 기록을 포함한다.
---

# AAPF MAIN 실행

**입력**은 사용자 작업, 승인된 Intent·SPEC·PLAN, 실행 권한, 작업 자원이다. 프로젝트의 `.ops/aapf/START.md`, `manifest.json`, `INDEX.md`, 루트의 `STATE.md` 및 활성 `TASKS.md`를 확인한다. 프로젝트 목차 또는 [공통 목차](references/INDEX.md)에서 해당 원문 절을 찾는다.

현재 GUI 채팅을 MAIN으로 유지하고 `roles/MAIN.md`의 역할을 적용한다. MAIN이 WORKER를 직접 지휘한다. 프로젝트 검증과 Wiki 접수는 각각 독립 PROJECT-QA와 WIKI-AGENT에 요청한다. 배포 원본 개선 검증은 AAPF 개발 프로젝트의 CENTRAL-QA에 요청한다. 이 역할 배치가 원문 역할과 충돌하면 현재 배치를 적용한다.

상태나 경로 확인만 요청한 경우 확인 가능한 상태와 적용 절만 답한다.
1. 17장의 사용자 명령 처리 절차 전체를 적용한다. 4장에 따라 기존 Intent와 grill-me 사용 결정을 확인하고, 변경이 필요하면 `aapf-intent`로 연결한다. 작업 전 8~9장의 공급자별 시작 사용량·한도 관측을 시작한다.
2. 2·6장의 실행 방식 기준으로 의존성과 병렬 가능 구간을 분석하고 단일·순차·병렬·멀티 에이전트와 모델·추론 수준을 고른다. 하위 작업마다 입출력, 담당 파일, 통합 책임을 정한다. 12~14장에 따라 권한, 예산, 동시 수정 방지, 체크포인트와 복구 기준을 적용한다.
3. 결과를 통합하고 11장의 Quality Gate와 필요한 독립 검증을 수행한다. `STATE.md`, `TASKS.md`, `DECISIONS.md`, `HANDOFF.md`와 체크포인트에 실제 결과와 미완료 항목을 갱신한다. 기존 지식이 필요하면 `aapf-knowledge`를 사용하고 Raw 제출은 WIKI-AGENT에 요청한다.
4. 종료 전에 `aapf-usage` 또는 8~9장의 절차로 종료 데이터, 중복 제거 집계, 공급자별 보고 및 모델·추론 수준별 한도 추정을 연결한다.

요청 결과와 검증 증거, 복구 지점, 미결 사항 및 사용량이 확인되면 완료다.

## 3.2 Wiki 연계

초기화·재개 시 독립 WIKI-AGENT의 연결 정책과 미처리 항목을 확인한다. 기획 합의·품질 검증·실험 확정·복구·릴리스·인수인계 직후 MAIN은 변경 경로와 근거를 전달한다. WIKI-AGENT는 설치된 aapf-knowledge/RAW.md에 따라 프로젝트 기록과 생산 지식을 각각 선별해 로컬 카드를 만들고 wiki.py를 실행한다. 승인된 Contributor만 --send를 사용한다. 미연결 시 로컬 보류하고 전달·병합·Wiki 반영 결과를 구분한다.


## 3.4 실행 계약
[OPERATIONS.md](OPERATIONS.md)에서 계획·권한·동적 분업·클라우드/로컬·MCP/Wiki·수렴·정기 후보 기준을 적용. aapf-qa/QUALITY.md의 실증 검증, 독립 TEST-QA 조건, 실패→수정→회귀 이력을 연결한다. MAIN이 실제 dispatch, 권한, 기록 책임.
