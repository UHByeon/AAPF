# AAPF 공통 스킬

패키지 **1.0.0** · 원문 프레임워크 **2.0.0**

8개의 Agent Skills를 프로젝트 사이에서 재사용한다. 설치 명령은 사용자 스킬 경로에만 파일 또는 링크를 추가한다. 프로젝트 상태와 외부 기능의 준비는 해당 프로젝트에서 `aapf-project-init`을 실행할 때 진행한다.

## 패키지 구조

| 경로 | 내용 |
|---|---|
| [assets/originals](assets/originals) | 전달된 5개 원본의 바이트 그대로 보관본 |
| [references/INDEX.md](references/INDEX.md) | 장, Hook 하위절, A~M 이벤트별 참조 목차 |
| [references/SOURCE_MAP.json](references/SOURCE_MAP.json) | 재조립 순서, 위치 및 해시 |
| [references/COMPATIBILITY.md](references/COMPATIBILITY.md) | 원문과 별도로 관리하는 실제 적용 조건 |
| [skills](skills) | 복사 또는 디렉터리 링크로 설치하는 8개 스킬 |
| [scripts](scripts) · [templates](templates) | 설치·검증·프로젝트 문서 생성과 공통 양식 |
| `manifest.json` · `CHECKSUMS.sha256` | 패키지 버전, 원본 및 배포 파일의 해시 |
| [CHANGELOG.md](CHANGELOG.md) | 릴리스 변경 이력 |

원문과 추출 참조는 바이트 그대로 유지한다. 적용 정책의 변경은 호환성 기록과 변경 이력에 남긴다. `skills/`에는 해당 스킬이 참조하는 파일만 배포한다. 초기화 스킬은 전체 프로젝트 참조를 생성할 수 있도록 모든 절과 필요한 원본 두 개를 갖는다. 다른 스킬은 원문 전체 파일을 포함하지 않는다. 양식, 목차와 참조는 패키지 빌드에서 비교한다.

## 설치와 발견

필요한 도구는 Python 3.9 이상과 로컬 파일을 읽을 수 있는 Agent Skills 지원 에이전트다. Python 도구는 표준 라이브러리만 쓴다. Git은 Git 기반 프로젝트와 롤백에만 필요하다. 외부 스킬 탐색·설치에 필요한 도구와 네트워크는 해당 프로젝트에서 확인한다.

ZIP을 풀고 `README.md`가 있는 폴더에서 실행한다. 둘 중 한 플랫폼에만 설치하려면 `both`를 `codex` 또는 `claude`로 바꾼다. 한 호스트의 파일을 다른 호스트로 옮긴 뒤에는 그곳에서 아래 절차를 실행한다.

```sh
python3 scripts/verify_sources.py
python3 scripts/install.py install --target both
python3 scripts/install.py verify --target both
```

Windows PowerShell에서는 `python3` 대신 `py -3` 또는 Python 3을 가리키는 `python`을 사용한다. 복사 설치가 기본값이다. macOS에서 릴리스 폴더를 유지하는 경우 `install` 명령에 `--style link`를 붙여 양쪽 런타임이 같은 패키지 폴더를 쓰게 할 수 있다. 링크 설치 후 패키지 폴더를 이동하면 링크도 다시 설치해야 한다. `--skill-root <경로>`는 사용자 지정 루트 또는 격리된 검증용 설치에 쓴다.

| 환경 | 사용자 공통 | 프로젝트 범위 | 직접 호출 |
|---|---|---|---|
| macOS Codex | `~/.agents/skills` | `.agents/skills` | `$aapf-project-init`, CLI의 `/skills` |
| Windows Codex | `%USERPROFILE%\.agents\skills` | `.agents\skills` | `$aapf-project-init`, CLI의 `/skills` |
| macOS Claude Code | `~/.claude/skills` | `.claude/skills` | `/aapf-project-init`, CLI의 `/skills` |
| Windows Claude Code | `%USERPROFILE%\.claude\skills` | `.claude\skills` | `/aapf-project-init`, CLI의 `/skills` |
| Orca 구조화 채팅 | 선택한 에이전트의 사용자 공통 경로 | 선택한 에이전트의 프로젝트 경로 | 입력란에서 `/` → 스킬 선택. Claude는 `/`, Codex는 `$`로 시작하는 토큰을 삽입 |
| 기타 Agent Skills | 해당 호스트의 문서에서 확인 | 해당 호스트의 문서에서 확인 | 완성된 스킬 폴더를 설치하고 호스트의 명시 호출 문법 사용 |

