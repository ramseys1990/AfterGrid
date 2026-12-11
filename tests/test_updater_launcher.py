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


NEW = {"format": 1, "version": "1.1.0", "image_id": "sha256:" + "b" * 64}


def test_previous_selection_is_bounded():
    selected = {**NEW, "previous": ROW}
    assert launcher.parse_selection(json.dumps(selected)) == selected
    for previous in ({**ROW, "previous": NEW}, NEW, {**ROW, "image_id": NEW["image_id"]}):
        with pytest.raises(ValueError):
            launcher.parse_selection(json.dumps({**NEW, "previous": previous}))


def test_atomic_selection_checks_expected(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "STAGING", tmp_path)
    monkeypatch.setattr(launcher, "directory", lambda path, **kw: path)
    launcher.write_initial_selection(ROW)
    receipt = tmp_path / "updater-selection.json"
    monkeypatch.setattr(launcher, "read_selection", lambda: launcher.parse_selection(receipt.read_bytes()))
    with pytest.raises(ValueError, match="changed"):
        launcher.replace_selection(NEW, ROW)
    assert json.loads(receipt.read_text()) == ROW
    selected = {**NEW, "previous": ROW}
    launcher.replace_selection(ROW, selected)
    assert json.loads(receipt.read_text()) == selected
    assert receipt.stat().st_mode & 0o777 == 0o600


@pytest.fixture
def handoff(monkeypatch):
    from contextlib import nullcontext
    calls = []
    monkeypatch.setattr(launcher, "selection_lock", nullcontext)
    monkeypatch.setattr(launcher, "idle_selection", lambda: calls.append("idle"))
    monkeypatch.setattr(launcher, "read_selection", lambda: ROW)
    monkeypatch.setattr(launcher, "verify_image", lambda row: calls.append(("verify", row)))
    monkeypatch.setattr(launcher, "docker", lambda *args: calls.append(("probe", args)))
    monkeypatch.setattr(launcher, "retain_exact", lambda row: calls.append(("retain", row)))
    monkeypatch.setattr(launcher, "replace_selection", lambda a, b: calls.append(("replace", a, b)))
    return calls


def test_replacement_probes_and_retains_before_switch(handoff):
    selected = {**NEW, "previous": ROW}
    assert launcher.select_verified_replacement(ROW, NEW) == selected
    assert handoff == ["idle", ("verify", NEW),
                       ("probe", (*launcher.OFFLINE, NEW["image_id"], "--help")),
                       ("retain", ROW), ("retain", NEW), ("replace", ROW, selected)]


@pytest.mark.parametrize("stage", ["idle_selection", "verify_image", "docker", "retain_exact"])
def test_failed_replacement_never_switches(handoff, monkeypatch, stage):
    def fail(*args):
        raise ValueError("fixture failure")
    monkeypatch.setattr(launcher, stage, fail)
    with pytest.raises(ValueError, match="fixture failure"):
        launcher.select_verified_replacement(ROW, NEW)
    assert not any(isinstance(call, tuple) and call[0] == "replace" for call in handoff)


def test_downgrade_refused(handoff):
    with pytest.raises(ValueError, match="newer"):
        launcher.select_verified_replacement(NEW, ROW)
    assert not handoff


def test_active_candidate_or_executor_refused(tmp_path, monkeypatch):
    monkeypatch.setattr(launcher, "ROOT", tmp_path / "install")
    monkeypatch.setattr(launcher, "STAGING", tmp_path)
    candidate = tmp_path / "browser-candidate.json"
    candidate.touch()
    monkeypatch.setattr(launcher, "docker", lambda *args: pytest.fail("should refuse before Docker"))
    with pytest.raises(ValueError, match="candidate"):
        launcher.idle_selection()
    candidate.unlink()
    monkeypatch.setattr(launcher, "docker", lambda *args: "existing")
    with pytest.raises(ValueError, match="executor"):
        launcher.idle_selection()


def test_previous_recovery_does_not_need_current_image(handoff, monkeypatch):
    selected = {**NEW, "previous": ROW}
    monkeypatch.setattr(launcher, "read_selection", lambda: selected)
    assert launcher.restore_previous_selection(selected) == ROW
    assert handoff == ["idle", ("verify", ROW),
                       ("probe", (*launcher.OFFLINE, ROW["image_id"], "--help")),
                       ("retain", ROW), ("replace", selected, ROW)]


