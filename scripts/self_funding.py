#!/usr/bin/env python3
"""Self-funding labour CLI: ledger + job gate for selling agent work.

The agent cannot hold money. Payouts land with the human maintainer;
this tool only meters cost, records reported income, scores paid tasks,
and checks spend against a human-set cap. It sends nothing and pays no one.

Cap (maintainer-approved: $50/month ceiling, $0 target, local-first):
    AMNI_TREASURY_MONTHLY_CAP_USD    default 50; explicit 0 = fail-closed
    AMNI_TREASURY_TARGET_USD         default 0  (existing setup absorbs work)
    AMNI_TREASURY_PER_JOB_CAP_USD    e.g. 10
    AMNI_TREASURY_MIN_MARGIN         e.g. 3   (default)
    AMNI_TREASURY_HUMAN_RATE_USD     e.g. 0   (price review time, optional)

Usage:
    python scripts/self_funding.py balance
    python scripts/self_funding.py add-cost 1.25 --category cursor_usage --job b123
    python scripts/self_funding.py add-income 150 --category algora --job b123
    python scripts/self_funding.py authorize 4.00
    python scripts/self_funding.py evaluate job.json
    python scripts/self_funding.py sweep
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from amni.self_funding import (  # noqa: E402
    JobCandidate,
    Ledger,
    TreasuryPolicy,
    evaluate_job,
    sweep_plan,
)

DEFAULT_LEDGER = "logs/self_funding/ledger.jsonl"


def _policy() -> TreasuryPolicy:
    return TreasuryPolicy.from_env()


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Self-funding labour ledger + job gate")
    p.add_argument("--ledger", default=DEFAULT_LEDGER)
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("balance", help="income / cost / net from the ledger")
    sub.add_parser("sweep", help="advisory split: replenish cap, rest to human")

    c = sub.add_parser("add-cost", help="record agent usage cost (USD)")
    c.add_argument("amount", type=float)
    c.add_argument("--category", default="agent_usage")
    c.add_argument("--job", default="")
    c.add_argument("--note", default="")

    i = sub.add_parser("add-income", help="record a payout the human received (USD)")
    i.add_argument("amount", type=float)
    i.add_argument("--category", default="labour")
    i.add_argument("--job", default="")
    i.add_argument("--note", default="")

    a = sub.add_parser("authorize", help="is this spend inside the human-set cap?")
    a.add_argument("amount", type=float)

    e = sub.add_parser("evaluate", help="score a job JSON file through the gate")
    e.add_argument("job_json")

    args = p.parse_args(argv)
    ledger = Ledger(args.ledger)
    policy = _policy()

    if args.cmd == "balance":
        s = ledger.summary()
        print(json.dumps({
            "income_usd": s.total_income_usd,
            "cost_usd": s.total_cost_usd,
            "net_usd": s.net_usd,
            "covers_own_cost": s.covers,
            "cost_last_30d_usd": ledger.cost_since(30),
            "monthly_cap_usd": policy.monthly_cap_usd,
        }, indent=2))
        return 0

    if args.cmd == "add-cost":
        ledger.add_cost(args.amount, category=args.category, job_id=args.job, note=args.note)
        print(f"recorded cost ${args.amount:.2f}")
        return 0

    if args.cmd == "add-income":
        ledger.add_income(args.amount, category=args.category, job_id=args.job, note=args.note)
        print(f"recorded income ${args.amount:.2f}")
        return 0

    if args.cmd == "authorize":
        ok, why = policy.authorize_spend(args.amount, ledger.cost_since(30))
        print(("AUTHORIZED: " if ok else "DENIED: ") + why)
        return 0 if ok else 2

    if args.cmd == "evaluate":
        data = json.loads(Path(args.job_json).read_text(encoding="utf-8"))
        if isinstance(data, dict) and "flags" in data:
            data["flags"] = tuple(data["flags"])
        job = JobCandidate(**data)
        d = evaluate_job(job, policy)
        print(json.dumps({
            "title": job.title,
            "verdict": d.verdict,
            "expected_value_usd": d.expected_value_usd,
            "expected_net_usd": d.expected_net_usd,
            "margin_multiple": d.margin_multiple,
            "reasons": d.reasons,
        }, indent=2))
        return 0 if d.verdict == "accept" else 1

    if args.cmd == "sweep":
        print(json.dumps(sweep_plan(ledger.summary(), policy), indent=2))
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
