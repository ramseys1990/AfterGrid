import socket
from urllib.error import URLError

import pytest
from worker import core_release_approval as approval


@pytest.mark.parametrize("asset", [True, False])
def test_temporary_dns_restarts_at_origin(monkeypatch, asset):
    url = approval.API + "/test"
    calls = []
    delays = []
    def opener(proxy, handler):
        class Client:
            def open(self, request, timeout):
                calls.append((request.full_url, handler))
                if len(calls) == 1:
                    error = socket.gaierror(socket.EAI_AGAIN, "temporary")
                    if asset:
                        handler.used = True
                        raise URLError(error)
                    raise error
                return "ok"
        return Client()
    monkeypatch.setattr(approval, "build_opener", opener)
    monkeypatch.setattr(approval.time, "sleep", delays.append)
    factory = (lambda: approval.AssetRedirect(url)) if asset else approval.NoRedirect
    assert approval.open_release(url, "*/*", factory, 5, approval.time.monotonic()+10) == "ok"
    assert [c[0] for c in calls] == [url, url]
    assert calls[0][1] is not calls[1][1]
    assert not getattr(calls[1][1], "used", False)
    assert delays == [0.25]


@pytest.mark.parametrize("error,count", [
    (URLError(socket.gaierror(socket.EAI_AGAIN, "temporary")), 2),
    (URLError(socket.gaierror(socket.EAI_NONAME, "unknown")), 1),
    (URLError("TLS failure"), 1),
    (TimeoutError(), 1),
    (ValueError("Unexpected release archive redirect"), 1),
])
def test_release_failure_bound(monkeypatch, error, count):
    calls = []
    class Client:
        def open(self, request, timeout):
            calls.append(request.full_url)
            raise error
    monkeypatch.setattr(approval, "build_opener", lambda *args: Client())
    monkeypatch.setattr(approval.time, "sleep", lambda _: None)
    with pytest.raises(type(error)):
        approval.fetch_json(approval.API, 100)
    assert len(calls) == count
    with pytest.raises(ValueError, match="timed out"):
        approval.open_release(approval.API, "*/*", approval.NoRedirect, 5, 0)
    assert len(calls) == count
