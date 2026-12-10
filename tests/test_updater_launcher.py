import json
import os
from pathlib import Path
import subprocess

import pytest

import updater_launcher as launcher


IMAGE = "sha256:" + "a" * 64
ROW = {"format": 1, "version": "1.0.0", "image_id": IMAGE}
LABELS = {"org.aftergrid.component": "updater",
          "org.aftergrid.updater.version": "1.0.0",
          "org.aftergrid.updater.protocol": "1"}


@pytest.mark.parametrize("row", [
    {**ROW, "format": True}, {**ROW, "format": 2},
    {**ROW, "version": "latest"}, {**ROW, "version": "01.0.0"},
    {**ROW, "image_id": "aftergrid-updater:latest"},
    {**ROW, "image_id": "--privileged"},
    {**ROW, "command": "sh"}, None,
])
def test_selection_rejects_unapproved_shape(row):
    with pytest.raises(ValueError):
        launcher.parse_selection(json.dumps(row))


def test_selection_rejects_duplicate_fields():
    with pytest.raises(ValueError):
        launcher.parse_selection(json.dumps(ROW)[:-1] + ', "format": 1}')


def test_selection_requires_exact_id_and_protocol(monkeypatch):
    monkeypatch.setattr(launcher, "read_selection", lambda: ROW)
    for image, labels in [
        ("sha256:" + "b" * 64, LABELS),
        (IMAGE, {**LABELS, "org.aftergrid.component": "worker"}),
        (IMAGE, {**LABELS, "org.aftergrid.updater.protocol": "2"}),
        (IMAGE, {**LABELS, "org.aftergrid.updater.version": "1.0.1"}),
        (IMAGE, None),
    ]:
        monkeypatch.setattr(launcher, "docker", lambda *a: json.dumps([image, labels]))
        with pytest.raises(ValueError):
            launcher.selected_image()


def test_identity_and_status_use_fixed_offline_arguments(monkeypatch):
    calls = []
    monkeypatch.setattr(launcher, "read_selection", lambda: ROW)
    monkeypatch.setattr(launcher, "directory", lambda path, **kw: path)

    def docker(*args):
        calls.append(args)
        if args[:2] == ("image", "inspect"):
            return json.dumps([IMAGE, LABELS])
        return "{}"

    monkeypatch.setattr(launcher, "docker", docker)
    assert launcher.identity() == ROW
    assert calls[-1] == (*launcher.OFFLINE, IMAGE, "--help")
    assert launcher.status() == {"updater": ROW, "persisted_status": {}}
    assert calls[-1] == (*launcher.OFFLINE, "--cap-add", "DAC_OVERRIDE",
        "--mount", "type=bind,src=/opt/aftergrid,dst=/opt/aftergrid,readonly",
        "--mount", "type=bind,src=/opt/aftergrid-updates,dst=/opt/aftergrid-updates,readonly",
        IMAGE, "--browser-status")
    assert all("/var/run/docker.sock" not in item for item in calls[-1])


def test_missing_image_does_not_fall_back_to_tag(monkeypatch):
    monkeypatch.setattr(launcher, "read_selection", lambda: ROW)
    calls = []

    def missing(*args):
        calls.append(args)
        raise subprocess.CalledProcessError(1, args)

    monkeypatch.setattr(launcher, "docker", missing)
    with pytest.raises(subprocess.CalledProcessError):
        launcher.identity()
    assert len(calls) == 1
    assert calls[0][-1] == IMAGE


def test_read_selection_rejects_symlink_and_nonprivate_file(tmp_path, monkeypatch):
    # Simulate the private staging directory without requiring root in unit tests.
    monkeypatch.setattr(launcher, "STAGING", tmp_path)
    monkeypatch.setattr(launcher, "directory", lambda path, **kw: path)
    real = tmp_path / "other.json"
    real.write_text(json.dumps(ROW))
    selection = tmp_path / "updater-selection.json"
    selection.symlink_to(real)
    with pytest.raises(OSError):
        launcher.read_selection()
    selection.unlink()
    selection.write_text(json.dumps(ROW))
    selection.chmod(0o644)
    with pytest.raises(ValueError):
        launcher.read_selection()


@pytest.mark.parametrize("variable", ["DOCKER_HOST", "DOCKER_CONTEXT", "DOCKER_CONFIG"])
def test_remote_context_refused(monkeypatch, variable):
    monkeypatch.setenv(variable, "untrusted")
    with pytest.raises(ValueError):
        launcher.docker("version")


def test_initial_selection_never_overwrites(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "STAGING", tmp_path)
    monkeypatch.setattr(launcher, "directory", lambda path, **kw: path)
    launcher.write_initial_selection(ROW)
    receipt = tmp_path / "updater-selection.json"
    assert json.loads(receipt.read_text()) == ROW
    assert receipt.stat().st_mode & 0o777 == 0o600
    with pytest.raises(FileExistsError):
        launcher.write_initial_selection({**ROW, "image_id": "sha256:" + "b" * 64})
    assert json.loads(receipt.read_text()) == ROW


def test_conflicting_pin_not_overwritten(monkeypatch):
    monkeypatch.setattr(launcher, "pinned_image", lambda: "sha256:" + "b" * 64)
    monkeypatch.setattr(launcher, "docker", lambda *args: pytest.fail("must not retag"))
    with pytest.raises(ValueError, match="Conflicting"):
        launcher.pin_selection(ROW)


def test_pin_repaired_from_exact_receipt(monkeypatch):
    calls = []
    pins = iter([None, IMAGE])
    monkeypatch.setattr(launcher, "pinned_image", lambda: next(pins))
    monkeypatch.setattr(launcher, "docker", lambda *args: calls.append(args))
    launcher.pin_selection(ROW)
    assert calls == [("image", "tag", IMAGE, launcher.PIN)]
