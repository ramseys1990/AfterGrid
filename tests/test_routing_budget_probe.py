import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from routing_budget_probe import BUDGET, GIB, RESERVE, available_memory, headrooms, select_budget, visible_cgroup


class RoutingBudgetTests(unittest.TestCase):
    def test_host_and_ancestor_headroom(self):
        self.assertTrue(select_budget(BUDGET + RESERVE, [], BUDGET, 0)["ready"])
        self.assertFalse(select_budget(BUDGET + RESERVE - 1, [], BUDGET, 0)["ready"])
        self.assertFalse(select_budget(16 * GIB, [12 * GIB, 5 * GIB], BUDGET, 0)["ready"])
        self.assertTrue(select_budget(16 * GIB, [7 * GIB], BUDGET, 0)["ready"])

    def test_unknown_or_unenforced_limit(self):
        for available, ancestors, limit, swap in [(None, [], BUDGET, 0),
                (8 * GIB, None, BUDGET, 0), (8 * GIB, [], 3 * GIB, 0),
                (8 * GIB, [], BUDGET, 1)]:
            with self.assertRaises(ValueError):
                select_budget(available, ancestors, limit, swap)

    def test_meminfo(self):
        self.assertEqual(available_memory("MemTotal: 100 kB\nMemAvailable: 50 kB\n"), 51200)
        for text in ("", "MemTotal: 100 kB\nMemAvailable: 101 kB", "MemTotal: 100 kB"):
            with self.assertRaises(ValueError):
                available_memory(text)

    def test_visible_hierarchy(self):
        mount = "42 31 0:26 / /sys/fs/cgroup ro - cgroup2 cgroup ro"
        self.assertEqual(str(visible_cgroup(mount, "0::/system.slice/builder.scope")),
                         "/sys/fs/cgroup/system.slice/builder.scope")
        for entry in ("0::/", "0::/../builder", ""):
            with self.assertRaises(ValueError):
                visible_cgroup(mount, entry)
        with self.assertRaises(ValueError):
            visible_cgroup(mount.replace(" / /sys", " /hidden /sys"), "0::/builder")

    def test_ancestor_limits(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            parent = root / "parent"
            parent.mkdir()
            builder = parent / "builder"
            builder.mkdir()
            (parent / "memory.max").write_text(str(8 * GIB))
            (parent / "memory.high").write_text(str(7 * GIB))
            (parent / "memory.current").write_text(str(2 * GIB))
            self.assertEqual(headrooms(builder, root), [6 * GIB, 5 * GIB])
            (parent / "memory.high").unlink()
            with self.assertRaises(OSError):
                headrooms(builder, root)
