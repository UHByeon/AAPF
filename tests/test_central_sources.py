import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from datetime import datetime, timezone
from urllib.error import HTTPError


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from centralqa import sources


NOW = datetime(2026, 12, 23, 2, 0, tzinfo=timezone.utc)
LATER = NOW.replace(hour=8)
PAPER = "https://arxiv.org/abs/2612.12001v1"
GITHUB = "https://github.com/openai/codex/releases/tag/v1.0"
VALIDATORS = {"etag": '"example"', "last_modified": "Wed, 23 Dec 2026 02:00:00 GMT"}
CLAUDE = {
    "id": "claude", "kind": "rss", "url": "https://claude.com/changelog/rss.xml",
    "modes": ["six-hour", "research"],
}
PAPERS = {
    "id": "arxiv-ai", "kind": "arxiv", "url": "https://rss.arxiv.org/rss/cs.AI",
    "modes": ["research"],
}
CODEX = {
    "id": "codex", "kind": "github",
    "url": "https://api.github.com/repos/openai/codex/releases?per_page=5",
    "modes": ["six-hour", "research"],
}
DOCS = {
    "id": "orca-docs", "kind": "docs", "url": "https://orca.dev/docs/cli/orchestration",
    "title": "Orca Orchestration", "modes": ["research"],
}


def rss(*items):
    rows = [
        f"<item><title>{title}</title><link>{url}</link>"
        f"<pubDate>Wed, 23 Dec 2026 00:00:00 GMT</pubDate>"
        f"<description>{value}</description></item>"
        for title, url, value in items
    ]
    return ("<rss><channel>" + "".join(rows) + "</channel></rss>").encode()


