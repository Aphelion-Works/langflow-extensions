from lfx_agent_skills.cache import ContentCache


def test_cache_touch_and_eviction():
    cache = ContentCache(max_entries=1, max_bytes=10)
    first = ("host", "a")
    second = ("host", "b")
    cache.put(first, b"12345", etag="etag-1")
    cache.touch(first, etag="etag-2")
    cache.put(second, b"678", etag=None)
    assert cache.get(first, ttl_seconds=60, allow_expired=True) is None
    hit = cache.get(second, ttl_seconds=60, allow_expired=False)
    assert hit is not None
    assert hit.payload == b"678"


def test_clear_cache_without_fingerprint_clears_all_pins():
    cache = ContentCache()
    cache.put_pin(("pin",), "commit-a")
    removed = cache.clear(None)
    assert removed >= 1
    assert cache.get_pin(("pin",), ttl_seconds=60, allow_expired=True) is None
