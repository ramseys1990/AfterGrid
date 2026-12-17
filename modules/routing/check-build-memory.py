"""Check enforced build-only cap and visible memory headroom before graph writes.\n\nNested appliance limits can be hidden; this is not a whole-host guarantee.\n"""
import json
import sys
from pathlib import Path, PurePosixPath

GIB = 1024**3
SUPPORTED = (2 * GIB, 4 * GIB)
RESERVE = 2 * GIB
ROOT = Path("/sys/fs/cgroup")


def available_memory(text, engine_total, root=ROOT):
    values = {}
    for line in text.splitlines():
        key, sep, rest = line.partition(":")
        if key in ("MemTotal", "MemAvailable"):
            fields = rest.split()
            if not sep or len(fields) != 2 or fields[1] != "kB" or key in values:
                raise ValueError("Invalid memory information")
            values[key] = int(fields[0]) * 1024
    total, available = values.get("MemTotal", 0), values.get("MemAvailable", -1)
    if not 0 <= available <= total or total <= 0:
        raise ValueError("Available memory unknown")
    if engine_total <= 0:
        raise ValueError("Engine capacity unknown")
    if engine_total < total:
        # Count the whole visible guest, including other applications.
        # Missing usage must not turn the guest ceiling into free memory.
        used = int((root / "memory.current").read_text())
        if used < 0:
            raise ValueError("Invalid guest usage")
        available = min(available, max(0, engine_total - used))
    return available


def select_budget(available, ancestor_headrooms, actual_limit, swap_limit, budget):
    # 4 GiB is a measured builder limit, 2 GiB is an experimental reserve.
    # A builder budget is not a guarantee about the whole appliance.
    if available is None or ancestor_headrooms is None:
        raise ValueError("Capacity unknown")
    if budget not in SUPPORTED or actual_limit != budget or swap_limit != 0:
        raise ValueError("Expected build-only memory/zero-swap cap not enforced")
    if available < 0 or any(value < 0 for value in ancestor_headrooms):
        raise ValueError("Invalid headroom")
    effective = min([available, *ancestor_headrooms])
    return {"ready": effective >= budget + RESERVE,
            "builder_budget_bytes": budget,
            "experimental_reserve_bytes": RESERVE,
            "effective_available_bytes": effective}


def visible_cgroup(mountinfo, memberships):
    full = False
    for row in mountinfo.splitlines():
        before, sep, after = row.partition(" - ")
        fields = before.split()
        if sep and after.split()[0] == "cgroup2" and fields[3:5] == ["/", str(ROOT)]:
            full = True
    entries = [row[3:] for row in memberships.splitlines() if row.startswith("0::")]
    if not full or len(entries) != 1:
        raise ValueError("Full visible cgroup v2 hierarchy required")
    path = PurePosixPath(entries[0])
    if not path.is_absolute() or ".." in path.parts or len(path.parts) < 2:
        raise ValueError("Builder cgroup hidden or invalid")
    return ROOT.joinpath(*path.parts[1:])


def headrooms(builder, root=ROOT):
    # Read parent limits, not the builder's own 4 GiB cap. The root in a
    # nested VM/LXC can hide further limits; physical validation is separate.
    limits = []
    current = builder.parent
    while True:
        maximum, high = current / "memory.max", current / "memory.high"
        if current != root or maximum.exists() or high.exists():
            for limit_file in (maximum, high):
                value = limit_file.read_text().strip()
                if value != "max":
                    limits.append(max(0, int(value) - int((current / "memory.current").read_text())))
        if current == root:
            return limits
        current = current.parent


def main():
    try:
        if len(sys.argv)!=3:raise ValueError("Expected builder budget and engine memory")
        budget=int(sys.argv[1])
        builder = visible_cgroup(Path("/proc/self/mountinfo").read_text(),
                                 Path("/proc/self/cgroup").read_text())
        result = select_budget(available_memory(Path("/proc/meminfo").read_text(), int(sys.argv[2])),
                               headrooms(builder),
                               int((builder / "memory.max").read_text()),
                               int((builder / "memory.swap.max").read_text()),budget)
    except (OSError, ValueError, IndexError) as exc:
        print(json.dumps({"ready": False, "reason": str(exc)}))
        return 71
    result["scope"]="visible cgroup hierarchy; outer limits may be hidden"
    print(json.dumps(result, sort_keys=True))
    if not result["ready"]:
        print("Not enough visible memory headroom; close other workloads or choose a smaller area.")
    return 0 if result["ready"] else 72


if __name__ == "__main__":
    raise SystemExit(main())
