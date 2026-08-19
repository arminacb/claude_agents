""" Custom Exception Class """


class ClaudeAgentsError(Exception):
    """ Base Exception Class for all package-specific exceptions """


class ConfigurationError(ClaudeAgentsError):
    """ Raised when a configuration is missing or invalid """


class ToolNotFoundError(ClaudeAgentsError):
    """ Raised when a tool is requested but not found in the registry """


class ToolExecutionError(ClaudeAgentsError):
    """ Raised when a registered tool raises an exception during execution
        Wraps the original exception so the agent loop can decide weather
        to report the failure back to the model as a tool result rather
        than crashing the whole conversation.
        """
    def __init__(self, tool_name:str, original_error: Exception) -> None:
        self.tool_name = tool_name
        self.original_error = original_error
        super().__init__(f"Tool '{tool_name}' failed: {self.original_error}")

class MaxIterationsExceededError(ClaudeAgentsError):
    """
    Raised when the agent loop exceeds its configured maximum number of iterations

    This is a safety value. Without it a tool that keeps triggering another tool call could
    loop indefinitely and burn API budget
    """