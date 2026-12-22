import unittest
from unittest.mock import patch

from backend import execution_queue


class ExecutionQueueTests(unittest.TestCase):
    def test_queue_claim_uses_service_role_rpc_and_worker_lease(self):
        with patch.object(execution_queue, "_rpc", return_value={"id": "abc"}) as rpc:
            result = execution_queue.claim_execution_intent("windows-demo-01", 30)
        self.assertEqual(result, {"id": "abc"})
        rpc.assert_called_once_with(
            "claim_execution_intent",
            {"p_worker_id": "windows-demo-01", "p_lease_seconds": 30},
        )

    def test_acknowledgement_rejects_order_submission_status(self):
        with self.assertRaises(ValueError):
            execution_queue.acknowledge_execution_intent(
                "abc", "windows-demo-01", "submitted", {}
            )

    def test_acknowledgement_uses_worker_identity(self):
        with patch.object(
            execution_queue, "_rpc", return_value={"status": "dry_run"}
        ) as rpc:
            execution_queue.acknowledge_execution_intent(
                "abc", "windows-demo-01", "dry_run", {"broker_verified": True}
            )
        self.assertEqual(rpc.call_args.args[0], "ack_execution_intent")
        self.assertEqual(
            rpc.call_args.args[1]["p_worker_id"], "windows-demo-01"
        )


if __name__ == "__main__":
    unittest.main()