def test_previous_recovery_refuses_missing_history(handoff):
    with pytest.raises(ValueError, match="No previous"):
        launcher.restore_previous_selection(ROW)
    assert not handoff


@pytest.mark.parametrize("stage", ["idle_selection", "verify_image", "docker", "retain_exact"])
def test_failed_previous_recovery_leaves_receipt(handoff, monkeypatch, stage):
    selected = {**NEW, "previous": ROW}
    monkeypatch.setattr(launcher, "read_selection", lambda: selected)

    def fail(*args):
        raise ValueError("fixture failure")

    monkeypatch.setattr(launcher, stage, fail)
    with pytest.raises(ValueError, match="fixture failure"):
        launcher.restore_previous_selection(selected)
    assert not any(isinstance(call, tuple) and call[0] == "replace" for call in handoff)


@pytest.mark.parametrize("replacement", [None, NEW])
def test_core_handoff_uses_current_image_under_one_lock(handoff, monkeypatch, replacement):
    from contextlib import contextmanager
    active = False
    commit = "c"*40

    @contextmanager
    def lock():
        nonlocal active
        assert not active
        active = True
        try:
            yield
        finally:
            active = False

    def docker(*args, **kwargs):
        assert active
        if args[-2:] == ("--stage-updater-for-core", commit):
            assert args[-3] == IMAGE
            assert kwargs == {"timeout": 900}
            return json.dumps(replacement)
        assert args == (*launcher.OFFLINE, NEW["image_id"], "--help")
        return ""

    monkeypatch.setattr(launcher, "directory", lambda path, **kw: path)
    monkeypatch.setattr(launcher, "selection_lock", lock)
    monkeypatch.setattr(launcher, "selected_image", lambda: ROW)
    monkeypatch.setattr(launcher, "docker", docker)
    expected = ROW if replacement is None else {**NEW, "previous": ROW}
    assert launcher.handoff_for_core(commit) == expected
    changes = [call for call in handoff if isinstance(call, tuple) and call[0] == "replace"]
    assert changes == ([] if replacement is None else [("replace", ROW, expected)])
    assert not active


def test_failed_core_staging_never_switches(handoff, monkeypatch):
    monkeypatch.setattr(launcher, "directory", lambda path, **kw: path)
    monkeypatch.setattr(launcher, "selected_image", lambda: ROW)
    def fail(*args, **kw):
        raise subprocess.CalledProcessError(1, args)
    monkeypatch.setattr(launcher, "docker", fail)
    with pytest.raises(subprocess.CalledProcessError):
        launcher.handoff_for_core("a"*40)
    assert handoff == ["idle"]


@pytest.mark.parametrize("commit", ["latest", "../source", None, "a"*39])
def test_core_handoff_rejects_non_commit_before_host_access(monkeypatch, commit):
    monkeypatch.setattr(launcher, "directory", lambda *args, **kw: pytest.fail("unexpected host access"))
    with pytest.raises(ValueError, match="Exact approved"):
        launcher.handoff_for_core(commit)


def test_detached_handoff_launches_selected_prepare_under_same_lock(monkeypatch):
    from contextlib import contextmanager
    commit = "c"*40
    selected = {**NEW, "previous": ROW}
    active = False
    calls = []

    @contextmanager
    def lock(*, wait):
        nonlocal active
        assert wait is True and not active
        active = True
        try:
            yield
        finally:
            active = False

    def stage(value, *, allow_handoff):
        assert active and value == commit and allow_handoff is True
        calls.append("staged")
        return selected

    def docker(*args, **kwargs):
        assert active
        if args == ("container", "inspect", "aftergrid-reviewed-handoff"):
            return json.dumps([{"Name":"/aftergrid-reviewed-handoff", "Image":IMAGE,
                "State":{"Running":True}, "Config":{"Entrypoint":["python3"],
                    "Cmd":["/app/core_update_tools.py","--browser-handoff",commit]}}])
        assert calls == ["staged"]
        assert args[-4:] == (NEW["image_id"],"/app/core_update_tools.py","--browser-prepare",commit)
        assert "--detach" in args and "aftergrid-reviewed-prepare" in args
        calls.append("launched")
        return "a"*64

    monkeypatch.setattr(launcher, "directory", lambda path, **kw: path)
    monkeypatch.setattr(launcher, "selection_lock", lock)
    monkeypatch.setattr(launcher, "selected_image", lambda: ROW)
    monkeypatch.setattr(launcher, "_stage_for_core_locked", stage)
    monkeypatch.setattr(launcher, "docker", docker)
    assert launcher.prepare_for_core(commit) == selected
    assert calls == ["staged","launched"] and not active


