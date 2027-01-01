#!/usr/bin/env python3
"""Real age round-trip on disposable synthetic archives, never production data."""
import hashlib
import importlib.util
import os
import re
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("encrypted_backup", Path(__file__).with_name("encrypted-backup.py"))
backup = importlib.util.module_from_spec(spec)
spec.loader.exec_module(backup)


class EncryptionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.source = self.root / "fixture.dump"
        self.source.write_bytes(b"synthetic fixture only\x00" * 1000)
        self.record(self.source)
        self.identity = self.root / "identity.txt"
        subprocess.run(["age-keygen", "-o", str(self.identity)], check=True, capture_output=True)
        self.recipient = subprocess.check_output(["age-keygen", "-y", str(self.identity)], text=True).strip()
        self.encrypted = self.root / "fixture.dump.age"
        self.restored = self.root / "restored.dump"

    def record(self, path):
        Path(str(path) + ".sha256").write_text(hashlib.sha256(path.read_bytes()).hexdigest() + "  " + path.name + "\n")

    def encrypt(self):
        backup.transform(self.source, self.encrypted, recipient=self.recipient)

    def test_roundtrip(self):
        self.encrypt()
        self.assertNotIn(b"synthetic fixture only", self.encrypted.read_bytes())
        backup.transform(self.encrypted, self.restored, identity=self.identity)
        self.assertEqual(self.source.read_bytes(), self.restored.read_bytes())
        backup.verified(self.restored)

    def test_hybrid_recipient_reaches_native_age_validation(self):
        # A shape-only fixture: the real CLI must validate the key checksum.
        recipient = "age1pq1" + "q" * 1952
        with patch.object(backup.subprocess, "run", return_value=subprocess.CompletedProcess([], 1)) as run:
            with self.assertRaisesRegex(ValueError, "age operation failed"):
                backup.transform(self.source, self.encrypted, recipient=recipient)
            self.assertEqual(run.call_args.args[0][:3], ["age", "-r", recipient])
        self.assertFalse(self.encrypted.exists())

    def test_reject_unsupported_recipient_shapes(self):
        with patch.object(backup.subprocess, "run") as run:
            for recipient in ("age1pq1" + "q" * 1951, "age1pq1" + "q" * 1953,
                              "age1pq1" + "b" * 1952, "age1plugin1" + "q" * 1952):
                with self.subTest(recipient_length=len(recipient)):
                    with self.assertRaisesRegex(ValueError, "Expected native age"):
                        backup.transform(self.source, self.encrypted, recipient=recipient)
            run.assert_not_called()

    def test_real_hybrid_roundtrip_when_supported(self):
        version = subprocess.check_output(["age", "--version"], text=True).strip()
        match = re.match(r"v?(\d+)\.(\d+)", version)
        if not match or tuple(map(int, match.groups())) < (1, 3):
            self.skipTest("Native hybrid recipients require age 1.3+")
        identity = self.root / "hybrid.txt"
        subprocess.run(["age-keygen", "-pq", "-o", str(identity)], check=True, capture_output=True)
        recipient = subprocess.check_output(["age-keygen", "-y", str(identity)], text=True).strip()
        self.assertTrue(recipient.startswith("age1pq1"))
        backup.transform(self.source, self.encrypted, recipient=recipient)
        backup.transform(self.encrypted, self.restored, identity=identity)
        self.assertEqual(self.source.read_bytes(), self.restored.read_bytes())

    def test_wrong_identity(self):
        self.encrypt()
        wrong = self.root / "wrong.txt"
        subprocess.run(["age-keygen", "-o", str(wrong)], check=True, capture_output=True)
        with self.assertRaises(ValueError):
            backup.transform(self.encrypted, self.restored, identity=wrong)
        self.assertFalse(self.restored.exists())

    def test_ciphertext_tamper_with_updated_checksum(self):
        self.encrypt()
        data = bytearray(self.encrypted.read_bytes())
        data[-1] ^= 1
        self.encrypted.write_bytes(data)
        self.record(self.encrypted)
        with self.assertRaises(ValueError):
            backup.transform(self.encrypted, self.restored, identity=self.identity)
        self.assertFalse(self.restored.exists())

    def test_plaintext_tamper(self):
        self.source.write_bytes(b"changed")
        with self.assertRaises(ValueError):
            self.encrypt()
        self.assertFalse(self.encrypted.exists())

    def test_no_overwrite(self):
        self.encrypted.write_bytes(b"preserve")
        with self.assertRaises(ValueError):
            self.encrypt()
        self.assertEqual(self.encrypted.read_bytes(), b"preserve")

    def test_wrong_sidecar_filename(self):
        Path(str(self.source) + ".sha256").write_text(backup.digest(self.source) + "  other.dump\n")
        with self.assertRaises(ValueError):
            self.encrypt()

    @unittest.skipUnless(os.name == "posix", "POSIX permissions")
    def test_public_identity_refused(self):
        self.encrypt()
        self.identity.chmod(0o644)
        with self.assertRaises(ValueError):
            backup.transform(self.encrypted, self.restored, identity=self.identity)


if __name__ == "__main__":
    unittest.main()
