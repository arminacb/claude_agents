"""Claude Agents - Learning to build AI agents with the Anthropic API."""

__version__ = "0.1.0"
__author__ = "A"

from claude_agents.agents.base import Agent
from claude_agents.client import get_client
from claude_agents.config import Config

__all__ = ["Agent", "get_client", "Config"]