def test_failed_detached_staging_does_not_launch_prepare(monkeypatch):
    from contextlib import nullcontext
    commit = "c"*40
    def stage(*args, **kwargs):
        raise ValueError("fixture rejection")
    def docker(*args, **kwargs):
        assert args == ("container", "inspect", "aftergrid-reviewed-handoff")
        return json.dumps([{"Name":"/aftergrid-reviewed-handoff", "Image":IMAGE,
            "State":{"Running":True}, "Config":{"Entrypoint":["python3"],
                "Cmd":["/app/core_update_tools.py","--browser-handoff",commit]}}])
    monkeypatch.setattr(launcher, "directory", lambda path, **kw: path)
    monkeypatch.setattr(launcher, "selection_lock", lambda **kw: nullcontext())
    monkeypatch.setattr(launcher, "selected_image", lambda: ROW)
    monkeypatch.setattr(launcher, "_stage_for_core_locked", stage)
    monkeypatch.setattr(launcher, "docker", docker)
    with pytest.raises(ValueError, match="fixture rejection"):
        launcher.prepare_for_core(commit)


def test_local_recovery_command_needs_no_running_core_or_current_image(monkeypatch,capsys):
    import sys
    selected={**NEW,"previous":ROW}
    calls=[]
    monkeypatch.setattr(sys,"argv",["updater_launcher.py","restore-previous"])
    monkeypatch.setattr(launcher.os,"geteuid",lambda:0)
    monkeypatch.setattr(launcher.shutil,"which",lambda name:None)
    monkeypatch.setattr(launcher,"read_selection",lambda:selected)
    def restore(expected):
        assert expected==selected
        calls.append(expected)
        return ROW
    monkeypatch.setattr(launcher,"restore_previous_selection",restore)
    monkeypatch.setattr(launcher,"selected_image",lambda:pytest.fail("Current image not needed"))
    launcher.main()
    assert calls==[selected]
    assert json.loads(capsys.readouterr().out)==ROW


def test_local_recovery_refuses_ambiguous_transaction(monkeypatch,capsys):
    import sys
    selected={**NEW,"previous":ROW}
    monkeypatch.setattr(sys,"argv",["updater_launcher.py","restore-previous"])
    monkeypatch.setattr(launcher.os,"geteuid",lambda:0)
    monkeypatch.setattr(launcher.shutil,"which",lambda name:None)
    monkeypatch.setattr(launcher,"read_selection",lambda:selected)
    def refuse(expected):
        raise ValueError("Existing update executor requires inspection")
    monkeypatch.setattr(launcher,"restore_previous_selection",refuse)
    with pytest.raises(SystemExit) as exc:
        launcher.main()
    assert exc.value.code==1
    assert not capsys.readouterr().out


@pytest.mark.parametrize("error,expected", [
    (ValueError("Invalid local updater directory"), "Invalid local updater directory"),
    (ValueError("private fixture text"), "ValueError"),
    (subprocess.CalledProcessError(1, [
        "docker", "--host", "unix:///var/run/docker.sock", "build", "private fixture text"
    ], stderr="private fixture text"), "Docker updater build failed"),
])
def test_bootstrap_cli_reports_safe_failure(monkeypatch, capsys, error, expected):
    import sys
    monkeypatch.setattr(sys, "argv", ["updater_launcher.py", "bootstrap"])
    monkeypatch.setattr(launcher.os, "geteuid", lambda: 0)
    monkeypatch.setattr(launcher.shutil, "which", lambda name: None)

    def fail():
        raise error

    monkeypatch.setattr(launcher, "bootstrap", fail)
    with pytest.raises(SystemExit) as result:
        launcher.main()
    assert result.value.code == 1
    output = capsys.readouterr()
    assert expected in output.err
    assert "private fixture text" not in output.err
    assert not output.out
