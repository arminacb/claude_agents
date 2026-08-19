""" Base class for tools an Agent can call """

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

class Tool(ABC):
    """
    A single callable capability exposed to the model

    Subclasses must define 'name', 'description' and 'input_schema'
    as class level attributes, and implement 'run'.
    Keeping this abstract means every tool is self-documenting and self-contained
    """

    name: str
    description: str
    input_schema: dict[str, Any]

    @abstractmethod
    def run(self, **kwargs: Any) -> str:
        """
        Execute the tool and return a string result
        """
        raise NotImplementedError

    def to_api_schema(self) -> dict[str, Any]:
        """ Convert the tool schema into API schema """
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }