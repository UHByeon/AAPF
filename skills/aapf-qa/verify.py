#!/usr/bin/env python3
"""Project-specific verification runner; Python 3.9+."""
from __future__ import annotations
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import signal
import stat
import statistics
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import uuid

KINDS = ("normal","negative","boundary","fault","fuzz","concurrency","security",
         "recovery","regression","stress","mutation","end-to-end","performance")
ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,63}")
COMMIT = re.compile(r"(?:[a-f0-9]{40}|[a-f0-9]{64})")
PLAN = "tests/aapf-verification.json"
ROOT = ".ops/aapf/quality"
MAX_PLAN = 262144
MAX_FILES = 20000
MAX_TREE_BYTES = 512*1024*1024

class VerificationError(ValueError):
    pass

def require(ok, message):
    if not ok:
        raise VerificationError(message)

def sha(data):
    return hashlib.sha256(data).hexdigest()

def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def dump(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()

def unique(pairs):
    result = {}
    for k,v in pairs:
        require(k not in result,"duplicate JSON key")
        result[k]=v
    return result

def parse(data, limit=MAX_PLAN):
    require(len(data)<=limit,"JSON exceeds size limit")
    def invalid(_):
        raise VerificationError("nonfinite number")
    return json.loads(data,object_pairs_hook=unique,parse_constant=invalid)

def fields(value, required, optional=()):
    require(isinstance(value,dict) and set(required)<=value.keys()<=set(required)|set(optional),
            "unexpected or missing fields")

def number(value,lo,hi):
    return type(value) is int and lo<=value<=hi

def string(value,n=512):
    return isinstance(value,str) and 0<len(value)<=n and "\0" not in value and bool(value.strip())

def check_id(value):
    return isinstance(value,str) and bool(ID.fullmatch(value))

def relative(value):
    require(string(value,1024) and "\\" not in value and ":" not in value,"invalid relative path")
    p=PurePosixPath(value)
    require(not p.is_absolute() and p.as_posix()==value and value!="." and
            all(part not in (".","..",".git") for part in p.parts),"unsafe relative path")
    return p

def project_root(path):
    path=Path(path).absolute()
    if sys.platform=="darwin":
        for alias in ("/tmp","/var"):
            alias=Path(alias)
            if path==alias or alias in path.parents:
                path=alias.resolve()/path.relative_to(alias)
                break
    require(".." not in path.parts and path.is_dir() and all(not p.is_symlink() and
            not getattr(p,"is_junction",lambda:False)() for p in (path,*path.parents)),"real project directory required")
    return path

def safe(root,name,mkdir=False):
    path=root
    for part in relative(name).parts:
        if path.is_dir():
            matches=[child.name for child in path.iterdir() if child.name.casefold()==part.casefold()]
            require(not matches or matches==[part],"case collision")
        path=path/part
        if os.path.lexists(path):
            d=path.lstat()
            require(not stat.S_ISLNK(d.st_mode) and not getattr(path,"is_junction",lambda:False)(),
                    "symlink or junction")
            require(stat.S_ISDIR(d.st_mode) or (stat.S_ISREG(d.st_mode) and d.st_nlink==1),
                    "unsupported or linked file")
        elif mkdir:
            path.mkdir(mode=0o700)
    return path

def atomic(path,data):
    require(not os.path.lexists(path) or (path.is_file() and not path.is_symlink() and path.stat().st_nlink==1),
            "unsafe result file")
    fd,temp=tempfile.mkstemp(prefix=".quality-",dir=path.parent)
    try:
        with os.fdopen(fd,"wb") as f:
            f.write(data); f.flush(); os.fsync(f.fileno())
        os.replace(temp,path)
    finally:
        if os.path.lexists(temp): os.unlink(temp)

def create(root,name,data):
    target=safe(root,name)
    if os.path.lexists(target):
        require(target.is_file(),"existing non-file")
        return False
    if target.parent!=root:
        safe(root,target.parent.relative_to(root).as_posix(),mkdir=True)
    with target.open("xb") as f: f.write(data)
    return True

def scaffold(root,providers,intent):
    require(safe(root,intent).is_file(),"existing intent document required")
    template=Path(__file__).resolve().parent/"quality"
    items={n:(template/n).read_bytes() for n in ("PRODUCT.md","DESIGN.md","SECURITY.md")}
    items[PLAN]=dump({"schema_version":1,"intent":intent,
                     "limits":{"max_cases":24,"max_seconds":900,"max_output_bytes":65536,"max_rounds":3},"cases":[]})
    for provider in providers:
        folder=".agents" if provider=="codex" else ".claude"
        items[f"{folder}/skills/project-verify/SKILL.md"]=(template/"PROJECT_VERIFY.md").read_bytes()
    for name in items:
        dst=safe(root,name)
        require(not dst.exists() or dst.is_file(),"existing non-file")
    out={"created":[],"preserved":[],"status":"DRAFT_REVIEW_REQUIRED"}
    for name,content in items.items():
        out["created" if create(root,name,content) else "preserved"].append(name)
    return out

def validate_plan(plan):
    fields(plan,("schema_version","intent","limits","cases"))
    require(type(plan["schema_version"]) is int and plan["schema_version"]==1,"schema")
    relative(plan["intent"])
    lim=plan["limits"]
    fields(lim,("max_cases","max_seconds","max_output_bytes","max_rounds"))
    require(number(lim["max_cases"],1,128) and number(lim["max_seconds"],1,3600)
            and number(lim["max_output_bytes"],1024,1048576) and number(lim["max_rounds"],1,10),"invalid budget")
    require(isinstance(plan["cases"],list) and 1<=len(plan["cases"])<=lim["max_cases"],"empty or excessive cases")
    seen={}
    for c in plan["cases"]:
        fields(c,("id","kind","criterion","argv","timeout","scope","expect"),("baseline","samples","metric"))
        require(check_id(c["id"]) and c["id"] not in seen,"duplicate or invalid test ID")
        require(c["kind"] in KINDS and string(c["criterion"],2048) and c["scope"] in ("fixture","sandbox"),
                "invalid test classification")
        require(isinstance(c["argv"],list) and 1<=len(c["argv"])<=64 and all(string(a,2048) for a in c["argv"]),
                "invalid argv")
        require(number(c["timeout"],1,min(lim["max_seconds"],600)),"invalid timeout")
        e=c["expect"]
        fields(e,("exit","stdout_contains"))
        require(number(e["exit"],0,125) and string(e["stdout_contains"],1024),"invalid outcome oracle")
        if c["kind"]=="mutation":
            require(c.get("baseline") in seen and seen[c["baseline"]]["expect"]["exit"]==0 and
                    e["exit"]!=0 and c["scope"]=="sandbox","mutation requires isolated mutant, passing baseline and explicit nonzero oracle")
        else:
            require("baseline" not in c,"unexpected baseline")
        require(number(c.get("samples",1),1,5),"sample count")
        if "metric" in c:
            m=c["metric"]
            fields(m,("name","unit","operator","target"))
            require(c["kind"]=="performance" and check_id(m["name"]) and string(m["unit"],32)
                    and m["operator"] in ("<=",">=") and type(m["target"]) in (int,float)
                    and abs(m["target"])<=10**12,"invalid metric")
        elif c["kind"]=="performance":
            raise VerificationError("performance requires measurable threshold")
        seen[c["id"]]=c
    return plan

def git_env():
    env={"PATH":str(Path(sys.executable).parent)+os.pathsep+os.defpath,
         "GIT_CONFIG_NOSYSTEM":"1","GIT_CONFIG_GLOBAL":os.devnull,"GIT_TERMINAL_PROMPT":"0","LANG":"C"}
    if os.name=="nt":
        env.update({k:os.environ[k] for k in ("SystemRoot","WINDIR") if k in os.environ})
    return env

def git(root,*args,limit=MAX_PLAN):
    r=subprocess.run(["git","-C",str(root),*args],env=git_env(),capture_output=True,timeout=30,check=True)
    require(len(r.stdout)<=limit,"git output exceeds limit")
    return r.stdout

def revision(root,rev):
    require(isinstance(rev,str) and COMMIT.fullmatch(rev),"full commit SHA required")
    require(Path(os.fsdecode(git(root,"rev-parse","--show-toplevel").strip())).resolve()==root.resolve(),
            "use Git repository root")
    require(git(root,"rev-parse","--verify",rev+"^{commit}").decode().strip()==rev,"invalid commit")
    return rev

def tree(root,rev):
    raw=git(root,"ls-tree","-r","-z",rev,limit=8*1024*1024)
    paths={}; prefixes={}
    for line in raw.split(b"\0")[:-1]:
        header,name=line.split(b"\t",1)
        mode,typ,oid=header.decode().split(" "); name=name.decode("utf8")
        relative(name)
        require(typ=="blob" and mode in ("100644","100755"),"git links or submodules unsupported")
        for key in [name]+[p.as_posix() for p in PurePosixPath(name).parents if p.as_posix()!="."]:
            require(prefixes.setdefault(key.casefold(),key)==key,"case-colliding path")
        paths[name]=(mode,oid)
    require(0<len(paths)<=MAX_FILES,"snapshot file count")
    return paths

def snapshot(root,rev,dest,paths):
    # Read exact committed blobs. Archive omissions, substituted bytes and links fail closed.
    archive=dest.parent/"snapshot.tar"
    oids=[oid for _,oid in paths.values()]
    sizes=subprocess.run(["git","-C",str(root),"cat-file","--batch-check=%(objectsize)"],
                         input=("\n".join(oids)+"\n").encode(),capture_output=True,check=True,timeout=30,env=git_env()).stdout.splitlines()
    require(len(sizes)==len(oids) and sum(int(n) for n in sizes)<=MAX_TREE_BYTES,"snapshot too large")
    with archive.open("wb") as out:
        subprocess.run(["git","-C",str(root),"archive","--format=tar",rev],
                       stdout=out,stderr=subprocess.PIPE,check=True,timeout=60,env=git_env())
    require(archive.stat().st_size<=MAX_TREE_BYTES+16*1024*1024,"snapshot too large")
    seen=set(); total=0
    with tarfile.open(archive) as tf:
        for item in tf:
            name=item.name.rstrip("/")
            if item.isdir():
                relative(name); continue
            require(item.isfile() and name in paths and name not in seen,"unexpected archive member")
            total+=item.size; require(total<=MAX_TREE_BYTES,"snapshot too large")
            data=tf.extractfile(item).read(); mode,oid=paths[name]
            dig=hashlib.sha1 if len(oid)==40 else hashlib.sha256
            require(dig(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()==oid,"snapshot blob mismatch")
            target=dest/name; target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(data); target.chmod(0o700 if mode=="100755" else 0o600)
            seen.add(name)
    require(seen==set(paths),"snapshot omitted files (check export-ignore)")
    archive.unlink()

@contextmanager
def lock(root):
    base=safe(root,ROOT,mkdir=True)
    p=safe(root,ROOT+"/runner.lock")
    with p.open("a+b") as f:
        if os.name=="posix":
            import fcntl
            try: fcntl.flock(f.fileno(),fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError as exc: raise VerificationError("verification already running") from exc
        else:
            import msvcrt
            f.seek(0)
            try: msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
            except OSError as exc: raise VerificationError("verification already running") from exc
        yield base

def execute(argv,cwd,seconds,max_output,backend,image=None):
    env={"PATH":str(Path(sys.executable).parent)+os.pathsep+os.defpath,
         "HOME":str(cwd),"TMPDIR":str(cwd),"LANG":"C.UTF-8","PYTHONNOUSERSITE":"1","PYTHONDONTWRITEBYTECODE":"1"}
    container=None
    docker=["docker","--host","unix:///var/run/docker.sock"]
    if backend=="docker":
        require(os.name=="posix","Docker backend requires verified local POSIX socket")
        require(isinstance(image,str) and re.fullmatch(r"sha256:[a-f0-9]{64}",image),"local immutable image ID required")
        container="aapf-verify-"+uuid.uuid4().hex
        argv=[*docker,"run","--rm","--pull=never","--name",container,
              "--network","none","--read-only","--cap-drop","ALL","--security-opt","no-new-privileges",
              "--pids-limit","128","--memory","1g","--cpus","2","--tmpfs","/tmp:rw,nosuid,size=64m",
              "--mount","type=bind,src="+str(cwd)+",dst=/work","--workdir","/work",
              "--user",str(os.getuid())+":"+str(os.getgid()) if hasattr(os,"getuid") else "65534:65534",
              "--env","HOME=/tmp",image,*argv]
        # Client configuration stays on host; no host variables or secret volumes are passed.
        env={k:v for k,v in os.environ.items() if not k.startswith("DOCKER_")}
    else:
        require(os.name=="posix","trusted-local is POSIX only; use supported isolation backend")
    started=time.monotonic()
    try:
        p=subprocess.Popen(argv,cwd=cwd,env=env,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE,start_new_session=os.name=="posix")
    except OSError:
        return {"status":"ERROR","reason":"launch","exit":None,"seconds":round(time.monotonic()-started,3)},b"",b""
    overflow=threading.Event(); streams=[bytearray(),bytearray()]
    def reader(pipe,buf):
        with pipe:
            while True:
                b=pipe.read(4096)
                if not b: break
                available=max_output-len(buf)
                buf.extend(b[:max(0,available)])
                if len(b)>available:
                    overflow.set(); break
    threads=[threading.Thread(target=reader,args=(pipe,buf),daemon=True) for pipe,buf in zip((p.stdout,p.stderr),streams)]
    for t in threads: t.start()
    reason=None
    def stop():
        if os.name=="posix":
            try: os.killpg(p.pid,signal.SIGKILL)
            except ProcessLookupError: pass
        elif p.poll() is None: p.kill()
    try:
        while p.poll() is None or any(t.is_alive() for t in threads):
            if overflow.is_set(): reason="output-limit"; break
            if time.monotonic()-started>=seconds: reason="timeout"; break
            time.sleep(.02)
        if overflow.is_set(): reason="output-limit"
        if reason: stop()
        p.wait(timeout=5)
    finally:
        stop()
        for t in threads: t.join(timeout=.25)
        if container:
            try:
                subprocess.run([*docker,"rm","-f",container],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=10)
                probe=subprocess.run([*docker,"ps","-aq","--filter","name=^/"+container+"$"],
                                     stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,timeout=10)
                if probe.returncode or probe.stdout.strip(): reason="container-cleanup"
            except (OSError,subprocess.SubprocessError): reason="container-cleanup"
    if backend=="docker" and p.returncode in (125,126,127):
        reason="container-launch"
    info={"status":"ERROR" if reason else "EXECUTED","reason":reason,"exit":p.returncode,
          "seconds":round(time.monotonic()-started,3)}
    return info,bytes(streams[0]),bytes(streams[1])

def evaluate(case,info,out):
    if info["status"]!="EXECUTED": return info["status"]
    expect=case["expect"]
    if info["exit"]!=expect["exit"] or expect["stdout_contains"].encode() not in out: return "FAIL"
    if "metric" in case:
        metric=case["metric"]
        matches=re.findall(rb"(?m)^AAPF_METRIC "+re.escape(metric["name"].encode())+rb" (-?\d+(?:\.\d+)?)\r?$",out)
        if len(matches)!=1: return "FAIL"
        try:
            value=Decimal(matches[0].decode())
            if not value.is_finite() or abs(value)>10**12: return "FAIL"
            info["metric"]=str(value)
        except InvalidOperation: return "FAIL"
    return "PASS"

def measurement(c,item):
    values=[Decimal(s["metric"]) for s in item["samples"]]
    median=statistics.median(values); m=c["metric"]; target=Decimal(str(m["target"]))
    result={"median":str(median),"unit":m["unit"],"target":str(target),"operator":m["operator"]}
    return result,(m["operator"]=="<=" and median<=target) or (m["operator"]==">=" and median>=target)

def run(root,rev,approved_digest,backend,image=None):
    rev=revision(root,rev); paths=tree(root,rev)
    require(PLAN in paths,"verification plan is not committed")
    raw=git(root,"show",rev+":"+PLAN); digest=sha(raw)
    require(approved_digest==digest,"approved plan digest mismatch")
    plan=validate_plan(parse(raw))
    require(plan["intent"] in paths,"intent missing from revision")
    require(backend in ("trusted-local","docker"),"unknown backend")
    if backend=="docker":
        require(isinstance(image,str) and re.fullmatch(r"sha256:[a-f0-9]{64}",image),"immutable local image required")
    with lock(root), tempfile.TemporaryDirectory(prefix="aapf-verify-") as scratch:
        run_id=uuid.uuid4().hex
        folder=safe(root,ROOT+"/runs/"+run_id,mkdir=True)
        result_path=folder/"run.json"
        result={"schema_version":1,"run_id":run_id,"revision":rev,"plan_sha256":digest,"backend":backend,"image":image,
                "started_at":now(),"status":"RUNNING","cases":[]}
        atomic(result_path,dump(result)); start=time.monotonic()
        try:
            source=Path(scratch)/"source"; source.mkdir(); snapshot(root,rev,source,paths)
            state={}
            for c in plan["cases"]:
                item={"id":c["id"],"kind":c["kind"],"status":"BLOCKED","samples":[]}
                remaining=plan["limits"]["max_seconds"]-(time.monotonic()-start)
                if c.get("baseline") and state.get(c["baseline"])!="PASS": item["reason"]="baseline-not-passed"
                elif c["scope"]=="sandbox" and backend!="docker": item["reason"]="requires-isolated-backend"
                elif remaining<=0: item["reason"]="budget"
                else:
                    for n in range(c.get("samples",1)):
                        remaining=plan["limits"]["max_seconds"]-(time.monotonic()-start)
                        if remaining<=0:
                            item["samples"].append({"status":"BLOCKED","reason":"budget"}); break
                        cwd=Path(scratch)/("case-"+c["id"]+"-"+str(n)); shutil.copytree(source,cwd)
                        remaining=plan["limits"]["max_seconds"]-(time.monotonic()-start)
                        if remaining<=0:
                            item["samples"].append({"status":"BLOCKED","reason":"budget"}); break
                        info,out,err=execute(c["argv"],cwd,min(c["timeout"],remaining),
                                             plan["limits"]["max_output_bytes"],backend,image)
                        info["status"]=evaluate(c,info,out)
                        info.update(stdout_sha256=sha(out),stderr_sha256=sha(err))
                        for suffix,data in (("stdout",out),("stderr",err)):
                            atomic(folder/(c["id"]+"-"+str(n)+"."+suffix),data)
                        item["samples"].append(info); shutil.rmtree(cwd)
                        if info["status"]!="PASS": break
                    statuses=[s["status"] for s in item["samples"]]
                    item["status"]=next((s for s in statuses if s!="PASS"),"PASS")
                    if len(statuses)!=c.get("samples",1) and item["status"]=="PASS": item["status"]="BLOCKED"
                    if item["status"]=="PASS" and "metric" in c:
                        item["measurement"],passed=measurement(c,item)
                        if not passed: item["status"]="FAIL"
                state[c["id"]]=item["status"]; result["cases"].append(item); atomic(result_path,dump(result))
            result["status"]="PASS" if all(x["status"]=="PASS" for x in result["cases"]) else "NOT_PASSED"
        except BaseException:
            result["status"]="INTERRUPTED"; raise
        finally:
            result["ended_at"]=now(); atomic(result_path,dump(result))
        return result

def load_run(root,run_id):
    require(isinstance(run_id,str) and re.fullmatch(r"[a-f0-9]{32}",run_id),"invalid run ID")
    result=parse(safe(root,ROOT+"/runs/"+run_id+"/run.json").read_bytes(),2*1024*1024)
    require(result.get("run_id")==run_id,"run ID mismatch")
    return result

def validate_evidence(root,run_id,rev):
    rev=revision(root,rev); r=load_run(root,run_id)
    raw=git(root,"show",rev+":"+PLAN); plan=validate_plan(parse(raw))
    require(r["revision"]==rev and r["plan_sha256"]==sha(raw),"stale evidence")
    require(r["status"] in ("PASS","NOT_PASSED") and len(r["cases"])==len(plan["cases"]),"incomplete evidence")
    require(r["backend"] in ("trusted-local","docker"),"invalid backend evidence")
    if r["backend"]=="docker":
        require(isinstance(r["image"],str) and re.fullmatch(r"sha256:[a-f0-9]{64}",r["image"]),"invalid image evidence")
    states={}
    for item,c in zip(r["cases"],plan["cases"]):
        require(item["id"]==c["id"] and item["kind"]==c["kind"],"incomplete evidence")
        samples=item["samples"]; n=c.get("samples",1)
        require(isinstance(samples,list) and len(samples)<=n,"invalid sample count")
        if c.get("baseline") and states[c["baseline"]]!="PASS":
            expected="baseline-not-passed"
        elif c["scope"]=="sandbox" and r["backend"]!="docker":
            expected="requires-isolated-backend"
        else: expected=None
        if not samples:
            require(item["reason"]==(expected or "budget"),"unexpected blocked evidence")
            status="BLOCKED"
        else:
            require(expected is None,"unexpected execution")
            statuses=[]
            for i,s in enumerate(samples):
                require(all(x=="PASS" for x in statuses),"samples after failure")
                if s["status"]=="BLOCKED":
                    require(s["reason"]=="budget","invalid blocked sample")
                    statuses.append("BLOCKED"); continue
                out,err=(safe(root,ROOT+"/runs/"+run_id+"/"+c["id"]+"-"+str(i)+"."+suffix).read_bytes() for suffix in ("stdout","stderr"))
                require(sha(out)==s["stdout_sha256"] and sha(err)==s["stderr_sha256"],"diagnostic evidence changed")
                if s["status"]=="ERROR":
                    require(s["reason"] in ("launch","output-limit","timeout","container-cleanup","container-launch"),"invalid error")
                    statuses.append("ERROR"); continue
                fresh={**s,"status":"EXECUTED"}
                require(s["reason"] is None and type(s["exit"]) is int,"invalid executed sample")
                status=evaluate(c,fresh,out)
                require(s["status"]==status,"oracle evidence mismatch")
                if "metric" in c and status=="PASS":
                    require(fresh["metric"]==s["metric"],"metric evidence mismatch")
                statuses.append(status)
            status=next((v for v in statuses if v!="PASS"),"PASS")
            require(status!="PASS" or len(samples)==n,"missing samples")
            if status=="PASS" and "metric" in c:
                measured,passed=measurement(c,item)
                require(item["measurement"]==measured,"measurement mismatch")
                if not passed: status="FAIL"
        require(item["status"]==status,"case outcome mismatch"); states[c["id"]]=status
    require(r["status"]==("PASS" if all(x=="PASS" for x in states.values()) else "NOT_PASSED"),"run outcome mismatch")
    return r

def gate(root,run_id,rev):
    r=validate_evidence(root,run_id,rev)
    require(r["status"]=="PASS","verification not passed")
    return {"status":"PASS","revision":rev,"run_id":run_id,"plan_sha256":r["plan_sha256"],
            "independent_qa":"REQUIRED_WHEN_POLICY_REQUIRES","release_approval":"SEPARATE"}

def fix(root,failed,fixed,case_id,regression_id):
    a=load_run(root,failed); b=load_run(root,fixed)
    a=validate_evidence(root,failed,a["revision"])
    require(a["revision"]!=b["revision"] and a["status"]=="NOT_PASSED","distinct failed revision required")
    gate(root,fixed,b["revision"])
    bad=next((c for c in a["cases"] if c["id"]==case_id and c["status"]=="FAIL"),None)
    good=next((c for c in b["cases"] if c["id"]==case_id and c["status"]=="PASS"),None)
    reg=next((c for c in b["cases"] if c["id"]==regression_id and c["kind"]=="regression" and c["status"]=="PASS"),None)
    require(bad and good and reg and regression_id!=case_id,"missing failed/fixed/regression evidence")
    old=validate_plan(parse(git(root,"show",a["revision"]+":"+PLAN)))
    new=validate_plan(parse(git(root,"show",b["revision"]+":"+PLAN)))
    require(a["plan_sha256"]==sha(git(root,"show",a["revision"]+":"+PLAN)),"stale failure evidence")
    old_case=next(c for c in old["cases"] if c["id"]==case_id)
    new_case=next(c for c in new["cases"] if c["id"]==case_id)
    require(old_case==new_case,"original test changed; independent review required")
    entry={"failed_run":failed,"fixed_run":fixed,"failed_revision":a["revision"],"fixed_revision":b["revision"],
           "case":case_id,"regression_case":regression_id,"status":"FIX_VERIFIED","recorded_at":now()}
    ident=sha(dump([failed,fixed,case_id,regression_id]))
    with lock(root):
        dest=ROOT+"/regressions/"+ident+".json"
        if not create(root,dest,dump(entry)): entry=parse(safe(root,dest).read_bytes())
    return entry

def quality_events(root,run_id):
    r=load_run(root,run_id)
    r=validate_evidence(root,run_id,r["revision"])
    events=[]
    for item in r["cases"]:
        h=list(sha((run_id+":"+item["id"]).encode())[:32]); h[12]="4"; h[16]="8"; s="".join(h)
        eid=f"{s[:8]}-{s[8:12]}-{s[12:16]}-{s[16:20]}-{s[20:]}"
        events.append({"schema_version":1,"kind":"quality","event_id":eid,"recorded_at":r["ended_at"],
                       "test_kind":item["kind"],"status":item["status"]})
    return events

def interrupt(signum, frame):
    raise KeyboardInterrupt("verification interrupted")

def main():
    if hasattr(signal,"SIGTERM"):
        signal.signal(signal.SIGTERM,interrupt)
    p=argparse.ArgumentParser(description=__doc__); p.add_argument("--project",type=Path,required=True)
    sub=p.add_subparsers(dest="command",required=True)
    sc=sub.add_parser("scaffold"); sc.add_argument("--provider",choices=("codex","claude","both"),required=True); sc.add_argument("--intent",default="INTENT.md")
    insp=sub.add_parser("inspect"); insp.add_argument("--revision",required=True)
    runp=sub.add_parser("run"); runp.add_argument("--revision",required=True); runp.add_argument("--approve-plan",required=True); runp.add_argument("--backend",choices=("trusted-local","docker"),required=True); runp.add_argument("--image")
    g=sub.add_parser("gate"); g.add_argument("--run-id",required=True); g.add_argument("--revision",required=True)
    f=sub.add_parser("record-fix"); f.add_argument("--failed",required=True); f.add_argument("--fixed",required=True); f.add_argument("--case",required=True); f.add_argument("--regression",required=True)
    e=sub.add_parser("quality-events"); e.add_argument("--run-id",required=True)
    args=p.parse_args(); os.umask(0o077); root=project_root(args.project)
    if args.command=="scaffold": r=scaffold(root,("codex","claude") if args.provider=="both" else (args.provider,),args.intent)
    elif args.command=="inspect":
        rev=revision(root,args.revision); raw=git(root,"show",rev+":"+PLAN)
        r={"revision":rev,"plan_sha256":sha(raw),"plan":validate_plan(parse(raw)),"status":"REVIEW_REQUIRED"}
    elif args.command=="run": r=run(root,args.revision,args.approve_plan,args.backend,args.image)
    elif args.command=="gate": r=gate(root,args.run_id,args.revision)
    elif args.command=="record-fix": r=fix(root,args.failed,args.fixed,args.case,args.regression)
    else: r=quality_events(root,args.run_id)
    print(dump(r).decode(),end="")
    return 1 if isinstance(r,dict) and r.get("status")=="NOT_PASSED" else 0

if __name__=="__main__":
    try:
        raise SystemExit(main())
    except KeyboardInterrupt:
        print("Verification interrupted",file=sys.stderr)
        raise SystemExit(130)
    except (OSError,ValueError,KeyError,TypeError,RecursionError,subprocess.SubprocessError) as exc:
        print("Verification failed: "+(str(exc) if isinstance(exc,VerificationError) else type(exc).__name__),file=sys.stderr)
        raise SystemExit(2)
