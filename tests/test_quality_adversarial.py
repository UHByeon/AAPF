"""Independent adversarial checks for v3.4's verification runner, only temporary synthetic repositories."""
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

ROOT=Path(__file__).resolve().parents[1]
TOOL=ROOT/"skills/aapf-qa/verify.py"
DEFAULT_PLAN={
    "schema_version":1,
    "intent":"INTENT.md",
    "limits":{"max_cases":24,"max_seconds":900,"max_output_bytes":65536,"max_rounds":3},
    "cases":[{"id":"case-id","kind":"negative","criterion":"Expected behavior for synthetic fixture","argv":["python3","tests/check.py"],"timeout":5,"scope":"fixture","expect":{"exit":0,"stdout_contains":"MARK"}}]
}

def invoke(argv,**kw):
    return subprocess.run([str(x) for x in argv],capture_output=True,text=True,timeout=30,**kw)
@unittest.skipUnless(os.name == "posix", "trusted-local runner fixtures require POSIX")
class VerifyAttackTest(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="test-qa-verify-")
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name).resolve()
        self.repo=self.root/"project space";self.repo.mkdir()
        self.git("init","-q")
        self.git("config","user.email","qa-fixture@example.invalid")
        self.git("config","user.name","QA fixture")
        self.git("config","commit.gpgsign","false")
        (self.repo/"INTENT.md").write_text("# Synthetic approved scenario\n")
        (self.repo/"tests").mkdir()
        self.plan=copy.deepcopy(DEFAULT_PLAN)
        self.case_file=self.repo/"tests/check.py"
        self.case_file.write_text("print('MARK')\n")
    def git(self,*cmd):
        c=invoke(["git","-C",self.repo,*cmd])
        self.assertEqual(c.returncode,0,c.stderr)
        return c.stdout.strip()
    def commit(self,plan=None):
        p=self.repo/"tests/aapf-verification.json"
        p.write_text(json.dumps(self.plan if plan is None else plan))
        self.plan_hash=hashlib.sha256(p.read_bytes()).hexdigest()
        self.git("add","--all");self.git("commit","-qm","fixture")
        self.rev=self.git("rev-parse","HEAD")
        return self.rev
    def cli(self,*args):
        return invoke([sys.executable,"-B",TOOL,"--project",self.repo,*args])
    def status(self,c):
        try: return json.loads(c.stdout)
        except (ValueError,TypeError): return {}
    def run_plan(self,approved=None,revision=None,backend="trusted-local",extra=()):
        return self.cli("run","--revision",revision or self.rev,"--approve-plan",self.plan_hash if approved is None else approved,"--backend",backend,*extra)
    def assert_refused(self,c):
        self.assertNotEqual(c.returncode,0,(c.stdout,c.stderr))
    def test_valid_plan_inspect_and_run(self):
        self.commit()
        c=self.cli("inspect","--revision",self.rev);self.assertEqual(c.returncode,0,c.stderr)
        c=self.run_plan();self.assertEqual(c.returncode,0,c.stderr)
        self.assertEqual(self.status(c)["status"],"PASS")
    def test_unapproved_hash_refused(self):
        self.commit();self.assert_refused(self.run_plan("0"*64))
    def test_mutated_expectation_not_pass_by_exit_alone(self):
        self.case_file.write_text("print('wrong result')\n")
        self.commit();self.assert_refused(self.run_plan())
    def test_wrong_exit_not_pass_by_marker_alone(self):
        self.case_file.write_text("print('MARK'); raise SystemExit(3)\n")
        self.commit();self.assert_refused(self.run_plan())
    def test_expected_failure_exact_status(self):
        self.case_file.write_text("print('MARK'); raise SystemExit(3)\n")
        self.plan["cases"][0]["expect"]["exit"]=3
        self.commit();c=self.run_plan();self.assertEqual(c.returncode,0,c.stderr)
    def test_original_worktree_dirty_is_not_tested(self):
        self.case_file.write_text("raise SystemExit(3)\n")
        self.commit();self.case_file.write_text("print('MARK')\n")
        # Refusal or failed test from committed snapshot both meet fail-closed invariant.
        self.assert_refused(self.run_plan())
        self.assertEqual(self.case_file.read_text(),"print('MARK')\n")
    def test_duplicate_and_boolean_case_fields_refused(self):
        # Duplicate IDs and boolean limits should not be coerced to integers.
        for mut in ("duplicate","bool_timeout","bool_exit","zero_limit","path_traversal","wrong_scope","abs_argv"):
            with self.subTest(mut=mut):
                plan=copy.deepcopy(DEFAULT_PLAN)
                case=plan["cases"][0]
                if mut=="duplicate":plan["cases"].append(copy.deepcopy(case))
                elif mut=="bool_timeout":case["timeout"]=True
                elif mut=="bool_exit":case["expect"]["exit"]=False
                elif mut=="zero_limit":plan["limits"]["max_cases"]=0
                elif mut=="path_traversal":case["argv"]=["python3","../check.py"]
                elif mut=="wrong_scope":case["scope"]="production"
                else:case["argv"]=["python3",str(self.root/"outside.py")]
                self.commit(plan)
                self.assert_refused(self.run_plan())
    def test_timeout_refused(self):
        self.case_file.write_text("import time; print('MARK',flush=True); time.sleep(10)\n")
        self.plan["cases"][0]["timeout"]=1
        self.commit()
        start=time.monotonic();self.assert_refused(self.run_plan());self.assertLess(time.monotonic()-start,8)
    def test_timeout_kills_descendant(self):
        marker=self.root/"sentinel.txt"
        child="import time; from pathlib import Path; time.sleep(4); Path("+repr(str(marker))+").write_text('escaped')"
        self.case_file.write_text("import sys,subprocess,time; subprocess.Popen([sys.executable,'-c',"+repr(child)+"]); print('MARK',flush=True); time.sleep(10)\n")
        self.plan["cases"][0]["timeout"]=1
        self.commit();self.assert_refused(self.run_plan())
        time.sleep(5)
        self.assertFalse(marker.exists(),"descendant survived timeout")
    def test_symlink_case_input_refused(self):
        outside=self.root/"outside.py";outside.write_text("print('MARK')\n")
        self.case_file.unlink();self.case_file.symlink_to(outside)
        self.commit()
        self.assert_refused(self.run_plan())
    def test_output_growth_limit(self):
        self.case_file.write_text("print('x'*131072); print('MARK')\n")
        self.plan["limits"]["max_output_bytes"]=1024
        self.commit()
        self.assert_refused(self.run_plan())
    def test_git_revision_injection(self):
        self.commit()
        for rev in ("HEAD","../../","--all","-n1",self.rev[:8]):
            with self.subTest(rev=rev):
                self.assert_refused(self.run_plan(revision=rev))
    def test_unvalidated_docker_image_refused(self):
        self.commit()
        self.assert_refused(self.run_plan(backend="docker",extra=("--image","user-controlled:latest")))
    def test_ops_dir_link_not_followed(self):
        self.commit()
        external=self.root/"unrelated";external.mkdir()
        (self.repo/".ops").symlink_to(external,target_is_directory=True)
        self.assert_refused(self.run_plan())
        self.assertEqual(list(external.iterdir()),[])

    def evidence(self,c):
        data=self.status(c)
        self.assertIn("run_id",data,(c.stdout,c.stderr))
        return data,self.repo/".ops/aapf/quality/runs"/data["run_id"]

    def gate(self,data,rev=None):
        return self.cli("gate","--run-id",data["run_id"],"--revision",rev or self.rev)

    def test_stale_and_tampered_gate_refused(self):
        self.commit()
        c=self.run_plan();self.assertEqual(c.returncode,0,c.stderr)
        data,folder=self.evidence(c)
        self.assertEqual(self.gate(data).returncode,0)
        (folder/"case-id-0.stdout").write_bytes(b"forged MARK")
        self.assert_refused(self.gate(data))
        self.case_file.write_text("print('other commit')\n")
        self.commit()
        self.assert_refused(self.gate(data))

    def test_forged_failed_result_not_counted(self):
        self.case_file.write_text("print('wrong')\n")
        self.commit()
        c=self.run_plan();self.assert_refused(c);data,folder=self.evidence(c)
        # Forge only the *observational quality record*, not any true successful execution.
        data["status"]="PASS";data["cases"][0]["status"]="PASS"
        data["cases"][0]["samples"][0]["status"]="PASS"
        (folder/"run.json").write_text(json.dumps(data))
        self.assert_refused(self.gate(data))
        self.assert_refused(self.cli("quality-events","--run-id",data["run_id"]))

    def test_valid_quality_event_no_sensitive_content(self):
        self.commit()
        c=self.run_plan();self.assertEqual(c.returncode,0,c.stderr);data,folder=self.evidence(c)
        event=self.cli("quality-events","--run-id",data["run_id"])
        self.assertEqual(event.returncode,0,event.stderr)
        payload=self.status(event)
        self.assertIsInstance(payload,list)
        self.assertEqual(len(payload),1)
        self.assertNotIn("MARK",event.stdout)
        self.assertNotIn(str(self.repo),event.stdout)
        self.assertEqual(payload[0]["status"],"PASS")
        self.assertEqual(payload,self.status(self.cli("quality-events","--run-id",data["run_id"])))

    def test_duplicate_json_key_refused(self):
        self.commit()
        plan=self.repo/"tests/aapf-verification.json"
        plan.write_text('{"schema_version": 1, '+plan.read_text()[1:])
        self.plan_hash=hashlib.sha256(plan.read_bytes()).hexdigest()
        self.git("add","--all");self.git("commit","-qm","duplicate key")
        self.rev=self.git("rev-parse","HEAD")
        self.assert_refused(self.run_plan())

    def test_sandbox_not_emulated_by_local_backend(self):
        self.plan["cases"][0]["scope"]="sandbox"
        self.commit()
        c=self.run_plan();self.assert_refused(c);data,_=self.evidence(c)
        self.assertEqual(data["cases"][0]["status"],"BLOCKED",data)

    def test_mutation_requires_working_baseline_and_nonzero(self):
        case=copy.deepcopy(self.plan["cases"][0])
        case.update(id="mutant",kind="mutation",baseline="missing",scope="sandbox",expect={"exit":1,"stdout_contains":"MARK"})
        self.plan["cases"].append(case)
        self.commit();self.assert_refused(self.run_plan())
        case["baseline"]="case-id";case["expect"]["exit"]=0
        self.commit();self.assert_refused(self.run_plan())
        case["expect"]["exit"]=1
        self.case_file.write_text("print('WRONG')\n")
        self.commit();c=self.run_plan();self.assert_refused(c);data,_=self.evidence(c)
        self.assertEqual(data["cases"][1]["status"],"BLOCKED")
        self.assertEqual(data["cases"][1]["reason"],"baseline-not-passed")

    def test_performance_oracle_duplicate_and_out_of_range(self):
        self.plan["cases"][0].update(kind="performance",samples=2,metric={"name":"latency","unit":"ms","operator":"<=","target":5})
        for scenario in ("bad", "duplicate","valid"):
            with self.subTest(scenario=scenario):
                output={"bad":"AAPF_METRIC latency 6","duplicate":"AAPF_METRIC latency 2\nAAPF_METRIC latency 3","valid":"AAPF_METRIC latency 4"}[scenario]
                self.case_file.write_text("print('MARK'); print("+repr(output)+")\n")
                self.commit()
                c=self.run_plan()
                if scenario=="valid":
                    self.assertEqual(c.returncode,0,c.stderr)
                    data,_=self.evidence(c);self.assertEqual(self.gate(data).returncode,0)
                else:self.assert_refused(c)

    def test_each_case_has_fresh_source_tree(self):
        self.case_file.write_text("from pathlib import Path; p=Path('state'); assert not p.exists(); p.write_text('state'); print('MARK')\n")
        second=copy.deepcopy(self.plan["cases"][0]);second["id"]="second"
        self.plan["cases"].append(second);self.commit()
        c=self.run_plan();self.assertEqual(c.returncode,0,c.stderr)
        self.assertFalse((self.repo/"state").exists())

    def test_concurrent_runner_lock_fail_closed(self):
        self.case_file.write_text("import time; time.sleep(3); print('MARK')\n")
        self.commit()
        cmd=[sys.executable,"-B",str(TOOL),"--project",str(self.repo),"run","--revision",self.rev,"--approve-plan",self.plan_hash,"--backend","trusted-local"]
        p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            runs=self.repo/".ops/aapf/quality/runs"
            deadline=time.monotonic()+5
            while not runs.exists() and p.poll() is None and time.monotonic()<deadline:time.sleep(.02)
            self.assertTrue(runs.exists())
            self.assert_refused(self.run_plan())
            out,err=p.communicate(timeout=10)
            self.assertEqual(p.returncode,0,err)
            self.assertEqual(len(list(runs.iterdir())),1)
        finally:
            if p.poll() is None:p.kill();p.wait()

    def test_git_archive_export_ignore_detected(self):
        (self.repo/".gitattributes").write_text("tests/check.py export-ignore\n")
        self.commit();self.assert_refused(self.run_plan())

    def test_total_time_budget_enforced(self):
        self.case_file.write_text("import time; time.sleep(1.5); print('MARK')\n")
        self.plan["limits"]["max_seconds"]=2
        self.plan["cases"][0]["timeout"]=2
        second=copy.deepcopy(self.plan["cases"][0]);second["id"]="second"
        self.plan["cases"].append(second);self.commit()
        c=self.run_plan();self.assert_refused(c)
        data,_=self.evidence(c)
        self.assertEqual(data["cases"][0]["status"],"PASS")
        self.assertNotEqual(data["cases"][1]["status"],"PASS")

    def test_scaffold_preserves_existing_files(self):
        (self.repo/"PRODUCT.md").write_text("user custom product")
        self.commit()
        c=self.cli("scaffold","--provider","both")
        self.assertEqual(c.returncode,0,c.stderr)
        self.assertEqual((self.repo/"PRODUCT.md").read_text(),"user custom product")
        self.assertTrue((self.repo/".agents/skills/project-verify/SKILL.md").is_file())
        self.assertTrue((self.repo/".claude/skills/project-verify/SKILL.md").is_file())
        first={str(f.relative_to(self.repo)):f.read_bytes() for f in (self.repo/".agents/skills/project-verify/SKILL.md",self.repo/".claude/skills/project-verify/SKILL.md",self.repo/"PRODUCT.md",self.repo/"DESIGN.md",self.repo/"SECURITY.md")}
        c=self.cli("scaffold","--provider","both");self.assertEqual(c.returncode,0,c.stderr)
        self.assertEqual(first,{k:(self.repo/k).read_bytes() for k in first})

    def test_fix_and_regression_require_real_failure_and_pass(self):
        self.case_file.write_text("print('WRONG')\n")
        self.commit();c=self.run_plan();self.assert_refused(c)
        failed,folder=self.evidence(c)
        self.case_file.write_text("print('MARK')\n")
        regression=copy.deepcopy(self.plan["cases"][0])
        regression.update(id="regression-case",kind="regression")
        self.plan["cases"].append(regression);self.commit()
        c=self.run_plan();self.assertEqual(c.returncode,0,c.stderr)
        fixed,_=self.evidence(c)
        def record():
            return self.cli("record-fix","--failed",failed["run_id"],"--fixed",fixed["run_id"],"--case","case-id","--regression","regression-case")
        c=record();self.assertEqual(c.returncode,0,c.stderr)
        self.assertEqual(self.status(c)["status"],"FIX_VERIFIED")
        self.assertEqual(self.status(c),self.status(record()))
        # Prior failure evidence must continue to validate even after a fix exists.
        (folder/"case-id-0.stdout").write_text("forged")
        self.assert_refused(record())

    def test_fix_refuses_weakened_plan(self):
        self.case_file.write_text("print('WRONG')\n")
        self.commit();c=self.run_plan();self.assert_refused(c)
        failed,_=self.evidence(c)
        self.plan["cases"][0]["expect"]["stdout_contains"]="WRONG"
        regression=copy.deepcopy(self.plan["cases"][0])
        regression.update(id="regression-case",kind="regression")
        self.plan["cases"].append(regression);self.commit()
        c=self.run_plan();self.assertEqual(c.returncode,0,c.stderr)
        fixed,_=self.evidence(c)
        self.assert_refused(self.cli("record-fix","--failed",failed["run_id"],"--fixed",fixed["run_id"],"--case","case-id","--regression","regression-case"))

    def test_killed_runner_cannot_supply_pass_evidence(self):
        # Force runner death and ensure interrupted RUNNING record is never a pass.
        # The child is deterministic, finite, no external changes.
        self.case_file.write_text("import time; time.sleep(2); print('MARK')\n")
        self.commit()
        cmd=[sys.executable,"-B",str(TOOL),"--project",str(self.repo),"run","--revision",self.rev,"--approve-plan",self.plan_hash,"--backend","trusted-local"]
        p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            runs=self.repo/".ops/aapf/quality/runs"
            deadline=time.monotonic()+5
            run_files=[]
            while p.poll() is None and time.monotonic()<deadline:
                run_files=list(runs.glob("*/run.json"))
                if run_files: break
                time.sleep(.02)
            self.assertEqual(len(run_files),1)
            p.terminate()
            p.communicate(timeout=10)
            self.assertNotEqual(p.returncode,0)
            data=json.loads(run_files[0].read_text())
            self.assertNotEqual(data["status"],"PASS")
            self.assert_refused(self.gate(data))
            self.assert_refused(self.cli("quality-events","--run-id",data["run_id"]))
        finally:
            if p.poll() is None:p.kill();p.wait()

    def test_sigterm_runner_cleans_up_active_child(self):
        ready=self.root/"fixture-ready"
        sentinel=self.root/"fixture-survived"
        self.case_file.write_text("from pathlib import Path; import time; Path("+repr(str(ready))+").touch(); time.sleep(3); Path("+repr(str(sentinel))+").touch(); print('MARK')\n")
        self.commit()
        cmd=[sys.executable,"-B",str(TOOL),"--project",str(self.repo),"run","--revision",self.rev,"--approve-plan",self.plan_hash,"--backend","trusted-local"]
        p=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
        try:
            deadline=time.monotonic()+6
            while not ready.exists() and p.poll() is None and time.monotonic()<deadline:time.sleep(.02)
            self.assertTrue(ready.exists(),"fixture child did not start")
            p.terminate();p.communicate(timeout=10)
            self.assertNotEqual(p.returncode,0)
            time.sleep(3.2)
            self.assertFalse(sentinel.exists(),"active child survived runner SIGTERM")
        finally:
            if p.poll() is None:p.kill();p.wait()

if __name__=="__main__":unittest.main(verbosity=2)
