import json
import pytest
from worker import portable_image_identity as p

def raw(value):
    return json.dumps(value,separators=(",",":")).encode()

def desc(value,kind):
    return {"digest":p.digest(value),"size":len(value),"mediaType":kind}

CONFIG="application/vnd.oci.image.config.v1+json"
MANIFEST="application/vnd.oci.image.manifest.v1+json"
INDEX="application/vnd.oci.image.index.v1+json"
DIFF="sha256:"+"b"*64

def evidence(arch="amd64"):
    config=raw({"os":"linux","architecture":arch,"rootfs":{"type":"layers","diff_ids":[DIFF]}})
    manifest=raw({"schemaVersion":2,"mediaType":MANIFEST,"config":desc(config,CONFIG),
        "layers":[{"digest":"sha256:"+"c"*64,"size":123,"mediaType":"application/vnd.oci.image.layer.v1.tar+gzip"}]})
    entry={**desc(manifest,MANIFEST),"platform":{"os":"linux","architecture":arch}}
    root=raw({"schemaVersion":2,"mediaType":INDEX,"manifests":[entry]})
    return root,manifest,config

@pytest.mark.parametrize("arch",["amd64","arm64"])
def test_pinned_exact_identity(arch):
    root,manifest,config=evidence(arch)
    expected={"platform":"linux/"+arch,"manifest_digest":p.digest(manifest),"image_id":p.digest(config),"diff_ids":[DIFF]}
    assert p.verify(p.digest(root),"linux/"+arch,root,manifest,config)==expected
    assert p.verify(p.digest(manifest),"linux/"+arch,manifest,None,config)==expected

@pytest.mark.parametrize("part",[0,1,2])
def test_tampered_evidence_refused(part):
    items=list(evidence())
    pinned=p.digest(items[0])
    items[part]+=b" "
    with pytest.raises(ValueError):p.verify(pinned,"linux/amd64",*items)

def test_wrong_platform_and_ambiguous_selection():
    root,manifest,config=evidence()
    with pytest.raises(ValueError):p.verify(p.digest(root),"linux/arm64",root,manifest,config)
    value=json.loads(root)
    value["manifests"]*=2
    bad=raw(value)
    with pytest.raises(ValueError,match="ambiguous"):p.verify(p.digest(bad),"linux/amd64",bad,manifest,config)
    value=json.loads(root);value["manifests"][0]["size"]+=1
    bad=raw(value)
    with pytest.raises(ValueError,match="size"):p.verify(p.digest(bad),"linux/amd64",bad,manifest,config)

def test_config_platform_and_layer_count_refused():
    _,manifest,config=evidence()
    for change in ({"architecture":"arm64"},{"rootfs":{"type":"layers","diff_ids":[]}}):
        config2=raw({**json.loads(config),**change})
        manifest2=raw({**json.loads(manifest),"config":desc(config2,CONFIG)})
        with pytest.raises(ValueError):p.verify(p.digest(manifest2),"linux/amd64",manifest2,None,config2)

def test_duplicate_json_and_untrusted_root_refused():
    root,manifest,config=evidence()
    with pytest.raises(ValueError):p.verify("sha256:"+"a"*64,"linux/amd64",root,manifest,config)
    bad=b'{"schemaVersion":2,"schemaVersion":2}'
    with pytest.raises(ValueError):p.verify(p.digest(bad),"linux/amd64",bad,None,config)
    bad=raw({"schemaVersion":2,"mediaType":[]})
    with pytest.raises(ValueError):p.verify(p.digest(bad),"linux/amd64",bad,None,config)
