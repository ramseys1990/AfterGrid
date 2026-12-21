"""Development-only advisory budget policy; not a production admission gate.

PBF size is a coarse trial allocation hint, never a bound on graph complexity.
Only exact measured inputs have verified cap evidence. Other inputs within
the observed envelope may attempt a bounded build; failure must be safe.
"""
import re

GIB=1024**3
RESERVE=2*GIB
# Exact measured Northeast source. The smaller fixture has a pinned Git
# blob identity, not a native provider MD5 receipt.
NORTHEAST_MD5="56fb284ea782c20bdd850cb027cc12b9"
PACIFIC_MD5="d3d4f652fc16d0e4c3297a26c312eda4"
SMALL_ENVELOPE_BYTES=3531143  # Liechtenstein, two 2 GiB replacement builds (#245).
STANDARD_ENVELOPE_BYTES=1819005534  # Native Northeast at 4 GiB.


# Compose override uses the exact reviewed source bind, read-only. Reset
# the inherited apps network before setting network_mode to none.
INSPECTION_OVERRIDE = """services:
  routing:
    restart: "no"
    networks: !reset []
    network_mode: none
    volumes:
      - type: bind
        source: ${AFTERGRID_ROOT:-/opt/aftergrid}/content/routing
        target: /routing
        read_only: true
        bind:
          create_host_path: false
"""


def inspect_source(compose, invoke, directory, slot):
    """A short-lived, disconnected, read-only probe; never launch a builder."""
    from pathlib import Path
    from tempfile import TemporaryDirectory
    if slot not in ("initial", "candidate"):
        raise ValueError("Invalid routing build slot")
    with TemporaryDirectory(dir=directory) as temp:
        path=Path(temp)/"inspect.yaml"
        path.write_text(INSPECTION_OVERRIDE)
        result=invoke(*compose,"--file",str(path),"run","--rm","--no-deps",
                      "-T","--pull","never","--entrypoint","/bin/sh",
                      "routing","/aftergrid/inspect-build.sh",slot,timeout=30).strip()
    if result=="retain" and slot=="initial":
        return None
    match=re.fullmatch(r"build ([1-9][0-9]{0,18})",result)
    if not match:
        raise ValueError("Routing source inspection returned unexpected data")
    return int(match.group(1))


def trial_budget(size):
    """Select a cap by measured envelope; not a capacity admission decision."""
    if type(size) is not int or size<=0 or size>STANDARD_ENVELOPE_BYTES:
        raise ValueError("Routing source outside measured memory envelope")
    return 2*GIB if size<=SMALL_ENVELOPE_BYTES else 4*GIB


def select_profile(region, size, digest, available, ancestor_headrooms, *, already_ready=False):
    if type(already_ready) is not bool:
        raise ValueError("Invalid graph readiness")
    if already_ready:
        return {"state":"retain","budget_bytes":None}
    if (not isinstance(region,str) or not region or type(size) is not int or size<=0
            or not isinstance(digest,str) or not re.fullmatch(r"[a-f0-9]{32}",digest)):
        return {"state":"unknown-source","budget_bytes":None}
    if (type(available) is not int or available<0 or ancestor_headrooms is None
            or any(type(v) is not int or v<0 for v in ancestor_headrooms)):
        return {"state":"capacity-unknown","budget_bytes":None}
    effective=min([available,*ancestor_headrooms])
    if size>STANDARD_ENVELOPE_BYTES:
        return {"state":"profile-unverified","budget_bytes":None,
                "effective_available_bytes":effective}
    exact=(region,size,digest)==("us-northeast",STANDARD_ENVELOPE_BYTES,NORTHEAST_MD5)
    # Keep the small allocation narrowly bounded to the largest measured 2 GiB
    # size. Other extracts may have different density/complexity. Never
    # assign 2 GiB to a larger source merely because available RAM is low.
    budget=trial_budget(size)
    state="ready" if exact else "trial"
    if effective<budget+RESERVE:
        state="insufficient-headroom"
    return {"state":state,"budget_bytes":budget,"effective_available_bytes":effective,
            "reserve_bytes":RESERVE,"evidence":"verified" if exact else "size-envelope-trial"}
