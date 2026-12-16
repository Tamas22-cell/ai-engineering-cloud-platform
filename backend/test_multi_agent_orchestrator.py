
import asyncio
import unittest
from unittest.mock import patch, AsyncMock

from agents import multi_agent_orchestrator as engine


class TestMultiAgentOrchestrator(
    unittest.IsolatedAsyncioTestCase
):

    def make_state(self):
        return {
            "run_id": "test-run",
            "task": "Design a secure AI API",
            "selected_agents": [],
            "results": {},
            "traces": [],
            "final_answer": "",
        }

    @patch.object(engine, "generate_response", new_callable=AsyncMock)
    async def test_supervisor_routing(self, mock):
        mock.return_value = '["coding", "security"]'
        result = await engine.supervisor(self.make_state())

        self.assertEqual(
            result["selected_agents"],
            ["coding", "security"],
        )

    @patch.object(engine, "generate_response", new_callable=AsyncMock)
    async def test_invalid_routing_fallback(self, mock):
        mock.return_value = "invalid JSON"

        result = await engine.supervisor(self.make_state())

        self.assertEqual(
            result["selected_agents"],
            ["research", "coding", "security"],
        )
        self.assertEqual(
            result["traces"][0]["status"], "fallback"
        )

    @patch.object(engine, "generate_response", new_callable=AsyncMock)
    async def test_specialist_success(self, mock):
        mock.return_value = "Technical solution"

        result = await engine.run_specialist(
            "coding", "Build an API"
        )

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["answer"], "Technical solution")

    @patch.object(engine, "generate_response", new_callable=AsyncMock)
    async def test_specialist_failure(self, mock):
        mock.side_effect = RuntimeError("API error")

        result = await engine.run_specialist(
            "security", "Review API"
        )

        self.assertEqual(result["status"], "failed")

    @patch.object(engine, "generate_response", new_callable=AsyncMock)
    async def test_parallel_execution(self, mock):
        started = 0
        ready = asyncio.Event()

        async def response(*args, **kwargs):
            nonlocal started
            started += 1

            if started == 3:
                ready.set()

            await asyncio.wait_for(ready.wait(), timeout=2)
            return "Agent result"

        mock.side_effect = response

        state = self.make_state()
        state["selected_agents"] = [
            "research", "coding", "security"
        ]

        result = await engine.parallel_execution(state)

        self.assertEqual(len(result["results"]), 3)
        self.assertEqual(len(result["traces"]), 3)
        self.assertTrue(all(
            r["status"] == "success"
            for r in result["results"].values()
        ))

    @patch.object(engine, "generate_response", new_callable=AsyncMock)
    async def test_synthesis(self, mock):
        mock.return_value = "Final technical answer"

        state = self.make_state()
        state["results"] = {
            "coding": {
                "status": "success",
                "answer": "API implementation",
            }
        }

        result = await engine.synthesis(state)

        self.assertEqual(
            result["final_answer"],
            "Final technical answer",
        )

    @patch.object(engine, "generate_response", new_callable=AsyncMock)
    async def test_all_agents_failed(self, mock):
        state = self.make_state()

        result = await engine.synthesis(state)

        self.assertEqual(
            result["traces"][-1]["status"], "failed"
        )
        mock.assert_not_awaited()

    @patch.object(engine, "generate_response", new_callable=AsyncMock)
    async def test_complete_workflow(self, mock):
        async def response(message, **kwargs):
            if message.startswith("Select specialist"):
                return '["coding", "security"]'
            if message.startswith("Combine"):
                return "Final orchestration result"
            return "Specialist result"

        mock.side_effect = response

        result = await engine.run_multi_agent(
            "Build a secure AI platform"
        )

        self.assertEqual(len(result["results"]), 2)
        self.assertEqual(len(result["traces"]), 4)
        self.assertTrue(result["run_id"])
        self.assertGreater(result["total_duration_ms"], 0)
        self.assertEqual(
            result["final_answer"],
            "Final orchestration result",
        )


if __name__ == "__main__":
    unittest.main()
