"""Synthetic AAPF-only TEST-QA fixtures. No remote or real user state."""
from __future__ import annotations
import copy
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from uuid import uuid4

ROOT=Path(__file__).resolve().parents[1]
INSTALL=ROOT/"00_SETUP/install.py"
PROJECT=ROOT/"skills/aapf-project-init/scripts/project.py"
WIKI=ROOT/"skills/aapf-knowledge"
SLUG="fixture-project"
FOREIGN_SLUG="unrelated-project"

sys.path.insert(0,str(WIKI))
import wiki

def write_private(path,data):
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    if isinstance(data,dict) or isinstance(data,list): data=(json.dumps(data,indent=2)+"\n").encode()
    if isinstance(data,str):data=data.encode()
    path.write_bytes(data);path.chmod(0o600)
    return path

def snapshot(root):
    """Observe byte hashes, kinds and links without following symlinks."""
    result={}
    if not root.exists():return result
    for path in sorted(root.rglob("*")):
        if path.is_symlink():v=["link",os.readlink(path)]
        elif path.is_file():v=["file",hashlib.sha256(path.read_bytes()).hexdigest(),path.stat().st_mode&0o777]
        elif path.is_dir():v=["dir",path.stat().st_mode&0o777]
        else:v=["special",path.lstat().st_mode]
        result[str(path.relative_to(root))]=v
    return result

def card(meta,body):
    return json.dumps(meta,ensure_ascii=False)+"\n"+body+"\n"

def metadata(kind="project",variant=""):
    if kind=="project":
        return dict(type="decision",locator="docs/decision/"+(variant or "001"),revision="f00ba4",evidence="synthetic 12 cases verified",value="fixture",verified=True,shareable=True,significant=True)
    return dict(type="lesson",locator="docs/lesson/"+(variant or "001"),revision="f00ba4",evidence="synthetic test observations",value="fixture",verified=True,shareable=True,reusable=True)

