from pathlib import Path
import subprocess as sp,sys,tempfile
root=Path(__file__).resolve().parents[1]
with tempfile.TemporaryDirectory() as d:
 p=Path(d)/'test project';p.mkdir()
 for name,folder in [('codex','.agents'),('claude','.claude')]:
    def run(op,ok=True):
        r=sp.run([sys.executable,str(root/'00_SETUP/install.py'),op,name,'--project',str(p)],capture_output=True)
        assert (r.returncode==0)==ok,(op,r.stdout,r.stderr)
    run('install');run('verify');run('install')
    assert len(list((p/folder/'skills').glob('*/SKILL.md')))==12
    f=p/folder/'skills/aapf-central/SKILL.md'
    orig=f.read_bytes();f.write_bytes(b'custom')
    run('check',False);run('install',False);assert f.read_bytes()==b'custom'
    f.write_bytes(orig);run('verify')
print('PASS dual install, verify, repeat, edit protection')
