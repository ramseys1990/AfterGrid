"""Exercise idle queue wakeups without running Compose or contacting Kiwix."""
import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from core.downloads import Downloads
from worker import worker


class QueueWakeTests(unittest.TestCase):
    def test_worker_commit_between_read_and_wait(self):
        for batch in (False, True):
            with self.subTest(batch=batch), TemporaryDirectory() as directory:
                signal = threading.Event()
                modules = Path(__file__).resolve().parents[1] / "modules"
                with patch.multiple(worker, STATE=Path(directory), MODULES=modules,
                                    JOB_READY=signal, RECOVERY_CORE_ONLY=False, RECOVERY_OFFLINE=False):
                    worker.init()
                    def on_idle(timeout):
                        self.assertEqual(timeout, 30)
                        if batch:
                            worker.enqueue_batch("a"*48, ["kiwix"])
                        else:
                            worker.enqueue("kiwix", "install")
                        self.assertTrue(signal.is_set())

                    with patch.object(signal, "wait", on_idle), patch.object(
                            worker, "execute", side_effect=StopIteration) as execute:
                        with self.assertRaises(StopIteration):
                            worker.process()
                        self.assertEqual(execute.call_args.args[0]["module"], "kiwix")

    def test_download_wakeup_and_idle_shutdown(self):
        with TemporaryDirectory() as directory:
            queue = Downloads(directory, directory)
            idle = threading.Event()
            received = threading.Event()
            wait = queue.ready.wait

            def on_idle(timeout):
                idle.set()
                return wait(timeout)

            def complete(row):
                queue.update(row["key"], "complete")
                received.set()

            with patch.object(queue.ready, "wait", on_idle), patch.object(queue, "execute", complete):
                queue.start()
                try:
                    self.assertTrue(idle.wait(3))
                    for name in ("first", "second"):
                        key = "/zim/wikipedia/"+name+".zim"
                        idle.clear()
                        received.clear()
                        if name == "first":
                            queue.enqueue(key)
                        else:
                            queue.reviewed_batch([(key, 1, "a"*64)], enqueue=True)
                        self.assertTrue(received.wait(3))
                        self.assertTrue(idle.wait(3))
                finally:
                    queue.close()
                self.assertFalse(queue.thread.is_alive())
