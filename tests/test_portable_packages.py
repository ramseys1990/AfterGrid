import copy
import io
import json
import zipfile
from pathlib import Path
import pytest
from core import portable_packages as p,marketplace as m,content_index as c
from test_collection_index import sample

TEMPLATES=json.loads((Path(__file__).resolve().parents[1]/"core/theme-templates.json").read_text())

@pytest.fixture
def resources(tmp_path,sample):
    _,_,index=sample
    manifest=copy.deepcopy(index["catalog"]["packages"][0]["manifest"])
    manifest["acquisition"].update(size_bytes=3,sha256=m.digest(b"abc"))
    path=tmp_path/"source.zim";path.write_bytes(b"abc")
    return [p.theme_item(TEMPLATES["overwatch"]),(p.content_item(manifest),path)]

def make(tmp_path,resources):
    path=tmp_path/"pack.zip"
    with path.open("xb") as out:
        index=p.write_archive(out,resources,"1.0.0",redistribution_confirmed=True)
    return path,index

def test_portable_roundtrip(tmp_path,resources):
    before=resources[1][1].stat()
    path,index=make(tmp_path,resources)
    with p.verified_archive(path,"1.0.0") as archive:
        assert archive.index==index
        assert archive.fingerprint==m.digest(m.canonical(index))
        assert archive.theme(index["items"][0])==TEMPLATES["overwatch"]
        dest=io.BytesIO();archive.copy_content(index["items"][1],dest)
        assert dest.getvalue()==b"abc"
    after=resources[1][1].stat()
    assert (before.st_ino,before.st_mtime_ns)==(after.st_ino,after.st_mtime_ns)
    assert resources[1][1].read_bytes()==b"abc"

def test_private_redistribution_and_source_change_refused(tmp_path,resources):
    private=copy.deepcopy(TEMPLATES["overwatch"]);private["license"]="Private"
    with pytest.raises(ValueError):p.theme_item(private)
    with pytest.raises(ValueError):p.write_archive(io.BytesIO(),resources,"1.0.0")
    resources[1][1].write_bytes(b"xyz")
    with pytest.raises(ValueError,match="checksum"):p.write_archive(io.BytesIO(),resources,"1.0.0",redistribution_confirmed=True)

@pytest.mark.parametrize("attack",["extra","traversal","duplicate","compression","symlink","wrong bytes","wrong size","noncanonical","oversized directory"])
def test_malformed_package_refused(tmp_path,resources,attack):
    path,index=make(tmp_path,resources)
    with zipfile.ZipFile(path) as archive:entries=[(i.filename,archive.read(i)) for i in archive.infolist()]
    bad=tmp_path/"bad.zip"
    with zipfile.ZipFile(bad,"w",compression=zipfile.ZIP_DEFLATED if attack=="compression" else zipfile.ZIP_STORED) as archive:
        for name,raw in entries:
            if attack=="wrong bytes" and name.endswith(".zim"):raw=b"xyz"
            if attack=="wrong size" and name.endswith(".zim"):raw=b"abcd"
            if attack=="noncanonical" and name=="manifest.json":raw+=b" "
            if attack=="symlink" and name.endswith(".zim"):
                info=zipfile.ZipInfo(name);info.create_system=3;info.external_attr=0o120777<<16;name=info
            archive.writestr(name,raw)
        if attack=="extra":archive.writestr("credentials.json",b"private")
        if attack=="traversal":archive.writestr("../escape",b"bad")
        if attack=="duplicate":
            with pytest.warns(UserWarning):archive.writestr("manifest.json",m.canonical(index))
        if attack=="oversized directory":
            for i in range(30):archive.writestr("x"*400+str(i),b"x")
    with pytest.raises(ValueError):
        with p.verified_archive(bad,"1.0.0"):pass

def test_conflicting_or_incompatible_items(tmp_path,resources):
    path,index=make(tmp_path,resources)
    with pytest.raises(ValueError,match="incompatible"):
        with p.verified_archive(path,"2.0.0"):pass
    with pytest.raises(ValueError,match="Duplicate"):p.validate_index({**index,"items":index["items"]*2},"1.0.0")
    other=copy.deepcopy(index["items"][1])
    other["id"]=other["manifest"]["id"]="community.test.other"
    other["sha256"]=other["manifest"]["acquisition"]["sha256"]="d"*64
    with pytest.raises(ValueError,match="Conflicting"):p.validate_index({**index,"items":[*index["items"],other]},"1.0.0")
    bad=tmp_path/"link.zip";bad.symlink_to(path)
    with pytest.raises(OSError):
        with p.verified_archive(bad,"1.0.0"):pass

def test_private_content_manifest_rejected(tmp_path,resources):
    item=copy.deepcopy(resources[1][0])
    item["manifest"]["license"]=" Private "
    with pytest.raises(ValueError,match="Private content"):
        p.content_item(item["manifest"])
    with pytest.raises(ValueError,match="Private content"):
        p.write_archive(io.BytesIO(),[(item,resources[1][1])],"1.0.0",redistribution_confirmed=True)
    path,index=make(tmp_path,resources)
    with zipfile.ZipFile(path) as archive:
        entries={name:archive.read(name) for name in archive.namelist()}
    index["items"][1]=item
    entries["manifest.json"]=m.canonical(index)
    bad=tmp_path/"private.zip"
    with zipfile.ZipFile(bad,"w") as archive:
        for name,raw in entries.items():archive.writestr(name,raw)
    with pytest.raises(ValueError,match="Private content"):
        with p.verified_archive(bad,"1.0.0"):pass
