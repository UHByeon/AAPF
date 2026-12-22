import json
from datetime import datetime, timedelta
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from centralqa import runner


class CadenceTest(unittest.TestCase):
    def test_kst_boundary(self):
        now = datetime(2026, 12, 31, 21, tzinfo=runner.KST)
        due = runner.next_slots(now)
        self.assertEqual(due["monthly"], "2027-01-01T09:00:00+09:00")
        self.assertEqual(due["weekly"], "2027-01-03T09:00:00+09:00")
        self.assertEqual(due["research"], "2027-01-01T03:00:00+09:00")
        self.assertEqual(due["daily"], "2027-01-01T06:00:00+09:00")
        self.assertEqual(due["six-hour"], "2027-01-01T00:00:00+09:00")

    def test_catch_up_and_no_duplicate_runs(self):
        start = datetime(2026, 12, 27, 2, tzinfo=runner.KST)
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            with patch.object(runner, "execute", return_value=({}, False)):
                config = {"timezone": "Asia/Seoul"}
                runner.dispatch(state, config, "tick", now=start)
                runs = runner.dispatch(state, config, "tick", now=start + timedelta(hours=8))
                self.assertEqual([run["job"] for run in runs["runs"]],
                                 ["research", "daily", "six-hour", "weekly"])
                self.assertEqual(runner.dispatch(state, config, "tick",
                                                 now=start + timedelta(hours=8))["runs"], [])
                self.assertEqual(len((state / "runs.jsonl").read_text().splitlines()), 4)
                self.assertEqual(len(list((state / "reports").glob("*.json"))), 4)

    def test_failed_slot_backoff_and_one_alert(self):
        now = datetime.now(runner.KST)
        slot = now - timedelta(hours=1)
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            (state / "reports").mkdir()
            queue = {"started_at": slot.isoformat(), "runs": {}}
            key = "research:" + slot.isoformat()
            with patch.object(runner, "execute", side_effect=TimeoutError):
                runner.record(state, queue, "research", slot, key, {}, now, 1)
                first = queue["runs"][key]
                self.assertGreater(datetime.fromisoformat(first["retry_at"]), now)
                runner.record(state, queue, "research", slot, key, {}, now, 2)
                self.assertGreater(queue["runs"][key]["retry_at"], first["retry_at"])
                runner.record(state, queue, "research", slot, key, {}, now, 3)
                self.assertNotIn("retry_at", queue["runs"][key])
            alerts = json.loads((state / "alerts.json").read_bytes())
            self.assertEqual(len(alerts), 1)
            self.assertEqual(next(iter(alerts.values()))["details"]["job"], "research")

    def test_same_state_is_locked(self):
        with tempfile.TemporaryDirectory() as directory:
            state = Path(directory)
            with runner.state_lock(state) as acquired:
                self.assertTrue(acquired)
                self.assertEqual(runner.dispatch(state, {"timezone": "Asia/Seoul"}, "tick"),
                                 {"status": "busy"})


if __name__ == "__main__":
    unittest.main()
