import json
import shutil
from pathlib import Path
import pytest
import recovery_assets as assets

def test_capture_and_verify_private_release(tmp_path,monkeypatch):
    source=Path(__file__).resolve().parents[1]
    root=tmp_path/"installed"
    root.mkdir()
    for d in assets.SOURCE_DIRS:shutil.copytree(source/d,root/d)
    for name in assets.TOP_FILES:
        if (source/name).is_file():shutil.copyfile(source/name,root/name)
    (root/".env").write_text("AFTERGRID_BIND=127.0.0.1\n")
    (root/"data").mkdir()
    (root/"data/secret").write_text("do not copy")
    images=[{"project":"aftergrid-core","service":"core","image_id":"sha256:"+"a"*64},
            {"project":"aftergrid-core","service":"worker","image_id":"sha256:"+"b"*64}]
    monkeypatch.setattr(assets,"local_docker",lambda:"linux/amd64")
    monkeypatch.setattr(assets,"image_inventory",lambda:images)
    def fake_save(rows,path):
        assert rows==images
        path.write_bytes(b"native archive fixture")
    monkeypatch.setattr(assets,"save_images",fake_save)
    dest=tmp_path/"assets"
    metadata=assets.capture(root,dest)
    assert not metadata["complete_recovery"]
    assert assets.verify(dest)==metadata
    assert (dest/"release/.env").stat().st_mode&0o777==0o600
    assert not (dest/"release/data").exists()
    with pytest.raises(ValueError):assets.capture(root,dest)
    with pytest.raises(ValueError):assets.capture(root,root/"inside")
    (dest/"images.tar").write_bytes(b"tampered")
    with pytest.raises(ValueError):assets.verify(dest)

def test_image_inventory_filters_project_and_service(monkeypatch):
    images={"core":"sha256:"+"a"*64,"worker":"sha256:"+"b"*64}
    def fake(*args,**kwargs):
        if args[:2]==("ps","--all"):
            return '\n'.join(json.dumps(x*64) for x in ("c","d")) if "label=com.docker.compose.project=aftergrid-core" in args else ""
        if args[:2]==("container","inspect"):
            service="core" if args[-1]=="c"*64 else "worker"
            return " ".join(json.dumps(x) for x in ({"com.docker.compose.project":"aftergrid-core","com.docker.compose.service":service},images[service],service+":latest","running"))
        if args[:2]==("image","inspect"):return json.dumps(args[-1])
        raise AssertionError("unexpected command")
    monkeypatch.setattr(assets,"docker",fake)
    assert {x["service"]:x["image_id"] for x in assets.image_inventory()}==images

def test_save_exact_ids(tmp_path,monkeypatch):
    calls=[]
    def fake(argv,**kwargs):
        calls.append(argv)
        Path(argv[4]).write_bytes(b"native archive")
    monkeypatch.setattr(assets.subprocess,"run",fake)
    ident="sha256:"+"a"*64
    path=tmp_path/"images.tar"
    assets.save_images([{"image_id":ident},{"image_id":ident}],path)
    assert calls==[["docker","image","save","--output",str(path),ident]]


def test_import_refuses_nonempty_and_checks_exact_ids(tmp_path,monkeypatch):
    first="sha256:"+"a"*64
    second="sha256:"+"b"*64
    value={"platform":"linux/amd64","images":[{"project":"aftergrid-core","service":"core","image_id":first},{"project":"aftergrid-core","service":"worker","image_id":second}]}
    monkeypatch.setattr(assets,"verify",lambda path:value)
    monkeypatch.setattr(assets,"local_docker",lambda:"linux/amd64")
    calls=[]
    loaded=False
    busy=True
    tags={}
    def docker(*args,**kwargs):
        if args==("ps","--all","--quiet"):return "existing" if busy else ""
        if args[:2]==("image","ls"):return first+"\n"+second if loaded else ""
        if args[:2]==("image","inspect"):return json.dumps(tags.get(args[-1],args[-1]))
        if args[:2]==("image","tag"):
            tags[args[-1]]=args[-2]
            return ""
        raise AssertionError(args)
    def load(argv,**kwargs):
        nonlocal loaded
        calls.append(argv)
        loaded=True
    monkeypatch.setattr(assets,"docker",docker)
    monkeypatch.setattr(assets.subprocess,"run",load)
    with pytest.raises(ValueError):assets.import_images(tmp_path,True)
    assert not calls
    busy=False
    with pytest.raises(ValueError):assets.import_images(tmp_path,False)
    assert not calls
    rows=assets.import_images(tmp_path,True)
    assert len(rows)==2 and set(tags.values())=={first,second}
    assert calls==[["docker","image","load","--input",str(tmp_path/"images.tar")]]
    output=tmp_path/"overrides"
    assets.write_overrides(value,output)
    override=json.loads((output/"aftergrid-core.json").read_text())
    assert all(x["pull_policy"]=="never" for x in override["services"].values())
    assert all(x["image"] in tags for x in override["services"].values())
    with pytest.raises(FileExistsError):assets.write_overrides(value,output)


