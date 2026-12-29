"""WIKI-AGENT outbox. Only explicit --send may contact GitHub."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile
import time

CHECKER = "7415fcb603bb17173d07e903e6dbaf7b35bbf865e677871b1a5ae539cae06c9e"
KINDS = {"project": "design decision experiment incident release operations handoff",
         "knowledge": "source research question answer analysis method lesson dataset"}
# Any matching email suffix also matches from the start of its local-part run.
# Try the whole run once, even when a 64 KiB card contains no spaces.
BLOCK = re.compile(r"(?i)private key|gh[pousr]_|github_pat_|sk-[\w-]{12}|AKIA[A-Z0-9]{16}|bearer\s+|(?:password|token|secret|api[_-]?key|비밀번호)\s*[:=]|(?<![\w.+-])[\w.+-]+@[\w.-]+\.\w+|01[016789][- ]?\d{3,4}[- ]?\d{4}|\d{6}-?[1-8]\d{6}|/(?:Users|home)/|[a-z]:\\Users\\|https?://\S+\?")

def digest(data):
    return hashlib.sha256(data).hexdigest()

def select(path, kind):
    if path.is_symlink() or not path.is_file() or path.stat().st_nlink != 1 or path.stat().st_size > 65536:
        raise ValueError("blocked")
    raw = path.read_bytes()
    text = raw.decode()
    header, body = text.split("\n", 1)
    if BLOCK.search(text) or b"\0" in raw:
        raise ValueError("blocked")
    m = json.loads(header)
    if not isinstance(m, dict) or m.get("type") not in KINDS[kind].split():
        raise ValueError("classification")
    if not all(m.get(k) is True for k in ("verified", "shareable", "significant" if kind == "project" else "reusable")):
        raise ValueError("review")
    if not all(isinstance(m.get(k), str) and m[k].strip() for k in ("locator", "revision", "evidence", "value")) or not body.strip():
        raise ValueError("evidence")
    identity = [kind, m["locator"], body.strip().replace("\r\n", "\n"), m["evidence"], m["value"]]
    batch = kind + "-" + digest(json.dumps(identity).encode())[:32]
    doc = ("# " + kind + " / " + m["type"] + "\n\n" +
           "\n".join("- " + k + " " + m[k] for k in ("locator","revision","evidence","value")) +
           "\n\n" + body.strip() + "\n").encode()
    return batch, doc, {k:m[k] for k in ("locator","revision")}

def run(cwd, *args):
    return subprocess.run(args, cwd=cwd, check=True, capture_output=True, text=True,
                          timeout=120, stdin=subprocess.DEVNULL).stdout.strip()

def stage(root, slug, batch, doc, source):
    folder = root / "llm_wiki_project/raw/inbox" / slug / batch
    if any(p.is_symlink() for p in (folder, *folder.parents) if p != root):
        raise ValueError("unsafe path")
    name = batch.split("-")[0] + ".md"
    manifest = dict(schema_version=1, project=slug, batch_id=batch, source=source,
                    request_id=None, supersedes=None, files={name:digest(doc)})
    folder.mkdir(parents=True, exist_ok=False)
    (folder/name).write_bytes(doc)
    (folder/"manifest.json").write_bytes(json.dumps(manifest, indent=2).encode())
    return str(folder.relative_to(root))

def submit(root, repo, slug, batch, doc, source):
    def call(*args):
        return run(root, *args)
    info = json.loads(call("gh","repo","view",repo,"--json","visibility,nameWithOwner"))
    if info["visibility"] != "PRIVATE" or info["nameWithOwner"] != repo:
        return "BLOCKED_DESTINATION"
    branch = "raw/" + slug + "/" + batch
    prs = json.loads(call("gh","pr","list","--repo",repo,"--head",branch,"--base","main",
                          "--state","all","--json","state,url,isCrossRepository"))
    for pr in prs:
        if not pr["isCrossRepository"]:
            return pr["state"] + " " + pr["url"]
    call("gh","repo","clone",repo,".","--","--branch","main","--single-branch","--depth","1")
    checker = root/"system/tools/check-raw-intake.py"
    if digest(checker.read_bytes()) != CHECKER:
        return "BLOCKED_CHECKER"
    if json.loads((root/"system/projects.json").read_bytes())["projects"].get(slug) != "Contributor":
        return "BLOCKED_ROLE"
    base = call("git","rev-parse","HEAD")
    call("git","switch","-c",branch)
    path = stage(root,slug,batch,doc,source)
    call("git","add","--",path)
    call("git","commit","-m","Raw " + batch)
    call(sys.executable,"-I",str(checker),"--project",slug,"--base",base,"--head","HEAD")
    if call("git","ls-remote","origin","refs/heads/"+branch):
        call("git","fetch","--depth","1","origin","refs/heads/"+branch)
        if call("git","rev-parse","FETCH_HEAD^{tree}") != call("git","rev-parse","HEAD^{tree}"):
            return "REVIEW_BRANCH"
    else:
        call("git","push","origin","HEAD:refs/heads/"+branch)
    return "OPEN " + call("gh","pr","create","--repo",repo,"--head",branch,"--base","main",
                          "--title","Raw " + batch,"--body","WIKI-AGENT intake for " + slug)

def private_queue(path):
    if any(p.is_symlink() or getattr(p,"is_junction",lambda:False)() for p in (path,*path.parents)):
        raise SystemExit("Unsafe queue path")
    if path.exists() and not path.is_dir():
        raise SystemExit("Unsafe queue directory")

def queue_file(path):
    if os.path.lexists(path):
        d=path.lstat()
        if not stat.S_ISREG(d.st_mode) or d.st_nlink!=1:
            raise SystemExit("Unsafe queue file")
    return path

def scan(home, slug, send):
    private_queue(home)
    repo = None
    if send:
        cfg = json.loads(queue_file(home/"policy.json").read_bytes())
        repo = cfg["repo"]
        if cfg.get("enabled") is not True or not re.fullmatch(r"[\w][\w.-]*/[\w][\w.-]*",repo):
            raise SystemExit("Check local policy")
    seen = set()
    for kind in KINDS:
        folder = home/kind
        private_queue(folder)
        folder.mkdir(exist_ok=True)
        for p in sorted(folder.glob("*.md")):
            try:
                batch, doc, source = select(p,kind)
            except (ValueError, OSError, RecursionError):
                print("REVIEW", p.name)
                continue
            if batch in seen:
                continue
            seen.add(batch)
            if not send:
                print("READY", batch)
                continue
            state = queue_file(home/(batch+".json"))
            prev = json.loads(state.read_bytes()) if state.exists() else {}
            if prev and prev["repo"] != repo:
                print("REVIEW_DESTINATION", batch)
                continue
            if prev.get("status","").split(" ")[0] in ("MERGED","CLOSED"):
                continue
            try:
                with tempfile.TemporaryDirectory() as tmp:
                    status = submit(Path(tmp),repo,slug,batch,doc,source)
            except (OSError, subprocess.SubprocessError, KeyError, ValueError) as exc:
                status = "RETRY " + type(exc).__name__
            with tempfile.NamedTemporaryFile(dir=home,delete=False,mode="w") as f:
                json.dump(dict(repo=repo,status=status,checked=time.time(),attempts=prev.get("attempts",0)+1),f)
            os.replace(f.name,state)
            print(status,batch,flush=True)

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("slug")
    parser.add_argument("--send", action="store_true")
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    if not re.fullmatch("[a-z0-9]+(?:-[a-z0-9]+)*", args.slug):
        parser.error("Invalid slug")
    os.umask(0o077)
    home = Path.home()/".aapf/wiki"/args.slug
    private_queue(home)
    home.mkdir(parents=True,exist_ok=True)
    while True:
        scan(home,args.slug,args.send)
        if not args.watch:
            break
        time.sleep(1800)
