"""Exercise the publication gate without contacting GitHub or publishing."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import textwrap

import pytest

WORKFLOW = Path(__file__).resolve().parents[1] / ".github/workflows/release-draft.yml"
pytestmark = pytest.mark.skipif(
    not all(shutil.which(tool) for tool in ("git", "bash", "jq")),
    reason="Publication gate requires git, bash and jq",
)
EMPTY = {"format": 1, "release": None}
INDEPENDENT = "releases/core-update-independent.json"


def git(root, *args):
    return subprocess.check_output(
        ["git", "-C", str(root), *args], text=True
    ).strip()


def write_record(root, path, record):
    (root / path).write_text(json.dumps(record) + "\n")


def release(version, commit):
    return {"format": 1, "release": {
        "version": version, "commit": commit,
        "archive_sha256": "a" * 64, "source_sha256": "b" * 64,
    }}


@pytest.mark.parametrize("case, expected", [
    ("images", INDEPENDENT),
    ("images-no-arm", None),
    ("images-wrong-commit", None),
    ("images-no-run", None),
    ("images-wrong-proof", None),
    ("images-old-updater", None),
    ("images-no-marker", None),
    ("images-no-upgrade", None),
    ("images-mutable", None),
    ("patch", INDEPENDENT),
    ("patch-no-arm", None),
    ("patch-missing-proof", None),
    ("patch-wrong-updater", None),
    ("upgrade", INDEPENDENT),
    ("upgrade-no-proof", None),
    ("upgrade-wrong-contract", None),
    ("upgrade-extra-change", None),
    ("baseline", "releases/core-update-independent.json"),
    ("legacy", "releases/core-update.json"),
    ("empty", ""),
    ("later", None),
    ("legacy-crossing", None),
    ("wrong-target", None),
    ("extra-change", None),
    ("wrong-parent", None),
    ("compatibility", None),
    ("no-core-check", None),
    ("no-ui-check", None),
    ("no-installer", None),
])
def test_publication_admission(tmp_path, case, expected):
    root = tmp_path / "repo"
    root.mkdir()
    git(root, "init", "-q")
    git(root, "config", "user.email", "fixture@example.invalid")
    git(root, "config", "user.name", "Fixture")
    (root / "core").mkdir()
    (root / "releases").mkdir()
    version = "1.3.0" if case in {"legacy", "legacy-crossing"} else (
        "2.2.0" if case == "later" else "2.0.0")
    patch = case.startswith("patch")
    prebuilt = case.startswith("images")
    upgrade = prebuilt or patch or case.startswith("upgrade")
    if upgrade:
        version = "2.1.0" if prebuilt else "2.0.2" if patch else "2.0.1"
    (root / "core/VERSION").write_text(version + "\n")
    write_record(root, "releases/core-update.json", release("1.3.0", "c" * 40))
    write_record(root, INDEPENDENT, release("2.0.0", "cbdf7aaf056943f2b3f07ad988ba5d2571fb5bf9") if upgrade else EMPTY)
    write_record(root, "releases/core-compatibility.json", EMPTY)
    if prebuilt:
        write_record(root, INDEPENDENT, {"format":1,"release":{"version":"2.0.2","commit":"f9b17362779c1f19b4199d95884ef32d761d7577","archive_sha256":"4abd98349ef3c09b695a65d93013f15c59739656b1a0e3512b52648f686dc015","source_sha256":"cb7387394df13e625cc0713abbd51974af40c5eb59e3cb2de645fcca1950425b"}})
        if case != "images-no-marker":
            (root / "core/PREBUILT").write_text("1\n")
        write_record(root, "releases/updater.json", {"format":1,"release":{"version":"1.3.2","commit":"35685b67a81f8bb9d1a7ada6af6ca2f6bc762227","protocol":1,"images":{"linux/amd64":{"image_id":"sha256:7afa1ea774eadce2250997e99b37742a98e4a78c22002a2f3183fe08a2278a0c","archive_sha256":"e306228118e07db6bbf8b4d70742407a2989793e82598eaa935f8514968d8790"},"linux/arm64":{"image_id":"sha256:7d1120a2839ac49ad057d4277fc64a0014cb81780249ac3c7a5d12ec28f5da35","archive_sha256":"2b00696d2cb9dc1ae49e9bd876314ffb5b98f863a6c2bcf84aff9d9be57f678e"}}}})
    if patch:
        previous = {"version":"2.0.1","commit":"c6d9d562f378d631dc551175c347e9480b21df5a","archive_sha256":"4efd4a160e289d88b0e32e54b1e576c19a3e07b88af611f20e4c347bdae286ee","source_sha256":"981e7839ece87207f71238f5933804bd9b073a8c80478b1a5bef507be8ff401e"}
        write_record(root, INDEPENDENT, {"format": 1, "release": previous})
        write_record(root, "releases/core-compatibility.json", {"format": 1, "release": {"target": previous}})
        write_record(root, "releases/updater.json", EMPTY)
    git(root, "add", ".")
    git(root, "commit", "-qm", "Candidate")
    candidate = git(root, "rev-parse", "HEAD")
    if case not in {"legacy", "empty"}:
        write_record(root, INDEPENDENT, release(
            "2.1.0" if case == "wrong-target" else "2.0.0",
            "d" * 40 if case == "wrong-parent" else candidate,
        ))
        if upgrade:
            offer = release(version, candidate)
            write_record(root, INDEPENDENT, offer)
            write_record(root, "releases/core-compatibility.json", {
                "format": 1, "release": {"target": offer["release"], "minimum_source": "2.0.0",
                "minimum_updater": "1.3.2" if prebuilt and case != "images-old-updater" else "1.3.1" if patch else "1.3.0", "protocol": 2 if case == "upgrade-wrong-contract" else 1}})
        if prebuilt:
            pairs = {p: {"core": "sha256:"+"1"*64, "worker": "sha256:"+"2"*64}
                     for p in ("linux/amd64", "linux/arm64")}
            if case == "images-no-arm":
                del pairs["linux/arm64"]
            if case == "images-mutable":
                pairs["linux/amd64"]["core"] = "latest"
            write_record(root, "releases/core-images.json", {
                "commit": "e"*40 if case == "images-wrong-commit" else candidate, "images": pairs})
        if patch:
            images = {p: {"archive_sha256": "a"*64, "image_id": "sha256:"+"b"*64}
                      for p in ("linux/amd64","linux/arm64")}
            if case == "patch-no-arm":
                del images["linux/arm64"]
            write_record(root, "releases/updater.json", {"format": 1, "release": {
                "version": "1.3.1", "protocol": 1, "images": images,
                "commit": "f"*40 if case == "patch-wrong-updater" else candidate}})
        if case in {"extra-change", "upgrade-extra-change"}:
            (root / "unreviewed").write_text("unexpected")
        if case == "compatibility":
            write_record(root, "releases/core-compatibility.json",
                         {"format": 1, "release": {"target": "unsupported"}})
        git(root, "add", ".")
        git(root, "commit", "-qm", "Approval")

    # Only run the actual read-only gate. A stub supplies Actions evidence;
    # the remaining publication code is deliberately never executed.
    job = WORKFLOW.read_text().split("  publish-approved:\n", 1)[1]
    prefix = job.split("        run: |\n", 1)[1].split(
        "          # Resolve exactly one official draft/published release", 1)[0]
    command = textwrap.dedent(prefix) + '\n' + 'printf "%s\\n" "$record"\n'
    fake_bin = tmp_path / "bin"
    fake_bin.mkdir()
    gh = fake_bin / "gh"
    gh.write_text("""#!/bin/bash