def test_stateless_recovery_mapping_requires_fixed_reviewed_digest_and_arch(monkeypatch):
    from worker import worker
    import recovery_data as data
    assert assets.STATELESS_IMAGES=={} and worker.COMMUNITY_REVIEWS=={}
    ident="community-fixture"
    ref="example.invalid/tool@sha256:"+"d"*64
    row={"project":"aftergrid-"+ident,"service":ident,"image_id":"sha256:"+"c"*64,"original_reference":ref}
    value={"platform":"linux/amd64","images":[
        {"project":"aftergrid-core","service":"core","image_id":"sha256:"+"a"*64},
        {"project":"aftergrid-core","service":"worker","image_id":"sha256:"+"b"*64},row]}
    with pytest.raises(ValueError):assets.recovery_image_rows(value)
    monkeypatch.setattr(assets,"STATELESS_IMAGES",{ident:ref})
    monkeypatch.setattr(assets,"MODULES",assets.MODULES|{ident})
    monkeypatch.setitem(data.SOURCES,ident,())
    assert data.required_records({},ident)==[]
    assert assets.recovery_image_rows(value)[-1]["image_id"]==row["image_id"]
    value["platform"]="linux/arm64"
    with pytest.raises(ValueError):assets.recovery_image_rows(value)
    value["platform"]="linux/amd64"
    row["original_reference"]="example.invalid/tool:latest"
    with pytest.raises(ValueError):assets.recovery_image_rows(value)


def test_capture_updater_selection_with_images(tmp_path,monkeypatch):
    from contextlib import nullcontext
    import updater_launcher as launcher
    root=tmp_path/"install";root.mkdir()
    staging=tmp_path/"staging";staging.mkdir(mode=0o700)
    stage=tmp_path/"asset-stage";stage.mkdir()
    previous={"format":1,"version":"1.0.0","image_id":"sha256:"+"a"*64}
    selected={"format":1,"version":"1.1.0","image_id":"sha256:"+"b"*64,"previous":previous}
    receipt=staging/"updater-selection.json"
    receipt.write_text(json.dumps(selected));receipt.chmod(0o600)
    script=staging/"updater_launcher.py"
    script.write_text("# fixture launcher");script.chmod(0o700)
    # Simulate root ownership in the unit test; the native fixture uses root.
    import os
    if os.geteuid()!=0:
        pytest.skip("Root-owned launcher capture acceptance")
    monkeypatch.setattr(launcher,"selection_lock",nullcontext)
    monkeypatch.setattr(assets,"check_updater_capture_idle",lambda *args:None)
    checked=[]
    monkeypatch.setattr(assets,"verify_updater_image",lambda row:checked.append(row))
    with assets.capture_updater(root,stage,updater_staging=staging) as row:
        assert row==selected
        assert assets.updater_image_rows(row)==[
            {"image_id":selected["image_id"],"version":"1.1.0"},
            {"image_id":previous["image_id"],"version":"1.0.0"}]
        assert (stage/"updater/updater_launcher.py").read_bytes()==script.read_bytes()
        assert json.loads((stage/"updater/updater-selection.json").read_text())==selected
    assert len(checked)==4


