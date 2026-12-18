---
name: aapf-hooks
description: AAPF v3 Hook 설계와 검증 요청에 사용한다.
---

# Hook 설계와 검증
지원 이벤트, 기존 설정, 권한, 중복과 재진입 방지, 실패 복구를 확인한다. 필요한 hook-NN 참조 절만 읽는다. 등록과 실제 이벤트 테스트를 구분한다.

필요할 때만 references/ 아래에서 source-1.md source-5.md 참조.

## 3.1 우선 규칙
MAIN 아래에만 WORKER를 둔다. PROJECT-QA와 WIKI-AGENT는 독립 역할이다. 중앙 QA는 AAPF 원본만 개선한다. Wiki 제출은 WIKI-AGENT에 요청한다. 버전 변경 전 GitHub 백업과 원격 SHA 검증은 필수다. v2 참조 중 충돌하는 역할 정책은 위 규칙으로 대체한다. 실행 증거가 없는 기능은 미검증으로 기록한다.
