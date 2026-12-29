import json
import sys
import tempfile
import unittest
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.centralqa import metrics


def usage(day, *, event_id=None, account="acct-0000000000000001", start_hour=10, end_hour=11):
    date = f"2026-12-{day:02}"
    return {
        "schema_version": 1,
        "kind": "usage",
        "event_id": event_id or str(uuid4()),
        "started_at": f"{date}T{start_hour:02}:00:00Z",
        "ended_at": f"{date}T{end_hour:02}:00:00Z",
        "provider": "openai",
        "account": account,
        "plan": "plus",
        "model": "gpt-6.2-sol",
        "effort": "high",
        "role": "MAIN",
        "scope": "provider",
        "tokens": {"input": 900, "output": 100, "cache_read": 300, "cache_write": 0, "reasoning": 10},
        "quota": [{
            "kind": "weekly",
            "start_remaining_bp": 9500,
            "end_remaining_bp": 9000,
            "start_reset_at": "2026-12-30T00:00:00Z",
            "end_reset_at": "2026-12-30T00:00:00Z",
            "overlapping_use": False,
        }],
    }


def registration(day, version):
    return {
        "schema_version": 1, "kind": "version", "event_id": str(uuid4()),
        "recorded_at": f"2026-12-{day:02}T11:00:00Z", "version": version, "status": "installed",
    }


