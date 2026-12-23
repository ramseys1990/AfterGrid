import json
import subprocess
from unittest.mock import Mock

import pytest

import core_update as update


COMMIT = "a" * 40
PLATFORM = "linux/arm64"
PAIR = {"core": "sha256:" + "1" * 64, "worker": "sha256:" + "2" * 64}
APPROVAL = dict(version="2.1.0", commit=COMMIT, archive_sha256="b"*64,
                source_sha256="c"*64, approval_commit="d"*40, asset_id=1, size=100)


@pytest.fixture
def release(tmp_path, monkeypatch):
    (tmp_path / "core").mkdir()
    (tmp_path / "core" / "PREBUILT").write_bytes(b"1\n")
    record = {"commit": COMMIT, "images": {p: PAIR.copy() for p in update.release_approval.UPDATER_PLATFORMS}}
    monkeypatch.setattr(update.release_approval, "fetch_json", Mock(return_value=record))
    monkeypatch.setattr(update, "build_candidate", Mock(side_effect=AssertionError("Unexpected local build")))
    monkeypatch.setattr(update.assets, "docker", Mock(side_effect=AssertionError("Unexpected Docker call")))
    return record


def prepare(path):
    return update.prepare_images(path, COMMIT, "a"*12, PLATFORM, APPROVAL)


def test_legacy_uses_build(tmp_path, monkeypatch):
    build = Mock(return_value="legacy")
    monkeypatch.setattr(update, "build_candidate", build)
    assert prepare(tmp_path) == "legacy"


@pytest.mark.parametrize("case", ["commit", "platform", "worker", "tag", "duplicate"])
def test_invalid_pair_never_pulls(tmp_path, release, case):
    pair = release["images"][PLATFORM]
    if case == "commit":
        release["commit"] = "e"*40
    elif case == "platform":
        del release["images"][PLATFORM]
    elif case == "worker":
        del pair["worker"]
    elif case == "tag":
        pair["worker"] = "latest"
    else:
        pair["worker"] = pair["core"]
    with pytest.raises(ValueError, match="Invalid prebuilt"):
        prepare(tmp_path)


@pytest.mark.parametrize("case", ["download", "component", "revision", "arch", "publisher", "valid"])
def test_prepare_pair(tmp_path, release, case):
    def docker(command, *args, **kwargs):
        if command == "pull":
            if case == "download" and "worker@" in args[-1]:
                raise subprocess.CalledProcessError(1, ["docker"])
            return ""
        if command == "tag":
            return ""
        assert command == "image"
        service = "worker" if "worker" in args[-1] else "core"
        if "--format" in args:
            return PAIR[service]
        labels = {"org.aftergrid.component": service, "org.opencontainers.image.revision": COMMIT,
                  "org.opencontainers.image.source": "https://github.com/ramseys1990/AfterGrid"}
        image = {"Id": PAIR[service], "Os": "linux", "Architecture": "arm64", "Config": {"Labels": labels}}
        if service == "worker":
            if case == "component":
                labels["org.aftergrid.component"] = "core"
            if case == "revision":
                labels["org.opencontainers.image.revision"] = "f"*40
            if case == "arch":
                image["Architecture"] = "amd64"
            if case == "publisher":
                labels.clear()
        return json.dumps([image])

    update.assets.docker.side_effect = docker
    if case == "valid":
        result = prepare(tmp_path)
        assert {s: row["image"] for s, row in result.items()} == PAIR
    else:
        with pytest.raises(ValueError) as failure:
            prepare(tmp_path)
        assert update.browser_failure_code(failure.value) == ("download_failed" if case == "download" else "archive_invalid")
        assert all(c.args[0] != "tag" for c in update.assets.docker.call_args_list)
    for service, digest in PAIR.items():
        update.assets.docker.assert_any_call("pull", "--platform", PLATFORM,
            f"ghcr.io/ramseys1990/aftergrid-{service}@{digest}", timeout=900)
    assert APPROVAL["approval_commit"] in update.release_approval.fetch_json.call_args.args[0]
