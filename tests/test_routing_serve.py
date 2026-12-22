from pathlib import Path

from worker import worker


def test_serving_override_is_scoped(monkeypatch):
    monkeypatch.setattr(worker, "catalog", lambda: {"routing": {}, "maps": {}})
    monkeypatch.setattr(worker, "RECOVERY_OFFLINE", False)
    monkeypatch.setattr(worker, "module_image_override", lambda ident: None)
    overlay = str(Path(worker.__file__).with_name("routing-serve.yaml"))
    for action in ("up", "config"):
        cmd = worker.command("routing", action, image_override="pinned.yaml")
        assert cmd[-5:] == ["--file", "pinned.yaml", "--file", overlay, action]
    for args in ((), ("run",), ("pull",), ("stop",)):
        assert overlay not in worker.command("routing", *args)
    assert overlay not in worker.command("maps", "up")
