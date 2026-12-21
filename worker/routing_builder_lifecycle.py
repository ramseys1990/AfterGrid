"""Bounded lifecycle prototype for one-shot routing graph builders.

Shared by the worker and native lifecycle acceptance tests.
"""
import codecs
import json
import os
import re
import selectors
import subprocess
import time
import uuid

NAME = "aftergrid-routing-graph-builder"
LABEL = "org.aftergrid.routing-build-token"
ID = re.compile(r"[a-f0-9]{64}")
GIB = 1024**3
BUILD_BUDGETS = {2 * GIB, 4 * GIB}
# Fixed user-facing reasons, not arbitrary native output.
ADMISSION_MESSAGES = {
    71: "Routing memory limits could not be verified.",
    72: "Not enough available memory. Close other workloads or choose a smaller area.",
    73: "Routing source changed. Review the area and retry.",
    74: "This area exceeds the tested routing memory range. Choose a smaller area.",
    75: "Routing exceeded its memory budget. Choose a smaller area.",
    76: "Routing source could not be inspected. Review the downloaded data.",
}


class RoutingAdmissionError(RuntimeError):
    def __init__(self, code):
        super().__init__(ADMISSION_MESSAGES[code])



def budget_override(budget, *, visible_capacity=False):
    if type(budget) is not int or budget not in BUILD_BUDGETS:
        raise ValueError("Unsupported routing build memory budget")
    settings={"mem_limit":budget,"memswap_limit":budget,"restart":"no"}
    if visible_capacity:
        # Temporary builder only. No additional mounts or capabilities.
        settings["cgroup"]="host"
    return {"services":{"routing":settings}}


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


def reconcile_builder(invoke, token, expected_id=None):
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
    if expected_id is not None and target != expected_id:
        raise RuntimeError("Interrupted builder identity changed; inspect before retry")
    invoke("rm", "-f", target, timeout=30)
    if owned_container(invoke, token) is not None:
        raise RuntimeError("Interrupted builder cleanup not confirmed")
    return True


def follow_logs(cid, log, seconds, *, env=None):
    """Forward output during execution, with bounded local CLI cleanup.

    This observes logs only. The caller still owns and removes the actual
    builder container, and checks its exit status independently.
    """
    if not ID.fullmatch(cid):
        raise ValueError("Invalid routing builder ID")
    argv = ["docker", "logs", "--follow", cid]
    deadline = time.monotonic() + seconds
    proc = subprocess.Popen(argv, env=env, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT)
    decoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
    try:
        with selectors.DefaultSelector() as selector:
            selector.register(proc.stdout, selectors.EVENT_READ)
            while True:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise subprocess.TimeoutExpired(argv, seconds)
                if not selector.select(remaining):
                    raise subprocess.TimeoutExpired(argv, seconds)
                chunk = os.read(proc.stdout.fileno(), 8192)
                if not chunk:
                    tail = decoder.decode(b"", final=True)
                    if tail:
                        log(tail)
                    break
                text = decoder.decode(chunk)
                if text:
                    log(text)
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise subprocess.TimeoutExpired(argv, seconds)
        code = proc.wait(timeout=remaining)
        if code:
            raise RuntimeError("Docker log follow exited with code " + str(code))
    finally:
        if proc.poll() is None:
            proc.kill()
            proc.wait(timeout=5)
        proc.stdout.close()


