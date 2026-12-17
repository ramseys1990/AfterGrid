"""Read-only native source admission fixture; no provider acquisition."""
import json
import os
from pathlib import Path
import subprocess
import tempfile


def main():
    image="ghcr.io/valhalla/valhalla:3.9.3"
    subprocess.run(["docker","pull",image],check=True,timeout=180)
    scripts=Path("modules/routing").resolve()
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        def inspect(slot,expected=None):
            p=subprocess.run(["docker","run","--rm","--network","none","--pull","never",
                "--read-only","--cap-drop","ALL","--security-opt","no-new-privileges",
                "--user",f"{os.getuid()}:{os.getgid()}",
                "-v",f"{root}:/routing:ro","-v",f"{scripts}:/aftergrid:ro",
                "--entrypoint","/bin/sh",image,"/aftergrid/inspect-build.sh",slot],
                capture_output=True,text=True,timeout=30)
            if expected is None:
                assert p.returncode!=0,(slot,p.stdout,p.stderr)
            else:
                assert p.returncode==0 and p.stdout.strip()==expected,(slot,p.stdout,p.stderr)
        inspect("initial")
        source=root/"region.osm.pbf"
        source.write_bytes(b"fixture")
        inspect("initial","build 7")
        inspect("candidate")
        first=root/"tiles"
        first.mkdir()
        (first/".aftergrid-ready").touch()
        inspect("initial","retain")
        inspect("candidate")
        incoming=root/"incoming.osm.pbf"
        incoming.symlink_to(source)
        inspect("candidate")
        incoming.unlink()
        incoming.write_bytes(b"replacement")
        inspect("candidate","build 11")
        second=root/"tiles-next"
        second.mkdir()
        (second/".aftergrid-ready").touch()
        inspect("candidate")
        (root/"active-slot").write_text("tiles-next\n")
        inspect("initial","retain")
        inspect("candidate")
        (first/".aftergrid-ready").unlink()
        first.rmdir()
        inspect("candidate","build 7")
        (root/"active-slot").unlink()
        (root/"active-slot").symlink_to(incoming)
        inspect("initial")
        inspect("candidate")
        inspect("../unexpected")
        assert source.read_bytes()==b"fixture" and incoming.read_bytes()==b"replacement"
    print("Read-only source/slot inspection: retain, initial, both replacement directions, missing/symlink/occupied/invalid refusal passed.")


if __name__=="__main__":
    main()
