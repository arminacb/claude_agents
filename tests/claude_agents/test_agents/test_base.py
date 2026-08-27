from unittest.mock import MagicMock

import pytest

from claude_agents.agents.base import Agent
from claude_agents.config import Config
from claude_agents.exceptions import MaxIterationsExceededError
from claude_agents.tools.calculator import CalculatorTool
from claude_agents.tools.registry import ToolRegistry


def _text_block(text: str) -> MagicMock:
    block = MagicMock()
    block.type = "text"
    block.text = text
    return block


def _tool_use_block(name: str, tool_input: dict, block_id: str = "toolu_1") -> MagicMock:
    block = MagicMock()
    block.type = "tool_use"
    block.name = name
    block.input = tool_input
    block.id = block_id
    return block


def test_think_returns_final_text_on_end_turn(config: Config) -> None:
    fake_response = MagicMock()
    fake_response.stop_reason = "end_turn"
    fake_response.content = [_text_block("Hello!")]

    agent = Agent(client=MagicMock(), config=config)
    agent._call_api = MagicMock(return_value=fake_response)

    assert agent.think("hi") == "Hello!"


def test_think_raises_after_max_iterations_of_tool_use(config: Config) -> None:
    fake_response = MagicMock()
    fake_response.stop_reason = "tool_use"
    fake_response.content = [_tool_use_block("Calculator", {"expression": "1 + 1"})]

    tools = ToolRegistry([CalculatorTool()])
    agent = Agent(client=MagicMock(), config=config, tools=tools)
    agent._call_api = MagicMock(return_value=fake_response)

    with pytest.raises(MaxIterationsExceededError):
        agent.think("hi")


def test_think_runs_tool_then_returns_final_text_and_records_history(config: Config) -> None:
    tool_use_response = MagicMock()
    tool_use_response.stop_reason = "tool_use"
    tool_use_response.content = [_tool_use_block("Calculator", {"expression": "2 + 2"}, block_id="toolu_1")]

    final_response = MagicMock()
    final_response.stop_reason = "end_turn"
    final_response.content = [_text_block("The answer is 4.")]

    tools = ToolRegistry([CalculatorTool()])
    agent = Agent(client=MagicMock(), config=config, tools=tools)
    agent._call_api = MagicMock(side_effect=[tool_use_response, final_response])

    result = agent.think("what is 2 + 2?")

    assert result == "The answer is 4."
    assert [m["role"] for m in agent.messages] == ["user", "assistant", "user", "assistant"]
    assert agent.messages[0]["content"] == "what is 2 + 2?"
    assert agent.messages[1]["content"] == tool_use_response.content
    assert agent.messages[2]["content"][0]["content"] == "4"
    assert agent.messages[3]["content"] == final_response.content


def test_think_accumulates_token_usage_across_api_calls(config: Config) -> None:
    from types import SimpleNamespace

    tool_use_response = MagicMock()
    tool_use_response.stop_reason = "tool_use"
    tool_use_response.content = [_tool_use_block("Calculator", {"expression": "2 + 2"})]
    tool_use_response.usage = SimpleNamespace(input_tokens=100, output_tokens=30)

    final_response = MagicMock()
    final_response.stop_reason = "end_turn"
    final_response.content = [_text_block("4")]
    final_response.usage = SimpleNamespace(input_tokens=140, output_tokens=10)

    tools = ToolRegistry([CalculatorTool()])
    agent = Agent(client=MagicMock(), config=config, tools=tools)
    agent._call_api = MagicMock(side_effect=[tool_use_response, final_response])

    agent.think("what is 2 + 2?")

    assert agent.usage.input_tokens == 240
    assert agent.usage.output_tokens == 40
    assert agent.usage.calls == 2


def test_reset_clears_message_history(config: Config) -> None:
    agent = Agent(client=MagicMock(), config=config)
    agent._add_user_message("hi")

    agent._reset()

    assert agent.messages == []


def test_agent_defaults_to_empty_tool_registry_when_tools_omitted(config: Config) -> None:
    agent = Agent(client=MagicMock(), config=config)

    assert agent._tools.to_api_schemas() == []


class TestCallApi:
    def test_includes_only_required_kwargs_by_default(self, config: Config) -> None:
        client = MagicMock()
        agent = Agent(client=client, config=config)
        agent._add_user_message("hi")

        agent._call_api()

        client.messages.create.assert_called_once_with(
            model=config.model,
            max_tokens=config.max_tokens,
            messages=agent.messages,
            thinking={"type": "adaptive"},
        )

    def test_includes_system_prompt_and_tools_when_set(self, config: Config) -> None:
        client = MagicMock()
        tools = ToolRegistry([CalculatorTool()])
        agent = Agent(client=client, config=config, tools=tools, system_prompt="be terse")
        agent._add_user_message("hi")

        agent._call_api()

        _, kwargs = client.messages.create.call_args
        assert kwargs["system"] == "be terse"
        assert kwargs["tools"] == tools.to_api_schemas()

    def test_omits_thinking_when_adaptive_thinking_disabled(self) -> None:
        config = Config(api_key="api_key", adaptive_thinking=False)
        client = MagicMock()
        agent = Agent(client=client, config=config)
        agent._add_user_message("hi")

        agent._call_api()

        _, kwargs = client.messages.create.call_args
        assert "thinking" not in kwargs


class TestExecuteToolCalls:
    def test_successful_tool_call_returns_result_block(self, config: Config) -> None:
        tools = ToolRegistry([CalculatorTool()])
        agent = Agent(client=MagicMock(), config=config, tools=tools)
        response = MagicMock()
        response.content = [_tool_use_block("Calculator", {"expression": "2 + 2"}, block_id="toolu_42")]

        results = agent._execute_tool_calls(response)

        assert results == [{"type": "tool_result", "tool_use_id": "toolu_42", "content": "4"}]

    def test_failed_tool_call_marks_result_as_error(self, config: Config) -> None:
        agent = Agent(client=MagicMock(), config=config, tools=ToolRegistry())
        response = MagicMock()
        response.content = [_tool_use_block("Nonexistent", {}, block_id="toolu_99")]

        results = agent._execute_tool_calls(response)

        assert len(results) == 1
        assert results[0]["type"] == "tool_result"
        assert results[0]["tool_use_id"] == "toolu_99"
        assert results[0]["is_error"] is True
        assert "Nonexistent" in results[0]["content"]

    def test_skips_non_tool_use_blocks(self, config: Config) -> None:
        agent = Agent(client=MagicMock(), config=config)
        response = MagicMock()
        response.content = [_text_block("hello")]

        results = agent._execute_tool_calls(response)

        assert results == []
