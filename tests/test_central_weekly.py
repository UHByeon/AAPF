from datetime import datetime, timedelta, timezone
from pathlib import Path
import sys
import unittest


sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.centralqa import weekly

BASE = datetime(2026, 12, 29, tzinfo=timezone.utc)


def iso_time(value):
    return value.isoformat(timespec="seconds").replace("+00:00", "Z")


def event(label, *, start, pp=1, token_count=100, duration=1, overlap=False, reset=False, **overrides):
    start_at = BASE + timedelta(days=start)
    end = start_at + timedelta(minutes=duration)
    data = dict(
        event_id=label, project="fixture", provider="openai", account="acct-1111111111111111",
        plan="pro", model="gpt-6.1-codex", effort="high",
        started_at=iso_time(start_at), ended_at=iso_time(end),
        tokens=dict(input=token_count, cache_read=0, cache_write=0, output=0, reasoning=0),
    )
    if pp is not None:
        initial_reset = iso_time(start_at + timedelta(days=4))
        end_reset = iso_time(start_at + timedelta(days=11)) if reset else initial_reset
        data["quota"] = [dict(
            kind="weekly", start_remaining_bp=8000, end_remaining_bp=8000 - round(pp * 100),
            start_reset_at=initial_reset, end_reset_at=end_reset, overlapping_use=overlap,
        )]
    return dict(data, **overrides)


