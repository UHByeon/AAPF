"""Transfer allowlisted numeric project metrics and analyze valid quota observations."""

import fcntl
import json
import os
import re
import stat
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median
from uuid import uuid4

SCHEMA_VERSION = 1
MIN_QUOTA_SAMPLES = 3
MAX_EVENT_BYTES = 16_384
MAX_COUNTER = 10**12
MAX_TASK_COUNTER = 10**6
ALIAS = re.compile(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*")
EVENT_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}")
ACCOUNT = re.compile(r"acct-[0-9a-f]{16}")
VERSION = re.compile(r"(?:0|[1-9]\d{0,3})\.(?:0|[1-9]\d{0,3})\.(?:0|[1-9]\d{0,3})")
TIMESTAMP = re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z")
MODELS = {
    "openai": re.compile(
        r"(?:gpt-\d{1,2}(?:\.\d{1,2})?(?:-(?:mini|nano|pro|codex|lite|astra|sol|terra|"
        r"luna|max|instant|thinking|chat|latest|preview)){0,4}|o[1-9](?:-(?:mini|pro|preview))?|"
        r"codex-mini-latest)(?:-\d{4}-\d{2}-\d{2})?"
    ),
    "anthropic": re.compile(
        r"claude-(?:(?:opus|sonnet|haiku)(?:-\d{1,2}){1,3}|"
        r"\d{1,2}(?:-\d{1,2})?-(?:opus|sonnet|haiku))(?:-\d{8}|-latest)?"
    ),
}
EFFORTS = {"none", "minimal", "low", "medium", "high", "xhigh", "max", "unknown"}
PLANS = {
    "free", "go", "plus", "pro", "prolite", "team", "business", "enterprise", "edu", "api",
    "claude-pro", "claude-max-5x", "claude-max-20x", "unknown",
}
ROLES = {"MAIN", "CENTRAL-QA", "PROJECT-QA", "WIKI-AGENT", "WORKER", "TEST-QA", "unknown"}
QUALITY_KINDS = {"normal", "negative", "boundary", "fault", "fuzz", "concurrency", "security", "recovery", "regression", "stress", "mutation", "end-to-end", "performance"}
QUALITY_STATUSES = {"PASS", "FAIL", "ERROR", "BLOCKED"}
SCOPES = {"provider", "agent"}
QUOTA_KINDS = {"short", "weekly", "model"}
TOKEN_FIELDS = ("input", "cache_read", "cache_write", "output", "reasoning")
VERSION_STATUSES = {"installed", "pending", "rolled_back"}
TASK_TYPES = {
    "coding", "review", "research", "documentation", "data_analysis",
    "operations", "testing", "planning", "other",
}
DIFFICULTIES = {"low", "medium", "high"}
OUTCOMES = {"success", "partial", "failed", "cancelled"}
QA_OUTCOMES = {"passed", "failed", "skipped"}
TASK_COUNTERS = ("tool_calls", "retries", "rework")
TASK_LABELS = {
    "task_type": TASK_TYPES, "difficulty": DIFFICULTIES, "outcome": OUTCOMES, "qa": QA_OUTCOMES,
}


class MetricsError(ValueError):
    """A metrics input failed validation without exposing its supplied content."""


def _object(value, required, optional=()):
    if not isinstance(value, dict) or not set(required) <= value.keys() <= set(required) | set(optional):
        raise MetricsError("Unexpected or missing metric fields")


def _matches(value, pattern, limit=64):
    return isinstance(value, str) and len(value) <= limit and pattern.fullmatch(value) is not None


def _alias(value):
    if not _matches(value, ALIAS, 32):
        raise MetricsError("Invalid approved project alias")
    return value


def _member(value, options):
    return isinstance(value, str) and value in options


def _timestamp(value):
    if not _matches(value, TIMESTAMP):
        raise MetricsError("Expected UTC timestamp in YYYY-MM-DDTHH:MM:SSZ format")
    try:
        return datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError:
        raise MetricsError("Invalid UTC timestamp") from None


