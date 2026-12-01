"""Disposable test only: normalize a locally built fixture, never trust user input."""
import json
from pathlib import Path
import sys
import tarfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from worker import portable_image_archive as archive, portable_image_identity as identity

root=Path(sys.argv[1])
with tarfile.open(root/"images.tar","r:") as saved:
    rows=json.load(saved.extractfile("manifest.json"))
    assert len(rows)==1
    config=saved.extractfile(rows[0]["Config"]).read()
value=json.loads(config)
ident=identity.digest(config)
assert ident==(root/"id").read_text().strip()
# Synthetic registry manifest for this locally built disposable image only.
# Production must use exact registry bytes and the release-pinned root digest.
manifest=json.dumps({"schemaVersion":2,"mediaType":"application/vnd.oci.image.manifest.v1+json",
    "config":{"digest":ident,"size":len(config),"mediaType":"application/vnd.oci.image.config.v1+json"},
    "layers":[{} for _ in value["rootfs"]["diff_ids"]]},separators=(",",":")).encode()
with (root/"images.tar").open("rb") as source,(root/"normalized.tar").open("xb") as output:
    proof=archive.normalize(source,output,pinned_digest=identity.digest(manifest),
        platform=value["os"]+"/"+value["architecture"],root_bytes=manifest,manifest_bytes=None,config_bytes=config)
assert proof["image_id"]==ident
print("Native Docker save normalized using exact fixture config and layer bytes.")