class SourceCollectionTests(unittest.TestCase):
    def setUp(self):
        temporary = TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.state = Path(temporary.name) / "private"

    def check(self, config, mode="research", now=NOW):
        return sources.collect({"sources": config}, self.state, mode, now)

    def test_vetted_default_template(self):
        template = json.loads((ROOT / "templates" / "central-qa-sources.json").read_bytes())
        actual = [sources.check_source(source) for source in template["sources"]]
        self.assertEqual({source["kind"] for source in actual}, {"arxiv", "docs", "github", "rss", "version"})
        self.assertTrue(any("six-hour" in source["modes"] for source in actual))
        self.assertTrue(all("research" in source["modes"] for source in actual))

    def test_bounded_unreviewed_metadata_and_mode_filter(self):
        feed = rss(("New Claude feature", "https://claude.com/changelog/new", "External prose"))
        with patch.object(sources, "fetch", return_value=(feed, VALIDATORS, "application/rss+xml")) as fetch:
            result = self.check([CLAUDE, PAPERS], mode="six-hour")

        self.assertEqual(fetch.call_count, 1)
        [item] = result["items"]
        self.assertEqual(item["published_at"], "2026-12-23T00:00:00Z")
        self.assertEqual(item["collected_at"], "2026-12-23T02:00:00Z")
        self.assertEqual(item["first_seen_at"], item["collected_at"])
        self.assertEqual(item["review_status"], "unreviewed")
        self.assertTrue(all(value is None for value in item["analysis"].values()))
        self.assertNotIn("External prose", (self.state / "sources.json").read_text())
        self.assertNotIn("External prose", json.dumps(result))

    def test_conditional_repeat_and_changed_revision(self):
        first = rss(("One", "https://claude.com/changelog/item", "old notes"))
        updated = rss(("One", "https://claude.com/changelog/item", "new notes"))
        old_response = (first, VALIDATORS, "application/rss+xml")
        with patch.object(sources, "fetch", side_effect=[
            old_response, (None, {}, None), old_response,
            (updated, VALIDATORS, "application/rss+xml"), old_response,
        ]) as fetch:
            [original] = self.check([CLAUDE])["items"]
            unchanged_cache = (self.state / "sources.json").read_bytes()
            second = self.check([CLAUDE], now=LATER)
            self.assertEqual(second["sources"][0]["status"], "not_modified")
            self.assertEqual((self.state / "sources.json").read_bytes(), unchanged_cache)
            self.assertEqual(fetch.call_args.args[1]["etag"], '"example"')
            self.assertEqual(self.check([CLAUDE])["items"], [])
            [observed] = self.check([CLAUDE], now=LATER)["items"]
            self.assertEqual(observed["first_seen_at"], original["first_seen_at"])
            self.assertNotEqual(observed["revision"], original["revision"])
            self.assertEqual(self.check([CLAUDE])["items"], [])

    def test_arxiv_relevant_revision_and_original(self):
        first = rss(("Coding agent evaluation", PAPER, "evidence"), ("Geometry", PAPER, "irrelevant"))
        later = rss(("Coding agent evaluation", PAPER[:-1] + "2", "evidence"))
        with patch.object(sources, "fetch", side_effect=[
            (first, VALIDATORS, "application/rss+xml"), (later, VALIDATORS, "application/rss+xml"),
        ]):
            [old] = self.check([PAPERS])["items"]
            [new] = self.check([PAPERS], now=LATER)["items"]
        self.assertEqual(old["url"], PAPER)
        self.assertEqual(new["url"], PAPER[:-1] + "2")
        self.assertEqual(new["first_seen_at"], old["first_seen_at"])
        self.assertNotEqual(new["revision"], old["revision"])

    def test_github_scope_and_docs_revision(self):
        public_release = {
            "name": "Candidate", "html_url": GITHUB, "published_at": "2026-12-23T02:00:00Z",
            "draft": False, "body": "Release notes", "assets": [{"browser_download_url": "none"}],
        }
        releases = [
            {**public_release, "html_url": "https://github.com/other/tool/releases/tag/v1.0"},
            {**public_release, "draft": True},
            public_release,
        ]
        responses = {
            CODEX["id"]: (json.dumps(releases).encode(), VALIDATORS, "application/json"),
            DOCS["id"]: (
                b"<nav>dynamic nav</nav><article>v1 <script>bad</script></article>",
                VALIDATORS, "text/html",
            ),
        }

        def fetch(source, previous):
            return responses[source["id"]]

        with patch.object(sources, "fetch", side_effect=fetch):
            [release, docs] = self.check([CODEX, DOCS])["items"]
            self.assertEqual(release["url"], GITHUB)
            self.assertEqual(docs["title"], "Orca Orchestration")
            self.assertIsNone(docs["published_at"])
            responses[DOCS["id"]] = (
                b"<nav>another nav</nav><article>v1 <script>different</script></article>",
                VALIDATORS, "text/html",
            )
            self.assertEqual(self.check([CODEX, DOCS])["items"], [])
            responses[DOCS["id"]] = (
                b"<article>new orchestrator documentation</article>", VALIDATORS, "text/html",
            )
            self.assertEqual([item["source_id"] for item in self.check([CODEX, DOCS])["items"]], [DOCS["id"]])

    def test_error_keeps_cache_and_discloses_no_raw_response(self):
        first = rss(("Claude", "https://claude.com/changelog/new", "news"))
        with patch.object(sources, "fetch", side_effect=[
            (first, VALIDATORS, "application/rss+xml"),
            (b"<!DOCTYPE rss><rss><channel/></rss>", {}, "application/rss+xml"),
        ]):
            self.check([CLAUDE])
            before = (self.state / "sources.json").read_bytes()
            result = self.check([CLAUDE])
        self.assertEqual(result["items"], [])
        self.assertEqual(result["sources"][0]["error"], "unsupported_xml")
        self.assertEqual(before, (self.state / "sources.json").read_bytes())

    def test_credentials_and_unapproved_destinations_fail_before_network(self):
        invalid = [
            "https://user:pass@claude.com/changelog/rss.xml",
            "https://claude.com/changelog/rss.xml?token=unexpected",
            "https://127.0.0.1/feed.xml",
            "file:///tmp/feed.xml",
        ]
        with patch.object(sources, "fetch") as fetch:
            for url in invalid:
                with self.subTest(url=url), self.assertRaisesRegex(sources.SourceError, "unapproved_source_url"):
                    self.check([{**CLAUDE, "url": url}])
            fetch.assert_not_called()

    def test_http_redirect_refusal_and_conditional_headers(self):
        error = HTTPError(CLAUDE["url"], 302, "moved", {"Location": "https://outside.invalid"}, None)
        with patch.object(sources, "trust_context"), patch.object(sources, "build_opener") as build:
            build.return_value.open.side_effect = error
            with self.assertRaisesRegex(sources.SourceError, "redirect_blocked"):
                sources.fetch(CLAUDE, VALIDATORS)
        request = build.return_value.open.call_args.args[0]
        self.assertEqual(request.get_header("If-none-match"), '"example"')
        self.assertNotIn("Authorization", request.headers)

    def test_http_response_size_limit(self):
        with patch.object(sources, "trust_context"), patch.object(sources, "build_opener") as build:
            response = build.return_value.open.return_value.__enter__.return_value
            response.headers = {"Content-Length": str(sources.MAX_BYTES + 1)}
            with self.assertRaisesRegex(sources.SourceError, "response_too_large"):
                sources.fetch(CLAUDE, {})
            response.read1.assert_not_called()


    def test_aapf_main_version_validates_and_deduplicates(self):
        aapf = {
            "id": "aapf-main-version", "kind": "version", "url": sources.AAPF_VERSION_URL,
            "modes": ["six-hour", "research"],
        }
        with patch.object(sources, "fetch", side_effect=[
            (b"3.2.0\n", VALIDATORS, "text/plain"),
            (b"3.2.0\n", {}, "text/plain"),
            (b"3.3.0\n", VALIDATORS, "text/plain"),
            (b"not a version", VALIDATORS, "text/plain"),
        ]):
            [old] = self.check([aapf], mode="six-hour")["items"]
            self.assertEqual(old["url"], sources.AAPF_SOURCE_URL)
            self.assertIsNone(old["published_at"])
            self.assertEqual(self.check([aapf])["items"], [])
            [new] = self.check([aapf])["items"]
            self.assertIn("3.3.0", new["title"])
            err = self.check([aapf])
            self.assertEqual(err["sources"][0]["error"], "invalid_aapf_version")
            self.assertEqual(err["items"], [])


    def test_recent_leads_recover_without_run_report(self):
        first = rss(("Claude release", "https://claude.com/changelog/test", "public notes"))
        with patch.object(sources, "fetch", side_effect=[
            (first, VALIDATORS, "application/rss+xml"), (None, {}, None),
        ]):
            initial = self.check([CLAUDE])["items"]
            self.assertEqual(self.check([CLAUDE], now=LATER)["items"], [])
        self.assertFalse((self.state / "reports").exists())
        self.assertEqual(sources.recent_leads(self.state, NOW), initial)
        self.assertEqual(sources.recent_leads(self.state, LATER), [])
        self.assertLessEqual((self.state / "sources.json").stat().st_size, sources.MAX_BYTES)


if __name__ == "__main__":
    unittest.main()
