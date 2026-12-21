"""Read-only native source admission fixture; no provider acquisition."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from worker.routing_budget_selection import inspect_source


def main():
    image="ghcr.io/valhalla/valhalla:3.9.3"
    subprocess.run(["docker","pull",image],check=True,timeout=180)
    scripts=Path("modules/routing").resolve()
    with tempfile.TemporaryDirectory() as temp:
        root=Path(temp)
        # Run the exact reviewed Compose service plus the worker's ephemeral
        # override. The inherited apps network is intentionally absent.
        routing=root/"content/routing"
        routing.mkdir(parents=True)
        modules=root/"modules/routing"
        modules.mkdir(parents=True)
        import shutil
        shutil.copytree(scripts,modules,dirs_exist_ok=True)
        shutil.copytree("worker/routing",root/"worker/routing")
        env={**os.environ,"AFTERGRID_ROOT":str(root)}
        prefix=("compose","--project-name","aftergrid-routing-inspection-test",
                "--project-directory",str(modules),"--file",str(modules/"compose.yaml"),
                "--file",str(Path("worker/routing-build.yaml").resolve()))
        def invoke(*args,timeout=30):
            return subprocess.check_output(["docker",*args],env=env,text=True,timeout=timeout)
        def inspect(slot,expected=None):
            try:
                observed=inspect_source(prefix,invoke,root,slot)
            except (subprocess.CalledProcessError,ValueError):
                if expected is None:
                    return
                raise
            assert expected is not None,(slot,observed)
            assert observed==(None if expected=="retain" else int(expected.split()[1]))
        root=routing
        # The real inspection command now supplies the same data bind and
        # reviewed image as the worker. Keep the negative and positive cases.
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
