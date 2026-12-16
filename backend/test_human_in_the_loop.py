
import unittest
from datetime import datetime, timedelta, timezone

from agents.human_in_the_loop import (
    RiskLevel,
    classify_risk,
    create_approval_request,
    apply_decision,
    can_execute,
)


class TestHumanInTheLoop(unittest.TestCase):

    def setUp(self):
        self.user_id = "test-user"
        self.approval = create_approval_request(
            "Deploy application",
            self.user_id,
        )

    def test_low_risk(self):
        self.assertEqual(
            classify_risk("Explain Python"),
            RiskLevel.LOW,
        )

    def test_medium_risk(self):
        self.assertEqual(
            classify_risk("Generate code"),
            RiskLevel.MEDIUM,
        )

    def test_high_risk(self):
        self.assertEqual(
            classify_risk("Deploy application"),
            RiskLevel.HIGH,
        )

    def test_critical_risk(self):
        self.assertEqual(
            classify_risk("Delete database"),
            RiskLevel.CRITICAL,
        )

    def test_pending_blocks_execution(self):
        self.assertFalse(
            can_execute(self.approval, self.user_id)
        )

    def test_approval(self):
        result = apply_decision(
            self.approval, self.user_id, True
        )
        self.assertEqual(result["status"], "APPROVED")
        self.assertTrue(can_execute(result, self.user_id))

    def test_rejection(self):
        result = apply_decision(
            self.approval, self.user_id, False
        )
        self.assertEqual(result["status"], "REJECTED")
        self.assertFalse(can_execute(result, self.user_id))

    def test_unauthorized_user(self):
        with self.assertRaises(PermissionError):
            apply_decision(
                self.approval, "other-user", True
            )

    def test_expired_approval(self):
        self.approval["expires_at"] = (
            datetime.now(timezone.utc)
            - timedelta(minutes=1)
        ).isoformat()

        result = apply_decision(
            self.approval, self.user_id, True
        )

        self.assertEqual(result["status"], "EXPIRED")
        self.assertFalse(can_execute(result, self.user_id))

    def test_duplicate_decision(self):
        result = apply_decision(
            self.approval, self.user_id, True
        )

        with self.assertRaises(ValueError):
            apply_decision(result, self.user_id, True)

    def test_execution_user_isolation(self):
        result = apply_decision(
            self.approval, self.user_id, True
        )

        self.assertFalse(
            can_execute(result, "other-user")
        )

    def test_invalid_timeout(self):
        with self.assertRaises(ValueError):
            create_approval_request(
                "Deploy application", self.user_id, 0
            )


if __name__ == "__main__":
    unittest.main()
