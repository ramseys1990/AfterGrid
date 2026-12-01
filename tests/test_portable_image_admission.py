import json
import io
from types import SimpleNamespace
import pytest
from worker import portable_image_admission as a
from test_portable_image_archive import fixture

def test_fixed_reference():
    pin="sha256:"+"a"*64
    assert a.pinned_digest("ghcr.io/kiwix/kiwix-serve:3.8.2@"+pin)==pin
    for ref in ("kiwix:latest","ghcr.io/kiwix/kiwix-serve:3.8.2","evil.invalid/image@"+pin):
        with pytest.raises(ValueError):a.pinned_digest(ref)

def test_admit_reconstructed_only_and_reuse(tmp_path,monkeypatch):
    stage=tmp_path/"private";stage.mkdir(mode=0o700)
    source,_,args=fixture(True)
    ref="ghcr.io/kiwix/kiwix-serve@"+args.pop("pinned_digest")
    args.pop("platform")
    proof=a.identity.verify(a.pinned_digest(ref),"linux/amd64",**args)
    ident=proof["image_id"]
    before={"sha256:"+"d"*64}
    current=set(before)
    original={"unrelated:latest":next(iter(before))}
    loaded=[]
    monkeypatch.setattr(a.shutil,"disk_usage",lambda _:SimpleNamespace(free=20*1024**3))
    monkeypatch.setattr(a,"image_ids",lambda:set(current))
    monkeypatch.setattr(a,"tags",lambda:dict(original))
    def docker(*argv,**kw):
        if argv[0]=="version":return "linux/amd64"
        if argv[:2]==("image","load"):
            import tarfile
            from pathlib import Path
            path=Path(argv[-1])
            assert path.parent.parent==stage
            with tarfile.open(path,"r:") as bundle:
                row=json.load(bundle.extractfile("manifest.json"))[0]
                assert row["RepoTags"] is None
                assert "repositories" not in bundle.getnames()
            current.add(ident);loaded.append(path)
            return ""
        assert argv[:2]==("image","inspect") and argv[-1]==ident
        return json.dumps({"Id":ident,"Os":"linux","Architecture":"amd64","RootFS":{"Layers":proof["diff_ids"]}})
    monkeypatch.setattr(a,"docker",docker)
    assert a.admit(source,stage,reviewed_ref=ref,confirmed=True,**args)==proof
    assert a.admit(source,stage,reviewed_ref=ref,confirmed=True,**args)==proof
    assert len(loaded)==1 and current==before|{ident} and not list(stage.iterdir())
    bad,_,_=fixture(True,"layer")
    with pytest.raises(ValueError):a.admit(bad,stage,reviewed_ref=ref,confirmed=True,**args)
    assert len(loaded)==1 and not list(stage.iterdir())
    with pytest.raises(ValueError,match="Confirm"):a.admit(source,stage,reviewed_ref=ref,**args)
