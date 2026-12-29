# PROJECT-QA 전용 업데이트
1. 새 배포본은 별도 폴더에 fetch/clone한다. 현재 설치 폴더에 pull하지 않는다. 기존 AAPF 개발 원본, 사용자 공통본, 각 프로젝트 설치 경로를 구별한다. 진행 중인 작업을 정지하고 변경 전후 대상을 정한다. 해당 프로젝트만 처리한다.
2. 대상 루트에서 diff, 미추적·무시 파일 및 실제 Hooks, 에이전트, 승인, 읽기 상태를 확인한다. 민감정보 제외 후 허용된 작업만 명시적으로 stage·commit한다. 기존 공통본과 Git 밖의 변경은 비밀 제거한 복원본을 전용 비공개 저장소에서 별도 커밋하고 나머지는 로컬 백업한다. 백업이 불완전하면 중단한다.
3. 각 변경 대상 Git 루트에서 python3 "배포본/scripts/snapshot.py" 실행. 현재 HEAD를 GitHub 복구 태그로 push하고 ls-remote SHA 확인에 실패하면 중단한다. 깨끗한 상태는 기존 커밋을 사용한다. 중앙 QA가 원본을 수정할 때도 이 절차를 먼저 수행한다.
4. 배포본에서 python3 00_SETUP/install.py check codex --project "TARGET" 실행. 충돌이나 잠금 없는 설치는 MIGRATION.md로 처리한다. 버전과 내용이 같으면 종료한다. 검증된 변경만 다음으로 적용한다.
```
python3 00_SETUP/install.py update codex --project "TARGET" --snapshot "방금 받은 복구 태그"
python3 00_SETUP/install.py verify codex --project "TARGET"
```
5. migrations의 해당 버전별 지침과 agents를 대조한다. 새 에이전트와 폴더를 추가하고 변경한 경로의 링크·Hook·템플릿을 수정한다. 삭제는 명시된 대상만 인수인계와 의존성 검사 후 처리한다. 공통 설치본을 바꿔 다른 프로젝트에 영향 주지 않는다.
6. 역할·스킬 발견·기존 기능·참조·Hook·자료 및 사용량 회귀 테스트 후 검토한 변경만 커밋·push하고 원격 브랜치 SHA를 재확인한다. 실패 시 별도 worktree에서 복구 태그로 변경 파일만 복원하고 추가 파일은 격리한다. 강제 push, 일괄 초기화 금지. 원격 검증 전 완료 표시 금지.


## 3.4 적용
기존 원격 복구 지점 확인 후 정상 update를 수행. migrations/3.4.0.md를 읽고 PRODUCT/DESIGN/SECURITY/검증 계획은 없는 파일에만 생성. PROJECT-QA는 TEST-QA 필요성 및 실제 호스트 발견·권한·Hook·예약 상태를 검증. 기존 사용자 상태와 Wiki 정책을 보존.

## 3.4.3 기기 이동
기존 기기와 새 기기의 데이터 이전은 [DEVICE_TRANSFER](DEVICE_TRANSFER.md)로 먼저 실시한다. 기존 잠금과 기록으로 복구되었는지 확인한 뒤에만 버전 변경을 별도로 승인·검증한다. 이전 기기의 데이터는 새 기기 검증 완료 전 삭제하지 않는다.