Claude Code의 사용자 설정 디렉터리를 재지정했다면 그 환경의 경로를 사용한다. WSL이나 SSH에서 에이전트를 실행하면 해당 실행 호스트의 홈을 기준으로 한다. Orca 사이드바 **Skills** 또는 `orca skills installed --json`에서 발견을 확인할 수 있다. 런타임에 새 파일이 보이지 않으면 Codex는 새 세션에서 확인하고 Claude Code는 `/reload-skills` 또는 새 세션에서 확인한다. [Codex 스킬 문서](https://learn.chatgpt.com/docs/build-skills), [Windows Codex](https://learn.chatgpt.com/docs/windows/windows-sandbox), [Claude Code 스킬 문서](https://code.claude.com/docs/en/skills), [Claude Code Windows 설치](https://code.claude.com/docs/en/setup), [Orca 스킬](https://orca.dev/docs/cli/skills), [Orca 채팅 선택기](https://orca.dev/docs/agents/native-chat).

## 첫 호출과 재개

다음 예시는 Codex 문법이다. Claude Code에서는 앞의 `$`를 `/`로 바꾼다.

```text
$aapf-project-init 이 폴더를 새 AAPF 프로젝트로 준비해. 공통 준비를 진행하고, 목적이 미확정이면 grill-me로 의도를 확인해.
$aapf-project-init 이 AAPF 프로젝트를 재개해. 저장된 초기화 상태와 활성 작업을 확인하고 다음 단계부터 이어가.
$aapf-qa 이번 주 AAPF 운영을 독립적으로 검토해. 근거와 미검증 항목, 필요한 조치와 다음 검토일을 기록해.
```

- 새 프로젝트는 `.ops/aapf/manifest.json`과 진입 문서, 운영 양식을 프로젝트 안에 만든다. 원문은 실제 최초 읽기를 완료한 후 증거와 함께 기록한다. 읽기 중 중단된 경우 마지막으로 확인된 행부터 이어 읽는다.
- 기존 AAPF 프로젝트는 저장된 읽기 기록과 초기화 상태를 사용한다. 기존 비 AAPF 프로젝트는 작업 폴더와 기존 `AGENTS.md`·`CLAUDE.md` 등을 먼저 확인하고, 충돌이 있으면 기존 지침과 병합 방식을 확인한다. 기존 파일은 보존한다.
- 재개는 `.ops/aapf/START.md`, `manifest.json`, `INDEX.md`, `STATE.md`, 활성 `TASKS.md`와 필요한 원문 절을 참조한다. 패키지 릴리스 버전 변경으로 프로젝트의 읽기 기록을 초기화하지 않는다. 원문이 실제 변경된 향후 릴리스는 변경된 절과 상태 스키마만 검토한다.
- 일반 ChatGPT에서는 [통합 원문](assets/originals/AAPF_v2_FULL.md)을 첨부하거나 붙여 넣고, [최초 실행·재개 호출문](assets/originals/AAPF_v2_START_RESUME.md)의 해당 명령을 사용한다. 실행 권한이나 영속 저장 기능이 없으면 그 단계의 수행 여부를 별도로 기록한다. [Agent Skills 규격](https://agentskills.io/specification).

## 업데이트·제거·복구

1. 새 버전 폴더에 ZIP을 풀고 `scripts/verify_sources.py`와 `scripts/release.py`를 실행한다. 검증된 배포 파일은 각 릴리스의 `CHECKSUMS.sha256`으로 식별한다.
2. 기존과 같은 구성이면 재설치에서도 그대로 사용한다. 내용이 다르거나 링크 대상이 다른 경우 설치기는 충돌 항목을 비교한 뒤 별도 백업 경로를 기록하고 중단한다. 자동으로 기존 파일을 교체하지 않는다.
3. 업데이트가 승인되면 기존 경로의 해당 AAPF 폴더 또는 링크만 스킬 탐색 루트 바깥의 백업으로 이동한 뒤 새 릴리스에서 설치한다. 직접 수정한 파일은 비교하고 필요에 따라 별도 보관한다. 각 플랫폼의 발견과 호출을 다시 검증한다.
4. 제거하려면 해당 8개 AAPF 폴더 또는 링크만 탐색 루트 바깥으로 옮긴다. 링크는 링크 자체를 옮긴다. 복구는 백업을 원래 위치로 되돌리거나 이전 ZIP을 설치해 확인한다. 프로젝트 상태 파일은 프로젝트의 독립된 데이터다.

후속 패키지를 편집할 때는 새 스테이징을 준비해 원본 스냅샷과 `references/`, `scripts/`, `templates/`, 각 `SKILL.md`를 검증한다. 원본에서 참조 재생성이 필요하면 `python3 scripts/verify_sources.py --build`, 배포 파일 생성은 `python3 scripts/release.py --build`를 실행한다. 패키지 버전과 원문 프레임워크 버전을 각각 기록한다.

## 운영에서 확인할 기능

스킬은 운영 절차를 제공한다. 프로젝트 Hook Dispatcher와 Adapter, 실제 QA/MAIN 생성, 정기 실행 등록, 모델 계측, 사용량 추정 학습 데이터는 프로젝트의 호스트 지원과 권한에 맞춰 확인한다. 설치 모드의 검증 결과는 파일·링크·해시 기준이며, 에이전트 선택기와 읽기 전용 호출 검증은 실행 호스트에서 별도로 확인한다. Windows, WSL, 원격 호스트와 일반 ChatGPT는 호스트별 검증이 필요하다. [호환성 기록](references/COMPATIBILITY.md).
