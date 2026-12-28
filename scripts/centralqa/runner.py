"""Deterministic CENTRAL-QA cadence, durable reports, and bounded retries."""

from contextlib import contextmanager
from datetime import datetime, time, timedelta, timezone
import json
import os
from pathlib import Path
import signal
import tempfile
from zoneinfo import ZoneInfo

from . import metrics, sources
from .paths import validate_layout


KST = ZoneInfo("Asia/Seoul")
JOBS = ("six-hour", "research", "daily", "weekly", "monthly")
HOURS = {"six-hour": (0, 6, 12, 18), "research": (3,), "daily": (6,),
         "weekly": (9,), "monthly": (9,)}
RETENTION = timedelta(days=62)
RETRY_MINUTES = (5, 30)
JOB_TIMEOUT = 110
REVIEW_FIELDS = {
    "source_id", "url", "revision", "summary", "aapf_difference", "applicability",
    "expected_benefit", "usage_cost_impact", "security_risk", "compatibility",
    "priority", "decision", "rationale",
}


def read_json(path, default=None):
    try:
        with path.open(encoding="utf-8") as stream:
            return json.load(stream)
    except FileNotFoundError:
        if default is None:
            raise
        return default


def write_json(path, value):
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent,
                                         prefix=".aapf-", delete=False) as stream:
            temporary = Path(stream.name)
            json.dump(value, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


@contextmanager
def state_lock(state):
    with (state / "runner.lock").open("a+b") as stream:
        if os.name == "nt":
            import msvcrt
            stream.seek(0)
            try:
                msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                yield False
                return
        else:
            import fcntl
            try:
                fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                yield False
                return
        yield True


@contextmanager
def deadline(seconds):
    if not hasattr(signal, "SIGALRM"):
        yield
        return

    def expired(_signal, _frame):
        raise TimeoutError("job deadline reached")

    previous = signal.signal(signal.SIGALRM, expired)
    signal.setitimer(signal.ITIMER_REAL, seconds)
    try:
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)


