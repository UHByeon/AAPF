"""Compare weekly quota observations with a strictly earlier empirical baseline."""

from bisect import bisect_left, insort
from collections import defaultdict
from datetime import datetime, timedelta


LOOKBACK_DAYS = 90
MIN_ESTIMATE_SAMPLES = 3
MIN_ANOMALY_SAMPLES = 5
HIGH_ABSOLUTE_PP = 1.0
HIGH_ACTUAL_MULTIPLIER = 2.0
HIGH_DISPERSION_MULTIPLIER = 3.0
MODERATE_RELATIVE_IQR = 0.25


def utc_timestamp(value):
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def total_tokens(event):
    counters = event["tokens"]
    total = counters["input"] + counters["output"]
    if event["provider"] == "anthropic":
        total += counters["cache_read"] + counters["cache_write"]
    return total


def unavailable_baseline(event, tokens):
    if event["plan"] in {"unknown", "api"}:
        return "unknown-subscription-plan"
    if event["effort"] == "unknown":
        return "unknown-effort"
    if not tokens:
        return "zero-tokens"
    return None


def weekly_observation(event, overlaps, baseline_hold):
    weekly = next((pair for pair in event.get("quota", []) if pair["kind"] == "weekly"), None)
    ended_at = utc_timestamp(event["ended_at"])
    snapshot = event.get("weekly_snapshot")
    snapshot_expired = snapshot is not None and utc_timestamp(snapshot["reset_at"]) <= ended_at
    snapshot_remaining = snapshot["remaining_bp"] / 100 if snapshot and not snapshot_expired else None
    if weekly is None:
        if snapshot_expired:
            return None, None, None, "reset"
        return None, snapshot_remaining, None, "overlap" if event["event_id"] in overlaps else "unobserved"

    if utc_timestamp(weekly["end_reset_at"]) <= ended_at:
        return None, snapshot_remaining, None, "reset"
    remaining = weekly["end_remaining_bp"] / 100
    if weekly["start_reset_at"] != weekly["end_reset_at"]:
        return None, remaining, None, "reset"
    delta = (weekly["start_remaining_bp"] - weekly["end_remaining_bp"]) / 100
    if delta < 0:
        return None, remaining, None, "negative-delta"
    if weekly["overlapping_use"] or event["event_id"] in overlaps:
        return delta, remaining, None, "overlap"
    if delta == 0:
        return delta, remaining, None, "zero-delta"
    if baseline_hold:
        return delta, remaining, None, baseline_hold
    return delta, remaining, delta, "observed"


def quantile(ordered, fraction):
    position = (len(ordered) - 1) * fraction
    index = int(position)
    lower, upper = ordered[index], ordered[min(index + 1, len(ordered) - 1)]
    return lower + (upper - lower) * (position - index)


def group_rows(rows):
    targets = sorted(rows, key=lambda item: (item["start"], item["event"]["event_id"]))
    samples = sorted(
        (item["end"], item["tokens"] / item["actual"])
        for item in rows if item["actual"] is not None
    )
    ratios = []
    first, next_sample = 0, 0
    for target in targets:
        start = target["start"]
        cutoff = start - timedelta(days=LOOKBACK_DAYS)
        # Discard expired admitted observations before admitting newly eligible ones.
        while first < next_sample and samples[first][0] < cutoff:
            ratios.pop(bisect_left(ratios, samples[first][1]))
            first += 1
        while next_sample < len(samples) and samples[next_sample][0] <= start:
            when, ratio = samples[next_sample]
            if when < cutoff:
                first += 1
            else:
                insort(ratios, ratio)
            next_sample += 1

        event = target["event"]
        expected = error = anomaly = coefficient = None
        confidence = "insufficient"
        reason = target["reason"]
        sample_count = len(ratios)
        estimate_status = "insufficient-priors"
        if target["hold"] or reason in {"overlap", "reset", "negative-delta"}:
            estimate_status = "held"
        elif sample_count >= MIN_ESTIMATE_SAMPLES:
            coefficient = quantile(ratios, 0.5)
            q1, q3 = quantile(ratios, 0.25), quantile(ratios, 0.75)
            relative_spread = (q3 - q1) / coefficient
            confidence = "moderate" if (
                sample_count >= MIN_ANOMALY_SAMPLES and relative_spread <= MODERATE_RELATIVE_IQR
            ) else "low"
            expected = target["tokens"] / coefficient
            estimate_status = "estimate"
            actual = target["actual"]
            if actual is not None:
                error = actual - expected
                if sample_count >= MIN_ANOMALY_SAMPLES:
                    # The reciprocal IQR measures dispersion in percentage points at this token volume.
                    dispersion_pp = target["tokens"] * (1 / q1 - 1 / q3)
                    anomaly = (
                        actual > expected * HIGH_ACTUAL_MULTIPLIER
                        and error > max(HIGH_ABSOLUTE_PP, HIGH_DISPERSION_MULTIPLIER * dispersion_pp)
                    )
        remaining = target["remaining"]
        yield {
            "event_id": event["event_id"],
            "project": event["project"],
            "started_at": event["started_at"],
            "ended_at": event["ended_at"],
            "provider": event["provider"],
            "plan": event["plan"],
            "model": event["model"],
            "effort": event["effort"],
            "observed_account_consumption_pp": target["observed"],
            "observed_account_end_remaining_percent": remaining,
            "observed_account_end_used_percent": round(100 - remaining, 2) if remaining is not None else None,
            "attributable_consumption_pp": target["actual"],
            "expected_consumption_pp": round(expected, 3) if expected is not None else None,
            "error_pp": round(error, 3) if error is not None else None,
            "absolute_error_pp": round(abs(error), 3) if error is not None else None,
            "tokens_per_percentage_point": round(coefficient, 2) if coefficient is not None else None,
            "prior_samples": sample_count,
            "confidence": confidence,
            "reason": reason,
            "estimate_status": estimate_status,
            "anomaly": anomaly,
        }


def compare(usage, overlaps):
    """Return chronological, retrospective comparison rows for deduplicated usage.

    The caller passes all available usage history and its account-overlap ID set.
    Completed earlier observations within the lookback can inform estimates.
    Account snapshots remain distinct from an eligible attributable difference.
    """
    groups = defaultdict(list)
    for event in usage:
        key = tuple(event[field] for field in ("provider", "account", "plan", "model", "effort"))
        tokens = total_tokens(event)
        hold = unavailable_baseline(event, tokens)
        observed, remaining, actual, reason = weekly_observation(event, overlaps, hold)
        groups[key].append({
            "event": event, "tokens": tokens, "hold": hold, "observed": observed,
            "remaining": remaining, "actual": actual, "reason": reason,
            "start": utc_timestamp(event["started_at"]), "end": utc_timestamp(event["ended_at"]),
        })
    comparisons = [row for timeline in groups.values() for row in group_rows(timeline)]
    return sorted(comparisons, key=lambda row: (row["ended_at"], row["event_id"]))
