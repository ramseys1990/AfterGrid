"""Prepare commit-bound release notes and exact source evidence; never publish."""
import argparse
import json
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import core_update as update


def prepare_metadata(root,archive,output,version,commit):
    if not update.STABLE_VERSION.fullmatch(version) or not update.COMMIT.fullmatch(commit):
        raise ValueError("Expected stable X.Y.Z and exact commit")
    root=Path(root);archive=Path(archive);output=Path(output)
    if update.source_version(root)!=version:
        raise ValueError("Release version differs from checked-out source")
    text=(root/"CHANGELOG.md").read_text(encoding="utf-8")
    match=re.search(r"(?m)^## "+re.escape(version)+r"[ \t]*\r?$",text)
    if not match:raise ValueError("Add a changelog section for this exact version")
    notes=re.split(r"(?m)^## ",text[match.end():],maxsplit=1)[0].strip()
    if not notes:raise ValueError("Release notes cannot be empty")
    checksum=update.assets.sha256_file(archive)
    with tempfile.TemporaryDirectory(prefix="aftergrid-release-") as tmp:
        source=Path(tmp)/"source"
        update.extract_candidate(archive,source,commit,checksum)
        if update.source_version(source)!=version:
            raise ValueError("Archived release version differs")
        digest=update.candidate_source_digest(source)
        if digest!=update.candidate_source_digest(root):
            raise ValueError("Archived source differs from checked-out release")
    output.mkdir(mode=0o700)
    record={"version":version,"tag":"v"+version,"commit":commit,
            "archive_sha256":checksum,"source_sha256":digest}
    (output/"aftergrid-release.json").write_text(json.dumps(record,sort_keys=True,indent=2)+"\n")
    (output/"release-notes.md").write_text(notes+"\n")
    return record


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,required=True)
    parser.add_argument("--archive",type=Path,required=True)
    parser.add_argument("--output",type=Path,required=True)
    parser.add_argument("--version",required=True)
    parser.add_argument("--commit",required=True)
    args=parser.parse_args()
    print(json.dumps(prepare_metadata(args.root,args.archive,args.output,args.version,args.commit)))
