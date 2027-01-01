# How a blast's damage falls off with distance

What share of an explosion's damage is left at each distance, and from which point of the body the
original measures. What came out is in [combat-rules.md](../../../docs/spec-notes/combat-rules.md) §11,
"Blast damage and distance"; the printed output behind it is in [counts/](counts/).

| File | What it is |
|---|---|
| `make_scripts.py` | writes the in-game scripts of a job; its header explains every log line |
| `run_original.py` | plays them in a copy of the original, with [creature_dt](../creature_dt/README.md)'s runner |
| `analyze.py` | prints every blast of a log and how far it is from the rule |
| `counts/original-1.txt` | its output with `--public` for the first run |
| `counts/original-2-own.txt` | the same for the second run, in the original |
| `counts/nvforever-516e5a728b-own.txt`, `counts/nvforever-7655952bbd-own.txt` | the same scripts in NVForever, with the rule and before it |

The scripts use script functions only. They read and patch no game program, nor its memory.

## The first run

December 31, 2026, 3:56 to 4:02 PM US Eastern, one Windows 11 PC that nobody was using. Fallout: New Vegas
1.4.0.525 (Steam, unmodified), English, xNVSE 6.4.8, JIP LN NVSE 57.30 with every game patch off, no other plugin.
Place: the Searchlight Airport runway, WastelandNV 37000, -117160, Normal. Three starts of the game (job `falloff`),
one for each target: the player, an NCR trooper (FE239) and a giant radscorpion (14F401), the last two held 1,000
units north of the player. Each stands still with nothing worn.

An invisible marker is moved to an offset from the target's feet; 0.7 seconds later the explosion is placed on it with `PlaceAtMe`,
and the script reads the Health lost and JIP's `GetHitBaseWeaponDamage`, the damage before armor. `SetExplosionTraitNumeric` gives
the frag grenade's explosion a damage and a radius of our own for that session, and no push. The log has the
explosion's own place, which was the marker's every time.

| Sweep | Direction | Radius | Damage |
|---|---|---|---|
| 0 | east, 60 units up | 400 | 100 |
| 1 | straight up from the feet | 400 | 100 |
| 2, 3, 4 | north, west, northeast, 60 up | 400 | 100 |
| 5 | east, 10 up | 400 | 100 |
| 6, 7 | east, 60 up | 200, 800 | 100 |
| 8 | east, 60 up | 400 | 50 |
| 9, 10 | east, 60 up: the frag grenade, the frag mine | their own | their own |

- `counts/original-1.txt` gives sweeps 9 and 10 as parts of the radius, without lengths, and leaves out the check lines and the Health the
  radscorpion lost after its armor, because they would give values of the game's records away (CONTRIBUTING rule 8). The line under
  each target counts every blast: the largest gap from the rule and the number on the wrong side of the radius.
- The radscorpion was still being moved when its first blast went off. That blast is marked and not counted.
- A first try started nothing: a file was missing from the folder the scripts were copied to.
- `FalloutNV.exe` SHA-256: `3a87f92f011e5dc9179ddf733cf08be2b39ea6e5b7a8a9e3a9a72dafcc1b104d`

## The second run: center to past the edge, and NVForever

December 31, 2026, the same PC, place and targets, nobody using it. Job `own`: the frag grenade's explosion and the frag mine's at their own damage
and radius, with no push, 10 units above the feet and eastward; 7 and 6 blasts for each target. In each game 39 blasts. Times are US Eastern.

| Game | Time | Largest gap: player | NCR trooper | Giant radscorpion | Wrong side of the radius |
|---|---|---|---|---|---|
| The original, set up as in the first run, a start for each target | 8:09 to 8:10 PM | 0.00000 | 0.00000 | **0.00142** | 0 |
| NVForever with the rule, 516e5a728b | 8:32 PM | 0.00000 | 0.00000 | 0.00000 | 0 |
| NVForever before it, 7655952bbd | 8:14 PM | 0.25000 | 0.27762 | 0.48115 | 4 |

- **The radscorpion in the original misses the limit of 0.001 set below before the run**, with one blast of 11: the mine's at 0.842 of its radius.
  It did not stand quite still, a few units to either side from one blast to the next. Having moved by less than a thousandth of the radius between
  the script's reading and the hit would be enough for that gap. That this is the cause is a guess; it was not checked. The limit stays as it was.
- Before the rule, the player's first three grenade blasts came in as 80 to 88 small losses each instead of one. Why is not known, so those three
  shares are less certain. The public output doesn't show the number of losses.
- The column `old` in the output is the old line measured from the feet. The old build measured to the nearest part of the body, so its own
  shares differ from that column.
- `nvforever.exe` SHA-256: with the rule `ed2b22c4e91a26f59748988129aeea994d393aea055ff8296f39d23a3f6a4f53`, before it
  `4ac1f26d0ba3f04a2bbf94806cffe5258ec071d5170657b8700e67d90898abb5`. `FalloutNV.exe` as above.

## Repeating it

In the original, with a copy of the game as [casino_luck](../casino_luck/README.md) describes (steps 1 to 4), about 6 minutes:

```
python tools/capture/blast_falloff/run_original.py C:\BlastFalloff try falloff
python tools/capture/blast_falloff/analyze.py C:\BlastFalloff\creaturedt-falloff-1.log C:\BlastFalloff\creaturedt-falloff-2.log C:\BlastFalloff\creaturedt-falloff-3.log
```

**What counts as agreement**: the largest gap from the rule is under 0.001, and no blast is on the wrong side of the radius.

In NVForever, whose blasts don't take `SetExplosionTraitNumeric`'s damage and radius, use the job `own`, the frag grenade and the frag mine
on the same three targets, from the center to past the edge, about a minute and a half. It also runs in the original, with `run_original.py`:

```
python tools/capture/blast_falloff/make_scripts.py OUT own moveto
nvforever.exe --play --cell 9,-29 --data "<Data>" --mod-layer "OUT\Data" --window windowed --size 1280x720
```

with the environment creature_dt's README gives. The log is `<home>\mods\GameRoot\creaturedt.log`.