set -eu
if [[ "$1 $2" == "run download" ]]; then
  test "$3" = 789 && test "$7" = proposed-core-images || exit 99
  mkdir "$9"
  cp releases/core-images.json "$9/"
  if [[ "$CASE" == images-wrong-proof ]]; then echo '{}' > "$9/core-images.json"; fi
  exit 0
fi
test "$1" = api
case "$2" in
  */git/ref/heads/main) git rev-parse HEAD ;;
  */actions/workflows/independent-upgrade-preflight.yml/runs*)
    if [[ "$CASE" != upgrade-no-proof ]]; then echo 456; fi ;;
  */actions/workflows/prebuilt-core.yml/runs*)
    if [[ "$CASE" != images-no-run ]]; then echo 789; fi ;;
  */actions/runs/456/jobs*) if [[ "$CASE" == images* && "$CASE" != images-no-upgrade ]]; then echo marketplace,updater-amd64,updater-arm64,upgrade-2.0.0,upgrade-2.0.1,upgrade-2.0.2
    elif [[ "$CASE" == patch* && "$CASE" != patch-missing-proof ]]; then echo marketplace,updater-amd64,updater-arm64,upgrade-2.0.0,upgrade-2.0.1
    else echo marketplace,published-scope; fi ;;
  */actions/workflows/ci.yml/runs*)
    if [[ "$CASE" == no-core-check ]]; then echo 0
    elif [[ "$4" == *'.id'* ]]; then echo 123
    else echo 1; fi ;;
  */actions/workflows/production-ui.yml/runs*)
    if [[ "$CASE" == no-ui-check ]]; then echo 0; else echo 1; fi ;;
  */actions/runs/123/jobs*)
    if [[ "$CASE" == no-installer ]]; then echo 0; else echo 1; fi ;;
  *) exit 97 ;;
esac
""")
    gh.chmod(0o755)
    result = subprocess.run(["bash", "-c", command], cwd=root, text=True,
        capture_output=True, env={**os.environ, "CASE": case,
        "RUNNER_TEMP": str(tmp_path), "GH_REPO": "fixture/fixture", "PATH": str(fake_bin) + os.pathsep + os.environ["PATH"]})
    if expected is None:
        assert result.returncode != 0, result.stdout
    else:
        assert result.returncode == 0, result.stderr + result.stdout
        assert result.stdout.strip() == expected
