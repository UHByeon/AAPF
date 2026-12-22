import json
from datetime import datetime, timedelta
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from centralqa import paths, runner


class LayoutTest(unittest.TestCase):
    def setUp(self):
        fixture = tempfile.TemporaryDirectory()
        self.addCleanup(fixture.cleanup)
        self.root = Path(fixture.name).resolve()
        self.state = self.root / "state"
        self.config = self.root / "config" / "central.json"
        self.drop = self.root / "drop"

    def validate(self):
        return paths.validate_layout(self.state, self.config, self.drop, ROOT)

    def test_init_refuses_project_ancestry_before_creating_files(self):
        project = self.root / "unrelated worktree"
        project.mkdir()
        (project / ".git").write_text("gitdir: elsewhere\n")
        with self.assertRaisesRegex(ValueError, "outside Git and AAPF"):
            runner.initialize(self.state, self.config, project / "drop" / "nested", ROOT)
        self.assertFalse(self.state.exists())
        self.assertFalse(self.config.parent.exists())
        self.assertFalse((project / "drop").exists())
        (project / ".git").unlink()
        (project / ".ops/aapf").mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "outside Git and AAPF"):
            paths.outside_project(project / "nested")

    def test_state_refuses_unrelated_directory_and_links(self):
        self.state.mkdir(mode=0o700)
        unrelated = self.state / "another project"
        (unrelated / ".git").mkdir(parents=True)
        with self.assertRaisesRegex(ValueError, "Unexpected entry in CENTRAL-QA state"):
            self.validate()
        (unrelated / ".git").rmdir()
        unrelated.rmdir()
        target = self.root / "outside.json"
        target.write_bytes(b"{}")
        alert = self.state / "alerts.json"
        alert.symlink_to(target)
        with self.assertRaisesRegex(ValueError, "without links"):
            self.validate()
        alert.unlink()
        os.link(target, alert)
        with self.assertRaisesRegex(ValueError, "without links"):
            self.validate()
        alert.unlink()
        linked = self.root / "alias"
        linked.symlink_to(self.root, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "cannot traverse symlinks"):
            paths.outside_project(linked / "absent")

    def test_dedicated_state_accepts_outputs_and_temp_files(self):
        runner.initialize(self.state, self.config, self.drop, ROOT)
        if os.name == "posix":
            self.assertEqual(self.config.stat().st_mode & 0o777, 0o600)
        reports = self.state / "reports"
        reports.mkdir(mode=0o700)
        (reports / "weekly-20261220T090000000000-1.json").write_text("{}")
        (reports / ".aapf-e1234rty").write_text("{}")
        (self.state / ".sources-ae2_rty7").write_text("{}")
        (self.state / ".metrics-f4c2d5c3-84d9-4f9f-ba68-fee001065d00.tmp").write_text("{}")
        (self.state / "notifications.json").write_text("{}")
        self.assertEqual(self.validate(), (self.state, self.config, self.drop))
        (reports / "unrelated").mkdir()
        with self.assertRaisesRegex(ValueError, "Unexpected entry in CENTRAL-QA reports"):
            self.validate()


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
