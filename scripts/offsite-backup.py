#!/usr/bin/env python3
"""Explicit opt-in S3 upload of an immutable age-encrypted backup only."""
import argparse
import base64
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit

spec = importlib.util.spec_from_file_location("encrypted_backup", Path(__file__).with_name("encrypted-backup.py"))
crypto = importlib.util.module_from_spec(spec)
spec.loader.exec_module(crypto)


def validate_target(bucket, prefix, endpoint):
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,61}[a-z0-9]", bucket) or ".." in bucket:
        raise ValueError("Invalid bucket")
    if not re.fullmatch(r"[A-Za-z0-9_-]+(?:/[A-Za-z0-9_-]+)*", prefix):
        raise ValueError("Explicit safe object prefix required")
    if endpoint:
        url = urlsplit(endpoint)
        if url.scheme != "https" or not url.hostname or url.username or url.password or url.query or url.fragment or url.path not in ("", "/"):
            raise ValueError("Explicit HTTPS S3 endpoint required")


def upload(client, source, bucket, prefix):
    validate_target(bucket, prefix, None)
    source = Path(source)
    if not re.fullmatch(r"[A-Za-z0-9_-]+\.dump\.age", source.name):
        raise ValueError("Expected named .dump.age archive")
    expected_digest = crypto.verified(source)
    # Snapshot exact bytes before transfer; the local source must be immutable.
    # Limit single PUT to 512 MiB; larger archives require a separate multipart design.
    with tempfile.TemporaryFile() as snapshot:
        h = hashlib.sha256()
        size = 0
        with source.open("rb") as stream:
            if stream.read(22) != b"age-encryption.org/v1\n":
                raise ValueError("Missing native age header")
            stream.seek(0)
            while chunk := stream.read(1024 * 1024):
                size += len(chunk)
                if size > 512 * 1024 * 1024:
                    raise ValueError("Archive exceeds single-upload size limit")
                h.update(chunk)
                snapshot.write(chunk)
        if h.hexdigest() != expected_digest or crypto.verified(source) != expected_digest:
            raise ValueError("Archive changed during snapshot")
        key = prefix + "/" + source.name
        checksum = base64.b64encode(h.digest()).decode("ascii")
        snapshot.seek(0)
        # Never retry unconditionally on a provider that rejects conditional PUT.
        response = client.put_object(Bucket=bucket, Key=key, Body=snapshot,
                                     ContentLength=size, IfNoneMatch="*",
                                     ChecksumSHA256=checksum,
                                     ContentType="application/octet-stream")
        version = response.get("VersionId")
        args = {"Bucket": bucket, "Key": key}
        if version:
            args["VersionId"] = version
        result = client.get_object(**args)
        body = result["Body"]
        remote = hashlib.sha256()
        count = 0
        try:
            while chunk := body.read(1024 * 1024):
                count += len(chunk)
                if count > size:
                    raise ValueError("Remote object exceeds expected length")
                remote.update(chunk)
        finally:
            body.close()
        if count != size or remote.digest() != h.digest():
            raise ValueError("Remote integrity check failed; inspect object manually")
        return {"status": "verified", "bytes": size, "sha256": h.hexdigest(),
                "scope": "configured_s3_target", "production_restore_verified": False}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--bucket", required=True)
    parser.add_argument("--prefix", required=True)
    parser.add_argument("--endpoint")
    parser.add_argument("--confirm-encrypted-upload", action="store_true")
    args = parser.parse_args()
    if not args.confirm_encrypted_upload:
        parser.error("Explicit upload confirmation required")
    try:
        validate_target(args.bucket, args.prefix, args.endpoint)
        import boto3
        from botocore.config import Config
        client = boto3.client("s3", endpoint_url=args.endpoint,
                              config=Config(connect_timeout=10, read_timeout=60,
                                            retries={"total_max_attempts": 2}))
        validate_target(args.bucket, args.prefix, client.meta.endpoint_url)
        print(json.dumps(upload(client, args.archive, args.bucket, args.prefix)))
    except Exception:
        parser.exit(1, "Upload or verification failed; inspect target and local configuration. No remote deletion attempted.\n")


if __name__ == "__main__":
    main()
