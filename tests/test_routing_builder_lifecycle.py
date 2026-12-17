import json
import subprocess
import unittest

from worker.routing_builder_lifecycle import GIB, ID, LABEL, NAME, budget_override, reconcile_builder, run_builder

CID = "a" * 64


class FakeDocker:
    def __init__(self, *, exit_code=0, wait_timeout=False, launch_timeout=False, occupied=False, wrong_label=False, restart_policy="no"):
        self.exit_code = exit_code
        self.wait_timeout = wait_timeout
        self.launch_timeout = launch_timeout
        self.present = occupied
        self.wrong_label = wrong_label
        self.restart_policy = restart_policy
        self.token = None
        self.removed = []
        self.calls = []

    def __call__(self, *args, timeout=15):
        self.calls.append(args)
        if args[0] == "info":
            return str(8*GIB)
        if args[0] == "ps":
            return CID if self.present else ""
        if args[0] == "compose":
            self.token = args[args.index("--label")+1].split("=",1)[1]
            self.present = True
            if self.launch_timeout:
                raise subprocess.TimeoutExpired(args, timeout)
            return CID
        if args[0] == "inspect":
            if args[1] == "-f":
                if "State.OOMKilled" in args[2]:
                    return "true" if self.exit_code==137 else "false"
                if "HostConfig.Memory" in args[2]:
                    return f"{4*GIB} {4*GIB}"
                return self.restart_policy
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

    def test_restart_reconciliation(self):
        fake=FakeDocker(occupied=True)
        fake.token="b"*32
        self.assertTrue(reconcile_builder(fake,fake.token))
        self.assertEqual(fake.removed,[CID])
        self.assertFalse(reconcile_builder(fake,fake.token))
        fake.present=True
        with self.assertRaises(RuntimeError):
            reconcile_builder(fake,"c"*32)
        self.assertEqual(fake.removed,[CID])
        with self.assertRaises(ValueError):
            reconcile_builder(fake,"invalid")

    def test_persist_before_launch(self):
        fake=FakeDocker()
        recorded=[]
        def persist(token):
            self.assertFalse(fake.present)
            self.assertEqual(len(token),32)
            recorded.append(token)
        run_builder(("compose",),fake,lambda _:None,"candidate",seconds=1,persist_token=persist)
        self.assertEqual(recorded,[fake.token])
        fake=FakeDocker()
        def unavailable(token):
            raise OSError("journal unavailable")
        with self.assertRaises(OSError):
            run_builder(("compose",),fake,lambda _:None,"candidate",seconds=1,persist_token=unavailable)
        self.assertFalse(fake.present)
        self.assertEqual(fake.removed,[])

    def test_stream_before_wait(self):
        fake=FakeDocker()
        output=[]
        def stream(cid, log, seconds):
            self.assertEqual(cid,CID)
            self.assertFalse(any(call[0]=="wait" for call in fake.calls))
            log("live progress")
        run_builder(("compose",),fake,output.append,"candidate",seconds=1,stream=stream)
        self.assertEqual(output,["live progress"])
        self.assertEqual(fake.removed,[CID])
        self.assertFalse(any(call[0]=="logs" for call in fake.calls))

    def test_stream_failure_removes_builder(self):
        fake=FakeDocker()
        def stream(cid, log, seconds):
            raise subprocess.TimeoutExpired(["docker","logs"],seconds)
        with self.assertRaises(subprocess.TimeoutExpired):
            run_builder(("compose",),fake,lambda _:None,"candidate",seconds=1,stream=stream)
        self.assertEqual(fake.removed,[CID])

    def test_restart_policy_must_be_disabled(self):
        fake=FakeDocker(restart_policy="unless-stopped")
        with self.assertRaisesRegex(RuntimeError,"must not restart"):
            self.run_case(fake)
        self.assertEqual(fake.removed,[CID])

    def test_budget_fixed_and_gate_precedes_native_build(self):
        self.assertEqual(budget_override(4*GIB)["services"]["routing"],
                         {"mem_limit":4*GIB,"memswap_limit":4*GIB,"restart":"no"})
        for bad in (0,3*GIB,-1,"4g",True):
            with self.assertRaises(ValueError):
                budget_override(bad)
        fake=FakeDocker()
        run_builder(("compose",),fake,lambda _:None,"candidate",seconds=1,budget=4*GIB)
        launch=next(call for call in fake.calls if call[0]=="compose")
        self.assertIn("memory.swap.max",launch[-4])
        self.assertEqual(launch[-2:],(str(4*GIB),"candidate"))
        self.assertEqual(fake.removed,[CID])


    def test_fixed_admission_reasons_and_cleanup(self):
        from worker.routing_builder_lifecycle import RoutingAdmissionError, ADMISSION_MESSAGES
        for code in (71,72,73,137):
            fake=FakeDocker(exit_code=code)
            expected=ADMISSION_MESSAGES[75 if code==137 else code]
            with self.assertRaises(RoutingAdmissionError) as exc:
                run_builder(("compose",),fake,lambda _:None,"candidate",seconds=1,
                            budget=4*GIB,source_bytes=7)
            self.assertEqual(str(exc.exception),expected)
            self.assertEqual(fake.removed,[CID])

    def test_automatic_build_requires_engine_memory_before_launch(self):
        from worker.routing_builder_lifecycle import RoutingAdmissionError
        for value in ("", "unknown", "0", "-1"):
            fake=FakeDocker()
            def invoke(*args, **kwargs):
                return value if args[0]=="info" else fake(*args,**kwargs)
            with self.assertRaises(RoutingAdmissionError):
                run_builder(("compose",),invoke,lambda _:None,"initial",budget=4*GIB,source_bytes=7)
            self.assertFalse(any(call[0]=="compose" for call in fake.calls))
        fake=FakeDocker()
        run_builder(("compose",),fake,lambda _:None,"initial",budget=4*GIB,source_bytes=7)
        launch=next(call for call in fake.calls if call[0]=="compose")
        self.assertEqual(launch[-2:],("7",str(8*GIB)))
