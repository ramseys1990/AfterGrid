#!/usr/bin/env python3
"""Fixed local entry point for the separately packaged system updater.

The installer bootstraps the bundled updater. Routine identity and status
operations are read-only. The exceptional local recovery action selects only
the exact retained previous updater, and refuses an unresolved transaction.
"""
import argparse
from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import tempfile

ROOT = Path("/opt/aftergrid")
STAGING = Path("/opt/aftergrid-updates")
PROTOCOL = 1
PIN = "aftergrid-updater:installed"
VERSION = re.compile(r"(?:0|[1-9][0-9]{0,5})(?:\.(?:0|[1-9][0-9]{0,5})){2}")
IMAGE = re.compile(r"sha256:[a-f0-9]{64}")
OFFLINE = ("run", "--rm", "--pull", "never", "--network", "none", "--read-only",
           "--cap-drop", "ALL", "--security-opt", "no-new-privileges")


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate updater selection field")
        result[key] = value
    return result


def directory(path, *, private=False):
    info = path.lstat()
    if (path.resolve(strict=True) != path or not stat.S_ISDIR(info.st_mode)
            or info.st_uid != 0 or info.st_mode & 0o022
            or private and stat.S_IMODE(info.st_mode) != 0o700):
        raise ValueError("Invalid local updater directory")
    return path


def validate_selection(row, *, previous_allowed=True):
    fields = {"format", "version", "image_id"}
    if (not isinstance(row, dict) or set(row) not in (fields, fields | {"previous"})
            or type(row["format"]) is not int or row["format"] != PROTOCOL
            or not isinstance(row["version"], str) or not VERSION.fullmatch(row["version"])
            or not isinstance(row["image_id"], str) or not IMAGE.fullmatch(row["image_id"])):
        raise ValueError("Invalid updater selection")
    if "previous" in row:
        if not previous_allowed:
            raise ValueError("Nested updater selection")
        old = validate_selection(row["previous"], previous_allowed=False)
        if old["image_id"] == row["image_id"] or old["version"] == row["version"]:
            raise ValueError("Previous updater must be distinct")
    return row


def parse_selection(data):
    return validate_selection(json.loads(data, object_pairs_hook=unique))


def read_selection():
    path = directory(STAGING, private=True) / "updater-selection.json"
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0
                or stat.S_IMODE(info.st_mode) != 0o600 or not 0 < info.st_size <= 4096):
            raise ValueError("Invalid private updater selection")
        data = stream.read(4097)
    if len(data) != info.st_size:
        raise ValueError("Updater selection changed during read")
    return parse_selection(data)


def docker(*args, timeout=20):
    # Do not use a remote Docker endpoint or an arbitrary caller context.
    if any(os.environ.get(key) for key in ("DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG")):
        raise ValueError("Use the local Docker engine")
    return subprocess.run(
        ["docker", "--host", "unix:///var/run/docker.sock", *args],
        check=True, capture_output=True, text=True, timeout=timeout,
    ).stdout.strip()


def verify_image(row):
    image = row["image_id"]
    actual, labels = json.loads(docker("image", "inspect", "--format",
                                      "[{{json .Id}},{{json .Config.Labels}}]", image))
    if (actual != image or not isinstance(labels, dict)
            or labels.get("org.aftergrid.component") != "updater"
            or labels.get("org.aftergrid.updater.protocol") != str(PROTOCOL)
            or labels.get("org.aftergrid.updater.version") != row["version"]):
        raise ValueError("Selected updater identity does not match")
    return row


def selected_image():
    return verify_image(read_selection())


def identity():
    row = selected_image()
    # The exact selected image must actually start, without access to the
    # host or network. The image label is not publisher approval.
    docker(*OFFLINE, row["image_id"], "--help")
    return row


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_initial_selection(row):
    """Publish once; an existing receipt is never overwritten."""
    directory(STAGING, private=True)
    row = parse_selection(json.dumps(row))
    fd, name = tempfile.mkstemp(prefix=".updater-selection-", dir=STAGING)
    try:
        with os.fdopen(fd, "w") as out:
            os.fchmod(out.fileno(), 0o600)
            json.dump(row, out)
            out.flush()
            os.fsync(out.fileno())
        os.link(name, STAGING / "updater-selection.json")
        sync_directory(STAGING)
    finally:
        Path(name).unlink(missing_ok=True)


