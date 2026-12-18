# AAPF 설치·검증 기록

2026-12-11 KST · 패키지 1.0.0 · 원문 프레임워크 2.0.0  
macOS 27.2.1 arm64 · Orca 1.4.304 · Orca 관리 Codex 0.175.0 · Orca 관리 Claude Code 2.1.341 · Python 3.11

[README](1.0.0/README.md) · [전체 ZIP](AAPF-1.0.0.zip) · [릴리스 manifest](1.0.0/manifest.json) · [SHA-256 목록](1.0.0/CHECKSUMS.sha256)

## 첨부 원본과 보관본

원본 5개를 읽기 전용으로 대조했다. 아래 해시는 첨부 원본과 [보관본](1.0.0/assets/originals)의 공통 SHA-256이다.

| 파일 | 바이트 | SHA-256 |
|---|---:|---|
| `AAPF_v2_FULL.md` | 96,495 | `ddf50621acb986a7ba19853028026ac44626d2f186b0bc7274269e31b01be1e5` |
| `AAPF_v2_START_RESUME.md` | 9,060 | `620649c6a974f633440924a984e6e98720fff25e684a8960161eae56c459d0a1` |
| `AAPF_v2_REFERENCE_BUNDLE.json` | 241,913 | `ad4d95bab3e40af0a12cf37a5a49a4f705bef5e6237f8afc1de7a5bd87b85344` |
| `AAPF_v2_VERIFICATION.md` | 27,383 | `862c080c6a9d2eda4e9863359aedc98a6b8f5ee989d294a68576f2f66d171918` |
| `aapf_materialize.py` | 18,618 | `19819af0b37bd40e5b452b31a2ed00fe3679d9c1c81751c4466d572fca79d7fa` |

참조 묶음의 45개 항목을 검증했다. 원문을 대상으로 생성한 [55개 참조 파일](1.0.0/references/INDEX.md)을 검증했다. 0~20장 및 15-A을 포함하는 22개 장의 본문 86,112바이트, Hook 15개 하위절과 헤더 22,361바이트, A~M 13개 이벤트와 헤더 8,090바이트가 각 원문 구간으로 정확히 재조립됐다. 전체 2,583행 통합 문서의 앞뒤 안내도 보관했다. 누락 또는 바이트 불일치는 없었다. 비교의 출처는 이번에 받은 첨부 파일이다.

## 설치·발견·읽기 전용 호출

설치 경로는 표의 각 이름에 대해 Codex `~/.agents/skills/<이름>`과 Claude Code `~/.claude/skills/<이름>`이다. 16개 경로를 검증했고, 두 환경에서 같은 릴리스의 `skills/<이름>`을 가리킨다.

| 스킬 | 진입점 바이트 | Orca 목록 | Codex 사용자 범위 | Claude Code 명령 목록 | Codex 실제 호출 근거 |
|---|---:|---|---|---|---|
| `aapf-project-init` | 3,071 | 발견 | 발견·활성 | 발견 | `scripts/project.py --mode status` |
| `aapf-intent` | 1,817 | 발견 | 발견·활성 | 발견 | `INTENT.md` 확정 답변과 미결 항목 |
| `aapf-execute` | 1,870 | 발견 | 발견·활성 | 발견 | 17장 사용자 명령 처리 |
| `aapf-usage` | 1,884 | 발견 | 발견·활성 | 발견 | 9.6절 관측·추정·누적 보고 |
| `aapf-qa` | 1,722 | 발견 | 발견·활성 | 발견 | `REVIEW.md` 실제 다음 검토일 |
| `aapf-hooks` | 1,841 | 발견 | 발견·활성 | 발견 | 호환성 문서, 실제 지원 및 대체 경로 |
| `aapf-recover` | 1,684 | 발견 | 발견·활성 | 발견 | 10.3절 체크포인트 |
| `aapf-skill-management` | 1,694 | 발견 | 발견·활성 | 발견 | 7.4절 동일 조건의 스킬 미사용 기준선 |

Orca의 `skills installed`에서 `home` 범위를 확인했다. Codex App Server의 `skills/list`에서는 8개 스킬이 오류 없이 활성화된 사용자 범위로 반환됐다. Claude Code SDK 초기화에서는 8개 직접 호출 명령을 확인했다. 실제 Codex 호출은 임시 폴더의 한 읽기 전용 세션에 명시적 스킬 입력 8개를 전달해, 각 본문에 있는 서로 다른 항목을 발췌하는 방식으로 확인했다. 원문이나 프로젝트를 모델에 다시 읽히지 않았다. Claude Code에는 인증된 계정이 없어 모델 응답은 미검증이다. Orca의 화면에서 선택해 전송하는 동작은 별도로 실행하지 않았다. [Orca 스킬 목록](https://orca.dev/docs/cli/skills), [Orca 호출 선택기](https://orca.dev/docs/agents/native-chat), [Codex App Server](https://learn.chatgpt.com/docs/app-server), [Claude Code 스킬](https://code.claude.com/docs/en/skills).

## 19개 요구 검증

| 번호 | 판정 | 관측 |
|---:|---|---|
| 1–2 | 통과 | 원본 5개 보존 및 원본별 SHA-256 일치 |
| 3–5 | 통과 | 기본 원문, Hook 하위절과 A~M, 장별 바이트 재조립 |
| 6–7 | 통과 | 8개 공식 스킬 형식 검사, 진입점과 목차의 내부 링크 해소, 242개 릴리스 파일 검증 |
| 8–9 | 통과 | 공통 경로 16개 검증, Orca·Codex·Claude Code에서 각 8개 발견 |
| 10 | 부분 검증 | Codex 명시 호출 8개 통과, Claude는 명령 목록 확인, Claude 모델 응답과 Orca 화면 상호작용은 미검증 |
| 11–13 | 통과 | 임시 폴더의 신규·최초 읽기 대기·재개 분기, 독립 상태 2개, 읽기 기록과 READY 분리, 보관본 부재 상태의 재개 |
| 14 | 통과 | 기존 프로젝트의 Git HEAD와 파일·링크 1,161개 지문이 작업 전후 동일. 임시 폴더에서 기존 문서·대소문자 변형·설치 충돌 보호 확인 |
| 15 | 통과 | ZIP을 새 경로에 풀어 무결성 검사와 링크 없는 설치·검증 성공. Windows 및 원격 호스트는 실행 미검증 |
| 16 | 통과 | 임시 프로젝트에 `AGENTS.md`, `CLAUDE.md` 각 880바이트 생성. 기존 파일은 보존 |
| 17 | 통과 | 8~9장의 공급자별 사용량 및 추정 정책이 원문과 동일 |
| 18 | 통과 | 7·16장과 관련 QA 원문 보존. 운영 프로젝트의 정기 실행은 별도 검증 |
| 19 | 통과 | 15-A.1~15-A.15 및 A~M 원문 보존. 호스트 Hook 실행은 별도 검증 |

문서 도구 테스트는 Python 3.9 구문 호환성과 macOS Python 3.11 실제 실행을 확인했다. 기존 원문 분할 도구의 프로젝트 manifest 재개도 임시 경로에서 확인했다. 파일 경로나 스킬의 로컬 수정이 충돌하면 변경 내용을 보존하고 백업하며, 자동 교체를 중단한다.

재사용 ZIP의 SHA-256은 `28584bbc9ff788f15e0b2a9bb1cace25e879f680fef071e1a91c84b099aef953`이다. 프로젝트별 초기화, grill-me 인터뷰, QA/MAIN 생성, Hook 등록, 정기 실행 등록은 이번 작업에서 수행하지 않았다.
