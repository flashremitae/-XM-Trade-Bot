import unittest
from unittest.mock import patch

from backend import main


class GuardianAlertRouteTests(unittest.TestCase):
    def test_valid_alert_is_authenticated_and_forwarded_to_owner_not_channel(self):
        payload = main.GuardianAlert(
            status="breached",
            equity=1000.0,
            floating_loss=50.0,
            threshold=50.0,
            remaining=0.0,
            limit_percent=5.0,
        )
        with patch.object(main, "authorize_bridge") as authorize, patch.object(main, "send_guardian_alert") as send:
            result = main.receive_guardian_alert(payload, "Bearer bridge-secret")
        authorize.assert_called_once_with("Bearer bridge-secret")
        send.assert_called_once()
        self.assertEqual(send.call_args.kwargs["status"], "breached")
        self.assertEqual(result["recipient"], "owner")
        self.assertFalse(result["order_execution_enabled"])

    def test_inconsistent_threshold_is_rejected(self):
        payload = main.GuardianAlert(
            status="breached",
            equity=1000.0,
            floating_loss=50.0,
            threshold=40.0,
            remaining=0.0,
            limit_percent=5.0,
        )
        with patch.object(main, "authorize_bridge"):
            with self.assertRaises(main.HTTPException) as raised:
                main.receive_guardian_alert(payload, "Bearer bridge-secret")
        self.assertEqual(raised.exception.status_code, 422)


    def test_non_five_percent_limit_is_rejected(self):
        with self.assertRaises(ValueError):
            main.GuardianAlert(
                status="breached",
                equity=1000.0,
                floating_loss=100.0,
                threshold=100.0,
                remaining=0.0,
                limit_percent=10.0,
            )


if __name__ == "__main__":
    unittest.main()
