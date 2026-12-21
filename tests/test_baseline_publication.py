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
        "2.1.0" if case == "later" else "2.0.0")
    upgrade = case.startswith("upgrade")
    if upgrade:
        version = "2.0.1"
    (root / "core/VERSION").write_text(version + "\n")
    write_record(root, "releases/core-update.json", release("1.3.0", "c" * 40))
    write_record(root, INDEPENDENT, release("2.0.0", "cbdf7aaf056943f2b3f07ad988ba5d2571fb5bf9") if upgrade else EMPTY)
    write_record(root, "releases/core-compatibility.json", EMPTY)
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
                "minimum_updater": "1.3.0", "protocol": 2 if case == "upgrade-wrong-contract" else 1}})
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
test "$1" = api
case "$2" in
  */git/ref/heads/main) git rev-parse HEAD ;;
  */actions/workflows/independent-upgrade-preflight.yml/runs*)
    if [[ "$CASE" != upgrade-no-proof ]]; then echo 456; fi ;;
  */actions/runs/456/jobs*) echo marketplace,published-scope ;;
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
