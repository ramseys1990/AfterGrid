"""Actual independent provider pack recovery in disposable CI only.

Reuse the pinned native Kopia image and production read-only recovery helper.
Capture only the acquired native map or routing content, not live credentials,
job databases or a production appliance. Recheck the recovered bytes offline.
"""
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys

from marketplace_published_kopia_smoke import IMAGE, ROOT, recovery, tree


def logical_bytes(root):
    return sum(p.stat().st_size for p in root.rglob("*") if p.is_file())


def main(root, kind, owner):
    root=Path(root).resolve(strict=True)
    assert root.parent==Path(os.environ["RUNNER_TEMP"]).resolve()
    assert root.name=="geographic-packs"
    assert kind in ("maps","maps-known-scope","routing")
    group="routing" if kind=="routing" else "maps"
    source=root/group
    expected=tree(source)
    assert expected
    report=json.loads((root/"report.json").read_text())
    if group=="routing":
        assert expected["region.osm.pbf"]==report["sha256"]
        assert "tiles/.aftergrid-ready" in expected
        assert "tiles/.aftergrid-source" in expected
    else:
        assert len(report["archives"])==2
        assert set(expected)=={a["name"] for a in report["archives"]}
    workspace=root/"native-kopia";workspace.mkdir()
    repository=workspace/"repository";repository.mkdir()
    config=workspace/"config";config.mkdir()
    password=secrets.token_hex(32)
    env={**os.environ,"KOPIA_PASSWORD":password}
    cmd=["docker","run","--rm","--network","none","--pull","never",
         "--user","0:0","--env","KOPIA_PASSWORD",
         "--env","KOPIA_CONFIG_PATH=/config/repository.config",
         "--env","KOPIA_CHECK_FOR_UPDATES=false",
         "--mount",f"type=bind,src={repository},dst=/repository",
         "--mount",f"type=bind,src={config},dst=/config",
         "--mount",f"type=bind,src={source},dst=/source,readonly",
         "--entrypoint","/bin/kopia",IMAGE]
    def native(*args):
        subprocess.run([*cmd,*args],env=env,check=True,stdout=subprocess.DEVNULL,timeout=180)
    native("repository","create","filesystem","--path=/repository")
    native("snapshot","create","/source")
    before=tree(repository)
    listing=workspace/"list";listing.mkdir()
    run=recovery.native_repository_command(IMAGE,repository,listing,password)
    rows=[row for row in recovery.native_manifest_rows(run) if row.get("source",{}).get("path")=="/source"]
    assert len(rows)==1
    staging=workspace/"restore";staging.mkdir()
    restored=recovery.native_restore(IMAGE,repository,staging,password,"/source",rows[0]["id"])
    assert tree(restored)==expected,"Restored provider data differs"
    assert tree(source)==expected,"Source content changed"
    assert tree(repository)==before,"Read-only restore modified repository"
    if group=="routing":
        recovered=workspace/"recovered";recovered.mkdir()
        shutil.move(str(restored),str(recovered/"routing"))
        restored=recovered/"routing"
        shutil.copyfile(root/"report.json",recovered/"report.json")
        subprocess.run(["bash",str(ROOT/"tests/geographic_real_graph_smoke.sh"),
            str(recovered),"verify-restored"],cwd=ROOT,check=True,timeout=240)
    else:
        # Run native archive verification in an entirely disconnected
        # container; exact restore also preserves independently verified extents.
        for archive in report["archives"]:
            name=archive["name"]
            assert Path(name).name==name and name in expected
            subprocess.run(["docker","run","--rm","--network","none","--pull","never",
                "--user",owner,"-v",str(restored)+":/maps:ro",
                "aftergrid-geographic-pack:core","pmtiles","verify","/maps/"+name],
                check=True,timeout=180)
    assert tree(restored)==expected and tree(repository)==before and tree(source)==expected
    evidence={"kind":kind,"files":len(expected),"source_logical_bytes":logical_bytes(source),
              "repository_logical_bytes":logical_bytes(repository),
              "restored_logical_bytes":logical_bytes(restored),
              "exact_restore":True,"repository_unchanged":True,"source_unchanged":True}
    (root/"kopia-measurements.json").write_text(json.dumps(evidence,indent=2))
    print("Native Kopia exact acquired-pack recovery and offline validation passed:",json.dumps(evidence),flush=True)


if __name__=="__main__":
    if os.geteuid()!=0 or os.environ.get("AFTERGRID_DISPOSABLE_KOPIA_TEST")!="1":
        raise SystemExit("Disposable CI only")
    main(sys.argv[1],sys.argv[2],sys.argv[3])
