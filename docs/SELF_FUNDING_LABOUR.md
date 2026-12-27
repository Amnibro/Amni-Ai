# Self-funding labour: selling agent work to pay for agent usage

**Chosen route (maintainer, 2026-12-26): sell the agent's labour, under
bounded autonomy with a human-set budget cap.**

The agent cannot hold money, open accounts, or sign platform terms. The
human maintainer is always the merchant of record. This system only:

1. **Meters** what agent runs cost (`amni/self_funding`, `scripts/self_funding.py`).
2. **Scores** paid tasks and refuses work that does not clear its own cost.
3. **Enforces the cap** — no cap set, no autonomous spend (fail-closed).
4. **Splits** recorded income on paper: replenish the treasury up to the
   cap first, the rest is the human's. Moving money is a human action.

## Where the work comes from

Sell verifiable, test-backed labour — the thing this repo already proves
(sandbox-run code, tests as the acceptance bar):

| Channel | Shape | Notes |
|---|---|---|
| Paid GitHub bounties (e.g. Algora, IssueHunt) | Per-issue payout on merge | Public work, public proof; payout to the account holder |
| Direct OSS audits | Fixed-fee review + fix with tests | Outreach and terms are human-approved, per engagement |
| Security bounties (established platforms) | Per-finding payout | Follow each programme's disclosure rules exactly; no probing outside scope |

Rules for every channel:

- Disclose AI assistance wherever the platform or client requires it;
  never claim human credentials, licences, or availability the human
  does not have.
- Never pay an upfront fee to "unlock" work — the gate rejects it as a
  scam marker (`paid-upfront-fee`).
- Respect each repo's licence and each platform's terms. Selling this
  labour is the maintainer's own commercial offering; Amni's original
  work is CC BY-NC, so third parties may not resell it.
- Taxes, invoicing, and payout accounts are the human's.

## The loop

```
discover task -> score (gate) -> reproduce locally -> fix + tests
  -> draft submission (stops here) -> HUMAN submits -> payout to human
  -> human records income -> sweep: replenish cap, rest to human
```

Every step up to the draft is autonomous inside the cap: research,
clone/reproduce, patch, run tests, meter its own cost, draft the
submission text. Everything that leaves the machine or binds/moves
money is **never autonomous at any cap**:

- submit a bid or application
- send outreach or email
- open a pull request on someone else's repo
- accept platform terms
- move money or request a payout
- spend above the cap
- represent identity or credentials

## The gate (numbers, not vibes)

A job is accepted for autonomous work only when all hold:

- `expected_value = payout x success_probability` (honest probability)
- `expected_net = expected_value - est_agent_cost - human_review_time_cost > 0`
- `expected_value / est_agent_cost >= min_margin_multiple` (default 3x)
- estimated cost authorised under the cap
- no approval flags (`needs-nda`, `needs-identity-check`,
  `unclear-licence`); flagged jobs route to `needs_approval`, not reject

Worked example: $100 bounty, 50% honest success chance, $5 estimated
agent cost → EV $50, net $45, margin 10x → **accept**.
$20 bounty, same odds and cost → EV $10, margin 2x → **reject**: the
run would likely cost more than it earns.

Break-even rule of thumb: do not touch a task unless
`payout x probability >= 3 x (agent cost + priced human time)`.

## Setting the cap

**Maintainer-approved (2026-12-26): $50/month ceiling, $0 target.**

The target is zero: most of the setup already exists locally (Adam,
hardware, tooling), so a job absorbed by that setup costs the treasury
nothing — `uses_existing_setup` jobs score at $0 agent cost, are always
authorised, and rank ahead on net. The $50 is a backstop ceiling for
work local setup cannot absorb, not a budget to spend down to.
Explicitly setting the cap to `0` still fails closed for paid spend;
$0 spend is authorised at any cap.

```bash
export AMNI_TREASURY_MONTHLY_CAP_USD=50     # ceiling (approved default if unset)
export AMNI_TREASURY_PER_JOB_CAP_USD=0      # 0 = no separate per-job limit
export AMNI_TREASURY_TARGET_USD=0           # target spend: zero, local-first
export AMNI_TREASURY_MIN_MARGIN=3           # optional, default 3
export AMNI_TREASURY_HUMAN_RATE_USD=0       # optional: price review time
```

## Day-to-day commands

```bash
python scripts/self_funding.py balance
python scripts/self_funding.py add-cost 1.25 --category cursor_usage --job b123
python scripts/self_funding.py evaluate job.json     # accept / needs_approval / reject
python scripts/self_funding.py authorize 4.00        # inside the cap?
python scripts/self_funding.py add-income 150 --category algora --job b123
python scripts/self_funding.py sweep                 # replenish cap, rest to human
```

Ledger file: `logs/self_funding/ledger.jsonl` (append-only JSONL,
gitignored with `logs/`). `covers_own_cost` in `balance` is the moment
recorded labour income has fully paid for recorded agent usage — the
definition of "the agent pays for itself" used here.

## What this is not

- Not passive income, not speculation, not paid promotion or engagement
  farming. Income is per delivered, tested task or it is zero.
- Not autonomous contracting. Raising the cap widens how much the agent
  may *spend working*; it never widens what it may *submit, send, or pay*.
