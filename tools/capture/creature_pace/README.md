# How often creatures attack

What sets the pause between a creature's blows in the original (#9452). What came out is in
[combat-rules.md](../../../docs/spec-notes/combat-rules.md) §10.2.1 and §10.2.2; the rule built from it in
[combat-ai.md](../../../docs/design/combat-ai.md) §15.2.

| File | What it is |
|---|---|
| `make_scripts.py` | writes the in-game scripts of a job, and says what the log's lines mean |
| `fights.py` | per case and attack clip: the gaps, the swing's length, where the player is when it ends |
| `pinned.py` | the same for a player held in reach: which blows came at the `a:` key, which later |
| `threshold.py` | the distance that best splits walking back from running back |
| `arrive.py` | after a push out of reach: which attacks began as the player was back in reach, which a hold later |
| `powers.py` | the share of power attacks within reach beside the rule, and from where the others began |
| `hits.py` | how many attacks hit, and the damage per minute of game clock |
| `replay.py` | the rule replayed on a free case's log, the original's or a build's, and how far off its left and right attacks began (the reach is read from the original's own logs) |
| `chain.py` | how often the next attack begins at the `a:` key, over all attacks and over left and right ones alone |
| `sixty.py` | the pace and the push at 60 frames a second (job `sixty`) beside job `swap` |
| `stuck.py` | the left and right attacks of `chain.py`'s free cases, split by whether the blow moved the player |
| `fresh.py` | what the rule expects of job `fresh`, and the comparison once it has run |
| `decision.py` | how often a creature goes on at the key while the player stays in reach, and how long it waits otherwise |
| `recount.py` | the counts of `stuck.py` and `chain.py` made a second time by code of its own; its counts are the better ones (reach is the farthest attack, not nine in ten) |
| `recount_checks.py` | how far `recount.py`'s counts depend on where reach is drawn, the share by attack chance, and the draw of 17 blows to read by hand |
| `walkback.py` | how fast it moves on its way back, while its swing plays and after |
| `rule.py` | the rule beside the measured gaps, and two other readings of it |
| `counts/free.txt` | `fights.py` on jobs `swap` and `rest`, 2026-12-29 |
| `counts/free-before-the-fix.txt` | `fights.py` on NVForever 5fff421f6, jobs `swap` (without its last case) and `rest`, 2026-12-29 and 2026-12-30 |
| `counts/pinned-before-the-fix.txt` | `pinned.py` on NVForever 5fff421f6, job `pin`, 2026-12-30 |
| `counts/pinned.txt`, `counts/chance.txt` | `pinned.py` on job `pin`, 2026-12-29, and `chance`, 2026-12-30 |
| `counts/arrive.txt` | `arrive.py` on `swap` and `rest` |
| `counts/powers.txt` | `powers.py` on `swap`, `rest`, `pin` and `chance` |
| `counts/hits.txt`, `counts/hits-before-the-fix.txt` | `hits.py` on `swap`, `rest` and `pin`, the original and NVForever 5fff421f6 |
| `counts/replay.txt` | `replay.py` on `swap` and `rest` |
| `counts/powers-before-the-fix.txt` | `powers.py` on NVForever 5fff421f6, `swap` (without its last case), `rest` and `pin` |
| `counts/hits-156bab818.txt` | `hits.py` on this branch at 156bab818, `swap` and `rest`, 2026-12-30 |
| `counts/chain.txt` | `chain.py` on `swap`, `rest` and `pin` |
| `counts/stuck.txt` | `stuck.py` on `swap` and `rest` |
| `counts/sixty.txt` | `sixty.py`: job `sixty` beside job `swap` |
| `counts/fresh-expected.txt` | `fresh.py predict`, written before job `fresh` ran |
| `counts/fresh.txt` | `fresh.py compare`, job `fresh` (December 31, 2026) |
| `counts/decision.txt` | `decision.py`, jobs `pin`, `chance`, `fresh`, `freshtrial` |
| `counts/recount.txt` | `recount.py` on `swap`, `rest` and `pin`, then on `chance`, `fresh` and `freshtrial` |
| `counts/recount-checks.txt` | `recount_checks.py`, `ranges` and `chance` |
| `counts/by-hand.txt` | the 17 blows read by hand |
| `counts/walkback.txt` | `walkback.py` on `swap` and `rest` |
| `counts/walk-or-run.txt` | `threshold.py` on `swap` and `rest` |
| `counts/rule.txt` | `rule.py --again` on `pin` and `chance` |

Jobs: `trial` (2 cases, 1 minute), `swap` and `rest` (free player, own and swapped combat
styles), `pintrial`, `pin` (held in reach), `chance` (one body, many styles, held in reach),
`sixty` (gecko and deathclaw, free, at 60 frames a second; one run, December 30, 2026),
`fresh` (11 cases in the open, the player put back when far off or stuck, and 3 with the player's back to
a fence, at 60 frames a second; one run, December 31, 2026), `freshtrial` (one case of each kind; `fresh.py check` says whether
the scripts worked).
`swap` and `rest` as they ran held two cases called "damage 1": SetAttackDamage was meant to weaken
the push, changed nothing, and was taken out, so those are repeats. In `rest` the spore carrier slept.

To repeat one: a copy of the game with only FalloutNV.esm and HonestHearts.esm loaded, xNVSE and
JIP LN NVSE with every patch of its INI off (its defaults change how DT and DR add up).
`python make_scripts.py OUT pin`, copy `OUT/Data` over the copy's `Data`, start it and leave
it alone: the scripts load the place, run the cases, write `creaturepace.log` in the game's
folder and quit. `CHECK` lines must have 1 in the fourth field, and the log must end with `DONE`.
A `MSG` line means that a message box stopped the game for a moment; the readers leave such gaps out.

The scripts use documented script functions only. They read and patch no game program or memory.
The raw logs are not in the repository.
