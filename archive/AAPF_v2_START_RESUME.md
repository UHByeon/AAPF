# AAPF v2 최초 실행·재개 명령

## 파일의 역할

- `AAPF_v2_FULL.md`: 기본 프롬프트 0~20장과 Hook 15-A.1~15-A.15의 **전체 원문**, 최초 1회 로딩 규칙. 요약본이 아니다.
- `aapf_materialize.py`: 전체 문서를 원문 그대로 나누어 짧은 진입점·목차·상태·참조 파일을 만드는 문서 도구. Python 3.9 이상, 외부 패키지 불필요.
- `AAPF_v2_REFERENCE_BUNDLE.json`: 이미 생성·검증한 45개 문서·상태 파일의 상대 경로, 본문, SHA-256을 보존한 데이터 묶음. 에이전트가 통째로 읽을 문서가 아니며, 백업·이관에 사용한다. 최초 사용은 전체 원문과 분할 도구 두 파일이면 충분하다.
- `AAPF_v2_VERIFICATION.md`: 복원 범위, 항목 수, 원문 재조립·재실행 검증과 실행 환경의 한계.

원문 보관본과 운영 참조 파일은 모든 요구사항을 보존한다. 아래의 짧은 호출문은 그 파일로 들어가는 입구이며, 전체 내용의 대체 요약문이 아니다.

## 1. 새 프로젝트에서 처음 사용할 때 붙여 넣기

프로젝트 폴더를 선택한 뒤 전체 원문 파일과 분할 도구를 함께 제공한다. 첨부 파일을 읽을 수 없는 환경이면 프로젝트의 `.ops/aapf-bootstrap/`에 두 파일을 저장한다.

```text
첨부한 AAPF_v2_FULL.md와 aapf_materialize.py를 현재 프로젝트에 적용하라.

먼저 기존 AGENTS.md, CLAUDE.md, STATE.md, TASKS.md와 .ops/aapf/manifest.json을 확인하라.
이미 전체 원문을 읽은 기록이 있으면 긴 초기 프롬프트를 다시 읽지 말고 저장된 단계부터 재개하라.
기록이 없을 때만 전체 원문을 처음 한 번 읽고, 원문을 요약하거나 생략하지 않은 채 .ops/aapf/에 분할·보존하라.
분할 도구를 사용할 수 있으면 이를 사용하되, 파일 생성 완료와 실제 읽기 완료와 프로젝트 초기화 완료를 구분하라.

현재 채팅은 QA로 유지하고 원문 19장의 Phase 1~6 및 15-A.15의 Hook 추가 절차를 진행하라.
이미 합의되거나 완료된 사항은 재승인·재실행하지 말라.
grill-me 인터뷰의 합의 내용은 INTENT.md에 누적하고, 수행하면서 SPEC/PLAN/STATE/TASKS/DECISIONS/HANDOFF 및 각 운영 문서에 실제 결과를 기록하라.
MAIN은 지원되는 GUI 에이전트를 우선하며, 단일/멀티 에이전트 선택과 하위 작업 분리는 원문 기준에 따라 결정하라.
AGENTS.md와 CLAUDE.md는 기존 지침을 보존하면서 필요한 문서·스킬의 목차 수준으로 유지하라.

중단 시 원문 읽기 완료 여부, 현재 초기화 단계, 다음 행동, 승인 대기 사유를 저장하라.
다음 실행부터는 START.md, manifest.json, 현재 상태와 작업에 필요한 참조 절만 읽도록 구성하라.
작업 종료 시 공급자별 에이전트 사용량 표와 모델·추론 수준별 한도 추정치를 보고하되, 관측할 수 없는 수치는 만들지 말라.
실제로 설치·설정·생성·검증하지 않은 기능은 완료로 표시하지 말라.
```

## 2. 이후 새 채팅에서 사용할 짧은 명령

이후 채팅에는 전체 원문 파일을 다시 첨부하거나 본문을 다시 붙여 넣지 않는다. 프로젝트의 짧은 진입점과 아래 호출문을 사용한다. 파일을 매번 자동 첨부하면 모델 지시와 별개로 전체 본문이 컨텍스트에 포함될 수 있다.

```text
현재 프로젝트의 .ops/aapf/START.md와 manifest.json을 먼저 확인하고,
STATE.md 및 TASKS.md의 저장된 단계부터 이어서 진행하라.
전체 초기 프롬프트와 archive/FULL.md를 다시 읽지 말고,
INDEX.md에서 이번 작업에 필요한 원문 참조 절과 관련 Intent·스킬만 선택해서 읽어라.
초기화가 미완료여도 처음부터 다시 시작하지 말라.

이번 작업: [여기에 요청]
```

## 3. QA의 정기 검토를 요청할 때

```text
QA 역할로 현재 프로젝트의 START.md, manifest.json, STATE.md와 검토 기한을 확인하라.
원문 전체를 다시 읽지 말고 runtime/07.md, runtime/16.md 및 해당 Hook 참조 절과 실제 측정 기록을 사용하라.
스킬 성능·대체 후보, 단일/멀티 에이전트 구성, Hook 동작, 사용량 수집과 모델·추론별 추정 오차를 평가하라.
검토 결과와 근거를 REVIEW.md에 기록하고, 교체·삭제 후보는 비교 결과와 영향·복구 방법을 보고한 뒤 사용자의 검토를 받아라.
```

