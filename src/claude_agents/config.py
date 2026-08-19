""" Config management """

from __future__ import annotations

import os
from dataclasses import dataclass
from claude_agents.exceptions import ConfigurationError

VALID_EFFORT_LEVELS = ("low", "medium", "high", "max")


@dataclass
class Config:
    """
    Immutable application configuration
    """
    api_key: str
    model: str = "claude-sonnet-5"
    max_tokens: int = 4096
    effort: str = "medium"
    adaptive_thinking: bool = True
    max_agent_iterations: int = 10

    def __post_init__(self) -> None:
        if not self.api_key:
            raise ConfigurationError("Environment variable ANTHROPIC_API_KEY not set")
        if self.effort not in VALID_EFFORT_LEVELS:
            raise ConfigurationError(f"effort must be one of {VALID_EFFORT_LEVELS}, got {self.effort!r}")
        if self.max_agent_iterations < 1:
            raise ConfigurationError(f"max_agent_iterations must be >= 1, got {self.max_agent_iterations}")

    @classmethod
    def from_env(cls) -> "Config":
        """
        Load configuration from environment variables
        """
        return cls(
            api_key=os.environ.get("ANTHROPIC_API_KEY", ""),
            model=os.environ.get("ANTHROPIC_MODEL", cls.model),
            max_tokens=int(os.environ.get("ANTHROPIC_MAX_TOKENS", cls.max_tokens)),
            effort=os.environ.get("ANTHROPIC_EFFORT", cls.effort),
            adaptive_thinking=os.environ.get(
                "ANTHROPIC_ADAPTIVE_THINKING", "true" if cls.adaptive_thinking else "false"
            ).lower() == "true",
            max_agent_iterations=int(os.environ.get("ANTHROPIC_MAX_AGENT_ITERATIONS", "10")),
        )



