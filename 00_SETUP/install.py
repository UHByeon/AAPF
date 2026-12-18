import argparse, hashlib, json, shutil, tempfile
from pathlib import Path
root=Path(__file__).resolve().parents[1]
a=argparse.ArgumentParser()
a.add_argument('action',choices=['manifest','check','install','verify'])
a.add_argument('provider',nargs='?',choices=['codex','claude'])
a.add_argument('--dest',type=Path)
args=a.parse_args()
def scan(base):
    out={}
    for f in sorted(base.rglob('*')):
        rel=f.relative_to(base)
        if base==root and (rel.parts[0] not in ('skills','archive','00_SETUP','README.md','.gitattributes','.gitignore') or '__pycache__' in rel.parts):continue
        if f.is_symlink():raise SystemExit('Unexpected link '+str(f))
        if f.is_file():out[rel.as_posix()]=hashlib.sha256(f.read_bytes()).hexdigest()
    return out
manifest=root/'checksums.json'
actual=scan(root)
if args.action=='manifest':
    manifest.write_text(json.dumps(actual,indent=2)+'\n',encoding='utf8')
    raise SystemExit(0)
if actual!=json.loads(manifest.read_text(encoding='utf8')):raise SystemExit('Package hash mismatch')
if not args.provider:a.error('provider required')
dest=(args.dest or Path.home()/('.agents' if args.provider=='codex' else '.claude')/'skills').expanduser()
if dest.is_symlink():raise SystemExit('Check destination link')
skills=sorted((root/'skills').glob('aapf-*'))
if len(skills)!=10:raise SystemExit('Expected ten skills')
with tempfile.TemporaryDirectory() as temp:
    pending=[]
    conflicts=[]
    for src in skills:
        p=Path(temp)/src.name
        shutil.copytree(src,p)
        v=root/'archive/v2'
        shutil.copytree(v/'references',p/'references')
        if src.name=='aapf-project-init':shutil.copytree(v/'assets',p/'assets')
        target=dest/src.name
        if target.is_symlink() or target.exists() and (not target.is_dir() or scan(target)!=scan(p)):
            conflicts.append(str(target))
        elif not target.exists():pending.append((p,target))
    if conflicts:raise SystemExit('Conflict; existing files preserved: '+str(conflicts))
    print(dest,'missing',len(pending),'identical',10-len(pending))
    if args.action=='verify' and pending:raise SystemExit('Incomplete')
    if args.action=='install':
        for p,t in pending:
            shutil.copytree(p,t)
            if scan(p)!=scan(t):raise SystemExit('Copy failed '+str(t))