def _json_bytes(data):
    return (json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=True) + "\n").encode()


def _load(data):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise MetricsError("Duplicate JSON keys")
        return result

    try:
        return json.loads(data, object_pairs_hook=unique)
    except (ValueError, UnicodeError, RecursionError):
        raise MetricsError("Invalid JSON metrics object") from None


def _validate(raw, project, received=False):
    common = {"schema_version", "event_id", "kind"}
    if received:
        common.add("project")
    if not isinstance(raw, dict) or type(raw.get("schema_version")) is not int:
        raise MetricsError("Missing metric schema version")
    if raw["schema_version"] != SCHEMA_VERSION or not _matches(raw.get("event_id"), EVENT_ID):
        raise MetricsError("Unsupported schema version or invalid event ID")
    if received and raw.get("project") != project:
        raise MetricsError("Project alias does not match its approved directory")

    if raw.get("kind") == "version":
        _object(raw, common | {"recorded_at", "version", "status"})
        _timestamp(raw["recorded_at"])
        if not _matches(raw["version"], VERSION) or not _member(raw["status"], VERSION_STATUSES):
            raise MetricsError("Invalid version registration")
        return dict(raw, project=project)

    if raw.get("kind") == "quality":
        _object(raw, common | {"recorded_at", "test_kind", "status"})
        _timestamp(raw["recorded_at"])
        if not _member(raw["test_kind"], QUALITY_KINDS) or not _member(raw["status"], QUALITY_STATUSES):
            raise MetricsError("Invalid quality observation")
        return dict(raw, project=project)

    if raw.get("kind") != "usage":
        raise MetricsError("Unsupported metric kind")
    _object(raw, common | {
        "started_at", "ended_at", "provider", "account", "plan", "model", "effort",
        "role", "scope", "tokens",
    }, {"shared_id", "quota", "weekly_snapshot", *TASK_LABELS, *TASK_COUNTERS})
    started_at, ended_at = _timestamp(raw["started_at"]), _timestamp(raw["ended_at"])
    if started_at >= ended_at:
        raise MetricsError("Usage must have a positive measurement interval")
    provider = raw["provider"]
    if not _member(provider, MODELS) or not _matches(raw["model"], MODELS[provider]):
        raise MetricsError("Unsupported provider or model identifier")
    if not _matches(raw["account"], ACCOUNT):
        raise MetricsError("Expected a non-identifying acct- alias with 16 lowercase hex digits")
    for key, choices in (("plan", PLANS), ("effort", EFFORTS), ("role", ROLES), ("scope", SCOPES)):
        if not _member(raw[key], choices):
            raise MetricsError("Unsupported plan, effort, role, or usage scope")
    if "shared_id" in raw and not _matches(raw["shared_id"], EVENT_ID):
        raise MetricsError("Invalid provider-shared measurement ID")
    for key, options in TASK_LABELS.items():
        if key in raw and not _member(raw[key], options):
            raise MetricsError("Unsupported task, difficulty, or outcome label")
    for key in TASK_COUNTERS:
        if key in raw and (type(raw[key]) is not int or not 0 <= raw[key] <= MAX_TASK_COUNTER):
            raise MetricsError("Task counters must be nonnegative bounded integers")

    tokens = raw["tokens"]
    _object(tokens, TOKEN_FIELDS)
    if any(type(n) is not int or not 0 <= n <= MAX_COUNTER for n in tokens.values()):
        raise MetricsError("Token counters must be nonnegative bounded integers")
    if tokens["reasoning"] > tokens["output"] or (
        provider == "openai" and tokens["cache_read"] + tokens["cache_write"] > tokens["input"]
    ):
        raise MetricsError("Token subcounters exceed their totals")

    if "weekly_snapshot" in raw:
        snapshot = raw["weekly_snapshot"]
        _object(snapshot, {"observed_at", "remaining_bp", "reset_at"})
        observed = _timestamp(snapshot["observed_at"])
        if (type(snapshot["remaining_bp"]) is not int or not 0 <= snapshot["remaining_bp"] <= 10_000
                or not started_at <= observed <= ended_at or _timestamp(snapshot["reset_at"]) <= observed):
            raise MetricsError("Invalid in-turn weekly account snapshot")

    quota = raw.get("quota", [])
    if not isinstance(quota, list) or len(quota) > len(QUOTA_KINDS):
        raise MetricsError("Invalid quota observation list")
    kinds = set()
    for pair in quota:
        _object(pair, {
            "kind", "start_remaining_bp", "end_remaining_bp", "start_reset_at",
            "end_reset_at", "overlapping_use",
        })
        kind = pair["kind"]
        if not _member(kind, QUOTA_KINDS) or kind in kinds:
            raise MetricsError("Unsupported or duplicate quota window kind")
        kinds.add(kind)
        if any(type(pair[k]) is not int or not 0 <= pair[k] <= 10_000
               for k in ("start_remaining_bp", "end_remaining_bp")):
            raise MetricsError("Quota remaining amounts must be integer basis points of 100%")
        _timestamp(pair["start_reset_at"])
        _timestamp(pair["end_reset_at"])
        if type(pair["overlapping_use"]) is not bool:
            raise MetricsError("Expected a boolean overlap observation")
    return dict(raw, project=project, quota=sorted(quota, key=lambda pair: pair["kind"]))


