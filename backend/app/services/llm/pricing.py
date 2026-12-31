"""What an LLM call cost, from its token counts and our price table (D-029).

Prices are USD per 1M tokens. Cached input tokens (a repeated prompt prefix the provider
served from its cache) are part of the input count but billed at the cheaper cached rate.
"""

from decimal import Decimal

from pydantic_ai.usage import RunUsage

from app.core.config import ModelPrice

PER_TOKEN = Decimal(1_000_000)


def _rate(usd_per_million: float) -> Decimal:
    # str() keeps 0.05 as exactly 0.05 (Decimal(0.05) would carry float rounding noise).
    return Decimal(str(usd_per_million)) / PER_TOKEN


def call_cost_usd(usage: RunUsage, price: ModelPrice) -> Decimal:
    cached = min(usage.cache_read_tokens, usage.input_tokens)
    fresh_input = usage.input_tokens - cached
    return (
        fresh_input * _rate(price.input)
        + cached * _rate(price.cached_input)
        + usage.output_tokens * _rate(price.output)
    )
