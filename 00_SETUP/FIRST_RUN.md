# 최초 한 번만 실행 · AAPF v3
새 기기의 Orca에서 압축을 풀거나 복제한 저장소를 열고 아래 문장을 입력한다.

> 00_SETUP/FIRST_RUN.md를 읽고 현재 에이전트용 AAPF 사용자 공통 스킬을 설치·검증해. 기존 사용자 설정은 보존해.

## 설치 에이전트용 절차
1. 이 문서의 상위 폴더 00_SETUP의 부모를 기준으로 작업한다. 운영 프로젝트 초기화, QA 삭제, Wiki 수정, 원문 전체 로딩은 하지 않는다.
2. 현재 공급자와 실제 스킬 탐색 위치를 확인한다. Codex는 ~/.agents/skills, Claude Code는 ~/.claude/skills를 기본 후보로 쓴다. 다르면 --dest "실제 스킬 디렉터리"를 추가한다. 사용자 홈 이외의 경로는 자동 추정하지 않는다. 다른 탐색 경로에 동명 스킬이 있으면 중복을 먼저 보고한다.
3. Python 3.9 이상으로 아래 명령을 순서대로 실행한다. Windows는 python3 대신 py -3, Claude Code는 codex 대신 claude를 쓴다. Python이 없으면 설치 필요 사항을 안내하고 멈춘다. 저장소를 신뢰할 수 있는지 확인하고 해시 오류 시 manifest를 다시 생성하지 않는다.

    python3 00_SETUP/install.py check codex
    python3 00_SETUP/install.py install codex
    python3 00_SETUP/install.py verify codex

4. 동일본은 건너뛴다. 충돌 시 기존 폴더를 보존하고 차이를 보고한다. 성공 결과는 설치 파일 검증이다. 새 세션의 스킬 목록에서 10개 이름을 확인하고 aapf-knowledge에 “접속이나 쓰기 없이 Contributor 권한만 설명해”라고 명시적으로 호출해 실제 발견과 응답을 별도 기록한다. 확인 불가 시 미검증이라고 보고한다.
5. 설치 후 이 문서는 다시 참조하지 않는다. 각 업무 프로젝트에서 aapf-project-init을 명시적으로 호출한다. 중앙 전용 프로젝트는 aapf-central을 호출한다. 기존 Wiki 연결이 없으면 미연결 상태로 진행한다. 이 저장소 자체를 업무 프로젝트로 초기화하지 않는다.

새 기기에는 저장소 전체만 복사한다. 이전 기기에서 설정한 권한, 경로, 계정, 세션과 실행 이력은 복사하지 않는다.
