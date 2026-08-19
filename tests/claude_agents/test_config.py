import pytest

from claude_agents.config import Config
from claude_agents.exceptions import ConfigurationError

_ENV_VARS = (
    "ANTHROPIC_API_KEY",
    "ANTHROPIC_MODEL",
    "ANTHROPIC_MAX_TOKENS",
    "ANTHROPIC_EFFORT",
    "ANTHROPIC_ADAPTIVE_THINKING",
    "ANTHROPIC_MAX_AGENT_ITERATIONS",
)


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in _ENV_VARS:
        monkeypatch.delenv(name, raising=False)


def test_valid_config_constructs() -> None:
    config = Config(api_key="key")
    assert config.api_key == "key"
    assert config.model == "claude-sonnet-5"


def test_missing_api_key_raises() -> None:
    with pytest.raises(ConfigurationError):
        Config(api_key="")


@pytest.mark.parametrize("effort", ["low", "medium", "high", "max"])
def test_valid_effort_levels_accepted(effort: str) -> None:
    config = Config(api_key="key", effort=effort)
    assert config.effort == effort


def test_invalid_effort_raises() -> None:
    with pytest.raises(ConfigurationError):
        Config(api_key="key", effort="bogus")


def test_non_positive_max_agent_iterations_raises() -> None:
    with pytest.raises(ConfigurationError):
        Config(api_key="key", max_agent_iterations=0)


def test_from_env_reads_every_variable(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "env-key")
    monkeypatch.setenv("ANTHROPIC_MODEL", "claude-haiku-4-5")
    monkeypatch.setenv("ANTHROPIC_MAX_TOKENS", "2048")
    monkeypatch.setenv("ANTHROPIC_EFFORT", "high")
    monkeypatch.setenv("ANTHROPIC_ADAPTIVE_THINKING", "false")
    monkeypatch.setenv("ANTHROPIC_MAX_AGENT_ITERATIONS", "3")

    config = Config.from_env()

    assert config.api_key == "env-key"
    assert config.model == "claude-haiku-4-5"
    assert config.max_tokens == 2048
    assert config.effort == "high"
    assert config.adaptive_thinking is False
    assert config.max_agent_iterations == 3


def test_from_env_falls_back_to_dataclass_defaults_when_unset(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "env-key")

    config = Config.from_env()

    assert config.model == Config.model
    assert config.max_tokens == Config.max_tokens
    assert config.effort == Config.effort
    assert config.adaptive_thinking == Config.adaptive_thinking
    assert config.max_agent_iterations == 10


@pytest.mark.parametrize("value", ["true", "True", "TRUE"])
def test_from_env_parses_adaptive_thinking_true(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "env-key")
    monkeypatch.setenv("ANTHROPIC_ADAPTIVE_THINKING", value)

    assert Config.from_env().adaptive_thinking is True


@pytest.mark.parametrize("value", ["false", "False", "no", ""])
def test_from_env_parses_adaptive_thinking_false(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("ANTHROPIC_API_KEY", "env-key")
    monkeypatch.setenv("ANTHROPIC_ADAPTIVE_THINKING", value)

    assert Config.from_env().adaptive_thinking is False
