"""
Lesson 2: Tool use playground

Run with a prompt to see whether Claude decides to call the Calculator tool:

    python examples/lesson_2_tool_use.py "what is 12 * (3 - 4)?"
    python examples/lesson_2_tool_use.py "what's the capital of France?"
"""
import sys

from claude_agents.agents.base import Agent
from claude_agents.client import get_client
from claude_agents.config import Config
from claude_agents.tools.calculator import CalculatorTool
from claude_agents.tools.registry import ToolRegistry


def main():
    if len(sys.argv) < 2:
        print("Usage: python examples/lesson_2_tool_use.py '<prompt>'")
        sys.exit(1)

    prompt = " ".join(sys.argv[1:])

    config = Config.from_env()
    client = get_client(config)
    tools = ToolRegistry([CalculatorTool()])
    agent = Agent(client, config, tools=tools)

    answer = agent.think(prompt)

    print("=" * 60)
    print(f"Prompt: {prompt}")
    print("-" * 60)
    for message in agent.messages:
        role = message["role"]
        content = message["content"]
        if isinstance(content, str):
            print(f"[{role}] {content}")
        else:
            for block in content:
                block_type = getattr(block, "type", None) or block.get("type")
                if block_type == "tool_use":
                    name = getattr(block, "name", None) or block.get("name")
                    tool_input = getattr(block, "input", None) or block.get("input")
                    print(f"[{role}] -> TOOL CALL: {name}({tool_input})")
                elif block_type == "tool_result":
                    tr_content = block.get("content") if isinstance(block, dict) else block.content
                    print(f"[{role}] -> TOOL RESULT: {tr_content}")
                elif block_type == "text":
                    text = getattr(block, "text", None) or block.get("text")
                    print(f"[{role}] {text}")
    print("-" * 60)
    print(f"Final answer: {answer}")
    print("=" * 60)


if __name__ == "__main__":
    main()
