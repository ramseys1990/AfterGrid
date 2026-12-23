"""Exercise digest-only delivery on a disposable GitHub Actions runner."""
import core_update_tools as update
import json
import os
from pathlib import Path
import shutil
import signal
import tempfile
import re
import subprocess
from unittest.mock import patch


REGISTRY = "127.0.0.1:5000"


def docker(*args):
    return subprocess.check_output(["docker", *args], text=True, timeout=300).strip()


def check_rollback(pair):
    """Fail a real trial after startup, with the test registry offline."""
    fixture = Path(tempfile.mkdtemp(prefix="aftergrid-guided-ci-"))
    root = fixture / "original"
    root.mkdir()
    shutil.copy("compose.yaml", root)
    shutil.copytree("modules", root / "modules")
    candidate = Path(tempfile.mkdtemp(dir=fixture))
    if docker("ps", "-aq", "--filter", "label=com.docker.compose.project=aftergrid-core"):
        raise RuntimeError("Expected an empty hosted runner")
    (root / ".env").write_text("AFTERGRID_ROOT=" + str(root) + "\n")
    for path in ("data/core", "content/kiwix", "content/maps", "content/routing"):
        (root / path).mkdir(parents=True, exist_ok=True)
        os.chown(root / path, 10001, 10001)
    previous = {}
    # Start the released services so they initialize the databases under test.
    for name, image in pair.items():
        tag = "aftergrid-baseline/" + name + ":test"
        identity = docker("image", "inspect", "--format", "{{.Id}}", tag)
        assert identity != image["image"]
        previous[name] = {"tag": tag, "image": identity}
    sentinel = docker("run", "-d", "--network", "none", "--pull", "never",
                      "--entrypoint", "sleep", previous["worker"]["image"], "900")
    try:
        prior = update.replace_core(root, previous)
        marker = root / "data/core/retained.txt"
        marker.write_text("original")
        plan = {"candidate": pair, "previous": prior, "configuration": {}}
        retained = {"previous": previous, "candidate_sha256": "a" * 64}

        class FailedProbe(Exception):
            pass

        def reject():
            (candidate / "core-trial/retained.txt").write_text("trial")
            raise FailedProbe()

        try:
            update.trial_replacement(root, candidate, plan, retained, reject)
        except FailedProbe:
            pass
        else:
            raise AssertionError("Expected the trial probe to fail")
        state = json.loads((candidate / "activation.json").read_text())
        assert state["phase"] == "returned_to_previous" and not state["trial_verified"]
        current = update.live_core(root)
        for name in previous:
            assert current[name]["image"] == previous[name]["image"]
            assert state["trial_containers"][name]["image"] == pair[name]["image"]
        assert marker.read_text() == "original"
        assert docker("inspect", "--format", "{{.State.Running}}", sentinel) == "true"
        print("Failed trial restored both healthy baseline images and preserved original state")
        check_interruption(root, pair, current)
        assert marker.read_text() == "original"
        assert docker("inspect", "--format", "{{.State.Running}}", sentinel) == "true"
    finally:
        docker("rm", "-f", sentinel)
        update.scoped_compose(root, "down")


