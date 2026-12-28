import importlib.util
from pathlib import Path
import unittest
spec=importlib.util.spec_from_file_location("ops",Path(__file__).resolve().parents[1]/"skills/aapf-execute/operations.py")
ops=importlib.util.module_from_spec(spec); spec.loader.exec_module(ops)
def task(id,**kw):
    t=dict(id=id,depends=[],writes=[],context=[],risk="read-only",approved_scope=True,target="local",cost=1,state="pending"); t.update(kw); return t
def data(*tasks,**kw):
    d=dict(max_parallel=2,max_rounds=3,round=1,budget_remaining=2,capabilities=dict(local=True,cloud=False,approved_remote=False,branch_lease=False),tasks=list(tasks)); d.update(kw); return d
class OperationsTest(unittest.TestCase):
    def test_parallel(self):
        r=ops.plan(data(task("a"),task("b"),task("c"))); self.assertEqual([x["owner"] for x in r["batch"]],["MAIN","WORKER"]); self.assertEqual(r["blocked"][0]["reason"],"BUDGET")
    def test_dep(self):
        r=ops.plan(data(task("a"),task("b",depends=["a"]))); self.assertEqual(r["blocked"][0]["reason"],"DEPENDENCY")
    def test_write_collision(self):
        a=task("a",risk="reversible",writes=["src"]); b=task("b",risk="reversible",writes=["src/a"])
        self.assertEqual(ops.plan(data(a,b))["blocked"][0]["reason"],"NEXT_BATCH")
    def test_read_write_collision(self):
        a=task("a",risk="reversible",writes=["src"]); b=task("b",context=["src/a"])
        for pair in [(a,b),(b,a)]: self.assertEqual(ops.plan(data(*pair))["blocked"][0]["reason"],"NEXT_BATCH")
    def test_approval(self):
        for t in [task("a",risk="destructive"),task("a",approved_scope=False)]:
            self.assertEqual(ops.plan(data(t))["blocked"][0]["reason"],"APPROVAL_REQUIRED")
    def test_cloud(self):
        c=dict(local=True,cloud=True,approved_remote=True,branch_lease=False)
        self.assertEqual(ops.plan(data(task("a",target="cloud"),capabilities=c))["blocked"][0]["reason"],"CAPABILITY_OR_LEASE")
        c["branch_lease"]=True
        self.assertEqual(ops.plan(data(task("a",target="cloud"),capabilities=c))["batch"][0]["target"],"cloud")
    def test_round(self):
        self.assertEqual(ops.plan(data(task("a"),round=4))["blocked"][0]["reason"],"REPLAN")
    def test_invalid(self):
        for d in [data(task("a",depends=["a"])),data(task("a",context=["../secret"])),data(task("a",writes=["src"])),data(task("a",depends=["b"])),data(task("a"),task("a"))]:
            with self.assertRaises(ValueError): ops.plan(d)
    def test_maintenance(self):
        e=dict(id="model1",kind="model-upgrade",slot="weekly",evidence="docs/research.md",eligible=True)
        d=dict(registered_slots=["weekly"],events=[e,e],previous_ids=[])
        r=ops.maintenance(d); self.assertEqual(len(r["requests"]),1); self.assertEqual(r["requests"][0]["action"],"REVIEW_REQUEST")
        d["previous_ids"]=[r["requests"][0]["id"]]; self.assertFalse(ops.maintenance(d)["requests"])
        d["previous_ids"]=[]; d["registered_slots"]=[]; self.assertEqual(ops.maintenance(d)["requests"][0]["action"],"PENDING")
