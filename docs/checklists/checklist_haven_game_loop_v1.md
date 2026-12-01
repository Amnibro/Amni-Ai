# Haven game loop v1

Goal: Adam and Ami play a channel game the way a person would: read help, open the menus, spend their energy on earning actions, and report what really happened.

- [x] Reproduce from the live transcript: no help read, no earning actions, a false "used both free spins" report, a run cut short by a dropped connection.
- [x] `helium/env/base.amni`: `llm_step` split into `llm_body` and `llm_take` so the game loop can run the same request without blocking.
- [x] `helium/env/core.amni`: non-blocking step thinking that services the socket; cache-ordered step prompt; asker-named, past-success and probe commands allowed; path tokens rejected; late replies and edits attached to their action; RUN FACTS board; last-run record per game; done guard; page, repeat, stale and mute guards; refused list and unopened-menu list in each step; guess budget of three.
- [x] `helium/haven_angel.amni`: command-only replies routed through the game loop; RUN FACTS and the latest actions in the tool result; last-run record in the chat prompt; sharper "should have played" check; sent commands passed to the grader.
- [x] `helium/env/critic.gold`: grader reads `GAME COMMANDS SENT BY act`; `critic_test` 19/19.
- [x] `--selftest`: 27 fixtures, 0 unreadable, 9 pressable controls.
- [x] Replay `helium/env/replay_game.jsonl` against `helium/env/havoc_sim.jsonl` (three scenarios from the transcript).
- [x] Regression replay `helium/env/replay_target.jsonl`.
- [x] Repair Adam's live Havoc memory (upload path stored as a command, garbled `?stats` arguments).
- [x] Deploy to adam-angel and ami-angel.
- [x] Watch the next live game run in the journal: `env think` times, `env + late reply`, no "connection dropped". Live 2026-11-30: 22 commands, socket stayed up through 62 s thinks, net worth $10,528 to $29,234.
- [x] Post the run report as the reply (the chat model's rewrite lost the result).
- [x] Retry a command once when it answered earlier and then went silent; skip chat timestamp markup in game facts.
- [x] Second live run 2026-11-30: reply attribution in a shared channel (another player's balance was read as Adam's), command counts for the grader, color markup, cents rounding, no stuck lesson on a time or step limit.
- [x] Watch a live run on that build with another player active in the channel (another player asked for stats mid-session, no cross-attribution seen).
- [x] Prerequisite rule loop (every fish swapped for a refused shop purchase): guard only while the need is newer than the last success, and never twice in a run.
- [x] Two-speed loop: plan batches sent without a model call, hand-back on surprise, per-command totals in RUN FACTS.
- [x] Watch a live run on the two-speed build: commands per think, hand-backs, pacing against the game's rate limit (three runs 2026-11-30: 77, 52 and 67 commands; found out-of-energy replies read as success, junk prerequisite rules, full prompt re-read every step; all three fixed).
- [x] Watch a live run on the two-turn prompt and the report fix (2026-11-30: first think 12 s, later thinks about 4 s; a stats request came back with the values, graded done).
- [ ] Watch a live run that runs out of energy: the bot holds instead of repeating the command, and no junk prerequisite rules are saved.
- [x] Reasoning loop: testable claims from measured results, proven or retired by later runs (`env/claims.gold`, `claims_test.gold`, 32 checks).
- [ ] Watch claims on live runs: ideas are general and checkable, proven ones change what the planner does.
- [ ] Save each proven claim with its supporting run facts as a training row.
- [x] Thought map store: stage tables with worked / did-not-work counts, table walk without a model call (`env/tmap.gold`, 27 checks).
- [x] Game loop reads the table before each planner call and votes on every sent action.
- [x] Replay: the same goal run three times, later runs use fewer planner calls for the same or better result (two goals, 77 commands each: planner calls 13 / 9 / 6, planner seconds 86 / 57 / 48, asker's path kept 6 of 6).
- [x] Asker's words outrank the table: named commands listed each step until sent, no table path before them, goal kind written last.
- [x] Score a link by measured change toward the goal, not only by the environment accepting the command (stages `gauge` and `pay`; walk picks the best-paying link; replay: number moved 14 / 14 / 17 times per pass against 2 / 1 / 2, 6 of 6 paths).
- [ ] Credit links by distance from the move (the send that moved the number counts most) and try it on a goal whose number falls.
- [ ] Watch the table on live runs: hits, wrong links voted down, planner still explores.
- [ ] Tables for the other stages: expected result per action (surprise check), why a surprise happened, and the chat side.
