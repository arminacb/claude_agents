""" Per-stage cost accounting for a pipeline run.

The pipeline talks to the model through three seams - ``parse``, ``plan``, ``judge`` -
each an ``ask: str -> str`` callable. :class:`MeteredAsk` wraps one of those, and after
every call records what that call actually cost (real token counts from the API
response, not an estimate) against a stage label in a shared :class:`CostMeter`.

:meth:`CostMeter.render` produces the table that goes in ``report.md`` and stdout.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Protocol

from claude_agents.usage import Usage, cost_usd


class UsageReportingAsk(Protocol):
    """An ``ask`` callable that also exposes the usage of its most recent call."""

    usage: Usage

    def __call__(self, prompt: str) -> str: ...


@dataclass
class CostMeter:
    """Collects per-stage :class:`Usage` for one run and totals it in dollars."""

    model: str
    by_stage: dict[str, Usage] = field(default_factory=dict)

    def record(self, stage: str, usage: Usage) -> None:
        self.by_stage[stage] = self.by_stage.get(stage, Usage()) + usage

    @property
    def total(self) -> Usage:
        return sum(self.by_stage.values(), Usage())

    @property
    def total_usd(self) -> float:
        return cost_usd(self.model, self.total)

    def render(self) -> str:
        """A Markdown table: one row per stage, plus a total, plus the run cost."""
        rows = [
            "| stage | calls | in tok | out tok | cost |",
            "| --- | --- | --- | --- | --- |",
        ]
        for stage, u in self.by_stage.items():
            rows.append(
                f"| {stage} | {u.calls} | {u.input_tokens} | {u.output_tokens} "
                f"| ${cost_usd(self.model, u):.4f} |"
            )
        t = self.total
        rows.append(
            f"| **total** | {t.calls} | {t.input_tokens} | {t.output_tokens} "
            f"| **${self.total_usd:.4f}** |"
        )
        return "\n".join(rows)


class MeteredAsk:
    """Wraps an ``ask`` that reports ``.usage``, recording each call under ``stage``."""

    def __init__(self, inner: UsageReportingAsk, stage: str, meter: CostMeter) -> None:
        self._inner = inner
        self._stage = stage
        self._meter = meter

    def __call__(self, prompt: str) -> str:
        reply = self._inner(prompt)
        self._meter.record(self._stage, self._inner.usage)
        return reply
