"""Run from the target repo after reviewing and committing its pre-update state."""
import subprocess as sp,datetime as dt,re
def git(*args):
    return sp.check_output(['git',*args],text=True).strip()
def clean():
    if git('status','--porcelain','--untracked-files=all'):raise SystemExit('Review and commit local changes first')
def check(tag,sha):
    if not re.fullmatch(r'aapf/pre-[0-9TZ]+-[0-9a-f]{12}',tag):raise SystemExit('Invalid recovery tag')
    ref='refs/tags/'+tag
    if git('ls-remote','--refs','origin',ref)!=sha+'\t'+ref:raise SystemExit('Remote snapshot mismatch')
def remote():
    urls=[git('remote','get-url',*opt,'--all','origin') for opt in [[],['--push']]]
    if urls[0]!=urls[1] or not re.fullmatch(r'(https://github\.com/|git@github\.com:|ssh://git@github\.com/)[\w.-]+/[\w.-]+',urls[0]):raise SystemExit('Check GitHub origin and push URL')
if __name__=='__main__':
    clean();remote()
    sha=git('rev-parse','HEAD')
    tag='aapf/pre-'+dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ')+'-'+sha[:12]
    ref='refs/tags/'+tag
    git('push','origin',sha+':'+ref)
    check(tag,sha)
    print(tag,sha)
