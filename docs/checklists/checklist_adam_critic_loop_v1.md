# Haven angels: self-graded turns that learn from wins and losses (v1)
- [x] `helium/env/critic.gold` -> `env/critic.amni`: figures and rounding-aware grounding (code spans skipped), last turn per person (`hold`/`held`), delivery grade, follow-up check, reflection with a veto.
- [x] `helium/critic_test.gold` -> `critic_test.amni`: 12/12.
- [x] `helium/amem/skills.gold` v2: pitfall kind, wins/losses, `credit`, retirement, recalled keys. `skills_test` 22/22.
- [x] Grade prompt picked on an 18-case eval against the 27B judge (14/18), seeing tool names but not results. Honest "could not get it" replies pass after trying the right tool or for private things. Lazy no-lookup refusals, bare commands and advice-instead-of-doing fail.
- [x] Reflection prompt eval: real misses give general lessons; private requests veto or teach "decline plainly". A second check drops lessons that would seek a person's location, identity or contact details, and a vetoed loss costs no skill a loss.
- [x] `haven_angel.amni`: grounding nudge (sources = system facts + messages + tool results), one grade nudge sized to the tool budget, up to two grounding nudges (the nudge text never counts as a source), budget-path rewrite, one shared verdict tail for chat and game turns, follow-up credit only when the review confirms a miss.
- [x] Replays on live servers (Adam 8807, judge 8797): full two-pass 22/22 clean on every round (0 off topic, 0 leaks, 0 forbidden, 0 no-reply). Game turns are graded, and their lessons refine across tries until the bot stops early on a dead game. The second nudge removed invented time limits. Recalled privacy lessons win the repeat locate case. Pullups went from 0/3 to 3/3 wins in focused runs.
- [x] Deploy to adam-angel and ami-angel (selftest ok, listening in 22 channels).
- [ ] Open: single-digit figures and ranges ("8-9 minute mile") are not checked; small numbers count as grounded when they appear anywhere in the sources.
