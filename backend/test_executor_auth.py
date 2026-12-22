import os
import unittest
from unittest.mock import patch

from backend.executor_auth import sign_executor_command, verify_executor_command


class ExecutorAuthTests(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(
            os.environ,
            {"MT5_EXECUTOR_SIGNING_SECRET": "x" * 48},
        )
        self.env.start()

    def tearDown(self):
        self.env.stop()

    def sample_intent(self):
        return {
            "id": "7c5c5c9b-18a7-4d4f-9a73-08e1f8e3b31d",
            "environment": "demo",
            "broker_server": "XMGlobalMU-MT5 2",
            "symbol": "GOLD",
            "direction": "BUY",
            "payload": {"entry": 3000.0, "stop_loss": 2990.0},
        }

    def test_signed_command_is_bound_to_worker(self):
        command = sign_executor_command(self.sample_intent(), "windows-demo-01")
        self.assertTrue(verify_executor_command(command, "windows-demo-01"))
        self.assertFalse(verify_executor_command(command, "other-worker"))

    def test_tampered_payload_is_rejected(self):
        command = sign_executor_command(self.sample_intent(), "windows-demo-01")
        command["payload"]["entry"] = 1.0
        self.assertFalse(verify_executor_command(command, "windows-demo-01"))

    def test_expired_command_is_rejected(self):
        command = sign_executor_command(
            self.sample_intent(), "windows-demo-01", ttl_seconds=-1
        )
        self.assertFalse(verify_executor_command(command, "windows-demo-01"))


if __name__ == "__main__":
    unittest.main()