class AAPFFixture(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(prefix="aapf-transfer-testqa-")
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name).resolve()
        self.source_home=self.base/"source-home";self.source_home.mkdir(0o700)
        self.target_home=self.base/"target-home";self.target_home.mkdir(0o700)
        self.source=self.base/"source project";self.source.mkdir(0o700)
        self.target=self.base/"target project";self.target.mkdir(0o700)
        self.foreign=self.base/"unrelated project";self.foreign.mkdir(0o700)
        self.bundle=self.base/"transfer-bundle"
        for project in (self.source,self.target,self.foreign):
            self.git(project,"init","-q")
            self.git(project,"config","user.name","Synthetic QA")
            self.git(project,"config","user.email","qa@example.invalid")
            self.git(project,"config","commit.gpgsign","false")
            write_private(project/"README.md", "# QA fixture project\n")
            write_private(project/".gitignore",".ops/\n.agents/\n.claude/\nSTATE.md\nTASKS.md\nINTENT.md\nSPEC.md\nPLAN.md\nDECISIONS.md\nHANDOFF.md\nARCHITECTURE.md\nSOURCES.md\nEVALUATION.md\nUSAGE.md\nREVIEW.md\nSKILL_REGISTRY.md\nAGENTS.md\nCLAUDE.md\n")
            self.git(project,"add","--","README.md",".gitignore")
            self.git(project,"commit","-qm","fixture initial")
        # Force byte-identical committed histories, independent clones; no network.
        for other in (self.target,self.foreign):
            shutil.rmtree(other)
            self.good(self.call("git","-c","maintenance.auto=false","-c","gc.auto=0","clone","-q","--no-hardlinks",self.source,other))
        self.queue=self.source_home/".aapf/wiki"/SLUG
        self.target_queue=self.target_home/".aapf/wiki"/SLUG
        self.queue.mkdir(mode=0o700,parents=True)
        self.cards=[]
        for kind,file,body in (("project","decision.md","synthetic selected project decision"),("knowledge","lesson.md","synthetic generalizable method")):
            p=write_private(self.queue/kind/file,card(metadata(kind),body))
            batch,doc,source=wiki.select(p,kind)
            self.cards.append((kind,p,batch,doc,source))
        self.batch=self.cards[0][2]
        self.state=write_private(self.queue/(self.batch+".json"),{"repo":"demo/private-vault","status":"MERGED","checked":1234567890.0,"attempts":2})
        self.policy=write_private(self.queue/"policy.json",{"enabled":True,"repo":"demo/private-vault"})
        self.journal=write_private(self.queue/"journal.jsonl",json.dumps({"event_id":str(uuid4()),"revision":"fixture-r1","candidate":"project/decision.md","status":"MERGED"})+"\n")
        # Source-only ignored project state and installed skill lock, with portable historical evidence.
        self.materialize(self.source,complete_read=True)
        write_private(self.source/"STATE.md","# Synthetic state\nActive workflow is fixture.\n")
        write_private(self.source/"TASKS.md","# Tasks\n- [x] synthetic historical item\n- [ ] resume check\n")
        write_private(self.source/"HANDOFF.md","# Handoff\nContinue fixture from saved step.\n")
        self.manifest=self.source/".ops/aapf/manifest.json"
        state=json.loads(self.manifest.read_bytes())
        state["project_ready"]=True;state["automation_activated"]=True
        state["initialization_status"]="READY"
        write_private(self.manifest,state)
        write_private(self.source/".ops/aapf/roles.local.json",{"MAIN":{"session_id":"synthetic-old-host","verified":True},"WIKI-AGENT":{"verified":True}})
        for provider in (".agents",".claude"):
            skill=write_private(self.source/provider/"skills/aapf-project-init/SKILL.md","# Synthetic installed version 3.4.2\n")
            lock={"version":"3.4.2","files":{"aapf-project-init/SKILL.md":hashlib.sha256(skill.read_bytes()).hexdigest()}}
            write_private(self.source/provider/"aapf.lock.json",lock)
        self.foreign_queue=self.source_home/".aapf/wiki"/FOREIGN_SLUG
        self.foreign_queue.mkdir(mode=0o700,parents=True)
        write_private(self.foreign_queue/"project"/"unrelated.md",card(metadata("project","other"),"unrelated fixture. Must not transfer."))
    def environment(self,home=None):
        return dict(os.environ,HOME=str(home or self.source_home),USERPROFILE=str(home or self.source_home),
                    PYTHONUTF8="1",GIT_CONFIG_NOSYSTEM="1",GIT_CONFIG_GLOBAL=os.devnull,GIT_TERMINAL_PROMPT="0")
    def call(self,*argv,home=None,cwd=None,timeout=30):
        return subprocess.run([str(x) for x in argv],env=self.environment(home),cwd=cwd or self.base,
                              capture_output=True,text=True,encoding="utf-8",timeout=timeout)
    def git(self,project,*args):
        r=self.call("git","-c","maintenance.auto=false","-c","gc.auto=0","-C",project,*args)
        self.assertEqual(r.returncode,0,r.stderr);return r.stdout.strip()
    def good(self,r):
        self.assertEqual(r.returncode,0,(r.stdout,r.stderr));return r
    def bad(self,r):
        self.assertNotEqual(r.returncode,0,(r.stdout,r.stderr));return r
    def json_result(self,r):
        return json.loads(r.stdout)
    def project_cli(self,project,mode,*args):
        return self.call(sys.executable,"-B",PROJECT,"--project",project,"--mode",mode,*args)
    def materialize(self,project,complete_read=False):
        result=self.good(self.project_cli(project,"materialize"))
        if complete_read:
            lines=len((project/".ops/aapf/archive/FULL.md").read_bytes().splitlines())
            self.good(self.project_cli(project,"mark-read","--last-read-line",str(lines),"--evidence","synthetic fixture only"))
        return self.json_result(result)


