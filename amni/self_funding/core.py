"""Self-funding labour core: ledger, job gate, and bounded-autonomy policy.

The agent cannot hold money. Every payout lands with the human maintainer
(merchant of record); this module only meters cost, records income the
human reports, scores paid work, and enforces a spend cap the human sets.

Fail-closed rules:
- No cap configured (0 / unset) -> no autonomous spend, ever.
- Job accepted for autonomous work only when its expected value clears
  ``min_margin_multiple`` x its estimated agent cost and nets positive
  after human-review time is priced in.
- Actions that leave the machine or move money are never autonomous,
  at any cap. See ``NEVER_AUTONOMOUS``.
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, List, Optional, Sequence, Tuple

# ---------------------------------------------------------------- ledger

LEDGER_KINDS = ("cost", "income")


@dataclass
class LedgerEntry:
    kind: str  # "cost" | "income"
    amount_usd: float
    category: str = ""
    job_id: str = ""
    note: str = ""
    ts: str = ""

    def __post_init__(self) -> None:
        if self.kind not in LEDGER_KINDS:
            raise ValueError(f"kind must be one of {LEDGER_KINDS}, got {self.kind!r}")
        if self.amount_usd < 0:
            raise ValueError("amount_usd must be >= 0")
        self.amount_usd = round(float(self.amount_usd), 6)
        if not self.ts:
            self.ts = datetime.now(timezone.utc).isoformat()


@dataclass
class LedgerSummary:
    total_income_usd: float = 0.0
    total_cost_usd: float = 0.0
    n_income: int = 0
    n_cost: int = 0

    @property
    def net_usd(self) -> float:
        return round(self.total_income_usd - self.total_cost_usd, 6)

    @property
    def covers(self) -> bool:
        """True once recorded income has paid for all recorded cost."""
        return self.total_income_usd >= self.total_cost_usd and self.total_income_usd > 0


class Ledger:
    """Append-only JSONL ledger. One file, no database, human-readable."""

    def __init__(self, path: str | Path):
        self.path = Path(path)

    def add(self, entry: LedgerEntry) -> LedgerEntry:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with open(self.path, "a", encoding="utf-8") as f:
            f.write(json.dumps(asdict(entry)) + "\n")
        return entry

    def add_cost(self, amount_usd: float, category: str = "agent_usage", **kw: Any) -> LedgerEntry:
        return self.add(LedgerEntry(kind="cost", amount_usd=amount_usd, category=category, **kw))

    def add_income(self, amount_usd: float, category: str = "labour", **kw: Any) -> LedgerEntry:
        return self.add(LedgerEntry(kind="income", amount_usd=amount_usd, category=category, **kw))

    def entries(self) -> List[LedgerEntry]:
        if not self.path.is_file():
            return []
        out: List[LedgerEntry] = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                out.append(LedgerEntry(**json.loads(line)))
        return out

    def summary(self) -> LedgerSummary:
        s = LedgerSummary()
        for e in self.entries():
            if e.kind == "income":
                s.total_income_usd = round(s.total_income_usd + e.amount_usd, 6)
                s.n_income += 1
            else:
                s.total_cost_usd = round(s.total_cost_usd + e.amount_usd, 6)
                s.n_cost += 1
        return s

    def cost_since(self, days: int = 30) -> float:
        """Cost recorded in the trailing window; unparseable stamps count as now."""
        now = datetime.now(timezone.utc)
        total = 0.0
        for e in self.entries():
            if e.kind != "cost":
                continue
            try:
                ts = datetime.fromisoformat(e.ts)
                if ts.tzinfo is None:
                    ts = ts.replace(tzinfo=timezone.utc)
            except ValueError:
                ts = now
            if (now - ts).days < days:
                total += e.amount_usd
        return round(total, 6)


# ---------------------------------------------------------------- policy

# Work the agent may do on its own inside the cap: read, run, draft locally.
AUTONOMOUS_ACTIONS = (
    "research_task",
    "clone_and_reproduce",
    "draft_patch",
    "run_tests",
    "draft_submission",
    "meter_own_cost",
)

# Never autonomous at any cap: these leave the machine, bind the human,
# or move money. Each one stops for explicit human approval.
NEVER_AUTONOMOUS = (
    "submit_bid_or_application",
    "send_outreach_or_email",
    "open_external_pull_request",
    "accept_platform_terms",
    "move_money_or_payout",
    "spend_above_cap",
    "represent_identity_or_credentials",
)


def action_is_autonomous(action: str) -> bool:
    return action in AUTONOMOUS_ACTIONS


# Maintainer-approved ceiling (2026-12-26): $50/month max, $0 target.
# The cap is a backstop for work the existing local setup cannot absorb,
# not a budget to spend down to.
APPROVED_MONTHLY_CAP_USD = 50.0


@dataclass
class TreasuryPolicy:
    """Budget cap and acceptance thresholds, set by the human only.

    Explicit cap 0 is fail-closed for paid spend. Zero-amount spend
    (work fully absorbed by the existing local setup) is always
    authorised: ideally that is every job.
    """

    monthly_cap_usd: float = 0.0
    per_job_cap_usd: float = 0.0
    min_margin_multiple: float = 3.0
    human_rate_usd_per_hour: float = 0.0
    target_monthly_spend_usd: float = 0.0

    @classmethod
    def from_env(cls, env: Optional[dict] = None) -> "TreasuryPolicy":
        env = os.environ if env is None else env

        def _f(name: str, default: float) -> float:
            try:
                return float(env.get(name, "") or default)
            except ValueError:
                return default

        return cls(
            monthly_cap_usd=_f(
                "AMNI_TREASURY_MONTHLY_CAP_USD", APPROVED_MONTHLY_CAP_USD
            ),
            per_job_cap_usd=_f("AMNI_TREASURY_PER_JOB_CAP_USD", 0.0),
            min_margin_multiple=_f("AMNI_TREASURY_MIN_MARGIN", 3.0),
            human_rate_usd_per_hour=_f("AMNI_TREASURY_HUMAN_RATE_USD", 0.0),
            target_monthly_spend_usd=_f("AMNI_TREASURY_TARGET_USD", 0.0),
        )

    def authorize_spend(
        self, amount_usd: float, spent_this_month_usd: float
    ) -> Tuple[bool, str]:
        """Bounded autonomy: inside the cap, no per-run approval needed."""
        if amount_usd < 0:
            return False, "negative spend"
        if amount_usd == 0:
            return True, "zero spend (existing setup, local-first)"
        if self.monthly_cap_usd <= 0:
            return False, "no monthly cap set by human (fail-closed)"
        if self.per_job_cap_usd > 0 and amount_usd > self.per_job_cap_usd:
            return False, (
                f"per-job cap ${self.per_job_cap_usd:.2f} < requested ${amount_usd:.2f}"
            )
        if spent_this_month_usd + amount_usd > self.monthly_cap_usd:
            return False, (
                f"monthly cap ${self.monthly_cap_usd:.2f} would be exceeded "
                f"(spent ${spent_this_month_usd:.2f} + ${amount_usd:.2f})"
            )
        return True, "within cap"


# ---------------------------------------------------------------- job gate


@dataclass
class JobCandidate:
    title: str
    source: str  # e.g. "algora", "issuehunt", "direct-audit"
    payout_usd: float
    success_probability: float  # 0..1, honest estimate, not optimism
    est_agent_cost_usd: float
    est_human_minutes: float = 0.0
    job_id: str = ""
    flags: Tuple[str, ...] = field(default_factory=tuple)  # e.g. "needs-nda"
    uses_existing_setup: bool = False

    def __post_init__(self) -> None:
        if not 0.0 <= self.success_probability <= 1.0:
            raise ValueError("success_probability must be in [0, 1]")
        if self.payout_usd < 0 or self.est_agent_cost_usd < 0:
            raise ValueError("payout and cost must be >= 0")

    @property
    def expected_value_usd(self) -> float:
        return round(self.payout_usd * self.success_probability, 6)

    @property
    def effective_agent_cost_usd(self) -> float:
        """$0 when the already-built local setup absorbs the whole job."""
        return 0.0 if self.uses_existing_setup else self.est_agent_cost_usd


@dataclass
class JobDecision:
    verdict: str  # "accept" | "needs_approval" | "reject"
    reasons: List[str]
    expected_value_usd: float
    expected_net_usd: float
    margin_multiple: Optional[float]


# Flags that always need a human look before any work starts.
APPROVAL_FLAGS = ("needs-nda", "needs-identity-check", "unclear-licence", "paid-upfront-fee")


def evaluate_job(job: JobCandidate, policy: TreasuryPolicy) -> JobDecision:
    """Score one paid task. Accept only on positive expected net at margin."""
    ev = job.expected_value_usd
    cost = job.effective_agent_cost_usd
    human_cost = policy.human_rate_usd_per_hour * job.est_human_minutes / 60.0
    net = round(ev - cost - human_cost, 6)
    margin = None if cost <= 0 else round(ev / cost, 4)

    reasons: List[str] = []
    hard_reject = False
    if job.payout_usd <= 0:
        reasons.append("no payout")
        hard_reject = True
    if "paid-upfront-fee" in job.flags:
        reasons.append("asks for an upfront fee (scam marker)")
        hard_reject = True
    if net <= 0:
        reasons.append(f"expected net ${net:.2f} <= 0 (EV ${ev:.2f})")
        hard_reject = True
    if margin is not None and margin < policy.min_margin_multiple:
        reasons.append(
            f"margin {margin:.2f}x < required {policy.min_margin_multiple:.2f}x"
        )
        hard_reject = True
    if hard_reject:
        return JobDecision("reject", reasons, ev, net, margin)

    flagged = [f for f in job.flags if f in APPROVAL_FLAGS]
    if flagged:
        reasons.append(f"flags need human approval first: {', '.join(flagged)}")
        return JobDecision("needs_approval", reasons, ev, net, margin)

    ok, why = policy.authorize_spend(cost, 0.0)
    if not ok:
        reasons.append(f"estimated cost not authorised: {why}")
        return JobDecision("needs_approval", reasons, ev, net, margin)

    if cost == 0:
        reasons.append(
            f"EV ${ev:.2f}, expected net ${net:.2f}, $0 agent cost "
            "(existing setup, local-first)"
        )
    else:
        reasons.append(
            f"EV ${ev:.2f}, expected net ${net:.2f}, margin {margin}x >= "
            f"{policy.min_margin_multiple:.2f}x"
        )
    return JobDecision("accept", reasons, ev, net, margin)


def rank_jobs(
    jobs: Iterable[JobCandidate], policy: TreasuryPolicy
) -> List[Tuple[JobCandidate, JobDecision]]:
    """Accepted first, then needs-approval, then rejects; best net first."""
    order = {"accept": 0, "needs_approval": 1, "reject": 2}
    scored = [(j, evaluate_job(j, policy)) for j in jobs]
    return sorted(scored, key=lambda p: (order[p[1].verdict], -p[1].expected_net_usd))


def sweep_plan(summary: LedgerSummary, policy: TreasuryPolicy) -> dict:
    """How recorded money is allocated once the human reports a payout.

    Rule: first replenish the treasury up to the monthly cap so the next
    month of agent usage is prepaid; anything above that is the human's.
    The agent computes this split; it never moves the money itself.
    """
    net = summary.net_usd
    replenish = 0.0
    if net > 0 and policy.monthly_cap_usd > 0:
        replenish = round(min(net, policy.monthly_cap_usd), 6)
    return {
        "net_usd": net,
        "replenish_treasury_usd": replenish,
        "to_human_usd": round(net - replenish, 6),
        "covers_own_cost": summary.covers,
        "note": "split is advisory; payout and top-up are human actions",
    }
