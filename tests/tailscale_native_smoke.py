"""Disposable native pre-enrollment smoke; no tailnet, credentials or host changes."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from worker.tailscale_status import (project_status, read_native_status, route_arguments,
                                     project_route_preferences)

FIXTURE = Path(__file__).resolve().parents[1] / "modules/tailscale/compose.yaml"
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
        override.write_text("services:\n  tailscale:\n    environment:\n      TS_HOSTNAME: aftergrid-disposable-pilot\n" + ("" if online_login else "    network_mode: none\n"))
        compose = ["docker", "compose", "-p", PROJECT, "-f", str(FIXTURE),
                   "-f", str(override)]

        def dc(*args, **kwargs):
            return run(compose + list(args), **kwargs)

        def inspect():
            cid = dc("ps", "-q", "tailscale").stdout.strip()
            assert cid, "Missing running candidate container"
            return json.loads(run(["docker", "inspect", cid]).stdout)[0]

        def check_container(container):
            config = container["HostConfig"]
            assert not config["Privileged"]
            assert config["NetworkMode"] == (f"{PROJECT}_default" if online_login else "none")
            assert config.get("PidMode") != "host"
            assert not config.get("CapAdd")
            assert "ALL" in config["CapDrop"]
            assert set(config.get("SecurityOpt") or []) & {
                "no-new-privileges", "no-new-privileges:true", "no-new-privileges=true"
            }
            assert not config.get("Devices")
            assert not config.get("PortBindings")
            assert config["LogConfig"]["Type"] == "none"
            mounts = container["Mounts"]
            assert len(mounts) == 1
            assert mounts[0]["Type"] == "volume"
            assert mounts[0]["Destination"] == "/var/lib/tailscale"
            env = dict(item.split("=", 1) for item in container["Config"]["Env"])
            assert env.get("TS_USERSPACE") == "true"
            assert env.get("TS_ACCEPT_DNS") == "false"
            assert env.get("TS_TAILSCALED_EXTRA_ARGS") == "--config=/run/aftergrid-tailscale.json"
            assert not env.get("TS_AUTHKEY")
            assert not env.get("TS_SERVE_CONFIG")
            assert env.get("TS_LOCAL_ADDR_PORT") == "127.0.0.1:9002"
            return mounts[0]["Name"]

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
                        actual = read_native_status(compose, os.environ, include_login_url=True)
                        assert actual["state"] == "needs_login" and "login_url" in actual
                        assert read_native_status(compose, os.environ) == {"state": "needs_login"}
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

        def check_applicability():
            # Exact runtime evidence, not an assertion of all future code paths.
            # Only boolean flags and counts leave the disposable container.
            probe = """
set -eu
command -v apk >/dev/null
if apk info -e busybox-extras-openrc >/dev/null 2>&1; then
    echo openrc_httpd_package=present
else
    echo openrc_httpd_package=absent
fi
httpd=0
native=0
openssl=0
for comm in /proc/[0-9]*/comm; do
    name=$(cat "$comm" 2>/dev/null) || continue
    case "$name" in
        httpd|openrc|openrc-init) httpd=$((httpd+1));;
        containerboot|tailscaled)
            native=$((native+1))
            maps=${comm%/comm}/maps
            test -r "$maps"
            if grep -E 'lib(ssl|crypto)[.]so' "$maps" >/dev/null; then
                openssl=$((openssl+1))
            else
                test "$?" -eq 1
            fi
            ;;
    esac
done
echo httpd_or_openrc_processes=$httpd
echo native_processes=$native
echo native_processes_mapping_openssl=$openssl
"""
            result = dc("exec", "-T", "tailscale", "sh", "-c", probe)
            flags = dict(line.split("=", 1) for line in result.stdout.splitlines())
            assert flags["openrc_httpd_package"] in {"present", "absent"}
            for key in ("httpd_or_openrc_processes", "native_processes",
                        "native_processes_mapping_openssl"):
                assert flags[key].isdigit()
            assert int(flags["native_processes"]) >= 1
            print("Applicability observation:", json.dumps(flags, sort_keys=True))
            # Absence of a loaded library at this instant is not proof that
            # static linkage, later loading or enrolled routing is unaffected.

        try:
            dc("pull", timeout=180)
            dc("up", "-d", timeout=90)
            first = inspect()
            state_name = check_container(first)
            check_status()
            check_applicability()
            if online_login:
                print("PASS: native pending browser enrollment URL, redacted by default; no login completed")
                return
            # Exercise native route preference changes only in the network-none
            # fixture. No tailnet account or actual advertised network exists.
            address = "192.168.250.7"
            for enabled, expected in ((True, "advertised"), (False, "disabled")):
                dc(*route_arguments(address, address, enabled=enabled), timeout=20)
                prefs = dc("exec", "-T", "tailscale", "tailscale", "debug", "prefs")
                assert project_route_preferences(prefs.stdout, address, address) == expected, "Native route preferences did not match request"
                assert read_native_status(compose, os.environ)["state"] != "connected"
            print("PASS: isolated native host-route preference and withdrawal; no traffic or enrollment")
            # Leave a route preference in the network-isolated daemon before recreation.
            dc(*route_arguments(address, address, enabled=True), timeout=20)
            prefs = dc("exec", "-T", "tailscale", "tailscale", "debug", "prefs")
            assert project_route_preferences(prefs.stdout, address, address) == "advertised"
            dc("exec", "-T", "tailscale", "touch", "/var/lib/tailscale/.smoke-marker")
            dc("stop", timeout=30)
            dc("up", "-d", "--force-recreate", timeout=90)
            second = inspect()
            assert second["Id"] != first["Id"]
            assert check_container(second) == state_name
            dc("exec", "-T", "tailscale", "test", "-f", "/var/lib/tailscale/.smoke-marker")
            check_status()
            prefs = dc("exec", "-T", "tailscale", "tailscale", "debug", "prefs")
            assert project_route_preferences(prefs.stdout, address, address) == "disabled"
            print("PASS: disconnected recreation retains the volume and resets route preferences")
            # Normal uninstall removes the Compose project, not its state volume.
            dc("down", "--timeout", "10", timeout=60)
            assert not dc("ps", "-a", "-q").stdout.strip(), "Removed project still has containers"
            assert run(["docker", "volume", "inspect", state_name]).returncode == 0
            dc("up", "-d", timeout=90)
            third = inspect()
            assert third["Id"] != second["Id"]
            assert check_container(third) == state_name
            dc("exec", "-T", "tailscale", "test", "-f", "/var/lib/tailscale/.smoke-marker")
            check_status()
            prefs = dc("exec", "-T", "tailscale", "tailscale", "debug", "prefs")
            assert project_route_preferences(prefs.stdout, address, address) == "disabled"
            print("PASS: disconnected uninstall/reinstall retains state and leaves routes disabled")
        finally:
            dc("down", "--volumes", "--timeout", "10", timeout=60)


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--online-login"]):
        raise SystemExit("Usage: tailscale_native_smoke.py [--online-login]")
    main(online_login=sys.argv[1:] == ["--online-login"])
