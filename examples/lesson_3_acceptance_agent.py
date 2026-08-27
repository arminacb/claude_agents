"""
Lesson 3: an agentic acceptance-test pipeline.

    fetch requirements -> parse into test cases -> plan browser steps ->
    execute against the site -> verify (assertions + LLM judge) ->
    human review (only when the machine is unsure) -> report

Reads examples/acceptance_demo/requirements.md, tests the login at
the-internet.herokuapp.com over plain HTTP, prints a summary, writes report.md.

    python examples/lesson_3_acceptance_agent.py                 # review only when unsure
    python examples/lesson_3_acceptance_agent.py --review none   # never stop for input
"""

from __future__ import annotations

import argparse
from pathlib import Path

from dotenv import load_dotenv

from claude_agents.acceptance.human_review import AutoReviewer, ConsoleReviewer, ReviewPolicy
from claude_agents.acceptance.pipeline import Pipeline, print_summary, to_markdown
from claude_agents.acceptance.requirements_source import FileRequirementsSource
from claude_agents.agents.base import Agent
from claude_agents.client import get_client
from claude_agents.config import Config

load_dotenv()

_HERE = Path(__file__).parent
_REQUIREMENTS = _HERE / "acceptance_demo" / "requirements.md"
_BASE_URL = "https://the-internet.herokuapp.com/login"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--review", choices=[p.value for p in ReviewPolicy], default="when_unsure")
    ap.add_argument("--out", type=Path, default=_HERE.parent / "report.md")
    args = ap.parse_args()

    policy = ReviewPolicy(args.review)
    reviewer = AutoReviewer() if policy is ReviewPolicy.NONE else ConsoleReviewer()

    config = Config.from_env()
    client = get_client(config)

    # This is the real "ask": a fresh, historyless Agent call per prompt.
    def ask(prompt: str) -> str:
        return Agent(client, config).think(prompt)

    pipeline = Pipeline(ask, _BASE_URL, reviewer=reviewer, policy=policy)

    report = pipeline.run(FileRequirementsSource(_REQUIREMENTS))

    print_summary(report)
    args.out.write_text(to_markdown(report), encoding="utf-8")
    print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
