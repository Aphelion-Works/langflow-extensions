from lfx_agent_skills.cache import ContentCache


def test_cache_isolates_credentials_and_commits():
    cache = ContentCache(max_entries=4, max_bytes=1024)
    private_key = (
        "api.github.com",
        "org",
        "repo",
        "a" * 40,
        "skills/a/SKILL.md",
        "private-fp",
    )
    public_key = (
        "api.github.com",
        "org",
        "repo",
        "a" * 40,
        "skills/a/SKILL.md",
        "public",
    )
    other_commit = (
        "api.github.com",
        "org",
        "repo",
        "b" * 40,
        "skills/a/SKILL.md",
        "private-fp",
    )
    cache.put(private_key, b"private", etag=None)
    cache.put(other_commit, b"other-commit", etag=None)
    assert cache.get(public_key, ttl_seconds=60, allow_expired=False) is None
    assert (
        cache.get(private_key, ttl_seconds=60, allow_expired=False).payload
        == b"private"
    )
    assert cache.clear("private-fp") == 2
    assert cache.get(private_key, ttl_seconds=60, allow_expired=True) is None


def test_expired_entry_is_hidden_until_stale_access_is_requested():
    cache = ContentCache()
    key = ("pin",)
    cache.put_pin(key, "abc")
    entry = cache._pins[key]
    entry.stored_at -= 10_000
    assert cache.get_pin(key, ttl_seconds=30, allow_expired=False) is None
    stale = cache.get_pin(key, ttl_seconds=30, allow_expired=True)
    assert stale is not None
    assert stale.stale is True
    assert stale.payload == "abc"
