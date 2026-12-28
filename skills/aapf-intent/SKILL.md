---
name: aapf-intent
description: AAPF 초기 기획, 기능별 Intent, 신규 업무의 요구사항·변경 승인, grill-me 인터뷰, INTENT·SPEC·PLAN 정합성을 다룬다. 이미 승인된 업무의 실행은 aapf-execute로 연결한다.
---

# AAPF Intent 관리

**입력**은 사용자 요청, 기존 요구사항·Intent·결정·승인 기록이다. 프로젝트의 `.ops/aapf/START.md`, `manifest.json`, `INDEX.md`, 루트의 `STATE.md`와 활성 `TASKS.md`를 확인하고 관련 기록만 읽는다. 독립 요구사항 검토에는 사용자가 제공한 문서와 [공통 목차](references/INDEX.md)를 사용한다.

상태나 경로 확인만 요청한 경우 확인 가능한 상태와 적용 절만 답한다.
- 4.1~4.3에서 Matt Pocock의 grill-me와 The AI-native SDLC playbook 근거를 확인한다. 최초 기획은 grill-me를 사용해 사용자와 목적, 범위, 제약, 성공 기준을 구체화한다. 사용자가 확인한 답변과 미결 사항을 `INTENT.md`에 누적한다.
- 신규 실질 작업은 4.4~4.5와 17장의 기준을 적용한다. 요청과 기존 Intent의 일치 여부, 모호한 요구사항, grill-me 권장 및 근거를 제시하고 한 번 선택을 확인한다. 이번 요청에 명시된 선택은 그대로 적용한다. 같은 요청의 도구 호출이나 테스트는 그 선택을 이어받는다.
- 기능별 Intent는 기존 Intent·결정과 연결하고 변경 이유, 영향과 필요한 승인을 기록한다. 5.4~5.5에 따라 범위·수용 기준·의존성을 `SPEC.md`와 `PLAN.md`에 연결한다. 구현 방식이 열린 경우 근거와 사용자 결정을 먼저 확보한다.

요구사항의 출처와 승인 상태가 명확하고 관련 문서에서 수정된 범위와 다음 행동을 추적할 수 있으면 완료다.


## 3.4 결과 중심 기획
승인 목적·수용 기준을 유지하고 방법 선택 여지는 명시. PRODUCT/DESIGN/SECURITY 초안과 프로젝트별 검증 계획은 승인된 Intent에서 파생한다(QUALITY.md). 최초/실질 변경 grill-me 원칙 유지.
