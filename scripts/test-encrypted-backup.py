#!/usr/bin/env python3
"""Real age round-trip on disposable synthetic archives, never production data."""
import hashlib
import importlib.util
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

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