@contextmanager
def _directory(path):
    path = Path(path)
    if not path.is_absolute() or ".." in path.parts:
        raise MetricsError("Expected an absolute directory path without traversal")
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open(path.anchor, flags)
    try:
        for part in path.parts[1:]:
            child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        yield fd
    finally:
        os.close(fd)


def _read(directory, name, max_bytes=None):
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    with os.fdopen(fd, "rb") as file:
        attributes = os.fstat(file.fileno())
        if not stat.S_ISREG(attributes.st_mode) or attributes.st_nlink != 1:
            raise MetricsError("Expected a regular metrics file without links")
        if max_bytes is not None:
            if attributes.st_size > max_bytes:
                raise MetricsError("Metrics event exceeds size limit")
            data = file.read(max_bytes + 1)
            if len(data) > max_bytes:
                raise MetricsError("Metrics event exceeds size limit")
            return data
        return file.read()


def _write(directory, name, payload, replace=False):
    temp = f".metrics-{uuid4()}.tmp"
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                 0o600, dir_fd=directory)
    try:
        with os.fdopen(fd, "wb") as file:
            file.write(payload)
            file.flush()
            os.fsync(file.fileno())
        if replace:
            os.replace(temp, name, src_dir_fd=directory, dst_dir_fd=directory)
            return True
        try:
            os.link(temp, name, src_dir_fd=directory, dst_dir_fd=directory, follow_symlinks=False)
        except FileExistsError:
            return False
        return True
    finally:
        try:
            os.unlink(temp, dir_fd=directory)
        except FileNotFoundError:
            pass


def export_event(raw, project_alias, drop_dir):
    """Validate a stdin JSON object and publish it atomically in its enrolled inbox."""
    project = _alias(project_alias)
    if isinstance(raw, (str, bytes)):
        if len(raw.encode() if isinstance(raw, str) else raw) > MAX_EVENT_BYTES:
            raise MetricsError("Metrics event exceeds size limit")
        raw = _load(raw)
    event = _validate(raw, project)
    payload = _json_bytes(event)
    if len(payload) > MAX_EVENT_BYTES:
        raise MetricsError("Metrics event exceeds size limit")
    name = event["event_id"] + ".json"
    with _directory(Path(drop_dir) / project) as inbox:
        if _write(inbox, name, payload):
            return {"status": "published", "kind": event["kind"]}
        if _read(inbox, name, MAX_EVENT_BYTES) != payload:
            raise MetricsError("Event ID already exists with conflicting payload")
    return {"status": "duplicate", "kind": event["kind"]}


