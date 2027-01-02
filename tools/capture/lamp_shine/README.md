# The lamps' highlight

The numbers behind "The lamps' highlight" in
[world.md](../../../docs/spec-notes/world.md) §8.

| File | What it is |
|---|---|
| `shine.py` | draws a room from the game's files and compares eight formulas with the highlight in the pictures; `printed/shine.txt` is what it printed for all seven views |
| `compare_build.py` | compares NVForever's pictures before and after with the original's; `printed/compare_build.txt` is what it printed |
| `test_files.py` | makes the altered meshes and the plugin for the pictures |
| `count_shapes.py` | counts the shapes the highlight can reach; `printed/count_shapes.txt` is what it printed for the base game and its DLC |

The pictures, meshes and plugins are not in the repository.

## The pictures of the original

Four of each view, with the room's models at glossiness 2, 10, 60 and 2000. At 2000 the highlight is
gone, so each picture minus that one is the highlight alone.

2560x1440, no multisampling, level camera, 12:00, HUD and weapon hidden. `z` is the eye's, the
heading is in degrees.

| View | Cell | Eye x, y, z | Heading | Taken |
|---|---|---|---|---|
| `stairs` | NVDLC04DivideStartBldg | -60, 0, 480 | 0 | 2026-12-30 |
| `storage-a` | HooverDamIntODeckStorage | 5150, -21450, 33850 | 270 | 2027-01-01 |
| `storage-b` | HooverDamIntODeckStorage | 4870, -21560, 33850 | 45 | 2027-01-01 |
| `checkpoint-a` | HDCombatTest | 4560, -21685, 33775 | 270 | 2027-01-01, 2027-01-02 |
| `checkpoint-b` | HDCombatTest | 4415, -21820, 33775 | 330 | 2027-01-02 |
| `khan` | BCKhanHideout | 2101, -214, 11420 | 135 | 2027-01-02 |
| `pump` | 1EWestPumpStation | 2377, 563, 10148 | 315 | 2027-01-02 |

Steam's unmodified game (1.4.0.525, English), no mods but the test plugin, xNVSE 6.4.8 and a small
plugin of our own that types console commands (its source is in `tools/capture/luck_driver`). It
loads a save and types `tgm`, `set timescale to 1`, `set gamehour to 12`, `coc <cell>`, `tcl`,
`player.setpos` and `player.setangle` (the feet are 118 under the eye) and `tm`, then presses the
game's own screenshot key. In the last two rooms the three people are switched off with
`"<reference>".disable` before the cell is entered. `bInvalidateOlderFiles=1`, so that the altered
meshes load.

The test plugin takes the bloom out everywhere. In the storage room it makes the lamp reach
farther. In the hideout and the pump station it also gives the cell the storage room's image space
and hides what is not fixed furniture.

## The pictures of NVForever

`compare_build.py` reads, from one folder: `orig-`, `before-` and `after-` with `stairs`, `storage`,
`khan` and `pump`; `W8-S0` (the original's `stairs` without its bloom, from the test plugin);
`R5-G10` and `R5-G2000` (the original's `pump` at those glossiness values, from above); and
`before-pump-G10`, `before-pump-G2000`, `after-pump-G10` and `after-pump-G2000`.

Taken on 2027-01-02. Before is f518e2a76a, after is fc4a0333fa, but `after-khan` is 3043934430.
That commit has the same formula and a slower shader: in `stairs`, `pump` and both glossiness
pictures no pixel differs by more than 2 of 255. Views as above (`storage` is `storage-b`), a new
empty settings folder for each start, 2560x1440, no HUD:

```
nvforever --data <Data> --play --cell <cell> --hour 12 --no-voice --no-messages --size 2560x1440
```

with `tgm`, `tcl`, `tfc`, `tm`, `set timescale to 1`, `tcai`, `settfcpos` and `settfcangle` in the
console. In `storage` the player is moved behind the camera first, and in `khan` and `pump` the
three people are disabled. The four glossiness pictures use the test plugin and the altered meshes,
with `--graphics-only no-eye-adaptation,no-glow`.

## Reading the scores

A score is the share of the highlight's variation that a formula explains (R²): 1 is all of it, 0
is no better than one even brightness, and below 0 is worse. Each lamp gets one strength for the
three glossiness values. The script draws the room with the camera lined up by the plain picture
only, and gives no scores when a check of the pictures fails.

Only some of it is a blind test:

| View | Limits set before the pictures were opened ("corner" had to be the best of the eight, too) | Result of that first run |
|---|---|---|
| `checkpoint-a` | at least 0.85, and 0.05 above "pixel" | 0.763, 0.619: not reached |
| `checkpoint-b` | the same, and 0.2 above "pixel" at glossiness 60 | 0.904, 0.795: passed |
| `khan` | at least 0.85, 0.15 above "pixel", 0.3 above it at glossiness 60 | 0.799, 0.519: not reached |
| `pump` | the same as `khan` | 0.978, 0.709: passed |

The first three were judged with earlier versions of the script. It had three faults, and the
formulas did not change when they were repaired. One texture sharpness per triangle and a camera a
pixel off were found after `checkpoint-a`. `checkpoint-b` was judged without them, but it is the
same room. That models in `Fallout - Misc.bsa` were never read was found after `khan`. The scores in
`printed/shine.txt` for the first six views come from the final script, so they are not blind.
`pump` was pictured after the script was final. The version here prints less than that one (not the
fitted strengths) and gives the same scores.

In `pump` one check passed narrowly: in the picture at glossiness 2 the unaltered things are 0.767
times as bright as in the plain picture, and the limit is 0.75. The script undoes that.

"Shine/plain" is the highlight's fitted strength over the plain light's. It lies between 0.76 and
1.46, so the pictures fit a highlight as strong as the light itself, but do not prove it.

## Repeating it

Needs Python with NumPy and Pillow, 4 GB of memory and 1 to 2 minutes a view.

```
python tools/capture/lamp_shine/test_files.py <Data dir> <output folder> pump
python tools/capture/lamp_shine/shine.py <Data dir> <folder with the pictures> pump
python tools/capture/lamp_shine/compare_build.py <folder with all the pictures>
python tools/capture/lamp_shine/count_shapes.py <Data dir>
```
