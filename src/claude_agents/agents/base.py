"""
Base agent class - foundation for all agents
"""

from __future__ import annotations

import anthropic
from anthropic import Anthropic
from anthropic.types import (
    ContentBlock,
    Message,
    MessageParam,
    ToolResultBlockParam,
)

from claude_agents.config import Config
from claude_agents.exceptions import (
    MaxIterationsExceededError,
    ToolExecutionError,
    ToolNotFoundError,
)
from claude_agents.tools.registry import ToolRegistry
from claude_agents.usage import Usage, usage_of


class Agent:
    """
    Base agent class
    All agents should inherit from this class
    Handles message management, API calls, and basic agent logic
    """

    def __init__(
            self,
            client: Anthropic,
            config: Config,
            tools: ToolRegistry | None = None,
            system_prompt: str | None = None,
    ) -> None:
        self._client = client
        self._config = config
        self._tools = tools or ToolRegistry()
        self._system_prompt = system_prompt
        self.messages: list[MessageParam] = []
        # Cumulative token usage across every API call this agent makes (one call for a
        # plain answer, more once tools loop). Callers read it to attribute cost.
        self.usage = Usage()

    def _call_api(self) -> Message:
        """
        Send the current message history to the Anthropic API and return the response.
        """
        kwargs = dict(
            model=self._config.model,
            max_tokens=self._config.max_tokens,
            messages=self.messages
        )
        if self._system_prompt:
            kwargs["system"] = self._system_prompt
        if self._tools.to_api_schemas():
            kwargs["tools"] = self._tools.to_api_schemas()
        if self._config.adaptive_thinking:
            kwargs["thinking"] = {"type": "adaptive"}
            # kwargs["output_config"] = {"effort": self._config.effort}
        return self._client.messages.create(**kwargs)

    def think(self, user_input: str) -> str:
        """
        Send a user message and run the agent loop until a final text answer is produced

        The loop terminates on stop_reason = "end_turn" (the model is done)
        and is bounded by max_agent_iterations so a misbehaving tool can't
        cause an unbounded number of API calls
        """
        self._add_user_message(user_input)
        for iteration in range(self._config.max_agent_iterations):
            response = self._call_api()
            self.usage += usage_of(response)
            self._add_assistant_message(response.content)

            if response.stop_reason != "tool_use":
                return self._extract_text(response)

            tool_results = self._execute_tool_calls(response)
            self._add_user_message(tool_results)
        raise MaxIterationsExceededError(
            f"Agent did not reach end_turn within "
            f"{self._config.max_agent_iterations} iterations."
        )

    def _reset(self) -> None:
        """Clear agent message history"""
        self.messages = []

    def _add_user_message(self, content: str | list[ToolResultBlockParam]) -> None:
        """Add a user message to the message list"""
        message = MessageParam(content=content, role="user")
        self.messages.append(message)

    def _add_assistant_message(self, content: str | list[ContentBlock]) -> None:
        """Add an assistant message to the message list"""
        message = MessageParam(content=content, role="assistant")
        self.messages.append(message)

    def _extract_text(self, response: anthropic.types.Message) -> str:
        return "".join(block.text for block in response.content if block.type == "text")

    def _execute_tool_calls(self, response: anthropic.types.Message) -> list[ToolResultBlockParam]:
        """ Run every tool_use block in the response and build the
            corresponding tool_results content blocks to send back

            A failed tool doesn't crash the loop. Instead, it gets
            reported back to the model as a tool_result, letting the
            model decide how to recover. (retry, ask the user, try a different approach)
        """
        results: list[ToolResultBlockParam] = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            try:
                output = self._tools.execute(block.name, block.input)
                results.append(
                    ToolResultBlockParam(
                        type="tool_result",
                        tool_use_id=block.id,
                        content=output,
                    )
                )
            except (ToolExecutionError, ToolNotFoundError) as exc:
                results.append(
                    ToolResultBlockParam(
                        type="tool_result",
                        tool_use_id=block.id,
                        content=str(exc),
                        is_error=True,
                    )
                )
        return results
