""" Token-usage accounting and cost estimation.

Every Anthropic API response carries a ``usage`` object (input/output token counts,
plus cache counters). :class:`Usage` collects those across many calls and
:func:`cost_usd` turns a total into dollars using a small list-price table.

Prices are USD per million tokens, copied from the public model pricing table
(https://docs.claude.com/en/docs/about-claude/models) on 2026-08-27. They are
list prices - no volume or batch discount. Cached input is billed at the standard
0.1x (read) and 1.25x (write) multipliers on the model's input rate; this
pipeline does not use prompt caching, so those counters stay at zero here.
"""

from __future__ import annotations

from dataclasses import dataclass

_CACHE_READ_MULTIPLIER = 0.1
_CACHE_WRITE_MULTIPLIER = 1.25


@dataclass(frozen=True)
class ModelPrice:
    input_per_mtok: float
    output_per_mtok: float


# Only the models this repo actually runs. Add a row before pointing a lesson at another.
PRICES: dict[str, ModelPrice] = {
    "claude-opus-5": ModelPrice(5.0, 25.0),
    "claude-sonnet-5": ModelPrice(2.0, 10.0),
    "claude-haiku-4-5": ModelPrice(1.0, 5.0),
}


@dataclass
class Usage:
    """A running total of token usage. Add per-response usage into it with ``+``."""

    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_input_tokens: int = 0
    cache_creation_input_tokens: int = 0
    calls: int = 0

    def __add__(self, other: "Usage") -> "Usage":
        if not isinstance(other, Usage):
            return NotImplemented
        return Usage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            cache_read_input_tokens=self.cache_read_input_tokens + other.cache_read_input_tokens,
            cache_creation_input_tokens=(
                self.cache_creation_input_tokens + other.cache_creation_input_tokens
            ),
            calls=self.calls + other.calls,
        )

    __radd__ = __add__  # so sum([...]) works

    @property
    def total_tokens(self) -> int:
        return (
            self.input_tokens
            + self.output_tokens
            + self.cache_read_input_tokens
            + self.cache_creation_input_tokens
        )


def usage_of(response: object) -> Usage:
    """Pull a :class:`Usage` out of an API response, tolerating fakes/mocks.

    A field that isn't a real ``int`` (e.g. a ``MagicMock`` attribute in a unit
    test) is read as 0, so accumulating usage never crashes a caller that didn't
    bother to set it.
    """
    raw = getattr(response, "usage", None)

    def field(name: str) -> int:
        value = getattr(raw, name, 0)
        return value if isinstance(value, int) else 0

    return Usage(
        input_tokens=field("input_tokens"),
        output_tokens=field("output_tokens"),
        cache_read_input_tokens=field("cache_read_input_tokens"),
        cache_creation_input_tokens=field("cache_creation_input_tokens"),
        calls=1,
    )


def cost_usd(model: str, usage: Usage) -> float:
    """Dollar cost of ``usage`` on ``model``, using the list prices above."""
    try:
        price = PRICES[model]
    except KeyError:
        raise KeyError(
            f"no price on record for model {model!r}; add it to claude_agents.usage.PRICES "
            f"(known: {', '.join(sorted(PRICES))})"
        ) from None

    billable_input = (
        usage.input_tokens
        + usage.cache_read_input_tokens * _CACHE_READ_MULTIPLIER
        + usage.cache_creation_input_tokens * _CACHE_WRITE_MULTIPLIER
    )
    return (
        billable_input * price.input_per_mtok + usage.output_tokens * price.output_per_mtok
    ) / 1_000_000