def run_builder(compose, invoke, log, slot, *, seconds=1800, persist_token=None,
                stream=None, record_id=None, clear_token=None, budget=None, source_bytes=None):
    """Use reviewed Compose prefix, fixed slot, exact container cleanup.

    invoke(*args, timeout=...) is a bounded Docker CLI wrapper.
    The caller supplies the existing reviewed Compose prefix, not user input.
    """
    if slot not in ("initial", "candidate"):
        raise ValueError("Invalid routing build slot")
    if not 0 < seconds <= 1800:
        raise ValueError("Invalid routing builder deadline")
    if budget is not None:
        budget_override(budget)
    if source_bytes is not None and (budget is None or type(source_bytes) is not int or source_bytes<=0):
        raise ValueError("Invalid inspected routing source size")
    if source_bytes is not None:
        # The engine sees the LXC guest's memory even when the builder
        # reads the physical host's /proc/meminfo. Never use it to raise a cap.
        try:
            engine_total = int(invoke("info", "--format", "{{.MemTotal}}", timeout=15).strip())
        except (ValueError, OSError, subprocess.SubprocessError):
            raise RoutingAdmissionError(71) from None
        if engine_total <= 0:
            raise RoutingAdmissionError(71)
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
        script = ("/aftergrid/build.sh", slot)
        if budget is not None:
            # Verify the effective private cgroup before the native process
            # begins. No graph modification on unsupported/unlimited/swap cap.
            cap_gate = (
                'test "$(cat /sys/fs/cgroup/memory.max)" = "$1" && '
                'test "$(cat /sys/fs/cgroup/memory.swap.max)" = 0 || '
                '{ echo "Routing build memory enforcement unavailable"; exit 1; }; '
            )
            source_gate = ""
            extra = ()
            build_command = 'exec /bin/sh /aftergrid/build.sh "$2"'
            if source_bytes is not None:
                # Host cgroup namespace exposes the visible parent limits.
                # Refuse unknown hierarchy or insufficient headroom before
                # touching the graph. Nested outer limits remain unverified.
                cap_gate = 'python3 /aftergrid/check-build-memory.py "$1" "$4"; '
                source_gate = (
                    'test "$(/bin/sh /aftergrid/inspect-build.sh "$2")" = "build $3" || '
                    '{ echo "Routing source changed after inspection; retry preparation"; exit 73; }; '
                )
                extra = (str(source_bytes), str(engine_total))
                # Reserve admission exit codes for the gates, not Valhalla.
                build_command = '/bin/sh /aftergrid/build.sh "$2" "$3" || exit 1'
            script = ("-ec",
                cap_gate +
                'echo "Routing build memory cap verified: $1 bytes; swap disabled"; '
                + source_gate + build_command,
                "aftergrid-routing-budget", str(budget), slot, *extra)
        invoke(*compose, "run", "-d", "--no-deps", "--pull", "never",
               "--name", NAME, "--label", LABEL + "=" + token,
               "--entrypoint", "/bin/sh", "routing", *script,
               timeout=60)
        cid = owned_container(invoke, token)
        if cid is None:
            raise RuntimeError("Routing builder not found after launch")
        if record_id is not None:
            record_id(token, cid)
        restart_policy = invoke("inspect", "-f", "{{.HostConfig.RestartPolicy.Name}}", cid).strip()
        if restart_policy not in ("", "no"):
            raise RuntimeError("Temporary routing builder must not restart automatically")
        if budget is not None:
            configured = invoke("inspect", "-f",
                "{{.HostConfig.Memory}} {{.HostConfig.MemorySwap}}", cid).strip()
            if configured != f"{budget} {budget}":
                raise RuntimeError("Routing builder memory limit not configured")
        deadline = time.monotonic() + seconds
        try:
            if stream is not None:
                stream(cid, log, seconds)
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise subprocess.TimeoutExpired(["docker", "wait", cid], seconds)
            code = int(invoke("wait", cid, timeout=remaining).strip())
        except subprocess.TimeoutExpired:
            log("Routing graph builder deadline exceeded; removing exact temporary container.")
            raise
        finally:
            if stream is None:
                log(invoke("logs", "--tail", "200", cid, timeout=15))
        if code != 0:
            if source_bytes is not None and code in (71,72,73):
                raise RoutingAdmissionError(code)
            if budget is not None and code==137:
                if invoke("inspect","-f","{{.State.OOMKilled}}",cid).strip()=="true":
                    raise RoutingAdmissionError(75)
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
        # A known successful launch or an actually removed matching container
        # settles ownership. Unknown launch with no visible container does not.
        if clear_token is not None and (cid is not None or target is not None):
            clear_token(token)
