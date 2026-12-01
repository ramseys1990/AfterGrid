import gzip
import io
import json
import tarfile
import pytest
from worker import portable_image_archive as a, portable_image_identity as p

def raw(value):
    return json.dumps(value,separators=(",",":")).encode()

def fixture(compressed=False,attack=None):
    layer=b"reviewed uncompressed layer bytes"
    config=raw({"os":"linux","architecture":"amd64","rootfs":{"type":"layers","diff_ids":[p.digest(layer)]}})
    manifest=raw({"schemaVersion":2,"mediaType":"application/vnd.oci.image.manifest.v1+json",
        "config":{"digest":p.digest(config),"size":len(config),"mediaType":"application/vnd.oci.image.config.v1+json"},
        "layers":[{"digest":p.digest(layer),"size":len(layer)}]})
    config_name=p.digest(config).split(":")[1]+".json"
    layer_name="b"*64+"/layer.tar"
    row={"Config":config_name,"Layers":[layer_name],"RepoTags":["unrelated:latest"]}
    source=io.BytesIO()
    with tarfile.open(fileobj=source,mode="w",format=tarfile.USTAR_FORMAT) as bundle:
        a.add_bytes(bundle,"manifest.json",raw([row,row] if attack=="multi" else [row]))
        a.add_bytes(bundle,config_name,config+b" " if attack=="config" else config)
        payload=layer+b"!" if attack=="layer" else layer
        a.add_bytes(bundle,layer_name,gzip.compress(payload) if compressed else payload)
        a.add_bytes(bundle,"repositories",b"untrusted tag metadata")
        if attack=="duplicate":a.add_bytes(bundle,layer_name,payload)
        if attack=="path":a.add_bytes(bundle,"../outside",b"x")
        if attack=="symlink":
            info=tarfile.TarInfo("link");info.type=tarfile.SYMTYPE;info.linkname="/tmp"
            bundle.addfile(info)
    return source,layer,dict(pinned_digest=p.digest(manifest),platform="linux/amd64",
                              root_bytes=manifest,manifest_bytes=None,config_bytes=config)

@pytest.mark.parametrize("compressed",[False,True])
def test_normalize_exact_config_and_layers_only(compressed):
    source,layer,args=fixture(compressed)
    output=io.BytesIO()
    evidence=a.normalize(source,output,**args)
    output.seek(0)
    with tarfile.open(fileobj=output,mode="r:") as bundle:
        config=evidence["image_id"].split(":")[1]+".json"
        assert set(bundle.getnames())=={config,"layers/0.tar","manifest.json"}
        assert bundle.extractfile(config).read()==args["config_bytes"]
        assert bundle.extractfile("layers/0.tar").read()==layer
        assert json.load(bundle.extractfile("manifest.json"))==[{"Config":config,"RepoTags":None,"Layers":["layers/0.tar"]}]

@pytest.mark.parametrize("attack",["multi","config","layer","duplicate","path","symlink"])
def test_reject_unsafe_or_tampered_archive(attack):
    source,_,args=fixture(True,attack)
    with pytest.raises(ValueError):a.normalize(source,io.BytesIO(),**args)

def test_expansion_bound(monkeypatch):
    source,_,args=fixture(True)
    monkeypatch.setattr(a,"MAX_LAYER",25)
    with pytest.raises(ValueError):a.normalize(source,io.BytesIO(),**args)

def test_extension_headers_refused():
    source=io.BytesIO()
    with tarfile.open(fileobj=source,mode="w",format=tarfile.PAX_FORMAT) as bundle:
        member=tarfile.TarInfo("manifest.json");member.pax_headers={"comment":"unexpected"}
        member.size=2;bundle.addfile(member,io.BytesIO(b"[]"))
    _,_,args=fixture()
    with pytest.raises(ValueError):a.normalize(source,io.BytesIO(),**args)