def initialize(state, config_path, drop, root):
    state, config_path, drop = validate_layout(state, config_path, drop, root)
    if config_path.exists():
        raise FileExistsError("local configuration already exists")
    config = {
        "timezone": "Asia/Seoul", "drop_dir": str(drop), "projects": {},
        "aapf_version": (root / "VERSION").read_text(encoding="utf-8").strip(),
        "sources": read_json(root / "templates/central-qa-sources.json")["sources"],
        "release_policy": "review-required", "recovery_verified_at": None,
    }
    for directory in (state, drop, config_path.parent):
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(config_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as stream:
        json.dump(config, stream, ensure_ascii=False, indent=2)
        stream.write("\n")
    return {"configured": True, "registered_projects": 0}


def slots(job, start, end):
    day = start.astimezone(KST).date()
    last = end.astimezone(KST).date()
    while day <= last:
        if ((job != "weekly" or day.weekday() == 6)
                and (job != "monthly" or day.day == 1)):
            for hour in HOURS[job]:
                due = datetime.combine(day, time(hour), KST)
                if start <= due <= end:
                    yield due
        day += timedelta(days=1)


def next_slots(now):
    return {job: next(slots(job, now + timedelta(microseconds=1),
                            now + timedelta(days=62))).isoformat() for job in JOBS}


def history_sources(state, now, days):
    since = now - timedelta(days=days)
    references = {(item["url"], item["revision"]): item
                  for item in sources.recent_leads(state, since)}
    for path in (state / "reports").glob("*.json"):
        if not path.name.startswith(("six-hour-", "research-")):
            continue
        report = read_json(path)
        if datetime.fromisoformat(report["finished_at"]) < since:
            continue
        for record in report.get("data", {}).get("research", {}).get("items", []):
            references[(record.get("url"), record.get("revision"))] = record
    reviewed = read_json(state / "reviews.json", {})
    return [dict(record, review=reviewed.get(record["revision"]))
            for record in references.values()]


def record_review(state, review):
    if (not isinstance(review, dict) or review.keys() != REVIEW_FIELDS
            or any(not isinstance(value, str) or not value.strip() or len(value) > 4000
                   for value in review.values())
            or review["priority"] not in {"low", "normal", "high", "critical"}
            or review["decision"] not in {"propose", "defer", "reject", "applied"}):
        raise ValueError("invalid source review schema")
    with state_lock(state) as acquired:
        if not acquired:
            return {"status": "busy"}
        match = any(
            all(item[field] == review[field] for field in ("source_id", "url", "revision"))
            for item in history_sources(state, datetime.now(KST), 62)
        )
        if not match:
            raise ValueError("source and revision must come from a local collection report")
        path = state / "reviews.json"
        reviews = read_json(path, {})
        reviews[review["revision"]] = dict(review, reviewed_at=datetime.now(KST).isoformat())
        write_json(path, reviews)
        if review["priority"] == "critical":
            alert(state, "source:" + review["revision"], "중요 자료 확인", {
                "source_id": review["source_id"], "url": review["url"],
            })
    return {"status": "reviewed", "source_id": review["source_id"], "decision": review["decision"]}


def findings(data):
    result = []
    unreviewed = sum(candidate["review"] is None for candidate in data["research_candidates"])
    if unreviewed:
        result.append({
            "priority": "review", "evidence": unreviewed,
            "proposal": "공식 원문과 신규 연구에서 AAPF 차이 및 적용 비용을 검토한다.",
            "verification": "현재 방식과 동일 과업 비교 및 독립 PROJECT-QA 확인",
            "decision": "review-required",
        })
    quality = data.get("usage", {}).get("quality_observations", [])
    if not quality:
        quality = data.get("quality_observations", [])
    unresolved = sum(row["count"] for row in quality if row["status"] != "PASS")
    if unresolved:
        result.append({"priority": "quality-review", "evidence": unresolved,
                       "proposal": "실패·차단 관측을 PROJECT-QA에 검토 요청",
                       "verification": "프로젝트 로컬 증거 및 회귀 검증",
                       "decision": "notice-only"})
    if data.get("project_updates"):
        result.append({
            "priority": "project-review", "evidence": len(data["project_updates"]),
            "proposal": "등록별 적용 버전을 PROJECT-QA가 검증한다.",
            "verification": "프로젝트 복구 태그 및 설치 파일 해시 검증",
            "decision": "notice-only",
        })
    return result


def execute(job, config, state, now, slot):
    if job in ("six-hour", "research"):
        data = {"research": sources.collect(config, state, job, now)}
        if job == "six-hour":
            data["ingestion"] = metrics.collect(config, state)
        errors = [source for source in data["research"]["sources"]
                  if source["status"] == "error"]
        return data, bool(errors)

    ingestion = metrics.collect(config, state)
    cutoff = datetime.combine(slot.date(), time.min, KST)
    if job == "monthly":
        cutoff = cutoff.replace(day=1)
        days = (cutoff - timedelta(days=1)).day
    else:
        days = {"daily": 1, "weekly": 7}[job]
    analysis = metrics.analyze(state, cutoff, days)
    versions = {record["project"]: record for record in metrics.analyze(
        state, now, 1
    ).get("versions", [])}
    data = {
        "ingestion": ingestion,
        "usage": analysis,
        "aapf_version": config["aapf_version"],
        "project_versions": {project: versions.get(project) for project, item in config["projects"].items()
                             if item.get("enabled")},
        "research_candidates": history_sources(state, now, days),
        "recovery_last_verified": config.get("recovery_verified_at"),
        "release_policy": config.get("release_policy", "review-required"),
    }
    installed_version = tuple(map(int, config["aapf_version"].split(".")))
    data["project_updates"] = [
        project for project, record in data["project_versions"].items()
        if record is not None and tuple(map(int, record["version"].split("."))) < installed_version
    ]
    data["proposals"] = findings(data)
    return data, False


def record(state, queue, job, slot, key, config, now, attempt):
    started = datetime.now(KST)
    record = {"job": job, "slot": slot.isoformat(), "attempt": attempt,
              "started_at": started.isoformat(), "status": "running"}
    if key:
        queue["runs"][key] = record
        write_json(state / "schedule.json", queue)
    try:
        with deadline(JOB_TIMEOUT):
            data, retry = execute(job, config, state, now, slot)
        record.update(data=data, status="partial" if retry else "success")
    except Exception as exc:
        record.update(status="failed", error=type(exc).__name__)
    finished = datetime.now(KST)
    record["finished_at"] = finished.isoformat()
    if key:
        if record["status"] != "success" and attempt <= len(RETRY_MINUTES):
            record["retry_at"] = (finished + timedelta(minutes=RETRY_MINUTES[attempt - 1])).isoformat()
        queue["runs"][key] = {name: value for name, value in record.items() if name != "data"}
    report_name = f"{job}-{slot.strftime('%Y%m%dT%H%M%S%f')}-{attempt}.json"
    write_json(state / "reports" / report_name, record)
    brief = {name: value for name, value in record.items() if name != "data"}
    with (state / "runs.jsonl").open("a", encoding="utf-8") as log:
        log.write(json.dumps(brief, ensure_ascii=False) + "\n")
    if key:
        write_json(state / "schedule.json", queue)
    if key and record["status"] != "success" and attempt > len(RETRY_MINUTES):
        alert(state, f"schedule:{key}", "자동화 반복 실패", {"job": job, "slot": record["slot"]})
    for project in record.get("data", {}).get("project_updates", []):
        alert(state, f"version:{project}:{config['aapf_version']}", "프로젝트 업데이트 검토", {
            "project": project, "version": config["aapf_version"],
        })
    return dict(brief, report=report_name)


def alert(state, key, reason, details):
    path = state / "alerts.json"
    alerts = read_json(path, {})
    if key not in alerts:
        alerts[key] = {"reason": reason, "details": details, "created_at": datetime.now(KST).isoformat()}
        write_json(path, alerts)


def tick(state, config, queue, now):
    start = max(datetime.fromisoformat(queue["started_at"]), now - RETENTION)
    queue["runs"] = {key: row for key, row in queue["runs"].items()
                     if datetime.fromisoformat(row["slot"]) >= start}
    candidates = []
    for job in JOBS:
        for slot in slots(job, start, now):
            key = f"{job}:{slot.isoformat()}"
            last = queue["runs"].get(key)
            if last is None:
                candidates.append((slot, job, key, 1))
            elif last["status"] == "running" and last["attempt"] > len(RETRY_MINUTES):
                last.update(status="failed", error="interrupted", finished_at=now.isoformat())
                write_json(state / "schedule.json", queue)
                alert(state, f"schedule:{key}", "자동화 반복 중단", {"job": job, "slot": last["slot"]})
            elif last["status"] == "running" or (
                "retry_at" in last and datetime.fromisoformat(last["retry_at"]) <= now
            ):
                candidates.append((slot, job, key, last["attempt"] + 1))
    # Process a small batch so later host wakes can catch up without monopolizing the host.
    chosen = sorted(candidates)[:4]
    runs = [record(state, queue, job, slot, key, config, now, attempt)
            for slot, job, key, attempt in chosen]
    return {"runs": runs, "remaining_due": len(candidates) - len(chosen),
            "next_slots": next_slots(now)}


def dispatch(state, config, command, job=None, now=None):
    now = (now or datetime.now(timezone.utc)).astimezone(KST)
    if config.get("timezone") != "Asia/Seoul":
        raise ValueError("expected Asia/Seoul configuration")
    with state_lock(state) as acquired:
        if not acquired:
            return {"status": "busy"}
        (state / "reports").mkdir(exist_ok=True)
        path = state / "schedule.json"
        queue = read_json(path, {"started_at": now.isoformat(), "runs": {}})
        if command == "status":
            return {"started_at": queue["started_at"], "runs": queue["runs"],
                    "next_slots": next_slots(now)}
        if not path.exists():
            write_json(path, queue)
        if command == "tick":
            return tick(state, config, queue, now)
        return record(state, queue, job, now, None, config, now, 1)
