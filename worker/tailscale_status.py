"""Project native Tailscale status for a future authenticated admin-only route.

No subprocess, storage, logging, network access or enrollment side effects.
Callers must enforce admin authorization and never cache or log the login URL.
A running backend does not prove that any remote application is reachable.
"""
import json
import re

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
