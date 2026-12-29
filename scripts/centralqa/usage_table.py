"""Render a local usage receipt from normalized counts and quota comparisons."""

from datetime import datetime
from zoneinfo import ZoneInfo


KST = ZoneInfo("Asia/Seoul")
ESTIMATE_LABEL = "CENTRAL-QA 회신 · 예상 주간 한도 소모"
PROVIDERS = {"openai": "Codex (OpenAI)", "anthropic": "Claude (Anthropic)"}


def measurement_time(started_at, ended_at):
    start = datetime.fromisoformat(started_at.replace("Z", "+00:00")).astimezone(KST)
    end = datetime.fromisoformat(ended_at.replace("Z", "+00:00")).astimezone(KST)
    end_format = "%H:%M:%S" if start.date() == end.date() else "%Y-%m-%d %H:%M:%S"
    return f"{start:%Y-%m-%d %H:%M:%S}–{end.strftime(end_format)} KST"


def estimate_reply(row):
    if row is None:
        return "회신 대기"
    estimate = row["expected_consumption_pp"]
    if estimate is None:
        return f"추정 보류 · 이전 유효 표본 {row['prior_samples']}건"
    amount = f"{estimate:,.3f}".rstrip("0").rstrip(".")
    return f"약 {amount}%p · 이전 유효 표본 {row['prior_samples']}건"


def render(event, row):
    def value(number, suffix):
        return f"{number:,.3f}".rstrip("0").rstrip(".") + suffix if number is not None else "미관측"

    metrics = row or {}
    observed = value(metrics.get("observed_account_consumption_pp"), "%p")
    delta = metrics.get("error_pp")
    error = f"{delta:+.3f}".rstrip("0").rstrip(".") + "%p" if delta is not None else "비교 보류"
    reasons = {
        "unobserved": "유효한 주간 전후 관측 없음",
        "overlap": "한도 관측 구간에 다른 턴이 걸침 · 작업별 귀속 보류",
        "reset": "리셋 구간 불일치 · 턴 귀속 보류",
        "negative-delta": "남은 한도 증가 · 턴 귀속 보류",
        "zero-delta": "표시상 변화 없음 · 표본 제외",
        "observed": "동일 주간 창의 계정 변화",
        "unknown-subscription-plan": "요금제 미관측 · 비교 보류",
        "unknown-effort": "추론 수준 미관측 · 비교 보류",
    }
    anomaly = metrics.get("anomaly")
    status = ("**이상치 · 예상보다 높은 한도 소모**" if anomaly is True else
              "높은 소모 경고 기준 미충족" if anomaly is False else
              reasons.get(metrics.get("reason"), "비교 표본 부족 또는 귀속 불가"))
    tokens = event["tokens"]
    input_tokens = tokens["input"]
    if event["provider"] == "anthropic":
        input_tokens += tokens["cache_read"] + tokens["cache_write"]
    fields = (
        ("프로젝트", event["project"]),
        ("사용 에이전트", event["role"]),
        ("AI 종류", f"{PROVIDERS[event['provider']]} · {event['model']} / {event['effort']}"),
        ("측정 시간", measurement_time(event["started_at"], event["ended_at"])),
        ("입력 토큰", f"{input_tokens:,}"),
        ("↳ 이미 처리한 입력을 다시 사용한 토큰 (입력에 포함)", f"{tokens['cache_read']:,}"),
        ("출력 토큰", f"{tokens['output']:,}"),
        ("총 토큰", f"{input_tokens + tokens['output']:,}"),
        ("남은 주간 사용 한도", value(metrics.get("observed_account_end_remaining_percent"), "%")),
        ("이번 구간에 줄어든 주간 한도", observed),
        ("실측 소모 − 예상 소모", error),
        ("판정", status),
        (ESTIMATE_LABEL, estimate_reply(row)),
    )
    return ("| 항목 | 값 |\n|---|---|\n"
            + "".join(f"| {name} | {item} |\n" for name, item in fields))
