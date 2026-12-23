import contextlib
import io
import subprocess
import sys
import unittest
from unittest.mock import patch
from urllib.error import URLError

import core_update as update


class StagingFailure(unittest.TestCase):
    def test_child_failure_reaches_handoff_without_private_output(self):
        commit = "a" * 40
        flag = "--stage-updater-for-core"
        stdout, stderr = io.StringIO(), io.StringIO()
        with patch.object(sys, "argv", ["updater", flag, commit]), \
                patch.object(update.os, "geteuid", return_value=0, create=True), \
                patch.object(update, "begin_browser_log"), \
                patch.object(update, "stage_updater_for_core", side_effect=URLError("private URL")), \
                contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr), \
                self.assertRaises(SystemExit) as stopped:
            update.main()
        self.assertEqual(stopped.exception.code, 1)
        self.assertEqual(stderr.getvalue(), "")
        marker = stdout.getvalue()
        self.assertEqual(marker, update.BROWSER_FAILURE_PREFIX + "download_failed\n")
        for mode, output, expected in [
            (flag, marker, "download_failed"),
            (flag, "private URL\n" + marker, "docker_failed"),
            (flag, marker + "private URL", "docker_failed"),
            (flag, update.BROWSER_FAILURE_PREFIX + "unrecognized", "docker_failed"),
            ("--other", marker, "docker_failed"),
            (flag, None, "docker_failed"),
        ]:
            err = subprocess.CalledProcessError(1, ["docker", "run", mode, commit],
                                                output=output, stderr="private URL")
            self.assertEqual(update.browser_failure_code(err), expected)


if __name__ == "__main__":
    unittest.main()