@pytest.mark.parametrize("change",[
    {"format":True},{"version":"latest"},{"image_id":"aftergrid:latest"},
    {"previous":{"format":1,"version":"1.1.0","image_id":"sha256:"+"a"*64}},
    {"previous":{"format":1,"version":"1.0.0","image_id":"sha256:"+"b"*64}},
])
def test_invalid_updater_recovery_identity_refused(change):
    selected={"format":1,"version":"1.1.0","image_id":"sha256:"+"b"*64}
    with pytest.raises(ValueError):assets.updater_image_rows({**selected,**change})


def test_import_updater_images_not_added_to_compose_mapping(tmp_path,monkeypatch):
    core="sha256:"+"a"*64
    worker="sha256:"+"b"*64
    updater="sha256:"+"c"*64
    selected={"format":1,"version":"1.1.0","image_id":updater}
    value={"platform":"linux/amd64","updater":selected,"images":[
        {"project":"aftergrid-core","service":"core","image_id":core},
        {"project":"aftergrid-core","service":"worker","image_id":worker}]}
    monkeypatch.setattr(assets,"verify",lambda path:value)
    monkeypatch.setattr(assets,"local_docker",lambda:"linux/amd64")
    tags={};loaded=False
    def docker(*args,**kwargs):
        if args==("ps","--all","--quiet"):return ""
        if args[:2]==("image","ls"):return "\n".join([core,worker,updater]) if loaded else ""
        if args[:2]==("image","inspect"):
            if "Config.Labels" in args[3]:
                assert args[-1]==updater
                return json.dumps([updater,{"org.aftergrid.component":"updater",
                    "org.aftergrid.updater.protocol":"1","org.aftergrid.updater.version":"1.1.0"}])
            return json.dumps(tags.get(args[-1],args[-1]))
        if args[:2]==("image","tag"):
            tags[args[-1]]=args[-2];return ""
        raise AssertionError(args)
    def load(argv,**kwargs):
        nonlocal loaded
        loaded=True
    monkeypatch.setattr(assets,"docker",docker)
    monkeypatch.setattr(assets.subprocess,"run",load)
    rows=assets.import_images(tmp_path,True)
    assert len(rows)==2
    assert tags["aftergrid-updater:retained-"+updater.split(":")[1]]==updater
    output=tmp_path/"overrides"
    assets.write_overrides(value,output)
    assert {p.name for p in output.iterdir()}=={"aftergrid-core.json"}


def test_updater_capture_allows_sealed_not_active_maintenance(tmp_path,monkeypatch):
    root=tmp_path/"root";root.mkdir()
    staging=tmp_path/"staging";staging.mkdir()
    marker=root/"data/core/recovery-maintenance.json"
    marker.parent.mkdir(parents=True)
    monkeypatch.setattr(assets,"docker",lambda *args:"")
    marker.write_text(json.dumps({"format":1,"phase":"sealed"}));marker.chmod(0o600)
    assets.check_updater_capture_idle(root,staging)
    marker.write_text(json.dumps({"format":1,"phase":"updating"}))
    with pytest.raises(ValueError,match="idle or sealed"):
        assets.check_updater_capture_idle(root,staging)
    marker.unlink()
    (staging/"browser-candidate.json").touch()
    with pytest.raises(ValueError,match="pending operation"):
        assets.check_updater_capture_idle(root,staging)


def test_restore_updater_never_overwrites_existing_staging(tmp_path,monkeypatch):
    root=tmp_path/"install";root.mkdir()
    staging=tmp_path/"staging";staging.mkdir()
    existing=staging/"unrelated";existing.write_text("retain")
    value={"updater":{"format":1,"version":"1.1.0","image_id":"sha256:"+"b"*64}}
    monkeypatch.setattr(assets.os,"geteuid",lambda:0)
    monkeypatch.setattr(assets,"local_docker",lambda:pytest.fail("must refuse before Docker"))
    with pytest.raises(ValueError,match="Existing updater staging"):
        assets.restore_updater_assets(tmp_path,value,root,updater_staging=staging)
    assert existing.read_text()=="retain"
