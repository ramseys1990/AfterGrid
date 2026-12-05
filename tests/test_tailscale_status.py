import json
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from worker.tailscale_status import (project_status, appliance_route, route_arguments,
                                     project_route_preferences, set_native_route)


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


class TailscaleRouteTest(unittest.TestCase):
    def test_only_matching_private_appliance_address(self):
        for address in ("192.168.2.5", "10.0.0.7", "172.20.1.4"):
            self.assertEqual(appliance_route(address, address), address + "/32")
        for address in ("0.0.0.0", "127.0.0.1", "8.8.8.8", "100.64.0.1",
                        "192.168.1.0/24", "192.168.1.2,10.0.0.0/8",
                        "::1", "", None, "192.168.1.2 --ssh"):
            with self.subTest(address=address), self.assertRaises(ValueError):
                appliance_route(address, address)
        with self.assertRaises(ValueError):
            appliance_route("192.168.1.2", "192.168.1.3")

    def test_fixed_native_flags(self):
        args = route_arguments("192.168.1.2", "192.168.1.2", enabled=True)
        self.assertEqual(args[:5], ("exec", "-T", "tailscale", "tailscale", "set"))
        self.assertIn("--advertise-routes=192.168.1.2/32", args)
        self.assertIn("--advertise-exit-node=false", args)
        self.assertIn("--accept-routes=false", args)
        self.assertIn("--accept-dns=false", args)
        self.assertIn("--ssh=false", args)
        self.assertIn("--exit-node=", args)
        self.assertIn("--advertise-routes=", route_arguments("", "", enabled=False))
        with self.assertRaises(ValueError):
            route_arguments("192.168.1.2", "192.168.1.2", enabled="yes")

    def test_project_only_expected_preferences(self):
        data = {"RouteAll": False, "CorpDNS": False, "RunSSH": False,
                "AdvertiseRoutes": [], "ExitNodeID": "", "ExitNodeIP": "",
                "Persist": {"PrivateNodeKey": "not-for-output"}}
        def project():
            return project_route_preferences(json.dumps(data), "192.168.1.2", "192.168.1.2")
        self.assertEqual(project(), "disabled")
        data["AdvertiseRoutes"] = None
        self.assertEqual(project(), "disabled")
        data["AdvertiseRoutes"] = ["192.168.1.2/32"]
        self.assertEqual(project(), "advertised")
        for routes in (["192.168.1.0/24"], ["0.0.0.0/0"], ["192.168.1.3/32"],
                       ["192.168.1.2/32", "::/0"], "192.168.1.2/32"):
            data["AdvertiseRoutes"] = routes
            self.assertEqual(project(), "unexpected")
        data["AdvertiseRoutes"] = []
        for flag in ("RouteAll", "CorpDNS", "RunSSH"):
            data[flag] = True
            self.assertEqual(project(), "unexpected")
            data[flag] = False
        data["ExitNodeID"] = "some-node"
        self.assertEqual(project(), "unexpected")
        self.assertEqual(project_route_preferences("[]", "", ""), "unavailable")


class NativeRouteMutationTest(unittest.TestCase):
    prefix = ["docker", "compose", "-p", "aftergrid-tailscale"]
    address = "192.168.25.7"

    @patch("worker.tailscale_status.subprocess.run")
    def test_enable_requires_enrollment_and_verified_readback(self, run):
        run.return_value = SimpleNamespace(stdout=b'{"BackendState":"NeedsLogin"}')
        with self.assertRaisesRegex(ValueError, "Sign in"):
            set_native_route(self.prefix, {}, self.address, self.address, enabled=True)
        self.assertEqual(run.call_count, 1)
        run.reset_mock()
        prefs = {"RouteAll": False, "CorpDNS": False, "RunSSH": False,
                 "AdvertiseRoutes": [self.address + "/32"], "ExitNodeID": "", "ExitNodeIP": ""}
        run.side_effect = [SimpleNamespace(stdout=b'{"BackendState":"Running"}'),
                           SimpleNamespace(stdout=b"private"),
                           SimpleNamespace(stdout=json.dumps(prefs).encode())]
        self.assertEqual(set_native_route(self.prefix, {}, self.address, self.address, enabled=True), "advertised")
        self.assertEqual(run.call_count, 3)
        self.assertIn("--advertise-routes="+self.address+"/32", run.call_args_list[1].args[0])
        self.assertTrue(all(call.kwargs.get("capture_output") for call in run.call_args_list))

    @patch("worker.tailscale_status.subprocess.run")
    def test_disable_refuses_unconfirmed_preferences(self, run):
        run.side_effect = [SimpleNamespace(stdout=b"private"), SimpleNamespace(stdout=b'{}')]
        with self.assertRaisesRegex(RuntimeError, "preferences not confirmed"):
            set_native_route(self.prefix, {}, "", "", enabled=False)
        self.assertIn("--advertise-routes=", run.call_args_list[0].args[0])


if __name__ == "__main__":
    unittest.main()
