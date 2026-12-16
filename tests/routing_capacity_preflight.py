"""Read-only preflight for the disposable US South acceptance VM, not runtime admission."""
import argparse
import json
import shutil
from pathlib import Path, PurePosixPath

GIB = 1024**3
# Conservative test starting point, not an established supported minimum.
MIN_MEMORY = 32 * GIB
MIN_FREE = 64 * GIB


def assess(available, cgroup_headroom, free):
    memory = min([available, *cgroup_headroom])
    return {"effective_available_memory_bytes": memory,
            "routing_free_bytes": free,
            "required_memory_bytes": MIN_MEMORY,
            "required_routing_free_bytes": MIN_FREE,
            "ready": memory >= MIN_MEMORY and free >= MIN_FREE}


def available_memory():
    for line in Path('/proc/meminfo').read_text().splitlines():
        if line.startswith('MemAvailable:'):
            _, value, unit = line.split()
            if unit == 'kB':
                return int(value) * 1024
    raise ValueError('MemAvailable unavailable')


def cgroup_headroom():
    # This test requires a normal Linux VM with the full cgroup v2 hierarchy.
    mounts = [line.split(' - ', 1) for line in Path('/proc/self/mountinfo').read_text().splitlines()]
    if not any(right.split()[0] == 'cgroup2' and left.split()[3:5] == ['/', '/sys/fs/cgroup']
               for left, right in mounts):
        raise ValueError('Full cgroup v2 mount required; use an isolated VM')
    entries = [line[3:] for line in Path('/proc/self/cgroup').read_text().splitlines() if line.startswith('0::')]
    if len(entries) != 1:
        raise ValueError('Cannot determine cgroup v2 path')
    relative = PurePosixPath(entries[0])
    if not relative.is_absolute() or '..' in relative.parts:
        raise ValueError('Invalid cgroup path')
    root = Path('/sys/fs/cgroup')
    current = root.joinpath(*relative.parts[1:])
    limits = []
    while True:
        for name in ('memory.max', 'memory.high'):
            limit_file = current / name
            if current == root and not limit_file.exists():
                continue  # The actual host root may have no memory controller limits.
            value = limit_file.read_text().strip()
            if value != 'max':
                limits.append(max(0, int(value) - int((current / 'memory.current').read_text())))
        if current == root:
            break
        current = current.parent
    return limits


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('fixture', type=Path, help='Existing empty disposable routing fixture directory')
    args = parser.parse_args()
    try:
        directory = args.fixture
        if directory.is_symlink() or not directory.is_dir() or any(directory.iterdir()):
            raise ValueError('Fixture must be an existing empty non-symlink directory')
        result = assess(available_memory(), cgroup_headroom(), shutil.disk_usage(directory).free)
    except (OSError, ValueError) as exc:
        print(json.dumps({'ready': False, 'reason': str(exc)}))
        return 1
    print(json.dumps(result, sort_keys=True))
    return 0 if result['ready'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
