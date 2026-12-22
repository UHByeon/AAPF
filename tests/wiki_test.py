import json
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"skills/aapf-knowledge"))
import wiki

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    wiki.scan(root,"demo",False)
    meta = dict(type="decision", locator="docs/test", revision="1", evidence="test passed",
                value="avoid regression", verified=True, significant=True, shareable=True)
    def card(kind, name, text):
        p = root/kind/(name+".md")
        p.write_bytes((json.dumps(meta)+"\n"+text).encode())
        return p
    first = card("project","a","selected design")
    card("project","b","selected design")
    card("project","secret","password=example")
    meta.update(type="lesson",reusable=True)
    second = card("knowledge","c","test method")
    meta["verified"] = False
    card("knowledge","draft","draft")
    (root/"policy.json").write_text('{"enabled":true,"repo":"demo/vault"}')
    with patch.object(wiki,"submit",side_effect=[OSError(),"MERGED url","OPEN url","MERGED url"]) as send:
        wiki.scan(root,"demo",False)
        assert not send.called
        for n in [2,3,4,4]:
            wiki.scan(root,"demo",True)
            assert send.call_count == n
    if len(sys.argv)>1:
        repo = root/"repo"
        repo.mkdir()
        def git(*args):
            return wiki.run(repo,"git","-c","user.name=test","-c","user.email=test@example.org",*args)
        git("init")
        (repo/"system").mkdir()
        (repo/"system/projects.json").write_text('{"schema_version":1,"projects":{"demo":"Contributor"}}')
        git("add",".")
        git("commit","-m","base")
        for p in (first,second):
            wiki.stage(repo,"demo",*wiki.select(p,p.parent.name))
            git("add",".")
            git("commit","-m","batch")
            print(wiki.run(repo,sys.executable,"-I",str(Path(sys.argv[1]).resolve()),"--project","demo","--base","HEAD~1","--head","HEAD"))
print("wiki tests passed")
