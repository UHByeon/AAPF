import json
import os
from pathlib import Path
import plistlib
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from centralqa import host


class HostTest(unittest.TestCase):
    def setUp(self):
        fixture = TemporaryDirectory()
        self.addCleanup(fixture.cleanup)
        self.root = Path(fixture.name).resolve()
        self.state = self.root / "private state"
        self.drop = self.root / "read-only metrics"
        self.config = self.root / "central config.json"
        self.state.mkdir(mode=0o700)
        self.drop.mkdir(mode=0o700)
        self.config.write_text(json.dumps({
            "drop_dir": str(self.drop), "projects": {"fixture": {"enabled": True}},
        }), encoding="utf-8")

    @unittest.skipUnless(os.name == "posix", "POSIX links required")
    def test_homebrew_ssl_paths_are_exact_files_in_matching_cellar(self):
        root = self.root / "brew"
        opt = root / "opt" / "openssl@4"
        opt.parent.mkdir(parents=True)
        keg = root / "Cellar" / "openssl@4" / "4.0.0_1"
        lib = keg / "lib"
        lib.mkdir(parents=True)
        opt.symlink_to(keg, target_is_directory=True)
        names = ("libcrypto.4.dylib", "libssl.4.dylib")
        for name in (*names, "libssl.3.dylib", "other.dylib"):
            (lib / name).touch()
        self.assertEqual(host.homebrew_openssl_files(root, 4),
                         {p / n for p in (lib, opt / "lib") for n in names})
        self.assertFalse(host.homebrew_openssl_files(root, 3))
        (lib / names[0]).unlink()
        (lib / names[0]).symlink_to(self.config)
        self.assertEqual(host.homebrew_openssl_files(root, 4), {lib / names[1], opt / "lib" / names[1]})

    def test_launchd_plist(self):
        plist = plistlib.loads(plistlib.dumps(host.launch_agent(self.state, self.config)))
        self.assertEqual(plist["Label"], host.label())
        self.assertTrue(plist["RunAtLoad"])
        self.assertEqual(plist["StartInterval"], 60)
        self.assertEqual(plist["WorkingDirectory"], str(self.state))
        self.assertEqual(plist["ProgramArguments"][-5:], [
            "--state", str(self.state), "--config", str(self.config), "tick",
        ])
        with patch.dict(os.environ, {"GH_TOKEN": "fake", "HTTPS_PROXY": "fake", "PYTHONTZPATH": str(self.root)}):
            environment = host.private_environment(self.state)
        self.assertEqual(environment["HOME"], "/var/empty")
        self.assertNotIn("GH_TOKEN", environment)
        self.assertNotIn("HTTPS_PROXY", environment)
        self.assertNotIn(str(self.root), environment["PYTHONTZPATH"])

    def test_config_and_drop_cannot_be_in_writable_state(self):
        self.assertEqual(host.load_paths(self.state, self.config), (self.state, self.config, self.drop))
        self.config.write_text(json.dumps({"drop_dir": str(self.state)}), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "must be separate"):
            host.load_paths(self.state, self.config)
        linked = self.root / "linked state"
        linked.symlink_to(self.state, target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "symlink"):
            host.load_paths(linked, self.config)

    def test_log_is_bounded_and_does_not_follow_links(self):
        outside = self.root / "unrelated"
        outside.write_bytes(b"untouched")
        logfile = self.state / "host.stdout.log"
        logfile.symlink_to(outside)
        with self.assertRaises(OSError):
            host.append_log(self.state, logfile.name, "test\n")
        logfile.unlink()
        os.link(outside, logfile)
        with self.assertRaisesRegex(ValueError, "Invalid scheduler log"):
            host.append_log(self.state, logfile.name, "test\n")
        self.assertEqual(outside.read_bytes(), b"untouched")
        logfile.unlink()
        logfile.write_bytes(b"x" * host.HOST_LOG_MAX_BYTES)
        host.append_log(self.state, logfile.name, "after rotation\n")
        self.assertEqual(logfile.read_text(), "after rotation\n")
        self.assertFalse(host.tick_has_work('{"runs": [], "remaining_due": 0}'))
        self.assertTrue(host.tick_has_work('{"runs": [{"job": "weekly"}]}'))

    def test_unsupported_host_fails_closed(self):
        with patch.object(host.sys, "platform", "unsupported"):
            with self.assertRaisesRegex(ValueError, "No unsandboxed run"):
                host.sandbox_command(self.state, self.config, self.drop, "-c", "raise SystemExit(1)")

    def test_host_data_rejects_project_paths(self):
        project = self.root / "other project"
        project.mkdir()
        (project / ".git").write_text("gitdir: relative fixture")
        with self.assertRaisesRegex(ValueError, "outside Git and AAPF projects"):
            host.load_paths(project / "empty state", self.config)
        with self.assertRaisesRegex(ValueError, "outside Git and AAPF projects"):
            host.load_paths(ROOT / "tests", self.config)
        drop = project / "metrics"
        drop.mkdir()
        self.config.write_text(json.dumps({"drop_dir": str(drop)}))
        with self.assertRaisesRegex(ValueError, "outside Git and AAPF projects"):
            host.load_paths(self.state, self.config)

    def test_notifies_only_important_alerts_once(self):
        (self.state / "alerts.json").write_text(json.dumps({
            "one": {"reason": "프로젝트 업데이트 검토", "details": {"private": "do not send"}},
            "ordinary": {"reason": "정기 작업 완료"},
        }))
        with patch.object(host, "local_notification", return_value=True) as notify:
            self.assertEqual(host.deliver_alerts(self.state), 1)
            self.assertEqual(host.deliver_alerts(self.state), 0)
            notify.assert_called_once_with("프로젝트 업데이트 검토")

    def test_reentrant_notification_does_not_duplicate_delivery(self):
        (self.state / "alerts.json").write_text(json.dumps({"one": {"reason": "중요 자료 확인"}}))

        def accept(_reason):
            self.assertEqual(host.deliver_alerts(self.state), 0)
            return True

        with patch.object(host, "local_notification", side_effect=accept) as notify:
            self.assertEqual(host.deliver_alerts(self.state), 1)
            notify.assert_called_once()

    @unittest.skipUnless(sys.platform == "darwin" and host.SANDBOX.is_file(), "requires sandbox-exec")
    def test_actual_read_write_and_network_boundaries(self):
        inbox = self.drop / "fixture"
        inbox.mkdir()
        metric = inbox / "f61863b2-acd4-4ffe-8bb7-6e4d0ac3d5c3.json"
        metric.write_bytes(b"allowed metric")
        other_format = inbox / "unstructured.log"
        other_format.write_bytes(b"not a registered format")
        unrelated = self.root / "unrelated credentials"
        unrelated.write_bytes(b"must not read or modify")
        link = self.drop / "link"
        link.symlink_to(unrelated)
        script = """
import errno, json, os, socket, ssl, sys
from pathlib import Path
from zoneinfo import ZoneInfo


def denied(action):
    try:
        action()
    except PermissionError as err:
        assert err.errno in {errno.EACCES, errno.EPERM}
    else:
        raise AssertionError('sandbox unexpectedly permitted operation')


config, metric, unrelated, link, other_format = map(Path, sys.argv[1:6])
assert config.read_text().startswith('{')
assert metric.read_bytes() == b'allowed metric'
assert Path(sys.argv[6]).read_text().strip()
repo = Path(sys.argv[6]).parent
sys.path.insert(0, str(repo / 'scripts'))
from centralqa.paths import validate_layout
drop = Path(json.loads(config.read_text())['drop_dir'])
assert validate_layout(Path.cwd(), config, drop, repo) == (Path.cwd(), config, drop)
assert ZoneInfo('Asia/Seoul')
assert ssl.create_default_context().get_ca_certs()
assert 'GH_TOKEN' not in os.environ
denied(unrelated.read_bytes)
denied(link.read_bytes)
denied(other_format.read_bytes)
denied(lambda: unrelated.write_bytes(b'oops'))
denied(lambda: metric.write_bytes(b'oops'))
denied(lambda: config.write_bytes(b'oops'))
with socket.socket() as client:
    denied(lambda: client.connect(('127.0.0.1', int(sys.argv[7]))))
Path('status.json').write_bytes(b'allowed state')
"""
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            port = str(listener.getsockname()[1])
            command = host.sandbox_command(
                self.state, self.config, self.drop, "-c", script,
                str(self.config), str(metric), str(unrelated), str(link), str(other_format),
                str(ROOT / "VERSION"), port,
            )
            result = subprocess.run(command, cwd=self.state, env=host.private_environment(self.state),
                                    capture_output=True, text=True, timeout=20)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.state / "status.json").read_bytes(), b"allowed state")
        self.assertEqual(unrelated.read_bytes(), b"must not read or modify")


if __name__ == "__main__":
    unittest.main()
