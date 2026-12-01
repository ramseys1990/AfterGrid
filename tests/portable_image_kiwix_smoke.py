"""Acquire exact Kiwix registry evidence online, then admit on a no-WAN test daemon."""
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import urllib.request
import xml.etree.ElementTree as ET

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from worker import portable_image_admission as admission,portable_image_identity as identity
from worker import recovery_assets

def exact_raw(ref,expected):
    raw=subprocess.check_output(["docker","buildx","imagetools","inspect","--raw",ref],timeout=60)
    # Some CLI versions append a display newline. Remove only when the
    # immutable registry digest proves the exact original byte sequence.
    for candidate in (raw,raw.removesuffix(b"\n")):
        if identity.digest(candidate)==expected:return candidate
    raise ValueError("Registry response bytes do not match pinned digest")

def prepare(folder,fixture,ref):
    folder.mkdir(mode=0o700)
    pin=admission.pinned_digest(ref)
    platform=admission.docker("version","--format","{{.Server.Os}}/{{.Server.Arch}}")
    os_name,arch=platform.split("/")
    root=exact_raw(ref,pin)
    value=json.loads(root)
    child=None
    if value.get("mediaType") in identity.INDEX_TYPES:
        matches=[x for x in value["manifests"] if x.get("platform",{}).get("os")==os_name and
                 x.get("platform",{}).get("architecture")==arch and
                 x.get("platform",{}).get("variant","") in ("","v8")]
        assert len(matches)==1
        selected=matches[0]["digest"]
        child=exact_raw("ghcr.io/kiwix/kiwix-serve@"+selected,selected)
        (folder/"platform.json").write_bytes(child)
    ident=json.loads(admission.docker("image","inspect","--format","{{json .Id}}",ref))
    recovery_assets.save_images([{"image_id":ident}],folder/"image.tar")
    with tarfile.open(folder/"image.tar","r:") as saved:
        row=json.load(saved.extractfile("manifest.json"))
        assert len(row)==1
        config=saved.extractfile(row[0]["Config"]).read()
    proof=identity.verify(pin,platform,root,child,config)
    assert proof["image_id"]==ident
    (folder/"root.json").write_bytes(root)
    (folder/"config.json").write_bytes(config)
    (folder/"reference.txt").write_text(ref)
    shutil.copyfile(fixture,folder/"fixture.zim")
    print("Actual registry-pinned Kiwix config and native saved image staged.")

def target(folder,ref):
    import socket
    assert {name for _,name in socket.if_nameindex()}=={"lo"},"Outer harness must have no WAN"
    assert not admission.image_ids()
    assert admission.docker("ps","-aq")==""
    assert (folder/"reference.txt").read_text()==ref
    with tempfile.TemporaryDirectory(prefix="portable-image-target-") as tmp:
        stage=Path(tmp)
        child=folder/"platform.json"
        args=dict(reviewed_ref=ref,root_bytes=(folder/"root.json").read_bytes(),
                  manifest_bytes=child.read_bytes() if child.exists() else None,config_bytes=(folder/"config.json").read_bytes())
        with (folder/"image.tar").open("rb") as source:
            proof=admission.admit(source,stage,confirmed=True,**args)
        ident=proof["image_id"]
        assert admission.image_ids()=={ident} and admission.tags()=={}
        with (folder/"image.tar").open("rb") as source:
            assert admission.admit(source,stage,confirmed=True,**args)==proof
        library=stage/"library";library.mkdir(mode=0o755)
        shutil.copyfile(folder/"fixture.zim",library/"fixture.zim")
        # Native image provides kiwix-manage; no downloaded helper required.
        admission.docker("run","--rm","--pull","never","--network","none","--user","0",
            "--entrypoint","kiwix-manage","-v",str(library)+":/data","-w","/data",ident,"library.xml","add","fixture.zim",timeout=60)
        reader=admission.docker("run","-d","--pull","never","-p","127.0.0.1:18777:8080",
            "-v",str(library)+":/data:ro",ident,"--library","/data/library.xml",timeout=60)
        try:
            opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
            def get(path):
                with opener.open("http://127.0.0.1:18777"+path,timeout=5) as r:return r.read(2*1024*1024)
            for _ in range(60):
                try:
                    data=get("/catalog/v2/entries")
                    break
                except OSError:time.sleep(.5)
            else:raise AssertionError("Reader unavailable")
            ns="{http://www.w3.org/2005/Atom}"
            entries=ET.fromstring(data).findall(ns+"entry")
            assert len(entries)==1
            href=next(x.get("href") for x in entries[0].findall(ns+"link") if x.get("type")=="text/html")
            assert href.startswith("/") and not href.startswith("//")
            assert b"<html" in get(href).lower()
            print("Independent no-WAN Docker daemon admitted exact Kiwix image and served native ZIM article.")
        finally:admission.docker("rm","-f",reader)

if __name__=="__main__":
    if sys.argv[1]=="prepare":prepare(Path(sys.argv[2]),Path(sys.argv[3]),sys.argv[4])
    elif sys.argv[1]=="target":target(Path(sys.argv[2]),sys.argv[3])
    else:raise SystemExit("prepare or target required")
