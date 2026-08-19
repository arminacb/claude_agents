import pytest

from claude_agents.config import Config


@pytest.fixture
def config() -> Config:
    return Config(api_key="api_key", max_agent_iterations=5)
