"""Self-funding labour: meter agent cost, score paid work, enforce the cap.

The human maintainer is the merchant of record. This package never holds
credentials, never moves money, and never submits anything externally.
"""
from amni.self_funding.core import (
    APPROVAL_FLAGS,
    APPROVED_MONTHLY_CAP_USD,
    AUTONOMOUS_ACTIONS,
    NEVER_AUTONOMOUS,
    JobCandidate,
    JobDecision,
    Ledger,
    LedgerEntry,
    LedgerSummary,
    TreasuryPolicy,
    action_is_autonomous,
    evaluate_job,
    rank_jobs,
    sweep_plan,
)

__all__ = [
    "APPROVAL_FLAGS",
    "APPROVED_MONTHLY_CAP_USD",
    "AUTONOMOUS_ACTIONS",
    "NEVER_AUTONOMOUS",
    "JobCandidate",
    "JobDecision",
    "Ledger",
    "LedgerEntry",
    "LedgerSummary",
    "TreasuryPolicy",
    "action_is_autonomous",
    "evaluate_job",
    "rank_jobs",
    "sweep_plan",
]
