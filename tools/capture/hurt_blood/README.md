# Blood on the screen when the player is hurt

How much blood a hit leaves on the screen, how it looks and how long it stays, in the original.
What came out is in [screen-splatter.md](../../../docs/spec-notes/screen-splatter.md) §6; the
printed output behind it is in [counts/](counts/).

| File | What it is |
|---|---|
| `make_scripts.py` | writes the in-game scripts of a job; its header explains the jobs and every log line |
| `measure.py` | counts the splats in the pictures of a job, or follows their fade |
| `fit_splats.py` | fits the game's own splat shapes to the splats that stand alone |
| `darkening.py` | checks the model against the older pictures of screen-splatter.md §5 |
| `counts/` | what they printed for each run |

The scripts use script functions only. They read and patch no game program, nor its memory. The
pictures come from a tool outside the game that takes the window's own picture as each `PIC` line
appears in the log. Pictures and raw logs are not here; the shape textures come from the reader's
own copy (`fnvtool bsa`).

## The runs

December 30, 2026, 4:45 to 5:40 PM US Eastern, one Windows 11 PC. Fallout: New Vegas (Steam,
unmodified), xNVSE 6.4.8, JIP LN NVSE 57.30 with every game patch off, only the game's own
masters, window 1002×783 (game 800×600), about 100 frames a second except where a job says
otherwise. Difficulty Normal, level 1, nothing worn.

| Job | Cases | Output in `counts/` | Remarks |
|---|---|---|---|
| `amount` | 44 | `original-amount.txt`, `original-amount-fit.txt` | |
| `kinds` | 18 | `original-kinds.txt` | the counts of the third person cases (4, 10, 16: the moving arm) and of the actor blown apart (5, 11, 17: a moving view) mean nothing; those pictures were judged by eye |
| `stream` | 2 | `original-stream.txt` | case 0 has a wall in the view from about 10 s on: only its first pictures count |
| `clock` | 4 | `original-clock-fade.txt` (`measure.py ... fade`) | |

`model-darkening.txt` is `darkening.py`'s output; it needs no run of the game.

Before these, two trial runs and the `view` job set up the place and the view; some starts of the
original ended before the first case (nothing is measured before it) and were started again.
