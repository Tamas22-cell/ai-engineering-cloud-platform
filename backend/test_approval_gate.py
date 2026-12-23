import unittest
from unittest.mock import AsyncMock, patch

from agents import approval_gate as gate


class TestApprovalGate(unittest.IsolatedAsyncioTestCase):

    @patch.object(gate, "run_multi_agent", new_callable=AsyncMock)
    @patch.object(gate, "consume_approval", new_callable=AsyncMock)
    async def test_unapproved_execution(self, consume, run):
        consume.return_value = None

        with self.assertRaises(gate.ApprovalRequiredError):
            await gate.execute_approved_workflow("id", "user")

        run.assert_not_awaited()

    @patch.object(gate, "run_multi_agent", new_callable=AsyncMock)
    @patch.object(gate, "consume_approval", new_callable=AsyncMock)
    async def test_approved_execution(self, consume, run):
        consume.return_value = {
            "task": "Approved task",
            "risk_level": "HIGH",
        }
        run.return_value = {"final_answer": "Success", "execution_status": "success"}

        result = await gate.execute_approved_workflow("id", "user")

        run.assert_awaited_once_with("Approved task", user_id="user")
        self.assertTrue(result["approval_consumed"])

    @patch.object(gate, "run_multi_agent", new_callable=AsyncMock)
    @patch.object(gate, "consume_approval", new_callable=AsyncMock)
    async def test_database_failure(self, consume, run):
        consume.side_effect = RuntimeError("Database unavailable")

        with self.assertRaises(RuntimeError):
            await gate.execute_approved_workflow("id", "user")

        run.assert_not_awaited()


if __name__ == "__main__":
    unittest.main()
