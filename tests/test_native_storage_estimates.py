import pytest
from core import map_downloads as maps, routing_downloads as routing


@pytest.mark.parametrize("module", [maps, routing])
def test_storage_reserve_and_limits(module):
    size = 100 * 1024**2
    estimate = module.storage_estimate(size, None)
    needed = estimate["required_free_bytes"]
    assert estimate["archive_bytes"] == size
    assert needed == estimate["peak_additional_bytes"] + module.RESERVE
    assert not estimate["fits"]
    assert not module.storage_estimate(size, needed - 1)["fits"]
    assert module.storage_estimate(size, needed)["fits"]
    assert not module.storage_estimate(module.LIMIT + 1, 10 * module.LIMIT)["within_limit"]
    assert not module.storage_estimate(0, 10 * module.LIMIT)["fits"]
    assert estimate["backup_additional_bytes"] is None


def test_map_headroom_and_routing_unknown_graph_capacity():
    size = 1024**2
    m = maps.storage_estimate(size, 10**10)
    r = routing.storage_estimate(size, 10**10)
    assert m["approximate"] and m["peak_additional_bytes"] > size
    assert not r["approximate"] and r["peak_additional_bytes"] == size
    assert r["graph_disk_bytes"] is None and r["graph_ram_bytes"] is None
    assert routing.storage_estimate(routing.LIMIT, routing.LIMIT + routing.RESERVE)["fits"]


def test_routing_graph_minimum_matches_native_strict_kib_guard():
    size=1024**2+17
    expected=(3*size//1024+512*1024+1)*1024
    e=routing.storage_estimate(size,size+expected-1)
    assert e["graph_min_free_after_download_bytes"]==expected
    assert e["graph_min_free_now_bytes"]==size+expected
    assert e["fits"] and not e["graph_min_fits"]
    assert routing.storage_estimate(size,size+expected)["graph_min_fits"]
    assert e["graph_disk_bytes"] is None and e["graph_ram_bytes"] is None
