# 새 PC 또는 재개
현재 채팅은 MAIN이다. GitHub에서 받은 AAPF의 VERSION과 커밋을 확인한다. 기존 PC에서 사용한 프로젝트를 이어갈 때 해당 업무 저장소도 마지막으로 검증한 커밋으로 별도 복제한다. 저장소가 다르면 AAPF만으로 업무 이력을 복원할 수 없다.
1. 이전 프로젝트의 버전 잠금과 프로젝트별 추가 설정, STATE, TASKS, HANDOFF, DECISIONS를 확인한다. 기존 잠금과 다르면 자동 업그레이드하지 말고 해당 버전을 먼저 복구한다.
2. 기존 상태가 없는 신규 프로젝트만 FIRST_RUN.md를 따른다. 기존 잠금과 설치본이면 verify 및 재개, 기기 변경이면 DEVICE_TRANSFER.md, 명시적으로 버전을 바꿀 때만 UPDATE.md를 따른다. 동일 잠금이면 verify만 수행한다. 기기별 계정, 인증, 경로와 세션은 이 PC에서 재연결한다.
3. templates/roles.json과 agents/를 기준으로 실제 Orca 지원 기능을 확인하고 기존 독립 GUI 채팅을 우선 재사용한다. 프로젝트별 세션과 권한을 확인하고 누락된 역할만 배정한다. WORKER는 MAIN 하위에만 둔다. AAPF 관리 프로젝트에는 CENTRAL-QA도 필요하다. 자동 생성이 불가능하면 역할별 지침과 남은 수동 단계를 출력한다.
4. 최초 설치 이후 이 문서를 매번 읽지 않는다. 프로젝트 상태와 필요한 스킬만 참조한다. 실제 호출, Hook, 사용량, Wiki 접수, 예약 검증을 각각 보고한다.

AAPF 개발·관리 프로젝트에서 기존 독립 CENTRAL-QA를 확인한 뒤 [중앙 QA 운영](CENTRAL_QA.md)의 로컬 설정과 예약을 복구한다. 다른 PC의 채팅 ID, 로컬 승인과 프로젝트별 원본 데이터는 각 호스트에서 별도로 연결한다.


## 3.4 검증 준비
기존 최초 읽기, 승인, 상태를 복원·존중한다. 설치/검증 후 aapf-qa/QUALITY.md로 승인된 Intent 기반 project-verify 초안을 준비하고 조건부 TEST-QA 역할은 호스트에서만 생성·검증한다. aapf-execute/OPERATIONS.md로 실행 제안을 검토한다.

## 3.4.3 기기 이동과 분기
- 최초 설치: 프로젝트의 실제 상태와 잠금이 없을 때만 FIRST_RUN과 INIT. 같은 기기 재개: 상태/활성 작업과 실제 잠금을 먼저 확인하고 필요한 절만 읽는다.
- 새 기기 기존 프로젝트: [DEVICE_TRANSFER](DEVICE_TRANSFER.md)로 같은 업무 커밋·잠금과 Git 밖의 상태/큐를 복구한다. .ops/aapf/device-transfer.pending.json이 있으면 과거 READY를 현재 기기의 검증 결과로 사용하지 않는다. 이전 기기 보존 및 호스트 재검증 이후 재개한다.
- 버전 업데이트는 복구 이후 독립 PROJECT-QA에게만 [UPDATE](UPDATE.md)로 요청한다. ChatGPT의 문서 전용 planning-state가 있으면 기존 읽기/Intent 기록을 검토하고 초기화로 덮어쓰지 않는다.