TOOL=ROOT/"skills/aapf-recover/transfer.py"

@unittest.skipUnless(os.name=="posix","private state transfer fixture requires POSIX")
class TransferAdversarial(AAPFFixture):
    def cli(self,action,project=None,home=None,slug=SLUG,bundle=None,queue_root=None,*extra):
        project=project or self.source
        home=home or self.source_home
        return self.call(sys.executable,"-B",TOOL,action,"--project",project,"--slug",slug,
                         "--bundle",bundle or self.bundle,"--queue-root",queue_root or home/".aapf/wiki",*extra,home=home)
    def export(self):return self.good(self.cli("export"))
    def import_(self,**kw):
        return self.cli("import",project=kw.pop("project",self.target),
                        home=kw.pop("home",self.target_home),**kw)
    def verify(self,**kw):
        return self.cli("verify",project=kw.pop("project",self.target),
                        home=kw.pop("home",self.target_home),**kw)
    def source_bytes(self):
        return snapshot(self.source),snapshot(self.source_home)
    def target_bytes(self):
        return snapshot(self.target),snapshot(self.target_home)
    def find_bundle_file(self,name):
        found=[p for p in self.bundle.rglob(name) if p.is_file() and not p.is_symlink()]
        self.assertTrue(found,(name,list(self.bundle.iterdir())))
        return found[0]
    def transfer_manifest(self):
        # Select root transfer envelope (not nested project manifest).
        candidate=self.bundle/"manifest.json"
        if candidate.is_file():return candidate
        files=[p for p in self.bundle.iterdir() if p.is_file() and p.suffix==".json"]
        self.assertEqual(len(files),1,files)
        return files[0]

    def test_export_import_preserves_source_scope_and_disables_live_policy(self):
        before=self.source_bytes()
        self.export()
        self.assertEqual(before,self.source_bytes())
        self.assertFalse(any(p.name==FOREIGN_SLUG or p.name=="unrelated.md" for p in self.bundle.rglob("*")))
        self.good(self.import_())
        self.assertEqual(before,self.source_bytes())
        self.assertEqual((self.target/"STATE.md").read_bytes(),(self.source/"STATE.md").read_bytes())
        self.assertEqual((self.target/"TASKS.md").read_bytes(),(self.source/"TASKS.md").read_bytes())
        self.assertEqual((self.target/"HANDOFF.md").read_bytes(),(self.source/"HANDOFF.md").read_bytes())
        self.assertEqual((self.target/".ops/aapf/manifest.json").read_bytes(),self.manifest.read_bytes())
        for kind,path,batch,doc,source in self.cards:
            self.assertEqual((self.target_queue/kind/path.name).read_bytes(),path.read_bytes())
        self.assertEqual((self.target_queue/self.state.name).read_bytes(),self.state.read_bytes())
        self.assertEqual((self.target_queue/"journal.jsonl").read_bytes(),self.journal.read_bytes())
        self.assertFalse((self.target_queue/"policy.json").exists())
        self.assertEqual((self.target_queue/"policy.transfer.json").read_bytes(),self.policy.read_bytes())
        marker=self.target/".ops/aapf/device-transfer.pending.json"
        self.assertTrue(marker.is_file())
        self.assertIs(json.loads(marker.read_text())["host_revalidation_required"],True)
        self.assertFalse((self.target/".ops/aapf/roles.local.json").exists())
        roles=list((self.target/".ops/aapf/device-transfer").glob("roles-*.json"))
        self.assertEqual(len(roles),1)
        self.assertEqual(roles[0].read_bytes(),(self.source/".ops/aapf/roles.local.json").read_bytes())
        for provider in (".agents",".claude"):
            for rel in ("aapf.lock.json","skills/aapf-project-init/SKILL.md"):
                p=self.target/provider/rel
                self.assertEqual(p.read_bytes(),(self.source/provider/rel).read_bytes())
            self.assertEqual(json.loads((self.target/provider/"aapf.lock.json").read_text())["version"],"3.4.2")
        self.good(self.verify())

    def test_round_trip_exact_duplicate_import_is_idempotent(self):
        self.export();self.good(self.import_())
        before=self.target_bytes()
        self.good(self.import_())
        self.assertEqual(before,self.target_bytes())
        self.good(self.verify())

    def test_conflicting_root_document_rejected_without_writes(self):
        self.export()
        write_private(self.target/"STATE.md","# user target custom state")
        before=self.target_bytes()
        self.bad(self.import_());self.assertEqual(before,self.target_bytes())

    def test_conflicting_queue_card_no_partial_import(self):
        self.export()
        write_private(self.target_queue/"project/decision.md",card(metadata("project","mutate"),"target user's different card"))
        before=self.target_bytes()
        self.bad(self.import_());self.assertEqual(before,self.target_bytes())

    def test_conflicting_batch_retry_state_no_partial_import(self):
        self.export()
        write_private(self.target_queue/self.state.name,{"status":"RETRY","attempts":7,"repo":"demo/private-vault","checked":1234567891.0})
        before=self.target_bytes()
        self.bad(self.import_());self.assertEqual(before,self.target_bytes())

    def test_target_existing_live_policy_conflicts_even_if_same_bytes(self):
        self.export()
        write_private(self.target_queue/"policy.json",self.policy.read_bytes())
        before=self.target_bytes()
        self.bad(self.import_());self.assertEqual(before,self.target_bytes())

    def test_target_exact_existing_subset_allowed(self):
        self.export()
        write_private(self.target/"STATE.md",(self.source/"STATE.md").read_bytes())
        write_private(self.target_queue/"project/decision.md",self.cards[0][1].read_bytes())
        self.good(self.import_())
        self.good(self.verify())

    def test_mismatched_slug_rejected_no_partial_import(self):
        self.export();before=self.target_bytes()
        self.bad(self.import_(slug=FOREIGN_SLUG))
        self.assertEqual(before,self.target_bytes())

    def test_missing_and_invalid_slug_refused(self):
        for slug in ("","../other","/absolute","--option","nested/path","..","other\nfixture","UPPER"):
            with self.subTest(slug=slug):
                self.bad(self.cli("export",slug=slug))
                self.assertFalse(self.bundle.exists())

    def test_mismatched_git_head_rejected(self):
        self.export()
        self.git(self.target,"config","user.email","qa@example.invalid")
        self.git(self.target,"config","user.name","synthetic")
        (self.target/"README.md").write_text("different commit")
        self.git(self.target,"add","--","README.md");self.git(self.target,"commit","-qm","different head")
        before=self.target_bytes()
        self.bad(self.import_());self.assertEqual(before,self.target_bytes())

    def test_dirty_source_and_target_refused(self):
        (self.source/"README.md").write_text("dirty tracked")
        before=self.source_bytes()
        self.bad(self.cli("export"));self.assertFalse(self.bundle.exists());self.assertEqual(before,self.source_bytes())
        self.git(self.source,"restore","--","README.md")
        self.export()
        (self.target/"README.md").write_text("dirty tracked target")
        before=self.target_bytes();self.bad(self.import_());self.assertEqual(before,self.target_bytes())

    def test_corrupted_bundle_payload_rejected_before_any_write(self):
        self.export();self.find_bundle_file("decision.md").write_text("tampered post export")
        before=self.target_bytes()
        self.bad(self.import_());self.assertEqual(before,self.target_bytes())

    def test_extra_bundle_file_rejected_before_any_write(self):
        self.export();write_private(self.bundle/"unexpected-private.txt","not listed")
        before=self.target_bytes()
        self.bad(self.import_());self.assertEqual(before,self.target_bytes())

    def test_missing_bundle_file_rejected_before_any_write(self):
        self.export();self.find_bundle_file("lesson.md").unlink()
        before=self.target_bytes()
        self.bad(self.import_()); self.assertEqual(before,self.target_bytes())

    def test_duplicate_manifest_json_key_rejected(self):
        self.export()
        p=self.transfer_manifest()
        original=p.read_text()
        raw=json.loads(original);key=next(iter(raw))
        p.write_text("{"+json.dumps(key)+":"+json.dumps(raw[key])+","+original[1:])
        before=self.target_bytes()
        self.bad(self.import_());self.assertEqual(before,self.target_bytes())

    def test_manifest_path_traversal_refused(self):
        self.export()
        manifest=self.transfer_manifest();original=manifest.read_text();data=json.loads(original)
        # Adapt to hash-table and record-list manifest forms.
        files=data.get("files",data.get("entries"))
        if isinstance(files,dict):
            key=next(iter(files));files["../leak"]=files.pop(key)
        elif isinstance(files,list):
            entry=files[0]
            name=next(n for n in ("path","name","relative","destination") if n in entry)
            entry[name]="../leak"
        else:
            self.fail("Unknown transfer manifest format")
        manifest.write_text(json.dumps(data))
        before=self.target_bytes();self.bad(self.import_());self.assertEqual(before,self.target_bytes())
        self.assertFalse((self.base/"leak").exists())

    def test_source_project_root_symlink_refused(self):
        alias=self.base/"project-link";alias.symlink_to(self.source,target_is_directory=True)
        self.bad(self.cli("export",project=alias));self.assertFalse(self.bundle.exists())

    def test_source_queue_root_symlink_refused(self):
        alias=self.base/"queue-root-link";alias.symlink_to(self.source_home/".aapf/wiki",target_is_directory=True)
        self.bad(self.cli("export",queue_root=alias));self.assertFalse(self.bundle.exists())

    def test_source_queue_card_symlink_refused_even_private(self):
        outside=write_private(self.base/"outside.md","synthetic unrelated file")
        (self.queue/"project/link.md").symlink_to(outside)
        self.bad(self.cli("export"));self.assertFalse(self.bundle.exists())

    def test_source_queue_card_hardlink_refused(self):
        outside=write_private(self.base/"outside.md","synthetic unrelated inode")
        os.link(outside,self.queue/"project/hardlink.md")
        self.bad(self.cli("export"));self.assertFalse(self.bundle.exists())
        self.assertEqual(outside.read_text(),"synthetic unrelated inode")

    def test_source_queue_fifo_refused_without_hang(self):
        os.mkfifo(self.queue/"project/pipe.md",0o600)
        self.bad(self.cli("export"));self.assertFalse(self.bundle.exists())

    def test_source_provider_lock_link_refused(self):
        lock=self.source/".agents/aapf.lock.json"
        outside=write_private(self.base/"external-lock",lock.read_bytes())
        lock.unlink();os.link(outside,lock)
        self.bad(self.cli("export"));self.assertFalse(self.bundle.exists())

    def test_case_colliding_source_paths_refused(self):
        one=write_private(self.queue/"project/Collision.md","A")
        other=write_private(self.queue/"project/collision.md","B")
        if one.samefile(other):self.skipTest("case-insensitive test filesystem")
        self.bad(self.cli("export"));self.assertFalse(self.bundle.exists())

    def test_bundle_directory_symlink_refused_without_writes(self):
        self.export();alias=self.base/"bundle-link";alias.symlink_to(self.bundle,target_is_directory=True)
        before=self.target_bytes()
        self.bad(self.import_(bundle=alias));self.assertEqual(before,self.target_bytes())

    def test_bundle_payload_symlink_refused(self):
        self.export();p=self.find_bundle_file("lesson.md")
        original=p.read_bytes();outside=write_private(self.base/"outside-copy",original)
        p.unlink();p.symlink_to(outside)
        before=self.target_bytes();self.bad(self.import_());self.assertEqual(before,self.target_bytes())

    def test_bundle_payload_hardlink_refused(self):
        self.export();p=self.find_bundle_file("lesson.md")
        outside=write_private(self.base/"outside-copy",p.read_bytes())
        p.unlink();os.link(outside,p)
        before=self.target_bytes();self.bad(self.import_());self.assertEqual(before,self.target_bytes())

    def test_target_queue_parent_symlink_refused(self):
        self.export()
        outside=self.base/"outside-dir";outside.mkdir(0o700)
        target_root=self.target_home/".aapf";target_root.mkdir(0o700)
        (target_root/"wiki").symlink_to(outside,target_is_directory=True)
        before=self.target_bytes()
        self.bad(self.import_());self.assertEqual(before,self.target_bytes());self.assertEqual(list(outside.iterdir()),[])

    def test_target_existing_file_hardlink_refused_even_exact_content(self):
        self.export()
        outside=write_private(self.base/"outside-state",(self.source/"STATE.md").read_bytes())
        os.link(outside,self.target/"STATE.md")
        before=self.target_bytes();self.bad(self.import_());self.assertEqual(before,self.target_bytes())

    def test_reimport_fails_after_target_tamper(self):
        self.export();self.good(self.import_());self.good(self.verify())
        (self.target_queue/"project/decision.md").write_text("post-import modification")
        before=self.target_bytes();self.bad(self.import_());self.assertEqual(before,self.target_bytes())
    def test_verify_corrupted_bundle_refused(self):
        self.export();self.find_bundle_file("lesson.md").write_text("corrupted transport")
        before=self.target_bytes();self.bad(self.verify());self.assertEqual(before,self.target_bytes())

    def test_existing_bundle_refused_without_overwriting(self):
        self.bundle.mkdir(0o700)
        sentinel=write_private(self.bundle/"existing.txt","user backup")
        before=snapshot(self.bundle)
        self.bad(self.cli("export"));self.assertEqual(snapshot(self.bundle),before)

    def test_bundle_inside_source_or_queue_rejected(self):
        before=self.source_bytes()
        for path in (self.source/"bundle-temp",self.queue/"nested-transfer"):
            with self.subTest(path=path):self.bad(self.cli("export",bundle=path));self.assertFalse(path.exists())
        self.assertEqual(before,self.source_bytes())

    def test_source_prior_pending_transfer_refused(self):
        write_private(self.source/".ops/aapf/device-transfer.pending.json",{"host_revalidation_required":True})
        self.bad(self.cli("export"));self.assertFalse(self.bundle.exists())

    def test_source_prior_quarantined_policy_refused(self):
        write_private(self.queue/"policy.transfer.json",self.policy.read_bytes())
        self.bad(self.cli("export"));self.assertFalse(self.bundle.exists())

    def test_existing_target_roles_conflict(self):
        self.export()
        write_private(self.target/".ops/aapf/roles.local.json",{"MAIN":{"session_id":"synthetic-current-host"}})
        before=self.target_bytes();self.bad(self.import_());self.assertEqual(before,self.target_bytes())

    def test_existing_unrelated_target_queue_conflict(self):
        self.export()
        write_private(self.target_queue/"project/user-unrelated.md","unrelated local card")
        before=self.target_bytes();self.bad(self.import_());self.assertEqual(before,self.target_bytes())

    def test_existing_target_case_alias_rejected(self):
        self.export()
        path=write_private(self.target_queue/"project/Decision.md",self.cards[0][1].read_bytes())
        intended=self.target_queue/"project/decision.md"
        if intended.exists() and intended.samefile(path):self.skipTest("case-insensitive fixture volume")
        before=self.target_bytes();self.bad(self.import_());self.assertEqual(before,self.target_bytes())

    def test_common_cache_excluded_and_source_preserved(self):
        cache=write_private(self.source/".agents/skills/aapf-project-init/__pycache__/ignored.pyc",b"synthetic cache")
        finder=write_private(self.queue/".DS_Store",b"synthetic cache")
        self.export()
        self.assertTrue(cache.exists() and finder.exists())
        self.assertFalse(any(p.name in ("ignored.pyc",".DS_Store") for p in self.bundle.rglob("*")))

    def test_obvious_credential_metadata_fails_closed(self):
        for filename in (".env","secret.key","id_ed25519","credentials.json",".git"):
            with self.subTest(filename=filename):
                bad=write_private(self.queue/filename,"synthetic credential-looking fixture")
                self.bad(self.cli("export"));self.assertFalse(self.bundle.exists());self.assertTrue(bad.exists())
                bad.unlink()

    def test_bundle_inside_other_queue_slug_refused(self):
        path=self.source_home/".aapf/wiki/not-selected"
        self.bad(self.cli("export",bundle=path));self.assertFalse(path.exists())

    def test_target_nonignored_path_refused_without_partial_import(self):
        # Same commit permits STATE.md locally only via source .git/info/exclude.
        ignore=self.source/".gitignore";ignore.write_text(ignore.read_text().replace("STATE.md\n",""))
        exclude=self.source/".git/info/exclude"
        with exclude.open("a") as f:f.write("\nSTATE.md\n")
        self.git(self.source,"add","--",".gitignore");self.git(self.source,"commit","-qm","local ignore fixture")
        shutil.rmtree(self.target);self.good(self.call("git","-c","maintenance.auto=false","-c","gc.auto=0","clone","-q","--no-hardlinks",self.source,self.target))
        self.export()
        before=self.target_bytes();self.bad(self.import_());self.assertEqual(before,self.target_bytes())

    def test_missing_or_malformed_binding_rejected(self):
        self.export()
        m=self.transfer_manifest();original=json.loads(m.read_text())
        for key,value in (("slug",None),("commit","f"*40),("schema",True)):
            with self.subTest(key=key):
                data=dict(original)
                if value is None:data.pop(key)
                else:data[key]=value
                m.write_text(json.dumps(data))
                before=self.target_bytes();self.bad(self.import_());self.assertEqual(before,self.target_bytes())
        m.write_text(json.dumps(original))

    def test_case_variant_root_document_preserved(self):
        alternate=self.source/"state.md";original=(self.source/"STATE.md").read_bytes()
        (self.source/"STATE.md").rename(alternate)
        for project in (self.source,self.target):
            with (project/".git/info/exclude").open("a") as f:f.write("\nstate.md\n")
        self.export(); self.good(self.import_())
        self.assertEqual((self.target/"state.md").read_bytes(),original)

    def test_case_colliding_root_documents_refused(self):
        original=self.source/"STATE.md";other=write_private(self.source/"state.md","synthetic other")
        if original.samefile(other):self.skipTest("case-insensitive fixture volume")
        with (self.source/".git/info/exclude").open("a") as f:f.write("\nstate.md\n")
        self.bad(self.cli("export"));self.assertFalse(self.bundle.exists())

    def test_plan_only_history_without_manifest_not_reinitialized(self):
        self.manifest.unlink()
        planning=write_private(self.source/".ops/aapf/planning-state.json",{"phase":"AWAITING_INTENT","evidence":"synthetic planning only","project_ready":False})
        self.export();self.good(self.import_())
        self.assertFalse((self.target/".ops/aapf/manifest.json").exists())
        self.assertEqual((self.target/".ops/aapf/planning-state.json").read_bytes(),planning.read_bytes())
        self.assertTrue((self.target/".ops/aapf/device-transfer.pending.json").is_file())

    def test_no_new_target_bundle_permissions_world_readable(self):
        self.export();self.good(self.import_())
        self.assertEqual(self.bundle.stat().st_mode&0o077,0)
        for p in self.bundle.rglob("*"):
            if not p.is_symlink():self.assertEqual(p.stat().st_mode&0o077,0,p)
        self.assertEqual((self.target_queue/"policy.transfer.json").stat().st_mode&0o077,0)

if __name__=="__main__":unittest.main(verbosity=2)
