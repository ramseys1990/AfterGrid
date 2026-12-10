"""One-time regression against the actual immutable published archives.

Read-only evidence: no Docker, maintenance or installed appliance mutations.
This deliberately demonstrates the old updater's refusal; it does not repair it.
"""
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import core_update as update

OLD={"version":"1.2.1","commit":"61e760a0aa456ba45b51c30fd7f202fa73e0c31f",
     "archive_sha256":"5b646b5aa08c08c7a0912852d01f7a5ce9e45fed01330dcf2aa7fea28f13b170",
     "source_sha256":"add890f0408d2bd7aae923e7b87e56f7c8fc6126e51aa0dd5372101d2f6e1cc3"}
NEW={"version":"1.3.0","commit":"4d70b9b029c00182b3c26385b9d7df143e450b1e",
     "archive_sha256":"a96f5f6ea2e5083d13f3fc0a716e1f93ca2131e16cae71edc251b6e1ec53527f",
     "source_sha256":"55b5fee62df5c29d7adf7d39a42de5707f1fba5fa9aa9950addeffc4ac2060e2"}
EXPECTED={"maps/README.md","tailscale/compose.yaml","tailscale/module.yaml"}


def inspect(old_archive,new_archive):
    with tempfile.TemporaryDirectory(prefix="aftergrid-published-scope-") as folder:
        old,new=(Path(folder)/name for name in ("old","new"))
        for path,root,record in ((old_archive,old,OLD),(new_archive,new,NEW)):
            update.extract_candidate(Path(path),root,record["commit"],record["archive_sha256"])
            assert update.source_version(root)==record["version"]
            assert update.candidate_source_digest(root)==record["source_sha256"]
        (old/".env").write_text("AFTERGRID_BIND=127.0.0.1\n")
        assert (old/"compose.yaml").read_bytes()==(new/"compose.yaml").read_bytes()
        before,after=(update.tree_hashes(root/"modules") for root in (old,new))
        changes={name for name in before.keys()|after.keys() if before.get(name)!=after.get(name)}
        assert changes==EXPECTED,changes
        if hasattr(update,"classify_module_scope"):
            assert update.classify_module_scope(old/"modules",new/"modules")=={
                "kind":"additive","added_modules":["tailscale"],"documentation":["maps/README.md"]}
        # Execute the released v1.2.1 scope check, not a reimplementation.
        # Disable pyc generation to avoid changing the reviewed source trees.
        check="""import sys
from pathlib import Path
import core_update_tools as old
root,target=map(Path,sys.argv[1:])
assert old.check_scope(root,root)
try:
    old.check_scope(root,target)
except ValueError as exc:
    assert str(exc)=="Module changes require a separately reviewed upgrade",str(exc)
else:
    raise AssertionError("Old updater unexpectedly accepted changed modules")
"""
        subprocess.run([sys.executable,"-B","-c",check,str(old),str(new)],
                       cwd=old/"worker",check=True,timeout=30)
        assert update.candidate_source_digest(old)==OLD["source_sha256"]
        assert update.candidate_source_digest(new)==NEW["source_sha256"]
        return {"from":OLD["version"],"to":NEW["version"],"compose_unchanged":True,
                "changed_module_paths":sorted(changes),"old_updater_refused":True}


if __name__=="__main__":
    print(json.dumps(inspect(*sys.argv[1:]),sort_keys=True))
