#!/usr/bin/env python3
"""Offline orchestration tests with real age and a fake object store."""
import importlib.util
import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from datetime import timedelta

spec = importlib.util.spec_from_file_location("job", Path(__file__).with_name("run-offsite-backup.py"))
job = importlib.util.module_from_spec(spec)
spec.loader.exec_module(job)


class Conflict(Exception):
    response = {"Error": {"Code": "PreconditionFailed"}}


class Store:
    def __init__(self):
        self.data = None
        self.puts = 0

    def put_object(self, **args):
        self.puts += 1
        if self.data is not None:
            raise Conflict()
        assert args["IfNoneMatch"] == "*"
        self.data = args["Body"].read()
        return {}

    def get_object(self, **args):
        return {"Body": io.BytesIO(self.data)}


class Tests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        source = self.root / "aiplatform-fixture.dump"
        source.write_bytes(b"synthetic fixture")
        digest = job.offsite.crypto.digest(source)
        Path(str(source) + ".sha256").write_text(digest + "  " + source.name + "\n")
        self.report = {"status": "completed", "scope": "local_compose",
                       "completed_at": job.now().isoformat(), "archive": source.name,
                       "sha256": digest, "bytes": source.stat().st_size}
        self.save()
        key = self.root / "identity.txt"
        subprocess.run(["age-keygen", "-o", str(key)], check=True, capture_output=True)
        recipient = subprocess.check_output(["age-keygen", "-y", str(key)], text=True).strip()
        self.cfg = {"bucket": "fixture-bucket", "prefix": "test", "recipient": recipient}
        self.store = Store()

    def save(self):
        job.write_json(self.root / "backup-status.json", self.report)

    def test_roundtrip_and_retry(self):
        first = job.run(self.root, self.cfg, self.store)
        second = job.run(self.root, self.cfg, self.store)
        self.assertEqual(first, second)
        self.assertEqual(first["status"], "verified")
        self.assertEqual(self.store.puts, 2)
        self.assertNotIn(b"synthetic fixture", self.store.data)

    def test_conflict_with_different_bytes(self):
        job.run(self.root, self.cfg, self.store)
        self.store.data += b"tampered"
        with self.assertRaises(ValueError):
            job.run(self.root, self.cfg, self.store)

    def test_stale_backup(self):
        self.report["completed_at"] = (job.now() - timedelta(hours=27)).isoformat()
        self.save()
        with self.assertRaises(ValueError):
            job.run(self.root, self.cfg, self.store)
        self.assertEqual(self.store.puts, 0)

    def test_report_mismatch(self):
        self.report["sha256"] = "0" * 64
        self.save()
        with self.assertRaises(ValueError):
            job.run(self.root, self.cfg, self.store)
        self.assertEqual(self.store.puts, 0)

    def test_atomic_status_replacement(self):
        path = self.root / "status.json"
        job.write_json(path, {"status": "failed"})
        job.write_json(path, {"status": "verified"})
        self.assertEqual(json.loads(path.read_text())["status"], "verified")


if __name__ == "__main__":
    unittest.main()
