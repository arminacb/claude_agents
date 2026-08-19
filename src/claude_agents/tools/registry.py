""" Registry that tracks available tools and dispatches calls to them"""

from __future__ import annotations

from typing import Any

from claude_agents.exceptions import ToolExecutionError, ToolNotFoundError
from claude_agents.tools.base import Tool

class ToolRegistry:
    """ Registry that tracks available tools and dispatches calls to them"""

    def __init__(self, tools: list[Tool] | None = None) -> None:
        self._tools: dict[str, Tool] = {}
        for tool in tools or []:
            self.register(tool)

    def register(self, tool: Tool) -> None:
        """ Adds a tool to the registry """
        self._tools[tool.name] = tool

    def to_api_schemas(self) -> list[dict[str, Any]]:
        """ Return the 'tools' parameter payload for a Messages API call """
        return [tool.to_api_schema() for tool in self._tools.values()]

    def execute(self, name:str, tool_input: dict[str, Any]) -> str:
        """ Run the named tool with the given input and return its result as string

        :raises ToolNotFoundError: if no tool with the given name was found
                ToolExecutionError: if the tool raises during execution. Wrapped so the agent loop
                can decide to surface as a tool result error rather than crashing
        """
        tool = self._tools.get(name)
        if tool is None:
            raise ToolNotFoundError(f"No tool registered under name {name}")

        try:
            return tool.run(**tool_input)
        except Exception as e:
            raise ToolExecutionError(name, e) from e
