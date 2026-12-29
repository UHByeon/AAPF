"""Offline outbox regressions for card size, classification and review."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOLS = Path(__file__).resolve().parents[1] / "skills/aapf-knowledge"
sys.path.insert(0, str(TOOLS))
import wiki


def card(text, **changes):
    meta = dict(type="lesson", locator="fixture/example", revision="r1",
                evidence="local comparison", value="repeatable",
                verified=True, shareable=True, reusable=True)
    return (json.dumps(meta | changes) + "\n" + text).encode()


class WikiCardTests(unittest.TestCase):
    def setUp(self):
        with tempfile.NamedTemporaryFile(suffix=".md", delete=False) as file:
            self.path = Path(file.name)
        self.addCleanup(self.path.unlink, missing_ok=True)

    def select(self, data):
        self.path.write_bytes(data)
        return wiki.select(self.path, "knowledge")

    def test_continuous_text_at_byte_limit(self):
        data = card("경계").ljust(65536, b"x")
        self.path.write_bytes(data)
        # Bound the regression test itself, including a fresh interpreter launch.
        check = subprocess.run([
            sys.executable, "-I", "-B", "-c",
            "import sys, pathlib; sys.path.insert(0, sys.argv[1]); import wiki; "
            "print(wiki.select(pathlib.Path(sys.argv[2]), 'knowledge')[0])",
            str(TOOLS), str(self.path),
        ], capture_output=True, timeout=5, check=True)
        self.assertRegex(check.stdout.strip(), rb"^knowledge-[a-f0-9]{32}$")
        with self.assertRaisesRegex(ValueError, "blocked"):
            self.select(data + b"x")

    def test_contact_filter_preserves_matches(self):
        for text in ("a@example.invalid", "사용자+소식@example.invalid",
                     "(a.b-c+tag@example.invalid)", "x" * 64000 + "@example.invalid",
                     "일반 내용\n이메일 = abc@example.invalid"):
            with self.subTest(length=len(text)), self.assertRaisesRegex(ValueError, "blocked"):
                self.select(card(text))
        with self.assertRaisesRegex(ValueError, "blocked"):
            self.select(card("body", evidence="mail@example.invalid"))
        for text in ("@example.invalid", "ordinary text", "a@example", "a + b"):
            with self.subTest(text=text):
                self.assertTrue(self.select(card(text))[0].startswith("knowledge-"))

    def test_revision_dedup_and_review(self):
        first = self.select(card("same body"))[0]
        self.assertEqual(first, self.select(card("same body", revision="r2"))[0])
        self.assertNotEqual(first, self.select(card("new body"))[0])
        for change in (dict(verified=False), dict(shareable=False), dict(reusable=False),
                       dict(evidence="")):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.select(card("same body", **change))


if __name__ == "__main__":
    unittest.main()
