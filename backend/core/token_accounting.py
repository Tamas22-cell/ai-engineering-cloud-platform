"""Validate measured completion usage without guessing prices or provider identity."""
import os
from decimal import Decimal, DecimalException

MAX_TOKEN_COUNT = 2147483647  # PostgreSQL INTEGER
MAX_COST = Decimal("99999999.9999999999")  # NUMERIC(18,10)
PROVIDERS = {"openai", "ollama", "huggingface"}


def valid_count(value):
    return type(value) is int and 0 <= value <= MAX_TOKEN_COUNT


def measured_counts(input_tokens, output_tokens):
    if not valid_count(input_tokens) or not valid_count(output_tokens):
        return 0, 0, False
    return input_tokens, output_tokens, True


def configured_openai_rates():
    try:
        rates = tuple(Decimal(os.getenv(key, "")) for key in
                      ("OPENAI_INPUT_USD_PER_1M", "OPENAI_OUTPUT_USD_PER_1M"))
        if any(not rate.is_finite() or rate < 0 for rate in rates):
            return None
        return rates
    except (DecimalException, ValueError):
        return None


def valid_cost(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        amount = Decimal(str(value))
        if not amount.is_finite() or not 0 <= amount <= MAX_COST:
            return None
        return amount
    except (DecimalException, ValueError, TypeError):
        return None


def estimate_openai_cost(input_tokens, output_tokens):
    rates = configured_openai_rates()
    if rates is None or not valid_count(input_tokens) or not valid_count(output_tokens):
        return None
    try:
        amount = valid_cost((input_tokens * rates[0] + output_tokens * rates[1]) / Decimal(1_000_000))
        return str(amount) if amount is not None else None
    except (DecimalException, ValueError, OverflowError):
        return None


def usage_for_storage(usage):
    if not isinstance(usage, dict) or usage.get("measured") is not True:
        return None
    provider, model = usage.get("provider"), usage.get("model")
    if not isinstance(provider, str) or provider not in PROVIDERS:
        return None
    if not isinstance(model, str) or not model.strip() or len(model) > 120 or "\x00" in model:
        return None
    inputs, outputs = usage.get("input_tokens"), usage.get("output_tokens")
    if not valid_count(inputs) or not valid_count(outputs):
        return None
    total = usage.get("total_tokens")
    if type(total) is not int or total != inputs + outputs or total <= 0:
        return None
    return {"provider": provider, "model": model, "input_tokens": inputs,
            "output_tokens": outputs, "cost": valid_cost(usage.get("estimated_cost_usd")) if provider == "openai" else None}
