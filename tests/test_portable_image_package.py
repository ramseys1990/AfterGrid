import io
import json
import zipfile
from types import SimpleNamespace
import pytest
from worker import portable_image_package as p
from test_portable_image_archive import fixture

def args_for():
    source,_,args=fixture(True)
    args["reviewed_ref"]="ghcr.io/kiwix/kiwix-serve@"+args.pop("pinned_digest")
    return source,args

def test_prerequisite_package_roundtrip(tmp_path,monkeypatch):
    source,args=args_for()
    path=tmp_path/"reader.zip"
    with path.open("xb") as output:
        proof=p.write(output,source,confirmed=True,**args)
    with zipfile.ZipFile(path) as pack:
        assert set(pack.namelist())==p.NAMES
        assert all(x.compress_type==zipfile.ZIP_STORED for x in pack.infolist())
    monkeypatch.setattr(p.shutil,"disk_usage",lambda _:SimpleNamespace(free=20*1024**3))
    stage=tmp_path/"private";stage.mkdir(mode=0o700)
    with p.opened(path,stage) as (saved,evidence):
        assert saved.read()==source.getvalue()
        assert evidence=={k:args[k] for k in ("root_bytes","manifest_bytes","config_bytes")}
    def admit(saved,folder,**kw):
        assert saved.read()==source.getvalue() and folder==stage
        assert kw["confirmed"] is True and kw["reviewed_ref"]==args["reviewed_ref"]
        return proof
    monkeypatch.setattr(p.admission,"admit",admit)
    assert p.import_package(path,stage,reviewed_ref=args["reviewed_ref"],confirmed=True)==proof
    assert not list(stage.iterdir())
    with pytest.raises(ValueError,match="Confirm"):p.import_package(path,stage,reviewed_ref=args["reviewed_ref"])
    with pytest.raises(ValueError,match="Confirm"):p.write(io.BytesIO(),source,**args)

@pytest.mark.parametrize("attack",["extra","duplicate","compressed","symlink","missing"])
def test_prerequisite_bad_envelope(tmp_path,monkeypatch,attack):
    source,args=args_for()
    valid=io.BytesIO()
    p.write(valid,source,confirmed=True,**args)
    with zipfile.ZipFile(valid) as pack:items=[(n,pack.read(n)) for n in pack.namelist()]
    path=tmp_path/"bad.zip"
    with zipfile.ZipFile(path,"w",compression=zipfile.ZIP_DEFLATED if attack=="compressed" else zipfile.ZIP_STORED) as pack:
        for name,data in items:
            if attack=="missing" and name=="config.json":continue
            if attack=="symlink" and name=="image.tar":
                info=zipfile.ZipInfo(name);info.create_system=3;info.external_attr=0o120777<<16;name=info
            pack.writestr(name,data)
        if attack=="extra":pack.writestr("credentials.json",b"private")
        if attack=="duplicate":
            with pytest.warns(UserWarning):pack.writestr("root.json",b"extra")
    monkeypatch.setattr(p.shutil,"disk_usage",lambda _:SimpleNamespace(free=20*1024**3))
    with pytest.raises(ValueError):
        with p.opened(path,tmp_path):pass
