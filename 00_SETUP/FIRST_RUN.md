# 신규 설치
Python 3.9 이상, Git과 공급자별 프로젝트 탐색 경로를 확인한다. 사용자 공통 및 기존 프로젝트에 동명 설치가 있으면 UPDATE.md로 분기한다. 저장소 루트에서 다음을 수행한다. Windows는 py -3, Claude Code는 claude를 사용한다. TARGET은 실제 대상 프로젝트의 절대 경로로 대체한다.
```
python3 00_SETUP/install.py check codex --project "TARGET"
python3 00_SETUP/install.py install codex --project "TARGET"
python3 00_SETUP/install.py verify codex --project "TARGET"
```
Codex .agents/skills 또는 Claude .claude/skills와 공급자별 잠금을 프로젝트에 생성한다. 설치된 12개 이름과 실제 호출을 새 세션에서 확인한다. 기존 사용자 공통 스킬과 동명이면 프로젝트 설치 파일의 경로를 명시해 호출한다.

현재 관리 프로젝트 자체에 설치하면 생성된 복사본은 배포 원본에서 제외하고 별도로 보존한다. 이 복사본을 이행할 때는 기존 잠금과 설치 파일을 백업·비교한 뒤, MIGRATION에 따라 검증된 변경과 일치하는 잠금만 적용한다. 일반 프로젝트에서는 새 PC 복구를 위해 잠금과 설치 파일을 민감정보 검사 후 프로젝트 Git에 포함한다. STARTER의 역할 검증으로 복귀한다.
