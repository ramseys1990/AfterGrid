#!/usr/bin/env python3
"""Local, read-only entry point for the separately packaged system updater.

The initial selection is a root-owned receipt written by a trusted installer
(future integration). Never resolve mutable image tags or accept an image,
URL, Docker argument or command from the caller. This first slice deliberately
does not install, replace or activate an updater.
"""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess

ROOT = Path("/opt/aftergrid")
STAGING = Path("/opt/aftergrid-updates")
PROTOCOL = 1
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


def parse_selection(data):
    row = json.loads(data, object_pairs_hook=unique)
    if (not isinstance(row, dict) or set(row) != {"format", "version", "image_id"}
            or type(row["format"]) is not int or row["format"] != PROTOCOL
            or not isinstance(row["version"], str) or not VERSION.fullmatch(row["version"])
            or not isinstance(row["image_id"], str) or not IMAGE.fullmatch(row["image_id"])):
        raise ValueError("Invalid updater selection")
    return row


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


def selected_image():
    row = read_selection()
    image = row["image_id"]
    actual, labels = json.loads(docker("image", "inspect", "--format",
                                      "[{{json .Id}},{{json .Config.Labels}}]", image))
    if (actual != image or not isinstance(labels, dict)
            or labels.get("org.aftergrid.component") != "updater"
            or labels.get("org.aftergrid.updater.protocol") != str(PROTOCOL)
            or labels.get("org.aftergrid.updater.version") != row["version"]):
        raise ValueError("Selected updater identity does not match")
    return row


def identity():
    row = selected_image()
    # The exact selected image must actually start, without access to the
    # host or network. The image label is not publisher approval.
    docker(*OFFLINE, row["image_id"], "--help")
    return row


def status():
    """Read persisted update receipts even if the portal/worker are down."""
    row = selected_image()
    directory(ROOT)
    directory(STAGING, private=True)
    result = json.loads(docker(*OFFLINE, "--cap-add", "DAC_OVERRIDE",
        "--mount", f"type=bind,src={ROOT},dst={ROOT},readonly",
        "--mount", f"type=bind,src={STAGING},dst={STAGING},readonly",
        row["image_id"], "--browser-status"))
    if not isinstance(result, dict):
        raise ValueError("Invalid updater status")
    # This is persisted journal status, not proof of live executor state.
    return {"updater": row, "persisted_status": result}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("identity", "status"))
    args = parser.parse_args()
    if os.geteuid() != 0 or Path("/etc/pve").exists() or shutil.which("pveversion"):
        parser.error("Run as root on the installed Linux guest, not the hypervisor")
    try:
        result = identity() if args.operation == "identity" else status()
        print(json.dumps(result, sort_keys=True))
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        parser.exit(1, "Updater unavailable; inspect the local selection and retained update evidence.\n")


if __name__ == "__main__":
    main()
