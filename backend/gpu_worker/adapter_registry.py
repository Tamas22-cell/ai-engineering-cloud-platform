"""Local adapter manifest registry for the standalone GPU worker.

This module does not publish adapters, alter database records, or deploy models.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path


def _digest(path: Path) -> str:
    hasher = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def register_adapter(adapter_dir: Path) -> dict:
    """Write a manifest of immutable adapter artifacts and training metadata.

    A manifest is created only after the training worker has saved adapter
    weights. Existing manifests are not overwritten.
    """
    adapter_dir = adapter_dir.resolve(strict=True)
    metadata_path = adapter_dir / "training_metadata.json"
    if not metadata_path.is_file():
        raise ValueError("Missing training_metadata.json")
    metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    if metadata.get("status") != "completed":
        raise ValueError("Only completed training can be registered")
    if not metadata.get("model_id") or not metadata.get("dataset_id"):
        raise ValueError("Missing model or dataset provenance")
    weights = sorted(
        p for p in adapter_dir.iterdir()
        if p.is_file() and (p.name.endswith(".safetensors") or p.name == "adapter_model.bin")
    )
    if not weights:
        raise ValueError("No adapter weight file found")
    config_path = adapter_dir / "adapter_config.json"
    if not config_path.is_file():
        raise ValueError("Missing adapter_config.json")
    artifacts = [config_path, metadata_path, *weights]
    manifest = {
        "schema_version": 1,
        "type": "peft_adapter",
        "model_id": metadata["model_id"],
        "dataset_id": metadata["dataset_id"],
        "method": metadata.get("method"),
        "files": [
            {"name": p.name, "size_bytes": p.stat().st_size, "sha256": _digest(p)}
            for p in artifacts
        ],
    }
    destination = adapter_dir / "adapter_manifest.json"
    # Exclusive creation prevents accidental replacement of existing provenance.
    with destination.open("x", encoding="utf-8") as stream:
        json.dump(manifest, stream, sort_keys=True, indent=2)
        stream.write("\n")
    return manifest


def verify_adapter(adapter_dir: Path) -> bool:
    """Check that manifest-listed files exist and match their SHA-256 digests."""
    adapter_dir = adapter_dir.resolve(strict=True)
    manifest_path = adapter_dir / "adapter_manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("schema_version") != 1 or manifest.get("type") != "peft_adapter":
        return False
    files = manifest.get("files")
    if not isinstance(files, list) or not files:
        return False
    for entry in files:
        if not isinstance(entry, dict):
            return False
        name = entry.get("name")
        if not isinstance(name, str) or Path(name).name != name or name in (".", ".."):
            return False
        path = adapter_dir / name
        if not path.is_file() or path.stat().st_size != entry.get("size_bytes"):
            return False
        if _digest(path) != entry.get("sha256"):
            return False
    return True
