""" Per-stage cost metering: MeteredAsk records real usage, CostMeter totals it. """

from claude_agents.acceptance.cost import CostMeter, MeteredAsk
from claude_agents.usage import Usage, cost_usd


class FakeAsk:
    """An ask whose ``.usage`` reflects the call it just answered."""

    def __init__(self, per_call: dict[str, Usage]) -> None:
        self._per_call = per_call
        self.usage = Usage()

    def __call__(self, prompt: str) -> str:
        self.usage = self._per_call[prompt]
        return "ok"


def test_metered_ask_records_each_call_under_its_stage():
    inner = FakeAsk(
        {
            "p": Usage(input_tokens=200, output_tokens=100, calls=1),
            "j": Usage(input_tokens=50, output_tokens=20, calls=1),
        }
    )
    meter = CostMeter("claude-haiku-4-5")

    MeteredAsk(inner, "parse", meter)("p")
    MeteredAsk(inner, "judge", meter)("j")

    assert meter.by_stage["parse"].input_tokens == 200
    assert meter.by_stage["judge"].output_tokens == 20


def test_repeated_stage_calls_accumulate():
    inner = FakeAsk({"a": Usage(input_tokens=10, output_tokens=1, calls=1)})
    meter = CostMeter("claude-haiku-4-5")
    plan = MeteredAsk(inner, "plan", meter)

    plan("a")
    plan("a")

    assert meter.by_stage["plan"].calls == 2
    assert meter.by_stage["plan"].input_tokens == 20


def test_total_and_cost_match_the_sum_of_stages():
    meter = CostMeter("claude-sonnet-5")
    meter.record("parse", Usage(input_tokens=300, output_tokens=120, calls=1))
    meter.record("plan", Usage(input_tokens=900, output_tokens=400, calls=3))

    assert meter.total.input_tokens == 1200
    assert meter.total.output_tokens == 520
    assert meter.total.calls == 4
    assert meter.total_usd == cost_usd("claude-sonnet-5", meter.total)


def test_render_has_a_row_per_stage_and_a_total():
    meter = CostMeter("claude-haiku-4-5")
    meter.record("parse", Usage(input_tokens=300, output_tokens=120, calls=1))
    meter.record("judge", Usage(input_tokens=1000, output_tokens=200, calls=3))

    table = meter.render()

    assert "| parse |" in table
    assert "| judge |" in table
    assert "**total**" in table
