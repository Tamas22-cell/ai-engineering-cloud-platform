import unittest
from unittest.mock import patch
from types import SimpleNamespace
import json

from release_gate import EvidenceError, REQUIRED, api_items, latest_run, verify_jobs

SHA = "a" * 40


def run(**overrides):
    return dict(id=1, created_at="2026-12-23T00:00:00Z", head_sha=SHA,
                head_branch="main", event="push", status="completed",
                conclusion="success", **{}) | overrides


def job(**overrides):
    return dict(name="drill", status="completed", conclusion="success",
                steps=[dict(name="exercise", status="completed", conclusion="success")]) | overrides


class ReleaseGateTests(unittest.TestCase):
    def test_exact_sha_and_branch(self):
        self.assertEqual(latest_run([run(), run(id=2, head_sha="b"*40),
                                     run(id=3, head_branch="feature")], SHA)["id"], 1)

    def test_pull_request_not_release_evidence(self):
        with self.assertRaises(EvidenceError):
            latest_run([run(event="pull_request")], SHA)

    def test_missing_run(self):
        with self.assertRaises(EvidenceError):
            latest_run([], SHA)

    def test_newest_pending_or_failed_does_not_fall_back(self):
        for state, conclusion in [("in_progress", None), ("completed", "failure"),
                                  ("completed", "cancelled"), ("completed", "skipped")]:
            with self.subTest(state=state, conclusion=conclusion):
                with self.assertRaises(EvidenceError):
                    latest_run([run(), run(id=2, status=state, conclusion=conclusion)], SHA)

    def test_required_jobs_and_steps(self):
        verify_jobs([job()], {"drill": ("exercise",)})

    def test_missing_duplicate_or_skipped_jobs(self):
        for jobs in [[], [job(), job()], [job(conclusion="skipped")]]:
            with self.subTest(jobs=jobs):
                with self.assertRaises(EvidenceError):
                    verify_jobs(jobs, {"drill": ()})

    def test_missing_or_skipped_exercise_step(self):
        for steps in [[], [dict(name="exercise", status="completed", conclusion="skipped")]]:
            with self.subTest(steps=steps):
                with self.assertRaises(EvidenceError):
                    verify_jobs([job(steps=steps)], {"drill": ("exercise",)})

    def test_all_required_workflows_present(self):
        self.assertEqual(len(REQUIRED), 5)
        self.assertEqual(len(REQUIRED["ci.yml"]), 7)

    @patch("release_gate.subprocess.run")
    def test_pagination_complete(self, call):
        call.return_value = SimpleNamespace(stdout=json.dumps([
            {"total_count": 2, "jobs": [job()]},
            {"total_count": 2, "jobs": [job(name="other")]},
        ]))
        self.assertEqual(len(api_items("repos/example/repo/actions/runs/1/jobs", "jobs")), 2)

    @patch("release_gate.subprocess.run")
    def test_incomplete_listing_fails(self, call):
        call.return_value = SimpleNamespace(stdout=json.dumps([{"total_count": 2, "jobs": [job()]}]))
        with self.assertRaises(EvidenceError):
            api_items("repos/example/repo/actions/runs/1/jobs", "jobs")


if __name__ == "__main__":
    unittest.main()