def _state(directory):
    try:
        state = _load(_read(directory, "metrics.json"))
    except FileNotFoundError:
        return {"schema_version": SCHEMA_VERSION, "events": {}, "conflicted_ids": []}
    _object(state, {"schema_version", "events", "conflicted_ids"})
    if state["schema_version"] != SCHEMA_VERSION or not isinstance(state["events"], dict):
        raise MetricsError("Invalid metrics state")
    ids = state["conflicted_ids"]
    if not isinstance(ids, list) or any(not _matches(i, EVENT_ID) for i in ids):
        raise MetricsError("Invalid metrics conflict state")
    for event_id, event in state["events"].items():
        if not isinstance(event, dict) or event.get("event_id") != event_id:
            raise MetricsError("Invalid stored metric ID")
        _validate(event, _alias(event.get("project")), received=True)
    return state


def _collect_inbox(directory, project, records, conflicts, summary):
    for name in sorted(os.listdir(directory)):
        if not name.endswith(".json"):
            continue
        event_id = name[:-5]
        if not _matches(event_id, EVENT_ID):
            summary["rejected"] += 1
            continue
        try:
            event = _validate(_load(_read(directory, name, MAX_EVENT_BYTES)), project, received=True)
            if event["event_id"] != event_id:
                raise MetricsError("Event filename must match event ID")
        except (MetricsError, OSError):
            summary["rejected"] += 1
            continue
        if event_id in conflicts:
            summary["duplicates"] += 1
        elif event_id not in records:
            records[event_id] = event
            summary["accepted"] += 1
        elif records[event_id] == event:
            summary["duplicates"] += 1
        else:
            del records[event_id]
            conflicts.add(event_id)
            summary["conflicts"] += 1


def collect(config, state):
    """Read enrolled project inboxes and maintain an idempotent private metrics state."""
    projects = config["projects"]
    if not isinstance(projects, dict):
        raise MetricsError("Expected an approved project mapping")
    for project, settings in projects.items():
        _alias(project)
        if not isinstance(settings, dict) or type(settings.get("enabled")) is not bool:
            raise MetricsError("Expected a boolean project enrollment")
    summary = dict.fromkeys(("accepted", "duplicates", "rejected", "conflicts", "missing_inboxes"), 0)
    with _directory(state) as state_dir:
        lock = os.open("metrics.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK,
                       0o600, dir_fd=state_dir)
        with os.fdopen(lock, "r+b") as handle:
            attributes = os.fstat(handle.fileno())
            if not stat.S_ISREG(attributes.st_mode) or attributes.st_nlink != 1:
                raise MetricsError("Expected a regular private metrics lock")
            fcntl.flock(handle, fcntl.LOCK_EX)
            current = _state(state_dir)
            records = current["events"]
            conflicts = set(current["conflicted_ids"])
            with _directory(config["drop_dir"]) as drop:
                for project, settings in sorted(projects.items()):
                    if not settings["enabled"]:
                        continue
                    try:
                        fd = os.open(project, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=drop)
                    except FileNotFoundError:
                        summary["missing_inboxes"] += 1
                        continue
                    except OSError:
                        summary["rejected"] += 1
                        continue
                    try:
                        _collect_inbox(fd, project, records, conflicts, summary)
                    finally:
                        os.close(fd)
            if summary["accepted"] or summary["conflicts"]:
                current["conflicted_ids"] = sorted(conflicts)
                _write(state_dir, "metrics.json", _json_bytes(current), replace=True)
    return summary


def _total_tokens(event):
    tokens = event["tokens"]
    total = tokens["input"] + tokens["output"]
    if event["provider"] == "anthropic":
        total += tokens["cache_read"] + tokens["cache_write"]
    return total


