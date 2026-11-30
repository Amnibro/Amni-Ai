# Haven angels: self-learned skills on PTEX + spherical recall (v1)
- [x] Measure the concept sphere for task matching: plain centroid cosine cannot tell tasks apart (weather vs Helium hello world 0.97); per-word spherical recall (20 nearest nodes + tangent links, recall@20 0.85) can.
- [x] `helium/amem/sphere.gold` -> `amem/sphere.amni`: npz/zip64 + deflate reader, word table, unit positions, level-1024 cells, tangent links, corpus counts; `node_of`, `count_of`, `cell`, `radius`, `tangent`, `near`. Loads in 0.07 s.
- [x] `helium/sphere_test.gold` -> `sphere_test.amni`: 15/15 (cells match the Python build, sell/sold tangent, joke/punchline neighbors, weather/python apart).
- [x] `helium/amem/skills.gold` -> `amem/skills.amni`: content words with multiword lemmas, word match by exact/stem/spherical recall, task score, category = rarest word's level-64 cell + word, `learn` (patches a near-identical skill instead of duplicating, refuses failed outcomes), `recall` (top 3 at score 0.35+, game skills only in their own game).
- [x] `helium/skills_test.gold` -> `skills_test.amni`: 17/17.
- [x] `haven_angel.amni`: recall into the per-message prompt (cached prefix untouched), recalled game skills passed to `act`, `did` trail from successful tools and finished `act` runs, learning after the reply passes review.
- [x] Replays: full two-pass 22/22 clean (0 off topic, 0 leaks, 0 forbidden); focused three-pass 15/15 with FDNY and pullups searching every pass, one skill each learned then patched, recall on later passes. Pass 2 no longer answers from an old result. An "I don't know" reply with no lookup yet now gets one nudge to search.
- [x] Deploy to adam-angel and ami-angel.
