# How close does the talk camera come to a creature or a robot?

The original gives every creature and robot tried the same view: about 134 units tall at the head bone, `Bip01 Head`, whatever the
speaker's size, scale and distance, and that bone a little above the middle. What NVForever does with it:
[dialogue-play.md](../../../docs/design/dialogue-play.md) §8.8. People are another rule, not settled here.

| File | What it is |
|---|---|
| `cam.py` | takes the original's pictures: one before a talk, two during it; needs [`owb.py`](../shared_order/README.md) beside it |
| `view_change.py` | the field of view and the turn between two pictures, from the background; `--test PICTURE` checks it on made pictures |
| `heights.py` | how tall the view is at the speaker, from those angles |
| `match.py` | the same height another way, and where the head bone lands, from our picture and the original's of the same spot |
| `counts/views.txt` | `view_change.py`'s lines for all 29 talks, the run's name in front |
| `counts/heights.txt`, `counts/match.txt` | the other two scripts' output |
| `counts/match-after.txt` | `match.py` again, with the changed NVForever |

`view_change.py`, `heights.py` and `match.py` need numpy, scipy and opencv-python-headless.

## How it was measured

January 2, 2027, 1:20 to 2:46 AM US Eastern, one Windows 11 PC that nobody was using. FalloutNV.exe 1.4.0.525 as Steam ships it (SHA-256
3A87F92F011E5DC9179DDF733CF08BE2B39EA6E5B7A8A9E3A9A72DAFCC1B104D), xNVSE 6.4.8, FalloutNV.esm and OldWorldBlues.esm only, no mods.
The console lines are run by [`LuckDriver-plain.cpp`](../luck_driver/README.md), which reads and changes no game code. 800x600, unless the name has `wide` (1280x720).

- **Place.** The base game's empty test room TestQAMap, the player at 2304, 7168, 8456, heading 90, looking level. The speaker is moved to
  the distance in the run's name, in front of the player and facing them, and most are held there with `setrestrained 1`. Mr. House
  stays in his penthouse and the player is put in front of him.
- **Runs.** `python cam.py talk victor400 001073E8 400 SAVE bring hold`, and so on; the picture is taken 2 and 4 seconds after `activate`.
- **Angles.** The player doesn't move, so the background changes only by the camera's turn and its field of view: `python view_change.py
  victor400-before.png victor400-talk1.png` (at 1280x720 with `--hfov 91.31`, since the original keeps the vertical angle).
  Rhonda talks as soon as she is brought, so her picture is compared with Primm Slim's from before; the third-person run `klein350pc` with `klein350`'s.
- **Changed one at a time** (Victor from 400): `scale05` and `scale15` are `setscale 0.5` and `1.5`; `turn90` turns him a quarter away. C0 is his own skeleton as a loose
  file, C4 the same with its box twice as large, C6 with the head bone 30 units higher, CX no loose file again.
- **Against NVForever.** 2:50 to 3:10 AM, main at 9cb4cd860c, `--fov 75`, 800x600, a new, empty home for each run, no mods, the same
  places in the test room (Mr. House in the Lucky 38). Muggy's talk was started with `StartConversation`, the others with `NVF_PLAY_TEST_TALK`: `python match.py OURS ORIGINAL
  victor400=0.47:109 house450=0.55:150 muggy250=0.31:52 marcus300=0.31:98 lily300=0.31:85`, the numbers from the log's `dialogue zoom: in on` lines.

The prediction was written before the pictures of five of the eleven were opened: Lily, Primm Slim, Rhonda, Yes Man and Festus. All five fit it, Lily only once her lean is allowed for (below).

- **The change, checked the same way.** January 2, 2027, 4:26 to 4:33 AM, commit 8f570fbd35, the same places: `counts/match-after.txt`, with `=0.45:134` for
  each. From that far off about half of what is matched around Muggy is the floor, so his head bone's place there counts for less than in `match.txt`.

## What the numbers say

- `heights.py` measures to the head bone of the skeleton's rest pose: 129 to 133 units for all but three runs. Marcus and Lily come out at 142 to 143,
  because they lean forward; matched against our picture, where the head is where the animation has it, they get 130 to 133. Muggy from 100 units, seen from
  steeply above, gives 121.
- With pictures from several distances, the head's distance can be fitted too. Then Victor, Klein, House and Muggy give 135 to 136 units, each with the head 7 to 12
  units further away than in the rest pose. Why is not known. NVForever uses one number, 134, to the head as drawn; against the five matched speakers
  its angle is within 2.5 %.
- Klein from 100 units: no narrowing.

## Not covered

Rex, ED-E and Tabitha started no talk in the test room. Creatures without a `Bip01 Head`, sizes other than the two above,
and split screen were not measured. The pictures and the skeletons are not here, since they are the game's.