def _dedup(events):
    groups = defaultdict(list)
    usage = []
    for event in events:
        if event["kind"] != "usage":
            continue
        if "shared_id" not in event:
            usage.append(event)
            continue
        groups[(event["provider"], event["account"], event["shared_id"])].append(event)
    unresolved = []
    conflict_groups = 0
    for group in groups.values():
        providers = [event for event in group if event["scope"] == "provider"]
        candidates = providers or group
        keeper = min(candidates, key=lambda event: (event["role"] != "MAIN", event["event_id"]))
        fields = ("started_at", "ended_at", "plan", "model", "effort", "tokens")
        if any(any(event[field] != keeper[field] for field in fields) for event in candidates):
            conflict_groups += 1
            unresolved.extend(candidates)
            continue
        same_quotas = defaultdict(list)
        for event in candidates:
            for pair in event["quota"]:
                if pair not in same_quotas[pair["kind"]]:
                    same_quotas[pair["kind"]].append(pair)
        quota = [pairs[0] for pairs in same_quotas.values() if len(pairs) == 1]
        usage.append(dict(keeper, quota=quota))
    return usage, unresolved, conflict_groups


def _overlaps(events):
    intervals = defaultdict(list)
    for event in events:
        intervals[(event["provider"], event["account"])].append(event)
    result = set()
    for group in intervals.values():
        group.sort(key=lambda event: event["started_at"])
        furthest_end = ""
        for index, event in enumerate(group):
            if event["started_at"] < furthest_end or (
                index + 1 < len(group) and group[index + 1]["started_at"] < event["ended_at"]
            ):
                result.add(event["event_id"])
            furthest_end = max(furthest_end, event["ended_at"])
    return result


def _summarize_usage(events):
    rows = {}
    daily = {}
    for event in events:
        key = tuple(event[field] for field in ("project", "provider", "model", "effort"))
        for target, group in ((rows, key), (daily, key + (event["ended_at"][:10],))):
            stats = target.setdefault(group, dict.fromkeys((*TOKEN_FIELDS, "events", "total_tokens"), 0))
            for field in TOKEN_FIELDS:
                stats[field] += event["tokens"][field]
            stats["events"] += 1
            stats["total_tokens"] += _total_tokens(event)
    fields = ("project", "provider", "model", "effort")
    return (
        [dict(zip(fields, key), **value) for key, value in sorted(rows.items())],
        [dict(zip(fields + ("date_utc",), key), **value) for key, value in sorted(daily.items())],
    )


def _rate(count, samples):
    return {"count": count, "samples": samples, "rate": round(count / samples, 4) if samples else None}


def _task_stats(events):
    seconds = [
        int((_timestamp(event["ended_at"]) - _timestamp(event["started_at"])).total_seconds())
        for event in events
    ]
    outcomes = Counter(event["outcome"] for event in events if "outcome" in event)
    checks = Counter(event["qa"] for event in events if "qa" in event)
    rework = [event["rework"] for event in events if "rework" in event]
    counts = {}
    for key in TASK_COUNTERS:
        samples = [event[key] for event in events if key in event]
        counts[key] = {"total": sum(samples) if samples else None, "samples": len(samples)}
    return {
        "observations": len(events), "total_tokens": sum(map(_total_tokens, events)),
        "duration_seconds_total": sum(seconds),
        "duration_seconds_mean": round(sum(seconds) / len(seconds), 2),
        "counts": counts, "outcomes": dict(outcomes), "qa_outcomes": dict(checks),
        "success": _rate(outcomes["success"], sum(outcomes.values())),
        "qa_pass": _rate(checks["passed"], checks["passed"] + checks["failed"]),
        "rework": _rate(sum(value > 0 for value in rework), len(rework)),
    }


def _task_metrics(events):
    tasks = defaultdict(list)
    comparable = defaultdict(lambda: defaultdict(list))
    for event in events:
        task_type = event.get("task_type", "unknown")
        difficulty = event.get("difficulty", "unknown")
        tasks[(task_type, difficulty, event["role"])].append(event)
        if "unknown" not in (task_type, difficulty, event["role"], event["effort"]):
            peer_group = (task_type, difficulty, event["role"], event["provider"])
            comparable[peer_group][(event["model"], event["effort"])].append(event)
    task_rows = [
        dict(task_type=task, difficulty=difficulty, role=role, **_task_stats(group))
        for (task, difficulty, role), group in sorted(tasks.items())
    ]
    comparisons = [
        {
            "task_type": task, "difficulty": difficulty, "role": role, "provider": provider,
            "method": "descriptive comparison within matching task, difficulty, role, and provider",
            "models": [
                dict(model=model, effort=effort, **_task_stats(group))
                for (model, effort), group in sorted(peers.items())
            ],
        }
        for (task, difficulty, role, provider), peers in sorted(comparable.items()) if len(peers) > 1
    ]
    return task_rows, comparisons