class WeeklyComparisonTests(unittest.TestCase):
    def setUp(self):
        self.priors = [event(f"prior-{day}", start=day) for day in range(-5, 0)]

    def rows(self, events, overlaps=()):
        return {row["event_id"]: row for row in weekly.compare(events, set(overlaps))}

    def test_prior_only_and_equal_cutoff(self):
        same_boundary_prior = event("same-boundary", start=-1 / 1440)
        future = event("future", start=1, pp=0.1)
        after_target_start = event("not-available", start=-2 / 1440, duration=4, pp=0.1)
        target = event("target", start=0, pp=2)
        result = self.rows([future, target, self.priors[0], same_boundary_prior,
                            after_target_start, self.priors[1]])["target"]
        self.assertEqual(result["prior_samples"], 3)
        self.assertEqual(result["expected_consumption_pp"], 1.0)
        self.assertEqual(result["attributable_consumption_pp"], 2.0)
        self.assertEqual(result["observed_account_end_used_percent"], 22.0)
        self.assertEqual(result["error_pp"], 1.0)
        self.assertIsNone(result["anomaly"])

    def test_past_history_bounded_by_ninety_days(self):
        old = event("old", start=-91)
        exact = event("exact", start=-90 - 1 / 1440)
        targets = [event("initial", start=0), event("later", start=3)]
        rows = self.rows([old, exact, *self.priors[:2], *targets])
        self.assertEqual(rows["initial"]["prior_samples"], 3)
        self.assertEqual(rows["later"]["prior_samples"], 3)
        self.assertEqual(rows["later"]["tokens_per_percentage_point"], 100.0)

    def test_group_boundaries_and_private_output(self):
        different = [
            event("other-account", start=-4, account="acct-aaaaaaaaaaaaaaaa"),
            event("other-plan", start=-3, plan="plus"),
            event("other-model", start=-2, model="gpt-6.1"),
            event("other-effort", start=-1, effort="medium"),
        ]
        shared = event("other-project-observation", start=-1, project="other-fixture")
        row = self.rows([*different, *self.priors[:2], shared, event("target", start=0)])["target"]
        self.assertEqual(row["prior_samples"], 3)
        self.assertEqual(row["expected_consumption_pp"], 1.0)
        self.assertNotIn("account", row)
        self.assertNotIn("acct-", str(row))

    def test_high_anomaly_and_normal_result(self):
        target = event("high", start=0, pp=4)
        normal = event("normal", start=1, pp=1.1)
        rows = self.rows([*self.priors, target, normal])
        self.assertTrue(rows["high"]["anomaly"])
        self.assertEqual(rows["high"]["error_pp"], 3.0)
        self.assertEqual(rows["high"]["confidence"], "moderate")
        self.assertFalse(rows["normal"]["anomaly"])

    def test_robust_dispersion_suppresses_false_anomaly(self):
        dispersed = [event(f"b-{i}", start=i-5, token_count=100 if i < 3 else 400) for i in range(5)]
        row = self.rows([*dispersed, event("target", start=0, pp=3)])["target"]
        self.assertEqual(row["expected_consumption_pp"], 1.0)
        self.assertEqual(row["confidence"], "low")
        self.assertFalse(row["anomaly"])

    def test_zero_actual_is_not_unobserved_and_does_not_train(self):
        zero, unknown = event("zero", start=0, pp=0), event("unobserved", start=1, pp=None)
        rows = self.rows([*self.priors, zero, unknown])
        self.assertEqual(rows["zero"]["observed_account_consumption_pp"], 0.0)
        self.assertIsNone(rows["zero"]["attributable_consumption_pp"])
        self.assertEqual(rows["zero"]["reason"], "zero-delta")
        self.assertIsNone(rows["zero"]["anomaly"])
        self.assertIsNone(rows["unobserved"]["observed_account_consumption_pp"])
        self.assertIsNone(rows["unobserved"]["observed_account_end_used_percent"])
        self.assertEqual(rows["unobserved"]["expected_consumption_pp"], 1.0)
        self.assertEqual(rows["unobserved"]["prior_samples"], 5)

    def test_overlaps_reset_and_unknown_scope_hold(self):
        explicit = event("explicit-overlap", start=0, pp=4, overlap=True)
        inferred = event("inferred-overlap", start=1, pp=4)
        changed_reset = event("reset", start=2, pp=4, reset=True)
        unknown = event("unknown", start=3, pp=4, effort="unknown")
        expired = event("expired", start=4, pp=4)
        expired["quota"][0].update(start_reset_at=expired["ended_at"], end_reset_at=expired["ended_at"])
        all_rows = self.rows([*self.priors, explicit, inferred, changed_reset, unknown, expired],
                             overlaps={"inferred-overlap"})
        for label in ("explicit-overlap", "inferred-overlap"):
            rows = all_rows[label]
            self.assertEqual(rows["reason"], "overlap")
            self.assertEqual(rows["observed_account_consumption_pp"], 4.0)
            self.assertEqual(rows["observed_account_end_used_percent"], 24.0)
            self.assertIsNone(rows["attributable_consumption_pp"])
            self.assertIsNone(rows["expected_consumption_pp"])
            self.assertIsNone(rows["anomaly"])
        for label in ("reset", "expired"):
            self.assertEqual(all_rows[label]["reason"], "reset")
            self.assertIsNone(all_rows[label]["observed_account_consumption_pp"])
        self.assertEqual(all_rows["reset"]["observed_account_end_remaining_percent"], 76.0)
        self.assertIsNone(all_rows["expired"]["observed_account_end_remaining_percent"])
        self.assertEqual(all_rows["unknown"]["reason"], "unknown-effort")
        self.assertEqual(all_rows["unknown"]["estimate_status"], "held")
        self.assertIsNone(all_rows["unknown"]["anomaly"])

    def test_snapshot_remaining_only_while_observed_window_is_active(self):
        active, expired = (event(label, start=0, pp=None) for label in ("active", "expired"))
        for sample, reset in ((active, "2026-12-30T00:00:00Z"), (expired, expired["ended_at"])):
            sample["weekly_snapshot"] = {
                "observed_at": sample["started_at"], "remaining_bp": 0, "reset_at": reset,
            }
        rows = self.rows([active, expired])
        self.assertEqual(rows["active"]["observed_account_end_remaining_percent"], 0)
        self.assertIsNone(rows["active"]["observed_account_consumption_pp"])
        self.assertIsNone(rows["expired"]["observed_account_end_remaining_percent"])
        self.assertEqual(rows["expired"]["reason"], "reset")

    def test_active_snapshot_can_replace_expired_pair_for_remaining_only(self):
        target = event("target", start=0)
        target["quota"][0].update(start_reset_at=target["ended_at"], end_reset_at=target["ended_at"])
        target["weekly_snapshot"] = {
            "observed_at": target["ended_at"], "remaining_bp": 6100, "reset_at": "2026-12-30T00:00:00Z",
        }
        row = self.rows([target])["target"]
        self.assertEqual(row["observed_account_end_remaining_percent"], 61)
        self.assertIsNone(row["observed_account_consumption_pp"])
        self.assertIsNone(row["attributable_consumption_pp"])

    def test_exclusions_cannot_calibrate_and_anthropic_cache_is_complementary(self):
        overlapping_prior = event("prior-overlap", start=-2, pp=20, overlap=True)
        reset_prior = event("prior-reset", start=-1, reset=True)
        target = event("target", start=0)
        rows = self.rows([self.priors[0], self.priors[1], overlapping_prior, reset_prior, target])
        self.assertEqual(rows["target"]["prior_samples"], 2)
        self.assertEqual(rows["target"]["estimate_status"], "insufficient-priors")
        self.assertIsNone(rows["target"]["expected_consumption_pp"])
        sample_tokens = dict(input=70, cache_read=15, cache_write=10, output=5, reasoning=1)
        samples = [event(f"claude-{d}", start=d, provider="anthropic", model="claude-sonnet-5-6",
                         tokens=sample_tokens) for d in range(-3, 1)]
        claude = self.rows(samples)["claude-0"]
        self.assertEqual(claude["tokens_per_percentage_point"], 100.0)


if __name__ == "__main__":
    unittest.main()
