# CENTRAL-QA 운영

관리 프로젝트의 독립 CENTRAL-QA 한 개를 사용한다. WORKER는 MAIN 하위에만 두고 프로젝트 적용은 해당 PROJECT-QA, Wiki 인수인계는 관리 프로젝트의 WIKI-AGENT를 거친다.

## 관리 프로젝트 설정

Git 저장소와 AAPF 프로젝트 외부에 전용 경로를 사용한다. 초기화는 경로를 검사한 뒤 파일을 생성한다. 상태 디렉터리에는 실행·수집·보고 파일만 둔다. macOS 예약 프로세스에는 설정 파일과 등록된 프로젝트의 UUID 이름 내보내기에 읽기 권한을 부여한다.

```sh
python3 scripts/central_qa.py --state "$STATE" --config "$CONFIG" init --drop "$DROP"
python3 scripts/centralqa/host.py --state "$STATE" --config "$CONFIG" install
python3 scripts/centralqa/host.py --state "$STATE" --config "$CONFIG" inspect
python3 scripts/centralqa/host.py --state "$STATE" --config "$CONFIG" run six-hour
```

`STATE`, `CONFIG`, `DROP`은 실제 절대 경로를 지정한다. 초기 설정은 기존 등록과 데이터를 교체하지 않는다. macOS 설치는 LaunchAgent와 샌드박스를 함께 사용한다. 호스트 실행기가 지원하지 않는 환경에서는 공통 실행기의 `tick`을 운영체제 스케줄러에 연결하고 동등한 접근 제한을 별도로 검증한다. Orca 프로젝트 예약은 새 에이전트 실행에 맞춰진 기능이므로 기존 CENTRAL-QA 채팅과 별도로 실행되는 이 수집 작업에는 LaunchAgent를 쓴다.

## 시간과 기록

| 작업 | Asia/Seoul |
|---|---|
| 릴리스·공식 변경 확인, 내보내기 수집 | 00:00, 06:00, 12:00, 18:00 |
| 원논문·오픈소스 동향 | 매일 03:00 |
| 전일 사용량과 프로젝트 버전 | 매일 06:00 |
| 종합 QA와 개선 후보 | 일요일 09:00 |
| 월간 추세와 구조·복구 검토 자료 | 매월 1일 09:00 |

실행기는 하나의 잠금과 예약 슬롯별 기록을 사용한다. 누락된 슬롯은 최근 62일에서 다음 기동에 확인하며 한 기동당 최대 네 건을 처리한다. 부분 실패나 일시 실패는 5분과 30분 뒤 재시도한다. 상태에는 `runs.jsonl`, `reports/`, `alerts.json`이 생성된다. macOS 호스트는 중요 항목의 범주만 로컬 알림 센터에 보내고 성공한 중복 방지 키를 `notifications.json`에 남긴다. 자동 수집은 LLM을 실행하지 않는다. 후보 차이, 비용 및 적용 결정을 확정하기 전에 CENTRAL-QA가 공식 원문을 검토한다.

원문 검토 결과는 `record-review`에 로컬 JSON을 넘겨 저장한다. 수집 결과의 `source_id`, `url`, `revision`과 함께 `summary`, `aapf_difference`, `applicability`, `expected_benefit`, `usage_cost_impact`, `security_risk`, `compatibility`, `priority`, `decision`, `rationale`을 기록한다. 우선순위는 `low`, `normal`, `high`, `critical` 중 하나이며 결정은 `propose`, `defer`, `reject`, `applied` 중 하나다.

## 프로젝트 연계와 승인

