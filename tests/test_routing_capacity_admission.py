"""Test the same capacity parser shipped with the temporary builder."""
import importlib.util
from pathlib import Path
import unittest

spec=importlib.util.spec_from_file_location("check_build_memory",Path(__file__).resolve().parents[1]/"modules/routing/check-build-memory.py")
probe=importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class CapacityAdmissionTests(unittest.TestCase):
    def test_each_supported_budget(self):
        for budget in probe.SUPPORTED:
            self.assertTrue(probe.select_budget(budget+probe.RESERVE,[],budget,0,budget)["ready"])
            self.assertFalse(probe.select_budget(budget+probe.RESERVE-1,[],budget,0,budget)["ready"])
            self.assertFalse(probe.select_budget(16*probe.GIB,[budget+probe.RESERVE-1],budget,0,budget)["ready"])
            for limit,swap in ((0,0),(budget,1),(3*probe.GIB,0)):
                with self.assertRaises(ValueError):
                    probe.select_budget(16*probe.GIB,[],limit,swap,budget)

    def test_hidden_or_invalid_scope_refuses(self):
        mount="42 31 0:26 / /sys/fs/cgroup ro - cgroup2 cgroup ro"
        self.assertEqual(str(probe.visible_cgroup(mount,"0::/system.slice/builder.scope")),
                         "/sys/fs/cgroup/system.slice/builder.scope")
        for entry in ("0::/","0::/../builder",""):
            with self.assertRaises(ValueError):
                probe.visible_cgroup(mount,entry)
        with self.assertRaises(ValueError):
            probe.visible_cgroup(mount.replace(" / /sys"," /hidden /sys"),"0::/builder")
