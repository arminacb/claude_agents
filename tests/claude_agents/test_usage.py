""" Token accounting and list-price cost math. """

from types import SimpleNamespace

import pytest

from claude_agents.usage import Usage, cost_usd, usage_of


def test_usage_adds_fieldwise_and_sum_starts_from_empty():
    a = Usage(input_tokens=10, output_tokens=5, calls=1)
    b = Usage(input_tokens=3, output_tokens=7, calls=1)

    total = sum([a, b], Usage())

    assert (total.input_tokens, total.output_tokens, total.calls) == (13, 12, 2)


def test_usage_of_reads_response_usage():
    response = SimpleNamespace(
        usage=SimpleNamespace(input_tokens=100, output_tokens=40)
    )

    u = usage_of(response)

    assert u.input_tokens == 100
    assert u.output_tokens == 40
    assert u.calls == 1


def test_usage_of_tolerates_missing_or_non_int_fields():
    # a bare object with no .usage, and a mock-like object whose fields aren't ints
    assert usage_of(object()) == Usage(calls=1)

    mocklike = SimpleNamespace(usage=SimpleNamespace(input_tokens="lots"))
    assert usage_of(mocklike).input_tokens == 0


def test_cost_usd_uses_list_prices():
    # claude-haiku-4-5: $1 / $5 per 1M in / out
    usage = Usage(input_tokens=1_000_000, output_tokens=1_000_000)

    assert cost_usd("claude-haiku-4-5", usage) == pytest.approx(6.0)


def test_cost_usd_unknown_model_is_a_clear_error():
    with pytest.raises(KeyError, match="no price on record"):
        cost_usd("gpt-4", Usage(input_tokens=10))
