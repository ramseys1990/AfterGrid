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

    def test_engine_ceiling_in_nested_guest(self):
        from tempfile import TemporaryDirectory
        gib=probe.GIB
        host="MemTotal: 12582912 kB\nMemAvailable: 10485760 kB"
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            self.assertEqual(probe.available_memory(host,12*gib,root),10*gib)
            with self.assertRaises(OSError):
                probe.available_memory(host,4*gib,root)
            usage=root/"memory.current"
            usage.write_text(str(gib))
            available=probe.available_memory(host,4*gib,root)
            self.assertEqual(available,3*gib)
            self.assertFalse(probe.select_budget(available,[],2*gib,0,2*gib)["ready"])
            self.assertEqual(probe.available_memory(host.replace("10485760","1048576"),4*gib,root),gib)
            self.assertEqual(probe.available_memory(host,8*gib,root),7*gib)
            usage.write_text(str(5*gib))
            self.assertEqual(probe.available_memory(host,4*gib,root),0)
