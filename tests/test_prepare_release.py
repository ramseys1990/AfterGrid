import json
import tarfile
from pathlib import Path

import pytest
from scripts.prepare_release import prepare_metadata

COMMIT="a"*40
VERSION="1.2.0"


def fixture(tmp_path):
    root=tmp_path/"checkout";root.mkdir()
    for name in ("core","worker","modules"):(root/name).mkdir()
    for name in ("core/Dockerfile","worker/Dockerfile","compose.yaml","modules/fixture.yaml"):
        (root/name).write_text("fixture\n")
    (root/"core/VERSION").write_text(VERSION+"\n")
    (root/"CHANGELOG.md").write_text("# Changelog\n\n## "+VERSION+"\n- Verified release change.\n\n## 1.1.0\n- Old change.\n")
    archive=tmp_path/"source.tar.gz"
    with tarfile.open(archive,"w:gz") as out:
        out.add(root,arcname="AfterGrid-"+COMMIT)
    return root,archive


def test_metadata_exact_version_and_source(tmp_path):
    root,archive=fixture(tmp_path)
    output=tmp_path/"evidence"
    result=prepare_metadata(root,archive,output,VERSION,COMMIT)
    assert result["version"]==VERSION and result["tag"]=="v"+VERSION and result["commit"]==COMMIT
    assert len(result["source_sha256"])==len(result["archive_sha256"])==64
    assert json.loads((output/"aftergrid-release.json").read_text())==result
    assert (output/"release-notes.md").read_text()=="- Verified release change.\n"


@pytest.mark.parametrize("mode",["version","notes","source","commit"])
def test_metadata_refuses_inconsistent_release(tmp_path,mode):
    root,archive=fixture(tmp_path)
    version=VERSION;commit=COMMIT
    if mode=="version":version="1.3.0"
    elif mode=="notes":(root/"CHANGELOG.md").write_text("# No release notes\n")
    elif mode=="source":(root/"core/Dockerfile").write_text("different\n")
    else:commit="b"*40
    output=tmp_path/"evidence"
    with pytest.raises(ValueError):prepare_metadata(root,archive,output,version,commit)
    assert not output.exists()
