import json
import subprocess
import unittest

from routing_builder_lifecycle import ID, LABEL, NAME, run_builder

CID = "a" * 64


class FakeDocker:
    def __init__(self, *, exit_code=0, wait_timeout=False, launch_timeout=False, occupied=False, wrong_label=False):
        self.exit_code = exit_code
        self.wait_timeout = wait_timeout
        self.launch_timeout = launch_timeout
        self.present = occupied
        self.wrong_label = wrong_label
        self.token = None
        self.removed = []
        self.calls = []

    def __call__(self, *args, timeout=15):
        self.calls.append(args)
        if args[0] == "ps":
            return CID if self.present else ""
        if args[0] == "compose":
            self.token = args[args.index("--label")+1].split("=",1)[1]
            self.present = True
            if self.launch_timeout:
                raise subprocess.TimeoutExpired(args, timeout)
            return CID
        if args[0] == "inspect":
            return json.dumps([{"Id":CID,"Name":"/"+NAME,"Config":{"Labels":{
                LABEL:"foreign" if self.wrong_label else self.token,
                "com.docker.compose.project":"aftergrid-routing",
                "com.docker.compose.service":"routing",
                "com.docker.compose.oneoff":"True"}}}])
        if args[0] == "wait":
            if self.wait_timeout:
                raise subprocess.TimeoutExpired(args, timeout)
            return str(self.exit_code)
        if args[0] == "logs":
            return "native log"
        if args[0] == "rm":
            self.removed.append(args[-1])
            self.present = False
            return CID
        raise AssertionError(args)


class BuilderLifecycleTests(unittest.TestCase):
    def run_case(self, fake):
        return run_builder(("compose","--project-name","aftergrid-routing"),fake,lambda _:None,"candidate",seconds=1)

    def test_success_removes_exact_container(self):
        fake=FakeDocker()
        self.run_case(fake)
        self.assertEqual(fake.removed,[CID])

    def test_timeout_and_failed_exit_cleanup(self):
        for fake,error in [(FakeDocker(wait_timeout=True),subprocess.TimeoutExpired),
                           (FakeDocker(launch_timeout=True),subprocess.TimeoutExpired),
                           (FakeDocker(exit_code=137),RuntimeError)]:
            with self.assertRaises(error):
                self.run_case(fake)
            self.assertEqual(fake.removed,[CID])

    def test_existing_or_foreign_container_not_removed(self):
        for fake in (FakeDocker(occupied=True),FakeDocker(wrong_label=True)):
            with self.assertRaises(RuntimeError):
                self.run_case(fake)
            self.assertEqual(fake.removed,[])

    def test_no_arbitrary_slot(self):
        fake=FakeDocker()
        with self.assertRaises(ValueError):
            run_builder(("compose",),fake,lambda _:None,"../other")
        self.assertEqual(fake.calls,[])
