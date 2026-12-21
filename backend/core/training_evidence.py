"""Reproducible dataset and split identity for the bounded regression trainer."""
import hashlib
import json
import numpy as np


def _digest(value):
    return hashlib.sha256(json.dumps(value, separators=(",", ":"), allow_nan=False).encode("utf-8")).hexdigest()


def prepare_training_data(config):
    rng = np.random.default_rng(config.seed)
    if config.x_values is not None:
        x = np.asarray(config.x_values, dtype=np.float64)
        y = np.asarray(config.y_values, dtype=np.float64)
        source = "uploaded_csv"
    else:
        x = rng.normal(size=config.samples)
        y = 2.5 * x + 0.7 + rng.normal(scale=config.noise, size=config.samples)
        source = "synthetic"
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError("Non-finite training data")
    indices = rng.permutation(x.size)
    cutoff = int(x.size * 0.8)
    train, test = indices[:cutoff], indices[cutoff:]
    data_hash = _digest(list(zip(x.tolist(), y.tolist())))
    split_hash = _digest([train.tolist(), test.tolist()])
    version = "linear-v2-" + _digest([data_hash, split_hash])
    evidence = {
        "dataset_sha256": data_hash,
        "split_sha256": split_hash,
        "dataset_source": source,
        "sample_count": int(x.size),
        "train_samples": len(train),
        "test_samples": len(test),
        "numpy_version": np.__version__,
        "rng": type(rng.bit_generator).__name__,
        "seed": config.seed,
    }
    return x, y, train, test, version, evidence
