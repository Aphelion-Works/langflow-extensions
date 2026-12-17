import pytest

from lfx_agent_skills.cache import clear_cache


@pytest.fixture(autouse=True)
def _clear_skill_cache():
    clear_cache()
    yield
    clear_cache()