def check_interruption(root, pair, prior):
    """Kill only the trial process. Recover using the saved on-disk record."""
    candidate = Path(tempfile.mkdtemp(dir=root.parent))
    source = candidate / "source"
    source.mkdir()
    shutil.copy(root / "compose.yaml", source)
    shutil.copytree(root / "modules", source / "modules")
    # The fixture needs stable source identities, not a build context.
    for name in pair:
        (source / name).mkdir()
        (source / name / "image-id").write_text(pair[name]["image"])
    plan = dict(format=1, root=str(root), activated=False, previous=prior,
                candidate=pair, platform=update.assets.local_docker(),
                configuration=update.check_scope(root, source),
                source_sha256=update.candidate_source_digest(source))
    update.write_private_json(candidate / "candidate.json", plan)
    retained = update.retain_previous(root, candidate)
    update.write_private_json(root / "data/core/recovery-maintenance.json",
                              dict(phase="updating", candidate_sha256=retained["candidate_sha256"]))

    def interrupt():
        (candidate / "core-trial/retained.txt").write_text("interrupted")
        os.kill(os.getpid(), signal.SIGKILL)

    pid = os.fork()
    if pid == 0:
        try:
            update.trial_replacement(root, candidate, plan, retained, interrupt)
        finally:
            os._exit(1)
    assert os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]) == -signal.SIGKILL
    assert update.inspect_trial(candidate)["phase"] == "verifying"
    # Restart only the two trial containers. Neither the daemon nor any
    # unrelated service is restarted. A fresh process reads the journal.
    trial = update.live_core(root, candidate / "trial-compose.json")
    docker("restart", trial["worker"]["container"], trial["core"]["container"])
    subprocess.run(["python3", "-c",
                    "from pathlib import Path; import sys, core_update_tools as u; "
                    "u.reconcile_trial(Path(sys.argv[1]), Path(sys.argv[2]))",
                    str(root), str(candidate)], check=True, timeout=420,
                   env={**os.environ, "AFTERGRID_DISPOSABLE_RECOVERY_TEST": "1"})
    state = update.read_json_private(candidate / "activation.json")
    assert state["reconciled_interruption"] and state["phase"] == "returned_to_previous"
    current = update.live_core(root)
    assert all(current[name]["image"] == prior[name]["image"] for name in prior)
    print("Interrupted trial recovered offline using the original images and journal")


def main():
    if os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted":
        raise SystemExit("Requires a disposable hosted runner")
    commit = os.environ["GITHUB_SHA"]
    arch = docker("version", "--format", "{{.Server.Arch}}")
    assert arch in ("amd64", "arm64")
    refs = {}
    tags = {}
    for service in ("core", "worker"):
        local = f"aftergrid-candidate/{service}:{commit}-{commit[:12]}"
        repo = f"{REGISTRY}/aftergrid-{service}"
        tag = f"{repo}:candidate"
        docker("tag", local, tag)
        result = docker("push", tag)
        digest = re.search(r"digest: (sha256:[a-f0-9]{64})\b", result)
        if not digest:
            raise RuntimeError("Missing registry digest")
        refs[service] = digest[1]
        tags[service] = tag
        docker("image", "rm", local)

    # Move the core tag to the wrong image. A tag-based download would now fail.
    docker("tag", tags["worker"], tags["core"])
    docker("push", tags["core"])
    docker("image", "rm", *tags.values())
    # Exercise the same pull and verification path as the appliance.
    update.CORE_IMAGE_PREFIX = REGISTRY + "/aftergrid-"
    # Stub only the approval download. Exercise the real selection and pull.
    approval = dict(version="2.1.0", commit=commit, archive_sha256="b"*64,
                    source_sha256="c"*64, approval_commit="d"*40, asset_id=1, size=100)
    platform = "linux/" + arch
    images = {p: {"core": "sha256:" + "1"*64, "worker": "sha256:" + "2"*64}
              for p in update.release_approval.UPDATER_PLATFORMS}
    images[platform] = refs
    with tempfile.TemporaryDirectory() as directory, patch.object(
            update.release_approval, "fetch_json", return_value={"commit": commit, "images": images}
    ), patch.object(update, "build_candidate", side_effect=AssertionError("Receiver attempted a build")):
        source = Path(directory)
        (source / "core").mkdir()
        (source / "core/PREBUILT").write_bytes(b"1\n")
        pair = update.prepare_images(source, commit, commit[:12], platform, approval)
    for service, item in pair.items():
        update.image_ref_matches(item["tag"], item["image"])
        assert item["tag"] == f"aftergrid-candidate/{service}:{commit}-{commit[:12]}"
    try:
        update.pull_candidate(refs, "0" * 40, "1" * 12, "linux/" + arch)
    except ValueError as exc:
        if str(exc) != "Prebuilt image identity mismatch":
            raise
    else:
        raise AssertionError("Accepted images from another release")
    docker("stop", os.environ["TEST_REGISTRY"])
    check_rollback(pair)
    print(f"Verified both pinned images on linux/{arch} after the tag changed")


if __name__ == "__main__":
    main()