## 4. 문서 파일만 먼저 생성할 때

프로젝트 루트에서 실행한다. 다음은 두 파일을 `.ops/aapf-bootstrap/`에 둔 경우다. 파일 위치가 다르면 `--source`와 스크립트 경로만 바꾼다.

macOS / Linux:

```bash
python3 .ops/aapf-bootstrap/aapf_materialize.py --source .ops/aapf-bootstrap/AAPF_v2_FULL.md --output .ops/aapf --mode materialize
```

Windows PowerShell:

```powershell
py -3 .ops/aapf-bootstrap/aapf_materialize.py --source .ops/aapf-bootstrap/AAPF_v2_FULL.md --output .ops/aapf --mode materialize
```

Windows에서 `py`가 없고 `python`이 설치돼 있으면 `py -3` 대신 `python`을 사용한다. 도구를 실행할 Python이 없는 환경에서는 설치했다고 가정하지 말고, 전체 문서의 지침에 따라 문서 작업으로 구성한다.

이 명령은 문서를 생성하고 원문과의 일치를 검증한다. Codex 설정, 외부 스킬, Hook, 스케줄러, 에이전트는 이 도구가 활성화하지 않는다. 원문의 각 초기화 절차는 해당 실행 환경에서 별도로 수행·검증한다.

## 5. 읽기 완료와 상태 확인

에이전트가 전체 원문을 실제로 읽은 뒤에만 읽기 기록을 남긴다. 예시의 증거 문자열은 실제 세션·메시지·완료 기록으로 바꾼다. 파일이 생성됐다는 것만으로 실행하지 않는다.

```bash
python3 .ops/aapf-bootstrap/aapf_materialize.py --output .ops/aapf --mode mark-read --evidence "실제 원문 읽기 완료 기록의 참조"
```

이후에는 원문 경로를 넘기지 않아도 된다.

```bash
python3 .ops/aapf-bootstrap/aapf_materialize.py --output .ops/aapf --mode status
```

`status`와 기존 프로젝트의 `materialize`는 원문을 읽지 않고 manifest와 파일 존재 여부만 확인한다. `mark-read`도 메타데이터만 기록하며 `READY`를 자동 지정하지 않는다.

파일의 원문 일치 검사가 실제로 필요할 때만 다음 명령을 사용한다. 이 모드는 명시적 무결성 검사이므로 파일 내용을 다시 읽어 해시를 계산한다. 검증용 파일 읽기와 대화 컨텍스트에 전체 문서를 재적재하는 것은 별개다.

```bash
python3 .ops/aapf-bootstrap/aapf_materialize.py --output .ops/aapf --mode verify
```

## 6. 기존 스킬을 호출하는 경우

현재 ChatGPT에 저장된 `aapf-project-init`은 이전에 저장이 허용된 **문서·기획용 스킬**이다. 이번 전체 원문 복원으로 자동 실행 스킬이 새로 설치됐다고 간주하지 않는다. 문서·기획 작업을 시작할 때 해당 스킬을 선택하고 다음처럼 지시할 수 있다.

```text
@aapf-project-init
첨부한 AAPF_v2_FULL.md의 전체 내용을 생략 없이 보존하되,
현재 스킬의 문서·기획 범위에서 최초 1회 읽기와 참조 파일 구조를 구성하라.
이미 적용된 프로젝트이면 START.md와 manifest.json을 기준으로 관련 참조 절만 읽고 재개하라.
기능 활성화 여부는 문서 생성 여부와 분리해서 보고하라.
```

`@`, `$`, `/` 호출 방식은 호스트에 따라 다르며 이름만 입력해 다른 기기에 설치되지는 않는다. Claude Code에 같은 이름의 스킬을 실제 설치한 경우 `/aapf-project-init`, Codex에서 발견되는 경우 `$aapf-project-init` 또는 `/skills` 선택 방식을 사용한다. Orca에서는 연결된 에이전트의 실제 스킬 발견·호출 방식을 확인한다. 같은 명령이 모든 GUI에서 작동한다고 가정하지 않는다.

## 7. 복구와 사용 범위

- 기존 파일과 내용이 다르면 덮어쓰지 않고 충돌을 보고한다. 일부 생성 후 중단됐다면 동일 내용의 파일은 보존하면서 재개할 수 있다.
- `manifest.json`이 손상되면 원문 재초기화로 덮지 않고 복구한다. 읽기 완료·승인·프로젝트 상태를 새로 만들지 않는다.
- 도구는 한 번에 한 프로세스만 실행한다. 중단으로 `.document-writer.lock`이 남으면 실제 실행 중인 프로세스가 없는지 확인한 뒤 잠금 파일을 처리한다.
- 일반 로컬 프로젝트의 문서 작업을 위한 도구이며, 다른 프로세스가 경로를 악의적으로 교체하는 환경의 보안 경계로 사용하지 않는다.
- 검증은 Linux / Python 환경에서 수행했다. Windows·macOS의 실제 로컬 실행, 각 GUI의 스킬 호출, 네이티브 Hook 활성화는 이 문서 생성 테스트로 검증됐다고 주장하지 않는다.
