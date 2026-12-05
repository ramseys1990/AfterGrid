import json
import unittest

from worker.tailscale_status import project_status


class TailscaleStatusTest(unittest.TestCase):
    def test_known_states(self):
        for native, public in (
            ("NoState", "starting"), ("Starting", "starting"),
            ("NeedsLogin", "needs_login"), ("NeedsMachineAuth", "needs_approval"),
            ("Running", "connected"), ("Stopped", "stopped"),
            ("Unrecognized", "unavailable"),
        ):
            with self.subTest(native=native):
                self.assertEqual(project_status(json.dumps({"BackendState": native})),
                                 {"state": public})

    def test_default_redacts_private_fields(self):
        raw = json.dumps({"BackendState": "NeedsLogin",
                          "AuthURL": "https://login.tailscale.com/a/abc123",
                          "Self": {"HostName": "private-device"},
                          "Peer": {"secret-peer": {}}, "Health": ["secret"]})
        self.assertEqual(project_status(raw), {"state": "needs_login"})
        self.assertEqual(project_status(raw, include_login_url=True),
                         {"state": "needs_login",
                          "login_url": "https://login.tailscale.com/a/abc123"})

    def test_url_only_for_pending_login(self):
        for state in ("Running", "Stopped", "NeedsMachineAuth", "Starting"):
            raw = json.dumps({"BackendState": state,
                              "AuthURL": "https://login.tailscale.com/a/abc123"})
            self.assertNotIn("login_url", project_status(raw, include_login_url=True))

    def test_reject_redirects_and_malformed_urls(self):
        for url in (None, [], "", "http://login.tailscale.com/a/abc",
                    "https://login.tailscale.com.evil.example/a/abc",
                    "https://login.tailscale.com@evil.example/a/abc",
                    "https://login.tailscale.com:443/a/abc",
                    "https://login.tailscale.com/a/abc?next=evil",
                    "https://login.tailscale.com/a/abc#fragment",
                    "https://login.tailscale.com/a/%2e%2e",
                    "https://login.tailscale.com/a/abc\n",
                    "https://login.tailscale.com/a/" + "a" * 129):
            raw = json.dumps({"BackendState": "NeedsLogin", "AuthURL": url})
            self.assertEqual(project_status(raw, include_login_url=True),
                             {"state": "needs_login"})

    def test_malformed_status_fails_closed(self):
        for raw in (None, "", b"\xff", "{}", "[]", '{"BackendState":[]}',
                    '{"BackendState":null}', "x" * (1024 * 1024 + 1)):
            self.assertEqual(project_status(raw), {"state": "unavailable"})


if __name__ == "__main__":
    unittest.main()
