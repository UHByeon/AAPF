# AAPF 플랫폼 호환성

원문 프레임워크 2.0.0 · 패키지 1.0.0 · 공식 문서 확인일 2026-12-11

## 스킬의 탐색과 배포

Codex의 사용자 공통 디렉터리는 `~/.agents/skills`, 저장소의 디렉터리는 `.agents/skills`다. Claude Code는 사용자 공통으로 `~/.claude/skills`, 프로젝트에서 `.claude/skills`를 탐색한다. 두 런타임 모두 스킬 폴더 수준 링크를 문서화했다. Windows나 링크 제한 환경에서는 일반 폴더 복사를 사용한다. 현재 릴리스는 스킬 폴더 안에서 유효한 상대 참조를 갖는다. [Codex](https://learn.chatgpt.com/docs/build-skills), [Claude Code](https://code.claude.com/docs/en/skills), [Agent Skills 규격](https://agentskills.io/specification).

Orca 구조화 채팅은 `/` 선택기에서 현재 에이전트가 사용하는 호출 토큰을 삽입한다. Codex CLI는 `/skills` 또는 `$` 선택, Claude Code CLI는 `/스킬이름`을 사용한다. 기존 세션에 나타나지 않으면 새 세션에서 우선 확인한다. [Orca 채팅](https://orca.dev/docs/agents/native-chat), [Orca 탐색 경로](https://orca.dev/docs/cli/skills).

## 운영 정책 적용

- 원문 1장에 나오는 컨텍스트 설정값과 제품 예시는 보관본 그대로 유지된다. 지원 컨텍스트와 자동 압축 한도는 사용 중인 모델·런타임의 공식 자료와 실제 관측으로 확인한다. 설정 변경은 프로젝트의 승인 범위와 실제 동작을 근거로 기록한다. [Codex 구성 참조](https://learn.chatgpt.com/docs/config-reference), [Claude Code 설정](https://code.claude.com/docs/en/settings).
- 원문 15-A의 이벤트 A~M은 의미별 운영 절차다. 실제 이벤트 이름·입력 필드·출력·종료 코드·권한·실행 순서 및 중복 여부는 설치 버전에서 확인한다. Codex 문서의 모델 요청 Hook과 Claude Code의 Hook 목록은 각기 별도의 계약이다. 보이지 않는 이벤트는 수동 체크포인트나 공식 계측에서 대체 가능성을 확인하고 실제 방식과 미지원 근거를 기록한다. Orca와 제공자 Hook에 동일 작업이 걸린 경우 검증 대상에 포함한다. [Codex Hook](https://learn.chatgpt.com/docs/hooks), [Claude Code Hook](https://code.claude.com/docs/en/hooks), [Orca Hook](https://orca.dev/docs/agents/hooks-memory).
- grill-me의 현재 상류 진입점은 `grilling` 스킬을 호출하는 위임 형식으로 표시된다. 실제 설치된 버전의 의존성과 동작을 확인한다. 원문에 따른 사용자 선택과 외부 스킬 도입 조건, 기존 스킬의 출처 검증을 유지한다. [grill-me](https://www.skills.sh/mattpocock/skills/grill-me), [find-skills](https://www.skills.sh/vercel-labs/skills/find-skills), [AI-native SDLC playbook](https://claude.com/resources/articles/the-ai-native-sdlc-playbook).
- 사용량 확인은 프로젝트와 계정의 관측 가능한 범위를 따른다. API 환산값과 구독 한도 관측은 각각 출처·시점·정의가 필요하다. 동일 모델 안에서도 처리 구간과 캐시가 단가에 영향을 준다. [OpenAI API 단가](https://developers.openai.com/api/docs/pricing), [Claude API 단가](https://platform.claude.com/docs/en/about-claude/pricing), [Orca 사용량](https://orca.dev/docs/agents/usage-tracking).

## 구현 범위

프로젝트 문서 생성기와 첫 원문 읽기 체크포인트는 패키지에 포함된다. 실제 스케줄 등록, Hook Dispatcher·Adapter, GUI 역할 구성, 공급자별 수집기와 구독 추정 학습은 프로젝트별 기능이다. 해당 환경에서 공식 지원, 권한, 신뢰 설정과 테스트 결과를 확보한 뒤 프로젝트 상태에 반영한다. 일반 ChatGPT에서는 통합 프롬프트를 독립적으로 사용하고 지원되는 도구 범위에서 진행한다.
