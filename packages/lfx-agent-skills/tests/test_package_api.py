from lfx_agent_skills import __version__, clear_cache
from lfx_agent_skills.cache import GLOBAL_CACHE


def test_clear_cache_public_api():
    key = ("api.github.com", "org", "repo", "a" * 40, "path", "fp-test")
    GLOBAL_CACHE.put(key, b"payload", etag=None)
    assert clear_cache("fp-test") == 1
    assert GLOBAL_CACHE.get(key, ttl_seconds=60, allow_expired=True) is None
    assert __version__ == "0.1.0"
    assert isinstance(clear_cache(None), int)
