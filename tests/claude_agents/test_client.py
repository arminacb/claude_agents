from unittest.mock import patch

from claude_agents.client import get_client
from claude_agents.config import Config


def test_get_client_uses_explicit_config_api_key() -> None:
    config = Config(api_key="explicit-key")

    client = get_client(config)

    assert client.api_key == "explicit-key"


def test_get_client_defaults_to_config_from_env() -> None:
    fallback_config = Config(api_key="env-key")
    with patch.object(Config, "from_env", return_value=fallback_config) as mock_from_env:
        client = get_client()

    mock_from_env.assert_called_once()
    assert client.api_key == "env-key"
