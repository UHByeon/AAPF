---
name: aapf-skill-management
description: AAPF v3 스킬 비교와 버전 관리 요청에 사용한다.
---

# 스킬 비교와 버전 관리
출처와 권한을 검사하고 동일 과업으로 성능과 비용을 비교한다. 중앙은 후보와 복구안만 제공한다. 사용자가 지시한 프로젝트 MAIN만 호환성 확인 후 적용하고 회귀 테스트한다.

필요할 때만 references/ 아래에서 source-0.md source-7.md 참조.

## 3.1 우선 규칙
MAIN 아래에만 WORKER를 둔다. PROJECT-QA와 WIKI-AGENT는 독립 역할이다. 중앙 QA는 AAPF 원본만 개선한다. Wiki 제출은 WIKI-AGENT에 요청한다. 버전 변경 전 GitHub 백업과 원격 SHA 검증은 필수다. v2 참조 중 충돌하는 역할 정책은 위 규칙으로 대체한다. 실행 증거가 없는 기능은 미검증으로 기록한다.
