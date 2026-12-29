---
name: aapf-project-init
description: 새 프로젝트에 AAPF를 적용하거나 중단된 초기화를 재개한다. 첫 원문 읽기, 운영 문서, MAIN과 독립 역할 준비, 사용자 기획 인터뷰 및 호스트 검증을 관리한다.
---

# AAPF 프로젝트 초기화와 재개

**입력**은 적용 대상 프로젝트 루트, 사용자 요청 범위, 기존 지침과 상태, 호스트 및 권한이다. 루트의 기존 `AGENTS.md`, `CLAUDE.md`, `STATE.md`, `TASKS.md`와 `.ops/aapf/START.md`, `manifest.json`, `INDEX.md`를 먼저 확인한다. 공통 경로는 [참조 목차](references/INDEX.md)와 [호환성 기록](references/COMPATIBILITY.md)을 사용한다.

## 3.4.3 진입 분기
부팅 시 공급자별 aapf.lock.json, 기존 .ops/aapf와 planning-state.json, STATE/HANDOFF, 이관 pending 표시를 확인한다. 설치 버전과 원문 schema/framework_version은 별개다. NEW는 기존 상태가 정말 없는 경우에만 materialize한다. ChatGPT 문서 전용 계획 기록과 기존 START가 있으면 읽기 증거와 지원되는 원문 해시를 확인하여 MIGRATION으로 연결하고 승인/실제 READY는 임의로 생성하지 않는다. 같은 기기 RESUME, 새 기기 복원, PROJECT-QA 전용 UPDATE를 분리한다. 새 기기에서는 aapf-recover/transfer.py와 배포본 00_SETUP/DEVICE_TRANSFER.md로 기존 커밋/잠금과 로컬 상태 및 Wiki 큐를 복원하고, .ops/aapf/device-transfer.pending.json이 있으면 세션·Hook·자동화·Wiki 권한의 현 호스트 검증 이후에만 현재 READY를 판단한다. 실제 이관 완료 전 소스 삭제 금지.

1. [프로젝트 문서 도구](scripts/project.py)의 `--mode status`로 분기와 기록된 단계를 확인한다. 기본 형식은 `python3 <이 스킬의 경로>/scripts/project.py --project <프로젝트 루트> --mode <모드>`이다. Windows는 설치된 `py -3` 또는 `python`을 사용한다. 상태 확인 요청은 이 결과와 다음 단계까지만 보고한다.
2. 위 분기를 확인한 뒤 실제 기존 기록이 없는 `NEW` 상태에서 초기화나 문서 생성을 요청받았으면 `--mode materialize`를 실행한다. 이 작업의 범위는 문서·참조 생성과 무결성 검증이다. 기존 운영 진입점을 보존하고 필요한 경우 [AGENTS.md](templates/AGENTS.md)와 [CLAUDE.md](templates/CLAUDE.md) 서식을 참고한다. 충돌이나 손상은 현재 증거를 보존하고 영향 범위만 확인한다.
3. `FIRST_READ_REQUIRED`에서 실제 초기화할 때만 `.ops/aapf/archive/FULL.md` 전체를 최초 한 번 읽는다. 출력 한도에 맞게 줄 범위로 나눈다. 중단 시 확인한 마지막 줄 번호와 근거를 `--mode checkpoint-read --last-read-line <N> --evidence <근거>`로 기록하고 다음 줄에서 이어간다. 첫 줄부터 마지막 표시까지 실제 읽은 뒤 `--mode mark-read --evidence <근거>`로 기록한다. `RESUME`에서는 원문 읽기 기록과 완료 단계를 유지하고 프로젝트 목차에서 필요한 절만 읽는다.
4. 현재 GUI 채팅을 MAIN으로 유지하고 19장 Phase 1~6과 15-A.15를 진행한다. 환경·컨텍스트·공식 자료와 기존 grill-me·find-skills를 확인한다. 필요한 준비와 설치는 출처를 검토해 승인 범위에서 수행·검증한다. 공통 준비 후 목적이 열려 있으면 `aapf-intent`의 grill-me 인터뷰를 통해 사용자 의도를 확보한다. 승인한 범위에서 SPEC·PLAN, 역할별 인수인계, 사용량 및 검토 체계를 구축한다. Hook은 `aapf-hooks`로 연결하고 실제 플랫폼 지원·권한·기존 설정을 검증한다.
   - 설치본의 `roles/`에 따라 PROJECT-QA, WIKI-AGENT를 독립 배정하고 AAPF 개발 프로젝트에는 CENTRAL-QA를 추가한다. 실제 프로젝트와 세션을 대조해 기존 독립 GUI 채팅을 우선 재사용하고 누락된 역할만 구성한다. 기존 프로젝트의 상설 QA는 PROJECT-QA로 이어간다. WORKER는 MAIN 하위에만 둔다. 원문과 역할 정책이 충돌하면 이 배치를 적용한다.
   - 신규 Wiki 권한은 Reader로 시작한다. Contributor는 권한과 담당 Raw 경로를 확인한 뒤 활성화한다. 기존 승인·읽기 기록·Wiki 권한을 보존하며 실제 세션과 연동이 확인된 범위만 기록한다.
5. 중단하면 `STATE.md`와 manifest에 단계, 근거, 승인 대기 및 다음 행동을 남긴다. 이미 `READY`인 프로젝트는 현재 작업을 담당하는 운영 스킬로 넘긴다.

문서 생성, 첫 읽기, 초기화 준비 상태를 별도로 기록한다. 실제 승인과 Phase 6 검증이 충족되면 `READY`를 기록하고 20장 양식으로 보고한다.

## 3.2 Wiki 연계

초기화·재개 시 독립 WIKI-AGENT의 연결 정책과 미처리 항목을 확인한다. 기획 합의·품질 검증·실험 확정·복구·릴리스·인수인계 직후 MAIN은 변경 경로와 근거를 전달한다. WIKI-AGENT는 설치된 aapf-knowledge/RAW.md에 따라 프로젝트 기록과 생산 지식을 각각 선별해 로컬 카드를 만들고 wiki.py를 실행한다. 승인된 Contributor만 --send를 사용한다. 미연결 시 로컬 보류하고 전달·병합·Wiki 반영 결과를 구분한다.


## 3.4 신규 기능
승인된 Intent 이후 aapf-qa/QUALITY.md의 프로젝트별 검증 초안 준비. 기존 문서/승인/원문 읽기 상태를 보존하고 독립 TEST-QA는 필요한 변경에서만 호스트 생성·발견을 확인하고 기록한다. 원문 다시 읽지 않는다.
