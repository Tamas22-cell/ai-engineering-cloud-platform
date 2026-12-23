"""Shared checks for portable regression artifacts. Hashes prove integrity, not origin."""
import hashlib
import hmac
import json
import math
import re


def artifact_integrity(artifact, digest):
    if not isinstance(artifact, dict) or not isinstance(digest, str) or not re.fullmatch(r"[a-f0-9]{64}", digest):
        return False
    try:
        canonical = json.dumps(artifact, sort_keys=True, separators=(",", ":"), allow_nan=False)
        return hmac.compare_digest(hashlib.sha256(canonical.encode("utf-8")).hexdigest(), digest)
    except (TypeError, ValueError, OverflowError, UnicodeError, RecursionError):
        return False


def artifact_schema_supported(artifact):
    return (
        isinstance(artifact, dict)
        and type(artifact.get("schema_version")) is int
        and artifact["schema_version"] == 1
        and artifact.get("algorithm") == "numpy_gradient_descent"
        and artifact.get("features") == ["x"]
        and artifact.get("target") == "y"
    )


def model_parameters(artifact):
    if not artifact_schema_supported(artifact):
        raise ValueError("Unsupported model artifact")
    p = artifact.get("parameters")
    keys = ("weight", "bias", "input_mean", "input_std")
    if not isinstance(p, dict) or any(type(p.get(key)) not in (int, float) for key in keys):
        raise ValueError("Invalid model parameters")
    try:
        values = tuple(float(p[key]) for key in keys)
    except (ValueError, OverflowError):
        raise ValueError("Invalid model parameters") from None
    if not all(math.isfinite(value) for value in values) or values[3] <= 0:
        raise ValueError("Invalid model parameters")
    return values


def artifact_checks(run):
    params = run.hyperparameters if isinstance(run.hyperparameters, dict) else {}
    artifact, digest = params.get("model_artifact"), params.get("artifact_sha256")
    try:
        model_parameters(artifact)
        valid_parameters = True
    except ValueError:
        valid_parameters = False
    return {
        "completed": run.status == "completed",
        "artifact_present": isinstance(artifact, dict) and isinstance(digest, str),
        "supported_schema": artifact_schema_supported(artifact),
        "integrity_ok": artifact_integrity(artifact, digest),
        "parameters_valid": valid_parameters,
    }