def _quota_estimates(events, overlaps, include_forecast):
    groups = defaultdict(list)
    weekly_tokens = Counter()
    exclusions = Counter()
    for event in events:
        key = tuple(event[field] for field in ("provider", "account", "plan", "model", "effort"))
        weekly_tokens[key] += _total_tokens(event)
        for kind in ("short", "weekly"):
            groups[key + (kind,)]
        for pair in event["quota"]:
            observations = groups[key + (pair["kind"],)]
            tokens = _total_tokens(event)
            delta = pair["start_remaining_bp"] - pair["end_remaining_bp"]
            if pair["overlapping_use"] or event["event_id"] in overlaps:
                exclusions["overlap"] += 1
            elif pair["start_reset_at"] != pair["end_reset_at"] or pair["end_reset_at"] <= event["ended_at"]:
                exclusions["reset"] += 1
            elif delta <= 0 or not tokens or event["effort"] == "unknown" or event["plan"] in {"unknown", "api"}:
                exclusions["unusable"] += 1
            else:
                observations.append((event["ended_at"], tokens, delta / 100))

    group_numbers = {key: i for i, key in enumerate(sorted({k[:2] for k in groups}), 1)}
    estimates = []
    forecasts = []
    for key, samples in sorted(groups.items()):
        provider, _, plan, model, effort, kind = key
        samples.sort()
        ratios = [tokens / points for _, tokens, points in samples]
        row = {
            "provider": provider, "account_group": group_numbers[key[:2]], "plan": plan,
            "model": model, "effort": effort, "window": kind, "samples": len(samples),
            "first_observed_at": samples[0][0] if samples else None,
            "last_observed_at": samples[-1][0] if samples else None,
            "method": "median of observed tokens per percentage point",
            "confidence": "insufficient", "tokens_per_percentage_point": None,
            "recent_mean_absolute_error_pp": None,
            "observed_sample_consumption_pp_total": round(sum(points for _, _, points in samples), 2),
        }
        if len(samples) >= MIN_QUOTA_SAMPLES:
            coefficient = median(ratios)
            relative_mad = median(abs(value - coefficient) for value in ratios) / coefficient
            row["confidence"] = "moderate" if len(samples) >= 5 and relative_mad <= 0.25 else "low"
            row["tokens_per_percentage_point"] = round(coefficient, 2)
            errors = [
                abs(tokens / median(ratios[:index]) - points)
                for index, (_, tokens, points) in enumerate(samples) if index >= MIN_QUOTA_SAMPLES
            ]
            if errors:
                row["recent_mean_absolute_error_pp"] = round(sum(errors[-10:]) / len(errors[-10:]), 3)
        estimates.append(row)
        if include_forecast and kind == "weekly":
            matched_weekly_tokens = weekly_tokens[key[:-1]]
            estimate = None
            if len(samples) >= MIN_QUOTA_SAMPLES and matched_weekly_tokens > 0:
                estimate = round(matched_weekly_tokens / median(ratios), 3)
            forecasts.append({
                **{field: row[field] for field in (
                    "provider", "account_group", "plan", "model", "effort", "samples", "confidence",
                    "first_observed_at", "last_observed_at", "observed_sample_consumption_pp_total",
                )},
                "recent_seven_day_tokens": matched_weekly_tokens,
                "estimated_next_seven_day_consumption_pp": estimate,
                "status": "estimate" if estimate is not None else "held",
                "method": "repeat observed seven-day token volume using the matched weekly quota coefficient",
            })
    return estimates, forecasts, dict(exclusions)


