---
name: aapf-hooks
description: AAPF Hook Engineering에서 공식 이벤트 지원 확인, Dispatcher·Adapter·Handler 설계, 프로젝트 등록·호환성·검증·복구를 다룬다. 활성 상태는 호스트의 실제 설정과 동작으로 확인한다.
---

# AAPF Hook Engineering

**입력**은 플랫폼·버전, 프로젝트 루트, 기존 Hook과 신뢰·권한 상태, 처리할 실제 이벤트와 요구사항이다. 프로젝트의 `.ops/aapf/START.md`, `manifest.json`, `INDEX.md`, 루트의 `STATE.md`와 활성 `TASKS.md`를 확인한다. 프로젝트 목차 또는 [공통 목차](references/INDEX.md)에서 **15-A.1~15-A.15 및 15-A.5의 A~M** 중 필요한 원문을 찾는다. 전체 설계 검토에는 이 범위 전체와 12·15장을 사용한다. [호환성 기록](references/COMPATIBILITY.md)의 근거와 현재 공식 문서를 확인한다.

상태나 경로 확인만 요청한 경우 확인 가능한 상태와 적용 절만 답한다.
1. 지원 이벤트, 입력·출력·승인 형식, 범위와 Orca·공급자 설정의 충돌을 조사한다. 이벤트별 실제 지원과 수동 대체·관측 한계를 기록한다.
2. 원문에 따라 Dispatcher·Adapter·Handler의 책임과 정규화, 순서·동시성, 중복 제거, 종료 및 중단 상태, MAIN–PROJECT-QA 연계, 재실행 상한을 정한다. 오류 정책·복구, 최소 권한과 비밀정보 처리, 지연·비용 측정까지 적용한다.
3. 실제 등록은 프로젝트 초기화에서 공식 지원과 권한·기존 설정을 검증하고 승인된 범위에서 진행한다. 변경 기록과 복구 경로를 남긴다. 격리 테스트와 실제 새 세션 검증을 구분하고 PROJECT-QA에 프로젝트 검증을 요청한다. 버전 업데이트에 수반되는 Hook 변경은 `aapf-version-control`과 `aapf-update`의 원격 복구 지점 검증을 먼저 거친다.

이벤트별 지원 근거, 구성 및 검증 결과, 오류·복구와 미검증 항목을 기록하면 완료다.

## 3.2 Wiki 연계

초기화·재개 시 독립 WIKI-AGENT의 연결 정책과 미처리 항목을 확인한다. 기획 합의·품질 검증·실험 확정·복구·릴리스·인수인계 직후 MAIN은 변경 경로와 근거를 전달한다. WIKI-AGENT는 설치된 aapf-knowledge/RAW.md에 따라 프로젝트 기록과 생산 지식을 각각 선별해 로컬 카드를 만들고 wiki.py를 실행한다. 승인된 Contributor만 --send를 사용한다. 미연결 시 로컬 보류하고 전달·병합·Wiki 반영 결과를 구분한다.
