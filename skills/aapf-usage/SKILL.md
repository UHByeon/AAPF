---
name: aapf-usage
description: AAPF v3 사용량 집계와 한도 추정 요청에 사용한다.
---

# 사용량 집계와 한도 추정
공급자·계정 별칭·모델·추론 수준·한도 기간별로 이벤트 ID를 부여하고 중복을 제거한다. 승인된 전달 통로로 지표만 중앙에 전송한다. 실패 시 로컬 보류한다. 각 MAIN은 중앙 추정 계수를 참조한다. 관측치와 추정치를 구분하고 표본·오차가 부족하면 추정 보류한다.

필요할 때만 references/ 아래에서 source-0.md source-8.md source- .md source-0.md source-9.md 참조.

## 3.1 우선 규칙
MAIN 아래에만 WORKER를 둔다. PROJECT-QA와 WIKI-AGENT는 독립 역할이다. 중앙 QA는 AAPF 원본만 개선한다. Wiki 제출은 WIKI-AGENT에 요청한다. 버전 변경 전 GitHub 백업과 원격 SHA 검증은 필수다. v2 참조 중 충돌하는 역할 정책은 위 규칙으로 대체한다. 실행 증거가 없는 기능은 미검증으로 기록한다.
