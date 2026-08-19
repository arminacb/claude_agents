"""
Lesson 1: Your First API Call

Key Insight: Claude is just an HTTP call. Everything agents do, builds on this.
"""
from anthropic.types import MessageParam

from claude_agents.client import get_client
from claude_agents.config import Config


def main():
    """ First API Call to Claude """

    config = Config.from_env()
    client = get_client(config)

    response = client.messages.create(
        model=config.model,
        max_tokens=1024,
        messages=[
            MessageParam(content="Say 'Hello from Claude!' and very briefly explain what you just did",
                         role="user")
        ]
    )
    print(f"response: {response}")
    print(f"response.content: {response.content}")
    response_text = response.content[0].text

    print("=" * 60)
    print("The response, human: ")
    print("=" * 60)
    print(response_text)
    print(f"Tokens used: {response.usage.input_tokens} input, {response.usage.output_tokens} output")
    print(f"stop_reason: {response.stop_reason}")
    print("=" * 60)


if __name__ == "__main__":
    main()
