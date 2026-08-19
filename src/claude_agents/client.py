from __future__ import annotations

from anthropic import Anthropic

from claude_agents.config import Config


def get_client(config: Config | None = None) -> Anthropic:
    """
    Create and return an Anthropic client.

    The API key is loaded from the environment variable ANTHROPIC_API_KEY.
    :return: Anthropic client
    """
    config = config or Config.from_env()
    return Anthropic(api_key=config.api_key)

