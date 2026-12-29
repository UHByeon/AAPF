import argparse, hashlib, json, shutil, stat, sys, subprocess as sp
from pathlib import Path
sys.dont_write_bytecode=True
root=Path(__file__).resolve().parents[1]
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None
a=argparse.ArgumentParser()
a.add_argument('action',choices=['manifest','check','install','verify','update'])
a.add_argument('provider',choices=['codex','claude'],nargs='?')
a.add_argument('--project',type=Path)
a.add_argument('--snapshot')
args=a.parse_args()
def package_files(folder):
    for path in folder.rglob('*'):
        if '__pycache__' in path.parts or path.name == '.DS_Store':
            continue
        if path.is_symlink():
            sys.exit('Link: '+str(path))
        if path.is_file():
            yield path

files={}
for name in ['skills','agents','scripts','archive','00_SETUP','templates','tests','migrations','README.md','VERSION','CHANGELOG.md','AGENTS.md','.gitignore','.gitattributes']:
    p=root/name
    if p.is_symlink():sys.exit('Link: '+str(p))
    for f in ([p] if p.is_file() else package_files(p)):
        files[f.relative_to(root).as_posix()]=sha(f)
m=root/'checksums.json'
if args.action=='manifest':
    m.write_text(json.dumps(files,sort_keys=True,indent=2)+'\n');sys.exit()
if files!=json.loads(m.read_bytes()):sys.exit('Package hash mismatch')
if not args.provider or not args.project:a.error('provider and --project required')
project=args.project.resolve(strict=True)
dest=project/('.agents' if args.provider=='codex' else '.claude')/'skills'
lock=dest.parent/'aapf.lock.json'
def safe(p):
    for segment in p.relative_to(project).parts:
        if segment in ['.','..']:sys.exit('Invalid path')
    while p!=project:
        if p.exists():
            info=p.lstat()
            if not stat.S_ISDIR(info.st_mode) and (not stat.S_ISREG(info.st_mode) or info.st_nlink!=1):sys.exit('Unsafe target: '+str(p))
        if p.is_symlink() or getattr(p,'is_junction',lambda:False)():sys.exit('Link: '+str(p))
        p=p.parent
safe(lock)
old=json.loads(lock.read_bytes())['files'] if lock.exists() else {}
sources={}
for skill in sorted((root/'skills').glob('aapf-*')):
    # Keep the 3.1.0 paths while giving each skill's maintained copies priority.
    payloads = [(root/'archive/v2/references', 'references')]
    if skill.name == 'aapf-project-init':
        payloads.append((root/'archive/v2/assets', 'assets'))
    payloads.extend([(skill, ''), (root/'agents', 'roles')])
    for base, sub in payloads:
        for source in package_files(base):
            target = Path(skill.name)/sub/source.relative_to(base)
            sources[target.as_posix()] = source
new={k:sha(p) for k,p in sources.items()}
plan=[];conflicts=[]
for k,h in new.items():
    t=dest/k;safe(t)
    if sha(t)==h:continue
    if (t.exists() and (not t.is_file() or sha(t)!=old.get(k))) or (not t.exists() and k in old):conflicts.append(k)
    else:plan.append(k)
for k in sorted(old.keys()-new.keys()):print('KEEP obsolete pending review',k)
data={'version':(root/'VERSION').read_text().strip(),'files':new}
changed=not lock.exists() or json.loads(lock.read_bytes())!=data
print('planned',len(plan),'conflicts',conflicts,'lock change',changed)
if conflicts:sys.exit('Preserved local edits. Follow MIGRATION.md')
if args.action=='check' or not (plan or changed):sys.exit()
if args.action=='verify':sys.exit('Not synchronized')
if args.action=='install' and (lock.exists() or any(dest.glob('aapf-*'))):sys.exit('Existing installation: use update')
if args.action=='update':
    import os
    os.chdir(project)
    sys.path.insert(0,str(root/'scripts'))
    from snapshot import git,clean,remote,check
    clean();remote()
    if Path(git('rev-parse','--show-toplevel')).resolve()!=project:sys.exit('Use repository root')
    check(args.snapshot or '',git('rev-parse','HEAD'))
    tracked=set(git('ls-files','-z').split('\0'))
    for f in [lock]+[dest/k for k in plan]:
        if f.exists() and f.relative_to(project).as_posix() not in tracked:sys.exit('Untracked target '+str(f))
written=[]
try:
    for k in plan:
        t=dest/k;t.parent.mkdir(parents=True,exist_ok=True)
        if sha(t)!=old.get(k):raise RuntimeError('Concurrent change')
        written.append((t,t.read_bytes() if t.exists() else None))
        t.write_bytes(sources[k].read_bytes())
        if sha(t)!=new[k]:raise RuntimeError(k)
    written.append((lock,lock.read_bytes() if lock.exists() else None))
    lock.write_text(json.dumps(data,sort_keys=True,indent=2)+'\n')
except BaseException:
    for t,b in reversed(written):
        if b is None:t.unlink(missing_ok=True)
        else:t.write_bytes(b)
    raise
