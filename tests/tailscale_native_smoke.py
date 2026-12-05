"""Disposable native pre-enrollment smoke; no tailnet, credentials or host changes."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from worker.tailscale_status import project_status

FIXTURE = Path(__file__).resolve().parent / "fixtures/tailscale/compose.yaml"
PROJECT = f"aftergrid-tailscale-smoke-{os.getpid()}"


def run(args, *, check=True, timeout=60):
    # Never print subprocess output: status can contain a browser login URL.
    result = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if check and result.returncode:
        raise RuntimeError(f"Native command failed: {args[0]} {args[1]}")
    return result


def main(*, online_login=False):
    with tempfile.TemporaryDirectory() as directory:
        override = Path(directory) / "offline.yaml"
        override.write_text("services:\n  tailscale:\n    network_mode: none\n")
        compose = ["docker", "compose", "-p", PROJECT, "-f", str(FIXTURE),
                   "-f", str(override)] if not online_login else [
                       "docker", "compose", "-p", PROJECT, "-f", str(FIXTURE)]

        def dc(*args, **kwargs):
            return run(compose + list(args), **kwargs)

        def inspect():
            cid = dc("ps", "-q", "tailscale").stdout.strip()
            assert cid, "Missing running candidate container"
            return json.loads(run(["docker", "inspect", cid]).stdout)[0]

        def check_status():
            deadline = time.monotonic() + (120 if online_login else 60)
            while time.monotonic() < deadline:
                result = dc("exec", "-T", "tailscale", "tailscale", "status",
                            "--json", check=False, timeout=10)
                try:
                    status = json.loads(result.stdout)
                except (ValueError, TypeError):
                    time.sleep(2)
                    continue
                if online_login:
                    projected = project_status(result.stdout, include_login_url=True)
                    assert projected["state"] != "connected", "Unexpected enrolled identity"
                    if projected["state"] == "needs_login" and "login_url" in projected:
                        assert not status.get("TailscaleIPs"), "Unexpected node IP"
                        assert "login_url" not in project_status(result.stdout)
                        return
                    time.sleep(2)
                    continue
                if status.get("BackendState") in {"NeedsLogin", "NoState", "Stopped"}:
                    assert project_status(result.stdout) == {"state": {"NeedsLogin": "needs_login",
                        "NoState": "starting", "Stopped": "stopped"}[status["BackendState"]]}
                    assert not status.get("TailscaleIPs"), "Unexpected enrolled identity"
                    assert not (status.get("Self") or {}).get("TailscaleIPs"), "Unexpected node IP"
                    return
                time.sleep(2)
            raise AssertionError("No expected unauthenticated native status within deadline")

        try:
            dc("pull", timeout=180)
            dc("up", "-d", timeout=90)
            first = inspect()
            config = first["HostConfig"]
            assert not config["Privileged"]
            assert config["NetworkMode"] == (f"{PROJECT}_default" if online_login else "none")
            assert not config.get("CapAdd")
            assert "ALL" in config["CapDrop"]
            assert not config.get("Devices")
            assert not config.get("PortBindings")
            assert config["LogConfig"]["Type"] == "none"
            assert all(m["Type"] == "volume" for m in first["Mounts"])
            state = [m for m in first["Mounts"] if m["Destination"] == "/var/lib/tailscale"]
            assert len(state) == 1
            check_status()
            if online_login:
                print("PASS: native pending browser enrollment URL, redacted by default; no login completed")
                return
            # Check persistent volume reuse across recreation, not identity restore.
            dc("exec", "-T", "tailscale", "touch", "/var/lib/tailscale/.smoke-marker")
            dc("stop", timeout=30)
            dc("up", "-d", "--force-recreate", timeout=90)
            second = inspect()
            assert second["Id"] != first["Id"]
            assert any(m["Name"] == state[0]["Name"] for m in second["Mounts"]
                       if m["Destination"] == "/var/lib/tailscale")
            dc("exec", "-T", "tailscale", "test", "-f", "/var/lib/tailscale/.smoke-marker")
            check_status()
            print("PASS: disconnected startup, no enrollment, restricted container, stop/recreate and volume reuse")
        finally:
            dc("down", "--volumes", "--timeout", "10", timeout=60)


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--online-login"]):
        raise SystemExit("Usage: tailscale_native_smoke.py [--online-login]")
    main(online_login=sys.argv[1:] == ["--online-login"])
