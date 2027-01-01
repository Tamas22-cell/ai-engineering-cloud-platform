#!/usr/bin/env python3
"""Opt-in daily offsite copy of the latest completed local Compose backup."""
import argparse
from datetime import datetime, timezone
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

spec = importlib.util.spec_from_file_location("offsite_backup", Path(__file__).with_name("offsite-backup.py"))
offsite = importlib.util.module_from_spec(spec)
spec.loader.exec_module(offsite)


def now():
    return datetime.now(timezone.utc)


def write_json(path, value):
    fd, name = tempfile.mkstemp(prefix=".offsite-", suffix=".partial", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            json.dump(value, stream, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(name, path)
    finally:
        if os.path.exists(name):
            os.unlink(name)


def read_json(path):
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 65536:
        raise ValueError("Invalid local configuration or report")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def local_directory(path):
    path = Path(path)
    if not path.is_absolute() or not path.is_dir() or path.is_symlink():
        raise ValueError("Existing absolute local directory required")
    root = Path(__file__).resolve().parent.parent
    resolved = path.resolve()
    if resolved == root or root in resolved.parents:
        raise ValueError("Backup and configuration must be outside repository")
    return resolved


def latest(directory):
    report = read_json(directory / "backup-status.json")
    if report.get("status") != "completed" or report.get("scope") != "local_compose":
        raise ValueError("No completed local backup")
    stamp = datetime.fromisoformat(report["completed_at"].replace("Z", "+00:00"))
    age = (now() - stamp).total_seconds()
    if not 0 <= age <= 26 * 3600:
        raise ValueError("Latest local backup is stale or future-dated")
    name = report["archive"]
    if not re.fullmatch(r"aiplatform-[A-Za-z0-9_-]+\.dump", name):
        raise ValueError("Invalid archive filename")
    source = directory / name
    digest = offsite.crypto.verified(source)
    if digest != report["sha256"].lower() or source.stat().st_size != report["bytes"]:
        raise ValueError("Local report mismatch")
    return source, digest


def configuration(path):
    path = Path(path)
    local_directory(path.parent)
    cfg = read_json(path)
    allowed = {"bucket", "prefix", "endpoint", "region", "profile", "recipient", "age_executable"}
    if not isinstance(cfg, dict) or set(cfg) - allowed:
        raise ValueError("Unsupported configuration fields; never put credentials here")
    if not all(isinstance(cfg.get(k), str) and cfg[k] for k in ("bucket", "prefix", "recipient", "region")):
        raise ValueError("Missing offsite settings")
    offsite.validate_target(cfg["bucket"], cfg["prefix"], cfg.get("endpoint"))
    if not re.fullmatch(r"(?:age1[023456789acdefghjklmnpqrstuvwxyz]{58}|age1pq1[023456789acdefghjklmnpqrstuvwxyz]{1952})", cfg["recipient"]):
        raise ValueError("Invalid native public recipient")
    return cfg


def make_client(cfg):
    import boto3
    from botocore.config import Config
    session = boto3.Session(profile_name=cfg.get("profile"), region_name=cfg["region"])
    if session.get_credentials() is None:
        raise ValueError("No S3 credentials available in scheduled account")
    client = session.client("s3", endpoint_url=cfg.get("endpoint"),
                            config=Config(connect_timeout=10, read_timeout=60,
                                          retries={"total_max_attempts": 2}))
    offsite.validate_target(cfg["bucket"], cfg["prefix"], client.meta.endpoint_url)
    return client


def verify_existing(client, cfg, cipher, digest):
    result = client.get_object(Bucket=cfg["bucket"], Key=cfg["prefix"] + "/" + cipher.name)
    body = result["Body"]
    remote = hashlib.sha256()
    count = 0
    size = cipher.stat().st_size
    try:
        while chunk := body.read(1024 * 1024):
            count += len(chunk)
            if count > size:
                raise ValueError("Existing remote object length mismatch")
            remote.update(chunk)
    finally:
        body.close()
    if count != size or remote.hexdigest() != digest:
        raise ValueError("Existing remote object differs; no overwrite attempted")
    return {"status": "verified", "bytes": size, "sha256": digest,
            "scope": "configured_s3_target", "production_restore_verified": False}


def run(directory, cfg, client):
    source, source_digest = latest(directory)
    pending = directory / "offsite-pending"
    pending.mkdir(exist_ok=True)
    if pending.is_symlink() or pending.resolve().parent != directory:
        raise ValueError("Invalid pending directory")
    cipher = pending / (source.name + ".age")
    binding = pending / (cipher.name + ".receipt.json")
    expected = {"source_sha256": source_digest,
                "recipient_sha256": hashlib.sha256(cfg["recipient"].encode("ascii")).hexdigest()}
    if cipher.exists() or binding.exists() or Path(str(cipher) + ".sha256").exists():
        receipt = read_json(binding)
        if any(receipt.get(k) != v for k, v in expected.items()):
            raise ValueError("Pending archive binding mismatch; inspect manually")
        digest = offsite.crypto.verified(cipher)
        if receipt.get("cipher_sha256") != digest:
            raise ValueError("Pending ciphertext mismatch")
    else:
        offsite.crypto.transform(source, cipher, recipient=cfg["recipient"])
        digest = offsite.crypto.verified(cipher)
        write_json(binding, dict(expected, cipher_sha256=digest))
    try:
        result = offsite.upload(client, cipher, cfg["bucket"], cfg["prefix"])
    except Exception as exc:
        # Only a conditional conflict can mean a prior attempt already uploaded it.
        # Never replace it; read it back and compare the entire ciphertext.
        code = getattr(exc, "response", {}).get("Error", {}).get("Code")
        if str(code) not in ("PreconditionFailed", "412"):
            raise
        result = verify_existing(client, cfg, cipher, digest)
    return dict(result, archive=cipher.name, source_sha256=source_digest)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--backup-directory", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--confirm-encrypted-upload", action="store_true")
    parser.add_argument("--preflight", action="store_true")
    args = parser.parse_args()
    if not args.preflight and not args.confirm_encrypted_upload:
        parser.error("Explicit upload confirmation required")
    try:
        directory = local_directory(args.backup_directory)
    except Exception:
        parser.exit(1, "Invalid backup directory.\n")
    status = {"schema_version": 1, "scope": "local_compose_offsite",
              "started_at": now().isoformat(), "status": "failed",
              "production_restore_verified": False}
    try:
        cfg = configuration(args.config)
        if cfg.get("age_executable"):
            executable = Path(cfg["age_executable"])
            if not executable.is_absolute() or not executable.is_file() or executable.name.lower() not in ("age.exe", "age"):
                raise ValueError("Invalid age executable")
            os.environ["PATH"] = str(executable.parent) + os.pathsep + os.environ.get("PATH", "")
        if not shutil.which("age"):
            raise ValueError("age unavailable")
        client = make_client(cfg)
        latest(directory)
        if args.preflight:
            print("OFFSITE PREFLIGHT: PASS (configuration and credentials found; no network upload)")
            return
        status.update(run(directory, cfg, client))
        print("OFFSITE BACKUP: VERIFIED")
    except Exception as exc:
        status["error_type"] = type(exc).__name__
        print("OFFSITE BACKUP FAILED; inspect local configuration and status", file=sys.stderr)
        raise SystemExit(1)
    finally:
        if not args.preflight:
            status["completed_at"] = now().isoformat()
            write_json(directory / "offsite-status.json", status)


if __name__ == "__main__":
    main()
