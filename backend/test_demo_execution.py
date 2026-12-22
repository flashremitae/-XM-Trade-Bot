import unittest
from decimal import Decimal

from backend.demo_execution import (
    DEFAULT_POLICY, RiskPolicy, calculate_volume, evaluate_entry_gate,
    floating_loss_guard,
)


class DemoExecutionRiskTests(unittest.TestCase):
    def test_volume_respects_half_percent_risk_and_rounds_down(self):
        result = calculate_volume(
            equity=1000, entry=2000, stop_loss=1990,
            tick_size=0.01, tick_value_loss=0.01,
            volume_min=0.01, volume_max=100, volume_step=0.01,
        )
        self.assertLessEqual(result["estimated_stop_loss_amount"], 5.0)
        self.assertEqual(result["volume"], 0.5)

    def test_rejects_minimum_lot_that_exceeds_risk_budget(self):
        with self.assertRaisesRegex(ValueError, "Minimum broker volume"):
            calculate_volume(
                equity=100, entry=2000, stop_loss=1990,
                tick_size=0.01, tick_value_loss=0.1,
                volume_min=0.1, volume_max=100, volume_step=0.1,
            )

    def test_stale_or_reference_data_fails_closed(self):
        result = evaluate_entry_gate(
            account_mode="DEMO", broker_server="XMGlobalMU-MT5 2",
            data_source="BiQuote", quote_fresh=False, candles_fresh=False,
            closed_candle_signal=True, stop_loss_present=True,
            reward_risk=2, daily_loss_amount=0, day_start_equity=1000,
            open_position_count=0,
            policy=RiskPolicy(execution_enabled=True),
        )
        self.assertFalse(result["approved"])
        self.assertFalse(result["execution_enabled"])

    def test_live_account_rejected_even_if_other_checks_pass(self):
        result = evaluate_entry_gate(
            account_mode="REAL", broker_server="XMGlobalMU-MT5 2",
            data_source="XM MT5", quote_fresh=True, candles_fresh=True,
            closed_candle_signal=True, stop_loss_present=True,
            reward_risk=2, daily_loss_amount=0, day_start_equity=1000,
            open_position_count=0,
            policy=RiskPolicy(execution_enabled=True),
        )
        self.assertFalse(result["approved"])
        self.assertIn("Account is not confirmed DEMO", result["reasons"])

    def test_daily_loss_lockout_and_position_limit(self):
        result = evaluate_entry_gate(
            account_mode="DEMO", broker_server="XMGlobalMU-MT5 2",
            data_source="XM MT5", quote_fresh=True, candles_fresh=True,
            closed_candle_signal=True, stop_loss_present=True,
            reward_risk=2, daily_loss_amount=20, day_start_equity=1000,
            open_position_count=2,
            policy=RiskPolicy(execution_enabled=True),
        )
        self.assertFalse(result["approved"])
        self.assertTrue(any("Daily loss" in x for x in result["reasons"]))
        self.assertTrue(any("Maximum concurrent" in x for x in result["reasons"]))

    def test_floating_loss_guard_is_alert_only(self):
        result = floating_loss_guard(equity=1000, aggregate_floating_loss=50)
        self.assertTrue(result["alert"])
        self.assertFalse(result["auto_close_enabled"])
        self.assertFalse(result["position_modification_enabled"])

    def test_entry_is_blocked_until_strategy_zone_retest_and_reaction_confirm(self):
        common = dict(
            account_mode="DEMO", broker_server="XMGlobalMU-MT5 2",
            data_source="XM MT5", quote_fresh=True, candles_fresh=True,
            closed_candle_signal=True, stop_loss_present=True,
            reward_risk=2, daily_loss_amount=0, day_start_equity=1000,
            open_position_count=0,
            policy=RiskPolicy(execution_enabled=True),
        )
        waiting = evaluate_entry_gate(**common)
        self.assertFalse(waiting["approved"])
        self.assertIn("Price has not retested the strategy entry zone", waiting["reasons"])
        self.assertIn("Retest reaction is not confirmed; do not chase price", waiting["reasons"])

        confirmed = evaluate_entry_gate(
            **common, retest_zone_valid=True, retest_confirmed=True
        )
        self.assertTrue(confirmed["approved"])

    def test_default_execution_is_off(self):
        self.assertFalse(DEFAULT_POLICY.execution_enabled)
        self.assertFalse(DEFAULT_POLICY.live_execution_enabled)


if __name__ == "__main__":
    unittest.main()
