"""Bounded native status and route operations for the reviewed Compose project.

Never return raw native output or persist login URLs or private preferences.
Callers must enforce admin authorization and never cache or log the login URL.
A running backend does not prove that any remote application is reachable.
"""
import ipaddress
import json
import re
import subprocess

_MAX_STATUS_BYTES = 1024 * 1024
_LOGIN_URL = re.compile(r"https://login\.tailscale\.com/a/[A-Za-z0-9]{1,128}", re.ASCII)
_STATES = {
    "NoState": "starting",
    "Starting": "starting",
    "NeedsLogin": "needs_login",
    "NeedsMachineAuth": "needs_approval",
    "Running": "connected",
    "Stopped": "stopped",
}


def project_status(raw, *, include_login_url=False):
    """Return only a fixed status and optionally a validated transient login URL."""
    unavailable = {"state": "unavailable"}
    if not isinstance(raw, (str, bytes)) or len(raw) > _MAX_STATUS_BYTES:
        return unavailable
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeError, RecursionError):
        return unavailable
    if not isinstance(data, dict):
        return unavailable
    backend = data.get("BackendState")
    if not isinstance(backend, str):
        return unavailable
    result = {"state": _STATES.get(backend, "unavailable")}
    if include_login_url is True and backend == "NeedsLogin":
        url = data.get("AuthURL")
        if isinstance(url, str) and _LOGIN_URL.fullmatch(url):
            result["login_url"] = url
    return result


def read_native_status(compose_command, env, *, include_login_url=False):
    """Use a trusted, fixed Compose prefix; never stream native output to logs."""
    try:
        result = subprocess.run(
            [*compose_command, "exec", "-T", "tailscale", "tailscale", "status", "--json"],
            env=env, capture_output=True, timeout=8, check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return {"state": "unavailable"}
    # Native NeedsLogin can be reported with a nonzero CLI exit code.
    return project_status(result.stdout, include_login_url=include_login_url)


_PRIVATE_LAN = tuple(ipaddress.IPv4Network(value) for value in
                     ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))


def appliance_route(bind, lan_bind):
    """Only the configured appliance's private IPv4 host route is eligible."""
    if not isinstance(bind, str) or not isinstance(lan_bind, str) or bind != lan_bind:
        raise ValueError("Configure the portal on the appliance private LAN address first")
    try:
        address = ipaddress.IPv4Address(bind)
    except ValueError:
        raise ValueError("Private IPv4 appliance address required") from None
    if not any(address in network for network in _PRIVATE_LAN):
        raise ValueError("Private IPv4 appliance address required")
    return str(address) + "/32"


def route_arguments(bind, lan_bind, *, enabled):
    """Fixed native CLI flags; no user-supplied route, exit node or DNS."""
    if type(enabled) is not bool:
        raise ValueError("Explicit route choice required")
    route = appliance_route(bind, lan_bind) if enabled else ""
    return ("exec", "-T", "tailscale", "tailscale", "set",
            "--advertise-routes=" + route, "--advertise-exit-node=false",
            "--accept-routes=false", "--accept-dns=false", "--ssh=false",
            "--exit-node=")


def project_route_preferences(raw, bind, lan_bind):
    """Read only reviewed local preferences, never expose keys or raw output.

    An advertised route is not proof of tailnet approval or allowed traffic.
    """
    if not isinstance(raw, (str, bytes)) or len(raw) > _MAX_STATUS_BYTES:
        return "unavailable"
    try:
        data = json.loads(raw)
    except (ValueError, UnicodeError, RecursionError):
        return "unavailable"
    if not isinstance(data, dict):
        return "unavailable"
    if any(data.get(key) is not False for key in ("RouteAll", "CorpDNS", "RunSSH")):
        return "unexpected"
    if data.get("ExitNodeID") or data.get("ExitNodeIP") not in (None, "", "invalid IP"):
        return "unexpected"
    if "AdvertiseRoutes" not in data:
        return "unavailable"
    routes = data["AdvertiseRoutes"]
    if routes is None or routes == []:
        return "disabled"
    try:
        expected = appliance_route(bind, lan_bind)
    except ValueError:
        return "unexpected"
    return "advertised" if routes == [expected] else "unexpected"


def read_route_preferences(compose_command, env, bind, lan_bind):
    try:
        result = subprocess.run(
            [*compose_command, "exec", "-T", "tailscale", "tailscale", "debug", "prefs"],
            env=env, capture_output=True, timeout=8, check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return "unavailable"
    return project_route_preferences(result.stdout, bind, lan_bind)


def set_native_route(compose_command, env, bind, lan_bind, *, enabled):
    """Only a fixed host route or withdrawal; no enrollment or policy mutation."""
    arguments = route_arguments(bind, lan_bind, enabled=enabled)
    if enabled and read_native_status(compose_command, env)["state"] != "connected":
        raise ValueError("Sign in to Tailscale first")
    try:
        subprocess.run([*compose_command, *arguments], env=env, capture_output=True,
                       timeout=20, check=True)
    except (OSError, subprocess.SubprocessError):
        raise RuntimeError("Native route change not confirmed") from None
    expected = "advertised" if enabled else "disabled"
    if read_route_preferences(compose_command, env, bind, lan_bind) != expected:
        raise RuntimeError("Native route preferences not confirmed")
    return expected