- 각 PROJECT-QA는 승인된 별칭을 등록하고, 프로젝트 쪽 완료 이벤트에서 필요한 필드만 추려 표준 이벤트를 생성한다. 중앙 실행기는 승인 등록에 있는 inbox 파일만 읽어 수치와 버전을 집계한다. 기존 Hook 설치 경로와 승인은 프로젝트가 관리한다.
- 프로젝트별 실제 적용 상태와 샘플의 출처를 기록한다. 계정·모델·추론 수준·관측 기간이 다른 한도 표본을 섞지 않는다. 실제 한도 관측과 표본이 부족하면 보고서에 추정 보류를 표시한다.
- 월간·주간 분석은 검증 후보를 만든다. 적용 후보는 문제·원인·영향, 백업·원격 검증, 개발 브랜치, 격리 검증·회귀와 전후 비교, 독립 PROJECT-QA, 버전·마이그레이션, 승인 범위, 배포, 후속 효과 검토 순서로 처리한다.
- 자동 수집기는 자료 및 통계를 출력한다. 자동 머지·푸시는 별도로 검증된 사용자 승인 정책에 등록한다. 권한, 보안 정책, 비용, 외부 연결, 역할 대규모 변경, 삭제·비호환 데이터 변경, 사용자 설정, 메이저 업데이트는 검토 대상으로 둔다.
- 배포 알림에는 버전, 기능·역할·폴더·의존성 변경, 영향, 복구 태그와 PROJECT-QA 업데이트 명령을 포함한다. 각 프로젝트 PROJECT-QA가 자체 백업 및 적용 여부를 판단한다. Wiki로 보낼 가치는 관리 프로젝트의 WIKI-AGENT에 넘긴다.

### 내보내기 형식

로컬 설정의 `projects`에 별칭과 `{"enabled": true}`를 추가하고 해당 inbox 폴더를 만든다. PROJECT-QA가 승인한 완료 이벤트에 다음 명령을 연결한다. `event.json`은 기존 Hook에서 관측한 정형 필드로만 구성한다.

```sh
python3 scripts/central_qa.py --state "$STATE" --config "$CONFIG" export-event "$PROJECT_ALIAS" < event.json
```

공통 필드는 `schema_version` 1, UUIDv4 `event_id`, `kind`다. `version`은 `recorded_at`, `version`, `status`를 사용한다. `usage`는 UTC `started_at`·`ended_at`, `provider`, 개인 식별과 무관한 `account` 별칭, `plan`, `model`, `effort`, `role`, `scope`, `tokens`를 사용한다. 카운터 이름은 `input`, `cache_read`, `cache_write`, `output`, `reasoning`이다. 공유 카운터는 `shared_id`를 재사용한다. `task_type`, `difficulty`, `outcome`, `qa`, `tool_calls`, `retries`, `rework`는 실제 관측값이 있을 때 추가한다. 한도는 같은 초기화 구간의 전후 관측값을 기준점 단위로 기록한다. 검증 규칙은 `scripts/centralqa/metrics.py`의 스키마를 따른다.

### 작업별 주간 한도 비교

프로젝트는 기존 Hook에서 관측한 수치만 전달한다. 중앙은 같은 공급자·계정 별칭·요금제·모델·추론 수준의 이전 90일 기록에서 최근 작업보다 먼저 끝난 관측을 비교한다. 유효한 표본 3건부터 토큰/%p의 중앙값으로 예상치를 표시한다. 계정 주간 사용률, 이번 구간의 계정 변화, 예상값과 차이는 따로 표시한다. 표시상 변화가 0인 구간은 화면에 남기고 비율 학습에서 제외한다. 리셋이나 감지된 동시 사용이 있는 구간은 작업에 귀속하지 않는다.

이상치 판정은 유효한 이전 표본 5건부터 적용한다. 관측 변화가 예상치의 2배를 넘고 차이가 1%p 및 기준 표본 산포를 넘어야 표시한다. 일간·주간 보고는 `weekly_comparisons` 및 `weekly_high_anomalies`를 포함한다. `usage-report PROJECT_ALIAS EVENT_ID`는 이미 승인된 수집함의 턴을 정기 수집 전에 읽어 로컬 표로 출력할 수 있다.
