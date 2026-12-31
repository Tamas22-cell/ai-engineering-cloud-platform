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
    return dict(id=1, name="drill", status="completed", conclusion="success",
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
        self.assertEqual(set(REQUIRED), {
            "ci.yml", "secret-scanning.yml", "kubernetes-runtime.yml",
            "kubernetes-rollback.yml", "disaster-recovery.yml",
            "backend-container-runtime.yml",
        })
        self.assertEqual(len(REQUIRED["ci.yml"]), 8)
        self.assertEqual(sum(map(len, REQUIRED.values())), 14)

    def test_expanded_required_steps_fail_closed(self):
        for workflow, name, expected_steps in [
            ("backend-container-runtime.yml", "backend-nonroot",
             ("Build actual backend image", "Verify image default identity and actual API liveness")),
            ("disaster-recovery.yml", "backup-restore-validation",
             ("Validate encrypted archive round-trip", "Validate off-site upload boundary (offline)",
              "Validate backup scheduler preview", "Validate backup and restore")),
            ("ci.yml", "windows-dev-preflight", ("Validate Windows PowerShell 5.1 preflight guards",)),
            ("disaster-recovery.yml", "windows-scheduler-validation",
             ("Validate Windows PowerShell 5.1 scheduler preview and guards",
              "Parse backup runner under Windows PowerShell 5.1")),
            ("ci.yml", "backend", ("Exercise real MLOps training and model lifecycle",)),
            ("ci.yml", "docker-compose-validation",
             ("Exercise actual production Compose database authentication",
              "Exercise actual Prometheus alert firing and resolved delivery",
              "Exercise PostgreSQL backup and isolated restore")),
        ]:
            self.assertEqual(REQUIRED[workflow][name], expected_steps)
            steps = [dict(name=s, status="completed", conclusion="success") for s in expected_steps]
            verify_jobs([job(name=name, steps=steps)], {name: expected_steps})
            for index in range(len(steps)):
                with self.subTest(workflow=workflow, step=expected_steps[index]):
                    with self.assertRaises(EvidenceError):
                        verify_jobs([job(name=name, steps=steps[:index] + steps[index+1:])],
                                    {name: expected_steps})
                    skipped = [dict(s) for s in steps]
                    skipped[index]["conclusion"] = "skipped"
                    with self.assertRaises(EvidenceError):
                        verify_jobs([job(name=name, steps=skipped)], {name: expected_steps})

    @patch("release_gate.subprocess.run")
    def test_pagination_complete(self, call):
        call.return_value = SimpleNamespace(stdout=json.dumps([
            {"total_count": 2, "jobs": [job()]},
            {"total_count": 2, "jobs": [job(id=2, name="other")]},
        ]))
        self.assertEqual(len(api_items("repos/example/repo/actions/runs/1/jobs", "jobs")), 2)

    @patch("release_gate.subprocess.run")
    def test_incomplete_listing_fails(self, call):
        call.return_value = SimpleNamespace(stdout=json.dumps([{"total_count": 2, "jobs": [job()]}]))
        with self.assertRaises(EvidenceError):
            api_items("repos/example/repo/actions/runs/1/jobs", "jobs")


    @patch("release_gate.subprocess.run")
    def test_reject_duplicate_ids_across_pages(self, call):
        call.return_value = SimpleNamespace(stdout=json.dumps([
            {"total_count": 2, "jobs": [job()]},
            {"total_count": 2, "jobs": [job(name="other")]},
        ]))
        with self.assertRaises(EvidenceError):
            api_items("repos/example/repo/actions/runs/1/jobs", "jobs")

    @patch("release_gate.subprocess.run")
    def test_reject_changing_page_totals(self, call):
        call.return_value = SimpleNamespace(stdout=json.dumps([
            {"total_count": 2, "jobs": [job()]},
            {"total_count": 3, "jobs": [job(id=2)]},
        ]))
        with self.assertRaises(EvidenceError):
            api_items("repos/example/repo/actions/runs/1/jobs", "jobs")

    @patch("release_gate.subprocess.run")
    def test_reject_malformed_pages_and_item_ids(self, call):
        for pages in [
            [None],
            [{"total_count": 1, "jobs": [None]}],
            [{"total_count": 1, "jobs": [job(id=True)]}],
            [{"total_count": 1, "jobs": [job(id=0)]}],
            [{"total_count": True, "jobs": [job()]}],
        ]:
            with self.subTest(pages=pages):
                call.return_value = SimpleNamespace(stdout=json.dumps(pages))
                with self.assertRaises(EvidenceError):
                    api_items("repos/example/repo/actions/runs/1/jobs", "jobs")

    @patch("release_gate.subprocess.run")
    def test_valid_empty_listing(self, call):
        call.return_value = SimpleNamespace(stdout=json.dumps([
            {"total_count": 0, "jobs": []},
        ]))
        self.assertEqual(api_items("repos/example/repo/actions/runs/1/jobs", "jobs"), [])

    def test_duplicate_required_steps_rejected(self):
        step = dict(name="exercise", status="completed", conclusion="success")
        with self.assertRaises(EvidenceError):
            verify_jobs([job(steps=[step, dict(step)])], {"drill": ("exercise",)})


if __name__ == "__main__":
    unittest.main()
