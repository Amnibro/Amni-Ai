"""Self-funding labour: ledger, cap gate, job scoring, autonomy lists."""
import tempfile
import unittest
from pathlib import Path

from amni.self_funding import (
    Ledger,
    TreasuryPolicy,
    action_is_autonomous,
    evaluate_job,
    rank_jobs,
    sweep_plan,
    JobCandidate,
)


class TestLedger(unittest.TestCase):
    def test_balance_and_covers(self):
        with tempfile.TemporaryDirectory() as td:
            led = Ledger(Path(td) / "ledger.jsonl")
            self.assertFalse(led.summary().covers)
            led.add_cost(2.50, job_id="j1")
            led.add_cost(1.50)
            led.add_income(10.00, job_id="j1")
            s = led.summary()
            self.assertEqual(s.total_cost_usd, 4.00)
            self.assertEqual(s.total_income_usd, 10.00)
            self.assertEqual(s.net_usd, 6.00)
            self.assertTrue(s.covers)

    def test_round_trip_entries(self):
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "l.jsonl"
            Ledger(p).add_income(25.0, category="algora", job_id="b1")
            entries = Ledger(p).entries()
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0].category, "algora")
            self.assertEqual(entries[0].job_id, "b1")


class TestPolicy(unittest.TestCase):
    def test_fail_closed_without_cap(self):
        ok, why = TreasuryPolicy().authorize_spend(1.00, 0.0)
        self.assertFalse(ok)
        self.assertIn("fail-closed", why)

    def test_within_and_over_cap(self):
        pol = TreasuryPolicy(monthly_cap_usd=50.0, per_job_cap_usd=10.0)
        self.assertTrue(pol.authorize_spend(5.0, 40.0)[0])
        self.assertFalse(pol.authorize_spend(11.0, 0.0)[0])   # per-job cap
        self.assertFalse(pol.authorize_spend(5.0, 46.0)[0])    # monthly cap

    def test_env_policy(self):
        pol = TreasuryPolicy.from_env({
            "AMNI_TREASURY_MONTHLY_CAP_USD": "50",
            "AMNI_TREASURY_PER_JOB_CAP_USD": "10",
        })
        self.assertEqual(pol.monthly_cap_usd, 50.0)
        self.assertEqual(pol.per_job_cap_usd, 10.0)

    def test_approved_default_cap_and_explicit_zero(self):
        self.assertEqual(TreasuryPolicy.from_env({}).monthly_cap_usd, 50.0)
        self.assertEqual(TreasuryPolicy.from_env({}).target_monthly_spend_usd, 0.0)
        ok, _ = TreasuryPolicy.from_env(
            {"AMNI_TREASURY_MONTHLY_CAP_USD": "0"}
        ).authorize_spend(1.00, 0.0)
        self.assertFalse(ok)

    def test_zero_spend_always_authorised(self):
        ok, why = TreasuryPolicy().authorize_spend(0.0, 0.0)
        self.assertTrue(ok)
        self.assertIn("zero spend", why)


def _job(**kw):
    base = dict(
        title="fix flaky test", source="algora", payout_usd=100.0,
        success_probability=0.5, est_agent_cost_usd=5.0,
    )
    base.update(kw)
    return JobCandidate(**base)


class TestJobGate(unittest.TestCase):
    def setUp(self):
        self.pol = TreasuryPolicy(monthly_cap_usd=100.0, min_margin_multiple=3.0)

    def test_accept_at_margin(self):
        d = evaluate_job(_job(), self.pol)  # EV 50, cost 5 -> 10x
        self.assertEqual(d.verdict, "accept")
        self.assertEqual(d.expected_value_usd, 50.0)
        self.assertEqual(d.expected_net_usd, 45.0)

    def test_reject_thin_margin(self):
        d = evaluate_job(_job(payout_usd=20.0), self.pol)  # EV 10, cost 5 -> 2x
        self.assertEqual(d.verdict, "reject")

    def test_reject_negative_net(self):
        d = evaluate_job(_job(payout_usd=8.0, success_probability=0.5), self.pol)
        self.assertEqual(d.verdict, "reject")

    def test_reject_upfront_fee_flag(self):
        d = evaluate_job(_job(flags=("paid-upfront-fee",)), self.pol)
        self.assertEqual(d.verdict, "reject")

    def test_nda_needs_approval_not_reject(self):
        d = evaluate_job(_job(flags=("needs-nda",)), self.pol)
        self.assertEqual(d.verdict, "needs_approval")

    def test_existing_setup_costs_zero(self):
        job = _job(uses_existing_setup=True)
        self.assertEqual(job.effective_agent_cost_usd, 0.0)
        d = evaluate_job(job, TreasuryPolicy())  # no cap, still fine at $0
        self.assertEqual(d.verdict, "accept")
        self.assertEqual(d.expected_net_usd, 50.0)

    def test_rank_accepts_first(self):
        ranked = rank_jobs([_job(payout_usd=20.0), _job()], self.pol)
        self.assertEqual(ranked[0][1].verdict, "accept")
        self.assertEqual(ranked[1][1].verdict, "reject")


class TestAutonomyAndSweep(unittest.TestCase):
    def test_action_lists(self):
        self.assertTrue(action_is_autonomous("run_tests"))
        self.assertTrue(action_is_autonomous("draft_patch"))
        self.assertFalse(action_is_autonomous("send_outreach_or_email"))
        self.assertFalse(action_is_autonomous("move_money_or_payout"))

    def test_sweep_replenishes_up_to_cap(self):
        with tempfile.TemporaryDirectory() as td:
            led = Ledger(Path(td) / "l.jsonl")
            led.add_cost(20.0)
            led.add_income(80.0)
            plan = sweep_plan(led.summary(), TreasuryPolicy(monthly_cap_usd=50.0))
            self.assertEqual(plan["net_usd"], 60.0)
            self.assertEqual(plan["replenish_treasury_usd"], 50.0)
            self.assertEqual(plan["to_human_usd"], 10.0)
            self.assertTrue(plan["covers_own_cost"])


if __name__ == "__main__":
    unittest.main()
