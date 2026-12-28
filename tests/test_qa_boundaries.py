"""Independent TEST-QA checks. These intentionally corrupt only synthetic fixtures."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from uuid import uuid4
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
sys.path.insert(0, str(ROOT/"skills/aapf-knowledge"))
from centralqa import metrics, paths, runner
import wiki

def call(args,timeout=20,**kw):
    return subprocess.run([sys.executable, "-B"] + list(map(str,args)), capture_output=True, text=True, timeout=timeout, **kw)

@unittest.skipUnless(os.name == "posix", "filesystem boundary fixtures require POSIX")
class BaselineBoundaryTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="test-qa-fixture-")
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve()
        self.state=self.root/"state"
        self.state.mkdir(mode=0o700)
        self.drop=self.root/"drop"
        self.drop.mkdir(mode=0o700)
        (self.drop/"demo").mkdir(mode=0o700)
        self.config={"projects":{"demo":{"enabled":True}},"drop_dir":str(self.drop),"timezone":"Asia/Seoul"}
        self.cfg=self.root/"config.json"
        self.cfg.write_text(json.dumps(self.config))
    def test_metric_duplicate_id_conflict(self):
        one={"schema_version":1,"event_id":str(uuid4()),"kind":"version","recorded_at":"2026-12-28T00:00:00Z","version":"3.3.0","status":"installed"}
        self.assertEqual(metrics.export_event(one,"demo",self.drop)["status"],"published")
        self.assertEqual(metrics.export_event(one,"demo",self.drop)["status"],"duplicate")
        with self.assertRaises(metrics.MetricsError):
            metrics.export_event({**one,"version":"9.0.0"},"demo",self.drop)
        self.assertEqual(metrics.collect(self.config,self.state)["accepted"],1)
        self.assertEqual(metrics.collect(self.config,self.state)["duplicates"],1)
    def test_metric_invalid_events(self):
        one={"schema_version":1,"event_id":str(uuid4()),"kind":"version","recorded_at":"2026-12-28T00:00:00Z","version":"3.3.0","status":"installed"}
        malformed=[b'{"kind":"x","kind":"y"}',b"\xff\x00", "not JSON", {**one,"schema_version":True}, {**one,"event_id":"../leak"}, {**one,"raw_transcript":"SYNTHETIC secret"}, {**one,"recorded_at":"2026-02-31T00:00:00Z"}, {**one,"version":"01.2.3"}, {**one,"status":"unknown"}, str("a"*100_000)]
        for value in malformed:
            with self.subTest(value=repr(value)[:80]):
                with self.assertRaises(metrics.MetricsError):
                    metrics.export_event(value,"demo",self.drop)
        self.assertEqual(list((self.drop/"demo").iterdir()),[])
    def test_metric_symlink_fifo_hardlink_rejected(self):
        event={"schema_version":1,"event_id":str(uuid4()),"kind":"version","recorded_at":"2026-12-28T00:00:00Z","version":"3.3.0","status":"installed","project":"demo"}
        outside=self.root/"private.json"
        outside.write_text(json.dumps(event))
        before=outside.read_bytes()
        p=self.drop/"demo"/(str(uuid4())+".json")
        p.symlink_to(outside)
        os.link(outside,self.drop/"demo"/(str(uuid4())+".json"))
        os.mkfifo(self.drop/"demo"/(str(uuid4())+".json"))
        agg=metrics.collect(self.config,self.state)
        self.assertEqual(agg["rejected"],3)
        self.assertEqual(agg["accepted"],0)
        self.assertEqual(outside.read_bytes(),before)
    def test_init_refuses_alias_and_project(self):
        project=self.root/"unrelated"
        project.mkdir(); (project/".git").mkdir()
        alias=self.root/"alias";alias.symlink_to(project,target_is_directory=True)
        for state in (alias,project/"sub"):
            with self.subTest(state=state):
                with self.assertRaises(ValueError):
                    runner.initialize(state,self.root/"new.json",self.drop,ROOT)
                self.assertEqual(list(project.iterdir()),[project/".git"])
    def test_manual_cli_refuses_alias_to_other_project(self):
        project=self.root/"other project";project.mkdir(); (project/".git").mkdir()
        alias=self.root/"alias";alias.symlink_to(project,target_is_directory=True)
        c=call([ROOT/"scripts/central_qa.py","--state",alias,"--config",self.cfg,"status"])
        self.assertNotEqual(c.returncode,0,c.stdout)
        self.assertEqual(list(project.iterdir()),[project/".git"])
    def test_metrics_accepts_test_qa_role(self):
        event={"schema_version":1,"kind":"usage","event_id":str(uuid4()),"started_at":"2026-12-28T01:00:00Z","ended_at":"2026-12-28T01:05:00Z","provider":"openai","account":"acct-0000000000000001","plan":"plus","model":"gpt-6.2-sol","effort":"high","role":"TEST-QA","scope":"agent","tokens":{"input":100,"output":10,"cache_read":0,"cache_write":0,"reasoning":0},"task_type":"testing","outcome":"success"}
        self.assertEqual(metrics.export_event(event,"demo",self.drop)["status"],"published")
        self.assertEqual(metrics.collect(self.config,self.state)["accepted"],1)
        report=metrics.analyze(self.state,"2026-12-29T00:00:00Z",2)
        self.assertEqual(report["usage_events"],1)
        self.assertIn("TEST-QA",json.dumps(report))
    def test_quality_metrics_minimal_and_deduplicated(self):
        one={"schema_version":1,"kind":"quality","event_id":str(uuid4()),"recorded_at":"2026-12-28T00:00:00Z","test_kind":"mutation","status":"FAIL"}
        self.assertEqual(metrics.export_event(one,"demo",self.drop)["status"],"published")
        self.assertEqual(metrics.export_event(one,"demo",self.drop)["status"],"duplicate")
        for bad in ({**one,"status":"FIX_VERIFIED"},{**one,"test_kind":"unverified"},{**one,"stdout":"SYNTHETIC project output"},{**one,"path":"/not/allowed"}):
            with self.subTest(bad=bad):
                with self.assertRaises(metrics.MetricsError):
                    metrics.export_event(bad,"demo",self.drop)
        self.assertEqual(metrics.collect(self.config,self.state)["accepted"],1)
        report=metrics.analyze(self.state,"2026-12-29T00:00:00Z",2)
        self.assertEqual(report["quality_observations"],[{"project":"demo","test_kind":"mutation","status":"FAIL","count":1}])
        self.assertNotIn("SYNTHETIC",json.dumps(report))

    def test_central_state_lock(self):
        with runner.state_lock(self.state) as acquired:
            self.assertTrue(acquired)
            self.assertEqual(runner.dispatch(self.state,self.config,"tick"),{"status":"busy"})

@unittest.skipUnless(os.name == "posix", "filesystem boundary fixtures require POSIX")
class WikiBoundaryTest(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(prefix="test-qa-wiki-")
        self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name).resolve();self.home=self.root/"home";self.home.mkdir()
        wiki.scan(self.home,"demo",False)
        self.meta={"type":"decision","locator":"docs/test","revision":"1","evidence":"test passed","value":"fixture","verified":True,"shareable":True,"significant":True}
    def card(self,path,meta,body="fixture"):
        path.write_text(json.dumps(meta)+"\n"+body)
    def test_wiki_policy_and_send_never_contact_without_enable(self):
        p=self.home/"project"/"card.md";self.card(p,self.meta)
        (self.home/"policy.json").write_text(json.dumps({"enabled":False,"repo":"demo/vault"}))
        with patch.object(wiki,"submit",side_effect=AssertionError("mock network should not invoke")) as network:
            wiki.scan(self.home,"demo",False)
            with self.assertRaises(SystemExit):
                wiki.scan(self.home,"demo",True)
            self.assertEqual(network.call_count,0)
    def test_wiki_deliberately_bad(self):
        p=self.home/"project"/"card.md"
        for meta,body in [(dict(self.meta,verified=False),"fixture"),(dict(self.meta,shareable=False),"fixture"),(dict(self.meta,significant=False),"fixture"),(self.meta,"password=fixture"),(dict(self.meta,evidence=""),"fixture"),(self.meta,""),(self.meta,"X"*70000)]:
            with self.subTest(meta=meta,body=body[:15]):
                self.card(p,meta,body)
                with self.assertRaises(ValueError):wiki.select(p,"project")
    def test_wiki_stage_refuses_duplicate_and_symlink(self):
        doc=b"synthetic project knowledge"
        batch="project-fixture"
        source={"locator":"docs/demo","revision":"1"}
        wiki.stage(self.root,"demo",batch,doc,source)
        with self.assertRaises(FileExistsError):
            wiki.stage(self.root,"demo",batch,doc,source)
        out=self.root/"unrelated";out.mkdir()
        (self.root/"llm_wiki_project/raw/inbox/linked").symlink_to(out,target_is_directory=True)
        with self.assertRaises(ValueError):
            wiki.stage(self.root,"linked",batch,doc,source)
        self.assertEqual(list(out.iterdir()),[])
    def test_wiki_queue_refuses_root_symlink(self):
        outside=self.root/"outside";outside.mkdir()
        alias=self.root/"alias";alias.symlink_to(outside,target_is_directory=True)
        with self.assertRaises((ValueError,SystemExit,OSError)):
            wiki.scan(alias,"demo",False)
        self.assertEqual(list(outside.iterdir()),[])
    def test_wiki_refuses_hardlink_source(self):
        target=self.root/"source.md";self.card(target,self.meta)
        hardlink=self.home/"project"/"hardlink.md";os.link(target,hardlink)
        with self.assertRaises((ValueError,SystemExit,OSError)):
            wiki.select(hardlink,"project")

if __name__=="__main__":
    unittest.main(verbosity=2)
