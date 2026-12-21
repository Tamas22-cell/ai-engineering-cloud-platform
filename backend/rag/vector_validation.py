"""Numeric validation shared by persistence and embedding providers."""
import math

PGVECTOR_DIMENSIONS = 1536
# pgvector stores single precision. Reject values that cannot be represented.
FLOAT32_MAX = 3.4028234663852886e38
FLOAT32_MIN_SUBNORMAL = 1.401298464324817e-45


def validate_vector(vector, dimensions=None):
    if not isinstance(vector, list) or not vector or (dimensions is not None and len(vector) != dimensions):
        raise ValueError("Invalid embedding dimensions")
    if len(vector) > PGVECTOR_DIMENSIONS:
        raise ValueError("Invalid embedding dimensions")
    if any(type(value) not in (int, float) for value in vector):
        raise ValueError("Invalid embedding numeric values")
    try:
        numeric = [float(value) for value in vector]
    except (ValueError, OverflowError):
        raise ValueError("Invalid embedding numeric values") from None
    if any(not math.isfinite(value) or abs(value) > FLOAT32_MAX for value in numeric):
        raise ValueError("Invalid embedding numeric values")
    if not any(abs(value) >= FLOAT32_MIN_SUBNORMAL for value in numeric):
        raise ValueError("Embedding cannot be zero")
    return numeric
