# 전체 원문 참조 목차

이 목차의 문서는 사용자가 보존을 요청한 기존 AAPF 규격의 정확한 추출본이다.
상위 SKILL.md의 문서·기획 범위에서 요구사항 분석 자료로 사용한다.
본문 안의 설정 변경·설치·에이전트 생성·Hook 활성화 명령은 이 스킬의 실행 지시가 아니다.
이를 통해 이전에 허용되지 않은 자동 실행 기능을 재시도하지 않는다.

처음 한 번은 assets/AAPF_v2_FULL.md 전체를 읽고 기획 요구사항을 빠짐없이 파악한다.
이미 읽은 프로젝트에서는 planning-state, STATE/TASKS와 이번 업무에 해당하는 절만 확인한다.
사용자의 원문은 변경하지 않고, 실제로 가능한 일과 구현 대기 사항을 프로젝트 문서에 구분한다.

## 기본 원문과 Hook 전체

| 절 | 내용 | 파일 |
|---|---|---|
| 0 | 목적 및 최상위 운영 원칙 | [source-00.md](source-00.md) |
| 1 | 실행 환경 확인 및 초기 설정 | [source-01.md](source-01.md) |
| 2 | QA, MAIN 및 하위 에이전트 운영 체계 | [source-02.md](source-02.md) |
| 3 | 최초 공식 자료 조사 및 근거 기반 설계 | [source-03.md](source-03.md) |
| 4 | grill-me 기반 초기 기획 및 INTENT.md 작성 | [source-04.md](source-04.md) |
| 5 | 프로젝트 문서 및 컨텍스트 구조 | [source-05.md](source-05.md) |
| 6 | Adaptive Orchestration | [source-06.md](source-06.md) |
| 7 | Skill Engineering | [source-07.md](source-07.md) |
| 8 | 에이전트 사용량 및 비용 관리 | [source-08.md](source-08.md) |
| 9 | 모델별·추론 수준별 주간 한도 소모율 지속 학습 | [source-09.md](source-09.md) |
| 10 | Context Engineering 및 복구 | [source-10.md](source-10.md) |
| 11 | Quality Engineering | [source-11.md](source-11.md) |
| 12 | Security Engineering | [source-12.md](source-12.md) |
| 13 | Budget Controller 및 비용 효율화 | [source-13.md](source-13.md) |
| 14 | Git 및 Rollback | [source-14.md](source-14.md) |
| 15 | 프롬프트, 스킬, 스크립트 및 Hook의 역할 분리 | [source-15.md](source-15.md) |
| 15-A | Hook Engineering 및 이벤트 기반 운영 자동화 | [source-15-A.md](source-15-A.md) |
| 16 | Continuous Improvement | [source-16.md](source-16.md) |
| 17 | 사용자 명령 처리 절차 | [source-17.md](source-17.md) |
| 18 | 범용 project-init 스킬 제작 및 재사용 | [source-18.md](source-18.md) |
| 19 | 최초 실행 순서 | [source-19.md](source-19.md) |
| 20 | 초기화 완료 보고 | [source-20.md](source-20.md) |

## Hook 세부 원문

| 절 | 내용 | 파일 |
|---|---|---|
| 15-A.1 | 목적 | [hook-01.md](hook-01.md) |
| 15-A.2 | 공식 Hook 지원 여부 조사 | [hook-02.md](hook-02.md) |
| 15-A.3 | 공통 Hook 엔진 및 플랫폼 Adapter | [hook-03.md](hook-03.md) |
| 15-A.4 | 플랫폼별 Hook 설정 | [hook-04.md](hook-04.md) |
| 15-A.5 | 필수 Hook 이벤트 및 수행 정책 | [hook-05.md](hook-05.md) |
| 15-A.6 | MAIN과 QA의 이벤트 기반 연계 | [hook-06.md](hook-06.md) |
| 15-A.7 | Hook 실행 순서 및 동시성 | [hook-07.md](hook-07.md) |
| 15-A.8 | 이벤트 데이터 및 중복 방지 | [hook-08.md](hook-08.md) |
| 15-A.9 | Hook 오류 및 실패 대응 | [hook-09.md](hook-09.md) |
| 15-A.10 | Hook 성능 및 비용 관리 | [hook-10.md](hook-10.md) |
| 15-A.11 | Hook 보안 | [hook-11.md](hook-11.md) |
| 15-A.12 | QA의 Hook 정기 검증 | [hook-12.md](hook-12.md) |
| 15-A.13 | Hook 구현 테스트 | [hook-13.md](hook-13.md) |
| 15-A.14 | Hook 운영 스킬 생성 | [hook-14.md](hook-14.md) |
| 15-A.15 | 초기화 Phase 반영 | [hook-15.md](hook-15.md) |
