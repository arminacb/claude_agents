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
import logging
import os
from dataclasses import replace
from pathlib import Path

from dotenv import load_dotenv

from claude_agents.acceptance.cost import CostMeter, MeteredAsk
from claude_agents.acceptance.human_review import AutoReviewer, ConsoleReviewer, ReviewPolicy
from claude_agents.acceptance.pipeline import Pipeline, print_summary, to_markdown
from claude_agents.acceptance.requirements_source import FileRequirementsSource
from claude_agents.agents.base import Agent
from claude_agents.client import get_client
from claude_agents.config import Config
from claude_agents.usage import Usage

load_dotenv()

_HERE = Path(__file__).parent
_REQUIREMENTS = _HERE / "acceptance_demo" / "requirements.md"
_BASE_URL = "https://the-internet.herokuapp.com/login"

# The three pipeline calls (parse / plan / judge) are structured-output tasks, not hard
# reasoning, so they run on a small model. The demo prints what the run actually cost
# (real token counts from the API) - see the "Cost" section of
# src/claude_agents/acceptance/README.md. Override with ACCEPTANCE_MODEL in .env.
_PIPELINE_MODEL = os.environ.get("ACCEPTANCE_MODEL", "claude-haiku-4-5")


class AgentAsk:
    """The real 'ask': a fresh, historyless Agent call per prompt.

    Exposes ``.usage`` for the most recent call so a MeteredAsk can price it.
    """

    def __init__(self, client, config: Config) -> None:
        self._client = client
        self._config = config
        self.usage = Usage()

    def __call__(self, prompt: str) -> str:
        agent = Agent(self._client, self._config)
        reply = agent.think(prompt)
        self.usage = agent.usage
        return reply


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--review", choices=[p.value for p in ReviewPolicy], default="when_unsure")
    ap.add_argument("--out", type=Path, default=_HERE.parent / "report.md")
    args = ap.parse_args()

    # Each pipeline stage logs an INFO line before it starts (fetch/parse/plan/execute/
    # verify/review). Set LOG_LEVEL=DEBUG in .env for per-HTTP-request detail.
    logging.basicConfig(
        level=os.environ.get("LOG_LEVEL", "INFO").upper(),
        format="%(levelname)-7s %(name)s: %(message)s",
    )

    policy = ReviewPolicy(args.review)
    reviewer = AutoReviewer() if policy is ReviewPolicy.NONE else ConsoleReviewer()

    config = Config.from_env()
    client = get_client(config)

    # Small model, thinking off - these calls just emit JSON.
    pipeline_config = replace(config, model=_PIPELINE_MODEL, adaptive_thinking=False)

    ask = AgentAsk(client, pipeline_config)
    meter = CostMeter(pipeline_config.model)
    pipeline = Pipeline(
        ask,
        _BASE_URL,
        parse_ask=MeteredAsk(ask, "parse", meter),
        plan_ask=MeteredAsk(ask, "plan", meter),
        judge_ask=MeteredAsk(ask, "judge", meter),
        reviewer=reviewer,
        policy=policy,
    )

    report = pipeline.run(FileRequirementsSource(_REQUIREMENTS))

    print_summary(report)
    cost_table = meter.render()
    print(f"\nCOST - {pipeline_config.model} (list price, this run)\n{cost_table}")

    md = to_markdown(report) + f"\n## Cost - {pipeline_config.model}\n\n{cost_table}\n"
    args.out.write_text(md, encoding="utf-8")
    print(f"\nwrote {args.out}")


if __name__ == "__main__":
    main()