@contextmanager
def selection_lock(*, wait=False):
    """Serialize selection changes; future write dispatch must share this lock."""
    path = directory(STAGING, private=True) / "updater-selection.lock"
    fd = os.open(path, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
    try:
        info = os.fstat(fd)
        if (not stat.S_ISREG(info.st_mode) or info.st_uid != 0
                or stat.S_IMODE(info.st_mode) != 0o600):
            raise ValueError("Invalid updater selection lock")
        fcntl.flock(fd, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        yield
    finally:
        os.close(fd)


def replace_selection(expected, replacement):
    """Atomically change one private receipt, under the selection lock."""
    validate_selection(replacement)
    fd, name = tempfile.mkstemp(prefix=".updater-selection-", dir=STAGING)
    try:
        with os.fdopen(fd, "w") as out:
            os.fchmod(out.fileno(), 0o600)
            json.dump(replacement, out)
            out.flush()
            os.fsync(out.fileno())
        if read_selection() != expected:
            raise ValueError("Updater selection changed")
        os.replace(name, STAGING / "updater-selection.json")
        sync_directory(STAGING)
    finally:
        Path(name).unlink(missing_ok=True)


def retain_exact(row):
    """Retain by immutable image ID; never overwrite a conflicting tag."""
    verify_image(row)
    tag = "aftergrid-updater:retained-" + row["image_id"].split(":")[1]
    ids = docker("image", "ls", "--no-trunc", "--filter", "reference=" + tag,
                 "--format", "{{.ID}}").splitlines()
    if ids and ids != [row["image_id"]]:
        raise ValueError("Conflicting updater retention tag")
    if not ids:
        docker("image", "tag", row["image_id"], tag)
    if docker("image", "inspect", "--format", "{{.Id}}", tag) != row["image_id"]:
        raise ValueError("Updater retention not confirmed")


def plain_selection(row):
    return {key: row[key] for key in ("format", "version", "image_id")}


def idle_selection(*, allow_handoff=False):
    """Refuse a known or ambiguous transaction before changing updater identity."""
    if any(os.path.lexists(ROOT / name) for name in (".install-pending", "recovery-install-plan.json")):
        raise ValueError("Finish installation or recovery before replacing updater")
    if os.path.lexists(STAGING / "browser-candidate.json"):
        raise ValueError("Existing update candidate requires inspection")
    names = ["aftergrid-reviewed-prepare", "aftergrid-reviewed-apply"]
    if not allow_handoff:
        names.append("aftergrid-reviewed-handoff")
    for name in names:
        if docker("ps", "-a", "--filter", "name=^/" + name + "$", "--format", "{{.ID}}"):
            raise ValueError("Existing update executor requires inspection")
    if os.path.lexists(ROOT / "data/core/recovery-maintenance.json"):
        raise ValueError("Existing maintenance requires inspection")


def _select_verified_replacement_locked(expected, replacement, *, allow_handoff=False):
    """Caller owns the selection lock and has authenticated the artifact."""
    validate_selection(expected)
    validate_selection(replacement, previous_allowed=False)
    if tuple(map(int, replacement["version"].split("."))) <= tuple(map(int, expected["version"].split("."))):
        raise ValueError("Updater replacement must be newer")
    if allow_handoff:
        idle_selection(allow_handoff=True)
    else:
        idle_selection()
    if read_selection() != expected:
        raise ValueError("Updater selection changed")
    verify_image(replacement)
    docker(*OFFLINE, replacement["image_id"], "--help")
    retain_exact(plain_selection(expected))
    retain_exact(replacement)
    selected = {**replacement, "previous": plain_selection(expected)}
    replace_selection(expected, selected)
    return selected


def select_verified_replacement(expected, replacement):
    """Internal handoff; the caller independently authenticates the artifact."""
    # Validate before taking the lock, including the downgrade refusal.
    validate_selection(expected)
    validate_selection(replacement, previous_allowed=False)
    if tuple(map(int, replacement["version"].split("."))) <= tuple(map(int, expected["version"].split("."))):
        raise ValueError("Updater replacement must be newer")
    with selection_lock():
        return _select_verified_replacement_locked(expected, replacement)


def _stage_for_core_locked(commit, *, allow_handoff=False):
    if allow_handoff:
        idle_selection(allow_handoff=True)
    else:
        idle_selection()
    expected = selected_image()
    result = json.loads(docker("run", "--rm", "--pull", "never", "--network", "bridge",
        "--read-only", "--cap-drop", "ALL", "--cap-add", "DAC_OVERRIDE",
        "--security-opt", "no-new-privileges",
        "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=256m",
        "--mount", f"type=bind,src={ROOT},dst={ROOT},readonly",
        "--mount", f"type=bind,src={STAGING},dst={STAGING}",
        "--mount", "type=bind,src=/var/run/docker.sock,dst=/var/run/docker.sock",
        expected["image_id"], "--stage-updater-for-core", commit, timeout=900))
    if result is None:
        if read_selection() != expected:
            raise ValueError("Updater selection changed")
        return expected
    return _select_verified_replacement_locked(expected, result, allow_handoff=allow_handoff)


def handoff_for_core(commit):
    """Internal handoff for an exact approved offer."""
    if not isinstance(commit, str) or not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise ValueError("Exact approved core commit required")
    directory(ROOT)
    with selection_lock():
        return _stage_for_core_locked(commit)


def prepare_for_core(commit):
    """Run only inside the fixed detached handoff helper.

    Wait for the short dispatcher to release the host lock, then retain that
    lock from approval checking through launch of the real prepare executor.
    A retained handoff container blocks other selection changes even between
    the dispatcher and this process.
    """
    if not isinstance(commit, str) or not re.fullmatch(r"[a-f0-9]{40}", commit):
        raise ValueError("Exact approved core commit required")
    directory(ROOT)
    with selection_lock(wait=True):
        expected = selected_image()
        name = "aftergrid-reviewed-handoff"
        rows = json.loads(docker("container", "inspect", name))
        if not isinstance(rows, list) or len(rows) != 1:
            raise ValueError("Expected one handoff executor")
        row = rows[0]
        if (row.get("Name") != "/"+name or row.get("Image") != expected["image_id"]
                or row.get("State", {}).get("Running") is not True
                or row.get("Config", {}).get("Entrypoint") != ["python3"]
                or row.get("Config", {}).get("Cmd") != ["/app/core_update_tools.py", "--browser-handoff", commit]):
            raise ValueError("Unexpected handoff executor identity")
        selected = _stage_for_core_locked(commit, allow_handoff=True)
        cid = docker("run", "--pull", "never", "--read-only", "--cap-drop", "ALL",
            "--cap-add", "DAC_OVERRIDE", "--security-opt", "no-new-privileges",
            "--mount", f"type=bind,src={ROOT},dst={ROOT},readonly",
            "--mount", f"type=bind,src={STAGING},dst={STAGING}",
            "--detach", "--name", "aftergrid-reviewed-prepare", "--network", "bridge",
            "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=256m",
            "--mount", "type=bind,src=/var/run/docker.sock,dst=/var/run/docker.sock",
            "--entrypoint", "python3", selected["image_id"], "/app/core_update_tools.py",
            "--browser-prepare", commit)
        if not re.fullmatch(r"[a-f0-9]{64}", cid):
            raise ValueError("Executor start not confirmed")
        return selected


def restore_previous_selection(expected):
    """Internal fallback before any system transaction starts.

    The current image may be missing or broken. Verify only the retained
    previous image, and do not offer the failed image as another fallback.
    As with replacement, callers must exclude the legacy worker writer.
    """
    validate_selection(expected)
    if "previous" not in expected:
        raise ValueError("No previous updater selection")
    with selection_lock():
        idle_selection()
        if read_selection() != expected:
            raise ValueError("Updater selection changed")
        previous = expected["previous"]
        verify_image(previous)
        docker(*OFFLINE, previous["image_id"], "--help")
        retain_exact(previous)
        replace_selection(expected, previous)
        return previous


def pinned_image():
    rows = docker("image", "ls", "--no-trunc", "--filter", "reference=" + PIN,
                  "--format", "{{.ID}}").splitlines()
    if not rows:
        return None
    if len(rows) != 1 or not IMAGE.fullmatch(rows[0]):
        raise ValueError("Unexpected retained updater image")
    return rows[0]


def pin_selection(row):
    # The tag retains the image against ordinary dangling-image cleanup;
    # execution always uses the exact ID in the private receipt.
    existing = pinned_image()
    if existing is not None and existing != row["image_id"]:
        raise ValueError("Conflicting retained updater image")
    if existing is None:
        docker("image", "tag", row["image_id"], PIN)
    if pinned_image() != row["image_id"]:
        raise ValueError("Updater retention not confirmed")


def bootstrap():
    """Initial install/resume only; no upgrade, pull-by-tag or reset."""
    with selection_lock():
        return _bootstrap_locked()


def _bootstrap_locked():
    directory(ROOT)
    directory(STAGING, private=True)
    marker = (ROOT / ".install-pending").lstat()
    if (not stat.S_ISREG(marker.st_mode) or marker.st_uid != 0
            or stat.S_IMODE(marker.st_mode) != 0o600):
        raise ValueError("An unfinished initial installation is required")
    try:
        row = read_selection()
    except FileNotFoundError:
        if pinned_image() is not None:
            raise ValueError("Existing updater image without a selection")
        # Build only the bundled, trusted initial installation source.
        # The installer holds its exclusive lock. A failed build leaves
        # no selected updater; retrying the unfinished install is safe.
        source = directory(ROOT / "worker")
        with tempfile.TemporaryDirectory(prefix=".updater-build-", dir=STAGING) as tmp:
            iid = Path(tmp) / "image-id"
            docker("build", "--target", "updater", "--iidfile", str(iid), str(source),
                   timeout=600)
            image = iid.read_text().strip()
            if not IMAGE.fullmatch(image):
                raise ValueError("Unexpected built updater image")
        actual, labels = json.loads(docker("image", "inspect", "--format",
                                          "[{{json .Id}},{{json .Config.Labels}}]", image))
        if actual != image or not isinstance(labels, dict):
            raise ValueError("Built updater identity differs")
        row = parse_selection(json.dumps({"format": PROTOCOL,
            "version": labels.get("org.aftergrid.updater.version"), "image_id": image}))
        verify_image(row)
        docker(*OFFLINE, image, "--help")
        write_initial_selection(row)
    else:
        verify_image(row)
        docker(*OFFLINE, row["image_id"], "--help")
    pin_selection(row)
    return identity()


def status():
    """Read persisted update receipts even if the portal/worker are down."""
    row = selected_image()
    directory(ROOT)
    directory(STAGING, private=True)
    result = json.loads(docker(*OFFLINE, "--cap-add", "DAC_OVERRIDE",
        "--mount", f"type=bind,src={ROOT},dst=/opt/aftergrid,readonly",
        "--mount", f"type=bind,src={STAGING},dst=/opt/aftergrid-updates,readonly",
        row["image_id"], "--browser-status"))
    if not isinstance(result, dict):
        raise ValueError("Invalid updater status")
    # This is persisted journal status, not proof of live executor state.
    return {"updater": row, "persisted_status": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("identity", "status", "bootstrap", "restore-previous"))
    args = parser.parse_args()
    if os.geteuid() != 0 or Path("/etc/pve").exists() or shutil.which("pveversion"):
        parser.error("Run as root on the installed Linux guest, not the hypervisor")
    try:
        result = {"identity": identity, "status": status, "bootstrap": bootstrap,
                  "restore-previous": lambda: restore_previous_selection(read_selection())}[args.operation]()
        print(json.dumps(result, sort_keys=True))
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError) as error:
        if args.operation == "bootstrap":
            # Only report fixed operation names or locally authored validation
            # messages. Never print raw Docker output, paths or credentials.
            detail = type(error).__name__
            if isinstance(error, subprocess.CalledProcessError):
                command = error.cmd
                if isinstance(command, (list, tuple)) and command[:3] == [
                        "docker", "--host", "unix:///var/run/docker.sock"]:
                    operation = tuple(command[3:5])
                    if operation[:1] == ("build",):
                        detail = "Docker updater build failed"
                    elif operation[:1] == ("run",):
                        detail = "Offline updater startup check failed"
                    elif operation in (("image", "inspect"), ("image", "ls"), ("image", "tag")):
                        detail = "Docker " + " ".join(operation) + " failed"
            elif isinstance(error, ValueError) and str(error) in {
                    "Invalid local updater directory",
                    "An unfinished initial installation is required",
                    "Existing updater image without a selection",
                    "Unexpected built updater image",
                    "Built updater identity differs",
                    "Selected updater identity does not match",
                    "Invalid updater selection",
                    "Invalid private updater selection",
                    "Invalid updater selection lock",
                    "Unexpected retained updater image",
                    "Conflicting retained updater image",
                    "Updater retention not confirmed",
                    "Use the local Docker engine"}:
                detail = str(error)
            parser.exit(1, "Updater setup: " + detail + ". Inspect the local updater evidence.\n")
        parser.exit(1, "Updater unavailable; inspect the local selection and retained update evidence.\n")


if __name__ == "__main__":
    main()
