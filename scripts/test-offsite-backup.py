#!/usr/bin/env python3
"""Offline S3 boundary tests; real age ciphertext, no credentials or network."""
import importlib.util
import io
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("offsite", Path(__file__).with_name("offsite-backup.py"))
offsite = importlib.util.module_from_spec(spec)
spec.loader.exec_module(offsite)


class FakeS3:
    def __init__(self):
        self.data = None
        self.tamper = False
        self.puts = 0

    def put_object(self, **args):
        self.puts += 1
        if args["IfNoneMatch"] != "*" or self.data is not None:
            raise RuntimeError("Precondition failed")
        self.data = args["Body"].read()
        self.put_args = args
        return {"VersionId": "fixture-version"}

    def get_object(self, **args):
        self.get_args = args
        return {"Body": io.BytesIO(self.data + (b"x" if self.tamper else b""))}


class OffsiteTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        plain = root / "fixture.dump"
        plain.write_bytes(b"synthetic database fixture")
        self.record(plain)
        identity = root / "identity.txt"
        subprocess.run(["age-keygen", "-o", str(identity)], check=True, capture_output=True)
        recipient = subprocess.check_output(["age-keygen", "-y", str(identity)], text=True).strip()
        self.source = root / "fixture.dump.age"
        offsite.crypto.transform(plain, self.source, recipient=recipient)
        self.client = FakeS3()

    def record(self, path):
        Path(str(path) + ".sha256").write_text(offsite.crypto.digest(path) + "  " + path.name + "\n")

    def upload(self):
        return offsite.upload(self.client, self.source, "fixture-bucket", "backups/test")

    def test_roundtrip(self):
        result = self.upload()
        self.assertEqual(result["status"], "verified")
        self.assertEqual(self.client.data, self.source.read_bytes())
        self.assertEqual(self.client.get_args["VersionId"], "fixture-version")
        self.assertEqual(self.client.put_args["IfNoneMatch"], "*")
        self.assertFalse(result["production_restore_verified"])

    def test_no_overwrite(self):
        self.upload()
        original = self.client.data
        with self.assertRaises(RuntimeError):
            self.upload()
        self.assertEqual(self.client.data, original)

    def test_remote_tamper(self):
        self.client.tamper = True
        with self.assertRaises(ValueError):
            self.upload()

    def test_bad_checksum(self):
        self.source.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.upload()
        self.assertEqual(self.client.puts, 0)

    def test_plaintext_disguised(self):
        self.source.write_bytes(b"plaintext")
        self.record(self.source)
        with self.assertRaises(ValueError):
            self.upload()
        self.assertEqual(self.client.puts, 0)

    def test_replacement_after_initial_verification_refused(self):
        original_verify = offsite.crypto.verified
        replacement = self.source.read_bytes() + b"replacement"
        calls = 0

        def verify_then_replace(path):
            nonlocal calls
            digest = original_verify(path)
            calls += 1
            if calls == 1:
                self.source.write_bytes(replacement)
                self.record(self.source)
            return digest

        with patch.object(offsite.crypto, "verified", side_effect=verify_then_replace):
            with self.assertRaisesRegex(ValueError, "Archive changed"):
                self.upload()
        self.assertEqual(self.client.puts, 0)

    def test_invalid_destination(self):
        for bucket, prefix, endpoint in [
            ("bad bucket", "test", None), ("fixture-bucket", "../x", None),
            ("fixture-bucket", "test", "http://example.test"),
            ("fixture-bucket", "test", "https://user@example.test"),
        ]:
            with self.subTest(bucket=bucket, prefix=prefix, endpoint=endpoint):
                with self.assertRaises(ValueError):
                    offsite.validate_target(bucket, prefix, endpoint)


if __name__ == "__main__":
    unittest.main()
