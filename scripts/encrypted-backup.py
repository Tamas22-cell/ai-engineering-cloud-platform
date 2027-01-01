#!/usr/bin/env python3
"""Encrypt verified local PostgreSQL archives with age; no network or uploads."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import subprocess
import tempfile


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def verified(path):
    if not path.is_file() or path.is_symlink() or path.stat().st_size == 0:
        raise ValueError("Nonempty regular archive required")
    sidecar = Path(str(path) + ".sha256")
    if sidecar.is_symlink() or not sidecar.is_file() or sidecar.stat().st_size > 4096:
        raise ValueError("Invalid checksum sidecar")
    parts = sidecar.read_text(encoding="ascii").strip().split("  ", 1)
    if len(parts) != 2 or not re.fullmatch(r"[a-fA-F0-9]{64}", parts[0]) or parts[1] != path.name:
        raise ValueError("Invalid checksum sidecar")
    expected = parts[0].lower()
    if digest(path) != expected:
        raise ValueError("Archive checksum mismatch")
    return expected


def transform(source, destination, *, recipient=None, identity=None):
    if (recipient is None) == (identity is None):
        raise ValueError("Choose exactly one encryption or decryption mode")
    source = Path(source).absolute()
    destination = Path(destination).absolute()
    decrypt = identity is not None
    if decrypt:
        if not source.name.endswith(".dump.age") or destination.suffix != ".dump":
            raise ValueError("Expected .dump.age input and .dump output")
        identity = Path(identity).absolute()
        if not identity.is_file() or identity.is_symlink():
            raise ValueError("Regular identity file required")
        if os.name == "posix" and identity.stat().st_mode & 0o077:
            raise ValueError("Identity file permissions must be private")
    else:
        if source.suffix != ".dump" or not destination.name.endswith(".dump.age"):
            raise ValueError("Expected .dump input and .dump.age output")
        # Native age recipients only: legacy X25519 or hybrid ML-KEM-768/X25519.
        # age itself verifies the Bech32 checksum and public key encoding.
        if not re.fullmatch(
            r"(?:age1[023456789acdefghjklmnpqrstuvwxyz]{58}|age1pq1[023456789acdefghjklmnpqrstuvwxyz]{1952})",
            recipient,
        ):
            raise ValueError("Expected native age X25519 or hybrid post-quantum public recipient")
    verified(source)
    if not destination.parent.is_dir():
        raise ValueError("Existing destination directory required")
    sidecar = Path(str(destination) + ".sha256")
    if os.path.lexists(destination) or os.path.lexists(sidecar):
        raise ValueError("Output already exists; refusing overwrite")
    if decrypt and os.name == "posix" and destination.parent.stat().st_mode & 0o077:
        raise ValueError("Plaintext destination directory must be private")

    # Restrictive temporary files on the destination filesystem. Publish with
    # hard links (exclusive creation, never overwrite a concurrent output).
    published = False
    checksum_published = False
    with tempfile.TemporaryDirectory(prefix=".age-backup-", dir=destination.parent) as temp:
        tmp = Path(temp) / "archive"
        tmp.touch(mode=0o600)
        checksum = Path(temp) / "checksum"
        try:
            args = ["age", "--decrypt", "-i", str(identity)] if decrypt else ["age", "-r", recipient]
            with tmp.open("wb") as stream:
                result = subprocess.run(args + [str(source)], stdout=stream,
                                        stderr=subprocess.DEVNULL, timeout=600)
                stream.flush()
                os.fsync(stream.fileno())
            if result.returncode or tmp.stat().st_size == 0:
                raise ValueError("age operation failed")
            verified(source)
            checksum.touch(mode=0o600)
            checksum.write_text(digest(tmp) + "  " + destination.name + "\n", encoding="ascii")
            os.link(tmp, destination)
            published = True
            os.link(checksum, sidecar)
            checksum_published = True
        finally:
            if published and not checksum_published:
                destination.unlink()
    return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--recipient")
    mode.add_argument("--identity", type=Path)
    args = parser.parse_args()
    try:
        transform(args.source, args.destination, recipient=args.recipient, identity=args.identity)
    except (ValueError, OSError, subprocess.SubprocessError):
        parser.exit(1, "Backup encryption/decryption refused; inspect local configuration.\n")
    print("AGE BACKUP OPERATION: PASS")


if __name__ == "__main__":
    main()