def usage_report(config, state, project, event_id):
    """Render a just-published event without advancing the central collector."""
    from .usage_table import render
    from .weekly import compare

    project = _alias(project)
    if not _matches(event_id, EVENT_ID) or not config["projects"].get(project, {}).get("enabled"):
        raise MetricsError("Expected an enrolled project and an event ID")
    with _directory(Path(config["drop_dir"]) / project) as directory:
        event = _validate(_load(_read(directory, event_id + ".json", MAX_EVENT_BYTES)),
                          project, received=True)
    if event["kind"] != "usage" or event["event_id"] != event_id:
        raise MetricsError("Expected the matching published usage event")
    with _directory(state) as directory:
        source = _state(directory)
    if event_id in source["conflicted_ids"]:
        raise MetricsError("The event has a conflicting identity")
    saved = source["events"]
    if event_id in saved and saved[event_id] != event:
        raise MetricsError("The saved event differs from the published event")
    events = saved.values() if event_id in saved else [*saved.values(), event]
    usage, unresolved, _ = _dedup(events)
    rows = compare(usage, _overlaps(usage + unresolved))
    row = next((value for value in rows if value["event_id"] == event_id), None)
    if row is None:
        raise MetricsError("The event is already represented by a shared measurement")
    return {"weekly": row, "markdown": render(event, row)}


def analyze(state, now, days):
    """Report deduplicated usage and empirical estimates over an observed time window."""
    from .weekly import compare

    if type(days) is not int or not 1 <= days <= 366:
        raise MetricsError("Analysis window must contain 1 to 366 days")
    now = _timestamp(now) if isinstance(now, str) else now
    if not isinstance(now, datetime) or now.tzinfo is None or now.utcoffset() is None:
        raise MetricsError("Analysis requires a timezone-aware clock")
    now = now.astimezone(timezone.utc)
    since = now - timedelta(days=days)
    with _directory(state) as directory:
        source = _state(directory)
    events = list(source["events"].values())
    valid = [event for event in events if _timestamp(event.get("ended_at", event.get("recorded_at"))) <= now]
    versions = {}
    for event in valid:
        if event["kind"] == "version":
            key = (event["recorded_at"], event["event_id"])
            if event["project"] not in versions or versions[event["project"]][0] < key:
                versions[event["project"]] = key, {
                    k: event[k] for k in ("project", "version", "status", "recorded_at")
                }
    quality = Counter((e["project"], e["test_kind"], e["status"]) for e in valid
                      if e["kind"] == "quality" and since < _timestamp(e["recorded_at"]))
    usage, unresolved, shared_conflicts = _dedup(valid)
    in_window = [event for event in usage if since < _timestamp(event["ended_at"])]
    usage_rows, daily = _summarize_usage(in_window)
    task_rows, comparisons = _task_metrics(in_window)
    overlaps = _overlaps(usage + unresolved)
    estimates, forecasts, quota_exclusions = _quota_estimates(in_window, overlaps, include_forecast=days == 7)
    cutoff = since.strftime("%Y-%m-%dT%H:%M:%SZ")
    weekly = [row for row in compare(usage, overlaps) if row["ended_at"] > cutoff]
    return {
        "quality_observations": [{"project": p,"test_kind": k,"status": s,"count": n}
                                 for (p,k,s),n in sorted(quality.items())],
        "days": days, "from_utc": since.isoformat(), "through_utc": now.isoformat(),
        "usage_events": len(in_window), "usage_by_project_provider_model": usage_rows,
        "daily_usage": daily, "quota_estimates": estimates, "quota_exclusions": quota_exclusions,
        "task_role_metrics": task_rows, "model_effort_comparisons": comparisons,
        "weekly_quota_forecast": forecasts,
        "weekly_comparisons": weekly,
        "weekly_high_anomalies": [row for row in weekly if row["anomaly"] is True],
        "shared_conflict_groups": shared_conflicts, "conflicting_ids": len(source["conflicted_ids"]),
        "versions": [version for _, version in sorted(versions.values(), key=lambda item: item[1]["project"])],
    }
