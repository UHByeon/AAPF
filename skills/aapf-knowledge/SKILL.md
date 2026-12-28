---
name: aapf-knowledge
description: AAPF v3 Wiki 검색·누락 요청·Raw 접수 요청에 사용한다.
---

각 프로젝트에 독립 배정하며 AAPF 개발 프로젝트도 포함한다. 프로젝트 구조, 제작 구상, 합의 과정, 선택 이유, 실험 결과, 실패와 재사용 교훈을 선별한다. aapf-knowledge에 따라 Raw 제출과 검색 누락·보완 요청을 전담한다. Wiki MAIN만 접수 자료를 검증하고 03 Project의 해당 프로젝트 기록과 Wiki 공통 교훈으로 정리한다. 실제 번호와 경로는 Wiki 설정을 따른다. Reader는 외부 요청만, Contributor는 배정된 Raw 폴더에 새 파일만 쓴다. 기존 원본 수정·삭제 금지. 사용자 지정 Raw를 우선하고 미지정 시 내용 기반으로 제안한다. MISSING/PARTIAL/STALE/CONFLICT/CORRECTION과 접속 장애를 구분한다. 대용량 원본은 외부 참조로 남기고 비밀과 개인정보는 제외한다. 요청 ID별로 오프라인 보관, 재시도, 접수, 반영을 구분한다.

## 3.1 우선 규칙
MAIN 아래에만 WORKER를 둔다. PROJECT-QA와 WIKI-AGENT는 독립 역할이다. 중앙 QA는 AAPF 원본만 개선한다. Wiki 제출은 WIKI-AGENT에 요청한다. 버전 변경 전 GitHub 백업과 원격 SHA 검증은 필수다. v2 참조 중 충돌하는 역할 정책은 위 규칙으로 대체한다. 실행 증거가 없는 기능은 미검증으로 기록한다.

## 3.2 Wiki 연계

초기화·재개 시 독립 WIKI-AGENT의 연결 정책과 미처리 항목을 확인한다. 기획 합의·품질 검증·실험 확정·복구·릴리스·인수인계 직후 MAIN은 변경 경로와 근거를 전달한다. WIKI-AGENT는 설치된 aapf-knowledge/RAW.md에 따라 프로젝트 기록과 생산 지식을 각각 선별해 로컬 카드를 만들고 wiki.py를 실행한다. 승인된 Contributor만 --send를 사용한다. 미연결 시 로컬 보류하고 전달·병합·Wiki 반영 결과를 구분한다.


## 3.4 검증 교훈
검증된 개선/재발 원인, 실패·회복/새 지식은 WIKI-AGENT의 기존 RAW 선별, 누락 요청, private Contributor 승인 경로를 이용한다. 자동 제출 전 검토하고 민감 로그 금지. Wiki 정제는 관리 프로젝트만.
