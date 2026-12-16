from routing_capacity_preflight import GIB, MIN_FREE, MIN_MEMORY, assess


def test_candidate_capacity():
    assert assess(MIN_MEMORY, [], MIN_FREE)['ready']
    assert not assess(MIN_MEMORY - 1, [], MIN_FREE)['ready']
    assert not assess(MIN_MEMORY, [], MIN_FREE - 1)['ready']


def test_shared_cgroup_headroom_is_conservative():
    result = assess(64 * GIB, [48 * GIB, 12 * GIB], 128 * GIB)
    assert result['effective_available_memory_bytes'] == 12 * GIB
    assert not result['ready']
