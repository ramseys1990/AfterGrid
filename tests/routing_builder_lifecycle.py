"""Bounded lifecycle prototype for one-shot routing graph builders.

Development only. No production worker call site until native acceptance.
"""
import json
import re
import subprocess
import uuid

NAME = "aftergrid-routing-graph-builder"
LABEL = "org.aftergrid.routing-build-token"
ID = re.compile(r"[a-f0-9]{64}")


def owned_container(invoke, token):
    """Return the exact immutable ID only after verifying ownership."""
    ids = invoke("ps", "-aq", "--no-trunc", "--filter", "name=^/" + NAME + "$").split()
    if not ids:
        return None
    if len(ids) != 1 or not ID.fullmatch(ids[0]):
        raise RuntimeError("Ambiguous routing builder identity")
    info = json.loads(invoke("inspect", ids[0]))
    if len(info) != 1:
        raise RuntimeError("Unexpected routing builder inspection")
    row = info[0]
    labels = row.get("Config", {}).get("Labels") or {}
    if (row.get("Id") != ids[0] or row.get("Name") != "/" + NAME
            or labels.get(LABEL) != token
            or labels.get("com.docker.compose.project") != "aftergrid-routing"
            or labels.get("com.docker.compose.service") != "routing"
            or str(labels.get("com.docker.compose.oneoff", "")).lower() != "true"):
        raise RuntimeError("Routing builder ownership not verified; inspect before retry")
    return ids[0]


def reconcile_builder(invoke, token):
    """Reclaim the exact builder associated with a durable interrupted job.

    Caller must have exclusive worker authority and a previously persisted
    token. Never infer ownership from name, age, or a container's own label.
    An absent container is not proof that an interrupted launch request has
    settled; caller must resolve that state before clearing its journal.
    """
    if not re.fullmatch(r"[a-f0-9]{32}", token):
        raise ValueError("Invalid persisted routing build token")
    target = owned_container(invoke, token)
    if target is None:
        return False
    invoke("rm", "-f", target, timeout=30)
    if owned_container(invoke, token) is not None:
        raise RuntimeError("Interrupted builder cleanup not confirmed")
    return True


def run_builder(compose, invoke, log, slot, *, seconds=1800, persist_token=None):
    """Use reviewed Compose prefix, fixed slot, exact container cleanup.

    invoke(*args, timeout=...) is a bounded Docker CLI wrapper.
    The caller supplies the existing reviewed Compose prefix, not user input.
    """
    if slot not in ("initial", "candidate"):
        raise ValueError("Invalid routing build slot")
    if not 0 < seconds <= 1800:
        raise ValueError("Invalid routing builder deadline")
    token = uuid.uuid4().hex
    # Never remove a pre-existing container of unknown ownership. A restart
    # reconciliation contract is required before integrating this prototype.
    if invoke("ps", "-aq", "--no-trunc", "--filter", "name=^/" + NAME + "$").strip():
        raise RuntimeError("Previous routing builder exists; inspect before retry")
    # Persistence must succeed before the first Docker launch request.
    # Production can use the existing job database; no new service required.
    if persist_token is not None:
        persist_token(token)
    cid = None
    try:
        invoke(*compose, "run", "-d", "--no-deps", "--pull", "never",
               "--name", NAME, "--label", LABEL + "=" + token,
               "--entrypoint", "/bin/sh", "routing", "/aftergrid/build.sh", slot,
               timeout=60)
        cid = owned_container(invoke, token)
        if cid is None:
            raise RuntimeError("Routing builder not found after launch")
        try:
            code = int(invoke("wait", cid, timeout=seconds).strip())
        except subprocess.TimeoutExpired:
            log("Routing graph builder deadline exceeded; removing exact temporary container.")
            raise
        finally:
            # Bounded log collection; streaming/progress integration is a separate
            # requirement before replacing the worker's existing live logging.
            log(invoke("logs", "--tail", "200", cid, timeout=15))
        if code != 0:
            raise RuntimeError("Routing builder exited with code " + str(code))
    finally:
        # Launch itself can fail after Docker creates the container. Look up
        # the token before removal; never delete by mutable name alone.
        target = owned_container(invoke, token)
        if target is not None:
            if cid is not None and target != cid:
                raise RuntimeError("Routing builder identity changed; inspect before retry")
            invoke("rm", "-f", target, timeout=30)
            if owned_container(invoke, token) is not None:
                raise RuntimeError("Routing builder cleanup not confirmed")