class CentralMetricsTest(unittest.TestCase):
    def setUp(self):
        self.scratch = tempfile.TemporaryDirectory()
        self.addCleanup(self.scratch.cleanup)
        root = Path(self.scratch.name).resolve()
        self.state = root / "state"
        self.state.mkdir()
        self.drop = root / "drop"
        for name in ("alpha", "beta", "unregistered"):
            (self.drop / name).mkdir(parents=True)
        self.config = {
            "drop_dir": self.drop,
            "projects": {"alpha": {"enabled": True}, "beta": {"enabled": True}},
        }

    def publish(self, event, alias="alpha"):
        return metrics.export_event(event, alias, self.drop)

    def report(self, days=7):
        metrics.collect(self.config, self.state)
        return metrics.analyze(self.state, "2026-12-23T12:00:00Z", days)

    def test_private_turn_table_is_available_before_scheduled_collection(self):
        event = usage(23)
        self.publish(event)
        report = metrics.usage_report(self.config, self.state, "alpha", event["event_id"])
        self.assertIn("| 이번 구간에 줄어든 주간 한도 | 5%p |", report["markdown"])
        self.assertIn("| 남은 주간 사용 한도 | 90% |", report["markdown"])
        self.assertIn("추정 보류", report["markdown"])
        self.assertNotIn(event["account"], report["markdown"])
        self.assertFalse((self.state / "metrics.json").exists())
        self.assertEqual(metrics.collect(self.config, self.state)["accepted"], 1)
        stored = self.report()["weekly_comparisons"]
        self.assertEqual(stored, [report["weekly"]])

    def test_weekly_snapshot_displays_account_remaining_without_inventing_a_delta(self):
        event = usage(23)
        event["quota"] = []
        event["weekly_snapshot"] = {
            "observed_at": "2026-12-23T10:30:00Z", "remaining_bp": 6100,
            "reset_at": "2026-12-30T00:00:00Z",
        }
        self.publish(event)
        report = metrics.usage_report(self.config, self.state, "alpha", event["event_id"])
        self.assertIn("| 남은 주간 사용 한도 | 61% |", report["markdown"])
        self.assertNotIn("최근 계정 주간 사용률", report["markdown"])
        self.assertEqual(report["weekly"]["observed_account_end_remaining_percent"], 61.0)
        self.assertEqual(report["weekly"]["observed_account_end_used_percent"], 39.0)
        self.assertIsNone(report["weekly"]["observed_account_consumption_pp"])
        self.assertIsNone(report["weekly"]["anomaly"])

    def test_strict_schema_and_safe_export(self):
        good = usage(23)
        self.assertEqual(self.publish(json.dumps(good))["status"], "published")
        self.assertEqual(self.publish(good)["status"], "duplicate")
        self.assertEqual(len(list((self.drop / "alpha").iterdir())), 1)
        for overrides in (
            {"raw_transcript": "private contact name"},
            {"account": "person@example.net"},
            {"model": "gpt-6-potentialsecret"},
            {"schema_version": True},
            {"effort": "unstructured"},
            {"task_type": "my private assignment"},
            {"retries": -1},
            {"tool_calls": True},
            {"outcome": "private free text"},
            {"tokens": {**good["tokens"], "input": True}},
        ):
            with self.assertRaises(metrics.MetricsError):
                self.publish({**good, **overrides})
        with self.assertRaises(metrics.MetricsError):
            self.publish(good, "../beta")
        with self.assertRaises(metrics.MetricsError):
            self.publish({**good, "plan": "pro"})
        with self.assertRaises(metrics.MetricsError):
            self.publish('{"schema_version":1,"schema_version":1}')

    def test_collector_allowlist_rejects_unsafe_names_and_links(self):
        good = usage(23)
        self.publish(good)
        self.publish(usage(23), "unregistered")
        self.publish(usage(22), "beta")
        self.config["projects"]["beta"]["enabled"] = False
        self.config["projects"]["linked"] = {"enabled": True}
        (self.drop / "linked").symlink_to(self.drop / "unregistered", target_is_directory=True)
        (self.drop / "alpha" / "transcript.json").write_text('{"private": "not a metric"}')
        (self.drop / "alpha" / f"{uuid4()}.json").symlink_to(
            self.drop / "alpha" / (good["event_id"] + ".json"),
        )
        first = metrics.collect(self.config, self.state)
        self.assertEqual(first["accepted"], 1)
        self.assertEqual(first["rejected"], 3)
        self.assertEqual(metrics.collect(self.config, self.state)["duplicates"], 1)
        self.assertEqual(self.report()["usage_events"], 1)
        self.assertTrue((self.drop / "alpha" / (good["event_id"] + ".json")).is_file())

    def test_conflicting_ids_are_excluded_on_repeated_collections(self):
        good = usage(23)
        self.publish(good)
        self.publish({**good, "plan": "pro"}, "beta")
        self.assertEqual(metrics.collect(self.config, self.state)["conflicts"], 1)
        report = self.report()
        self.assertEqual(report["usage_events"], 0)
        self.assertEqual(report["conflicting_ids"], 1)

    def test_shared_parent_child_and_identical_provider_event_count_once(self):
        event = usage(23)
        event["shared_id"] = str(uuid4())
        self.publish(event)
        child = {**usage(23), "shared_id": event["shared_id"], "scope": "agent", "role": "WORKER"}
        child["tokens"]["input"] = 800
        self.publish(child, "beta")
        self.publish({**event, "event_id": str(uuid4())})
        report = self.report()
        self.assertEqual(report["usage_events"], 1)
        self.assertEqual(report["daily_usage"][0]["total_tokens"], 1000)
        self.assertEqual(next(x for x in report["quota_estimates"] if x["window"] == "weekly")["samples"], 1)

    def test_inconsistent_shared_provider_reports_fail_closed(self):
        shared = str(uuid4())
        event = {**usage(23), "shared_id": shared}
        self.publish(event)
        self.publish({
            **event, "event_id": str(uuid4()), "tokens": {**event["tokens"], "input": 700},
        }, "beta")
        report = self.report()
        self.assertEqual(report["shared_conflict_groups"], 1)
        self.assertEqual(report["usage_events"], 0)

    def test_quota_estimator_requires_valid_pair_and_learns_only_separated_groups(self):
        for day in (17, 18, 19, 20):
            self.publish(usage(day))
        reset = usage(21)
        reset["quota"][0]["end_reset_at"] = "2026-12-31T00:00:00Z"
        self.publish(reset)
        self.publish(usage(22, end_hour=12))
        self.publish(usage(22, start_hour=11, end_hour=13))
        self.publish(usage(22, account="acct-0000000000000002"))
        zero = usage(23)
        zero["quota"][0]["end_remaining_bp"] = zero["quota"][0]["start_remaining_bp"]
        self.publish(zero)
        no_observation = usage(23, start_hour=12, end_hour=13)
        no_observation["quota"] = []
        self.publish(no_observation)
        report = self.report()
        self.assertEqual(report["quota_exclusions"], {"overlap": 2, "reset": 1, "unusable": 1})
        rows = [row for row in report["quota_estimates"] if row["window"] == "weekly"]
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0]["samples"], 4)
        self.assertEqual(rows[0]["tokens_per_percentage_point"], 200)
        self.assertEqual(rows[0]["recent_mean_absolute_error_pp"], 0)
        self.assertEqual(rows[0]["confidence"], "low")
        self.assertEqual(rows[0]["first_observed_at"], "2026-12-17T11:00:00Z")
        self.assertEqual(rows[1]["samples"], 1)
        self.assertIsNone(rows[1]["tokens_per_percentage_point"])
        self.assertNotIn("acct-", json.dumps(report))

    def test_task_rates_and_comparable_model_groups_exclude_unknown_or_different_tasks(self):
        self.publish({
            **usage(20), "task_type": "coding", "difficulty": "high", "tool_calls": 4,
            "retries": 2, "outcome": "success", "qa": "passed", "rework": 1,
        })
        self.publish({
            **usage(21), "task_type": "coding", "difficulty": "high", "effort": "medium",
            "model": "gpt-6.2-astra", "outcome": "failed", "qa": "skipped", "rework": 0,
        })
        self.publish({
            **usage(22), "task_type": "coding", "difficulty": "low", "effort": "low",
            "outcome": "success", "qa": "failed",
        })
        self.publish({**usage(23), "task_type": "research", "difficulty": "high", "role": "WORKER"})
        report = self.report()
        rows = {(row["task_type"], row["difficulty"], row["role"]): row for row in report["task_role_metrics"]}
        coding = rows[("coding", "high", "MAIN")]
        self.assertEqual(coding["duration_seconds_total"], 7200)
        self.assertEqual(coding["success"], {"count": 1, "samples": 2, "rate": 0.5})
        self.assertEqual(coding["qa_pass"], {"count": 1, "samples": 1, "rate": 1.0})
        self.assertEqual(coding["rework"], {"count": 1, "samples": 2, "rate": 0.5})
        self.assertEqual(coding["counts"]["tool_calls"], {"total": 4, "samples": 1})
        self.assertEqual(rows[("research", "high", "WORKER")]["success"]["rate"], None)
        comparisons = report["model_effort_comparisons"]
        self.assertEqual(len(comparisons), 1)
        self.assertEqual(
            [(row["model"], row["effort"]) for row in comparisons[0]["models"]],
            [("gpt-6.2-astra", "medium"), ("gpt-6.2-sol", "high")],
        )

    def test_weekly_forecast_distinguishes_observed_pairs_from_conditional_projection(self):
        for day in (19, 20, 21):
            self.publish(usage(day))
        unmeasured = usage(22)
        unmeasured["quota"] = []
        self.publish(unmeasured)
        other_account = usage(22, account="acct-0000000000000002")
        other_account["quota"] = []
        self.publish(other_account)
        first, second = self.report()["weekly_quota_forecast"]
        self.assertEqual(first["samples"], 3)
        self.assertEqual(first["observed_sample_consumption_pp_total"], 15)
        self.assertEqual(first["recent_seven_day_tokens"], 4000)
        self.assertEqual(first["estimated_next_seven_day_consumption_pp"], 20)
        self.assertEqual(first["status"], "estimate")
        self.assertEqual(second["samples"], 0)
        self.assertIsNone(second["estimated_next_seven_day_consumption_pp"])
        self.assertEqual(second["status"], "held")
        self.assertEqual(self.report(days=1)["weekly_quota_forecast"], [])

    def test_vendor_token_accounting_and_daily_window(self):
        self.publish(usage(22))
        anthropic = {**usage(23), "provider": "anthropic", "model": "claude-sonnet-4-5"}
        anthropic["tokens"]["cache_write"] = 20
        self.publish(anthropic)
        report = self.report(days=1)
        self.assertEqual(report["usage_events"], 1)
        self.assertEqual(report["daily_usage"][0]["total_tokens"], 1320)
        self.assertEqual(report["daily_usage"][0]["date_utc"], "2026-12-23")

    def test_version_registration_selects_most_recent_nonfuture_observation(self):
        self.publish(registration(21, "3.1.1"))
        self.publish(registration(22, "3.3.0"))
        self.publish(registration(24, "9.9.9"))
        self.publish(registration(22, "1.0.0"), "beta")
        versions = self.report(days=1)["versions"]
        self.assertEqual([(row["project"], row["version"]) for row in versions],
                         [("alpha", "3.3.0"), ("beta", "1.0.0")])


if __name__ == "__main__":
    unittest.main()
