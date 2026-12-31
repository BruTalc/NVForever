"""tools/capture/creature_pace: the in-game scripts' shape, the log reader and the rule."""
import importlib.util
import re
import statistics as st
import sys
import tempfile
import unittest
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "creature_pace"


def load(name, alone=True):
    """Under a name of its own: casino_luck has a make_scripts too."""
    spec = importlib.util.spec_from_file_location(f"creature_pace_{name}" if alone else name, FOLDER / f"{name}.py")
    m = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = m
    spec.loader.exec_module(m)
    return m


fights = load("fights", alone=False)
powers = load("powers", alone=False)
hits, make_scripts = load("hits"), load("make_scripts")
rule = load("rule", alone=False)
replay = load("replay", alone=False)
walkback = load("walkback", alone=False)
sixty = load("sixty", alone=False)
fresh = load("fresh")
recount = load("recount")


class Scripts(unittest.TestCase):
    def test_every_job_is_written(self):
        for job, cases in (("trial", 2), ("swap", 9), ("rest", 9), ("pin", 12), ("pintrial", 2), ("chance", 8)):
            with tempfile.TemporaryDirectory() as d:
                make_scripts.main(d, job)
                udf = Path(d) / "Data/NVSE/user_defined_functions"
                put = (udf / "lk_put.gek").read_text("ascii")
                self.assertEqual(put.count("GetFormFromMod"), cases, job)
                self.assertEqual((udf / "lk_pin.gek").exists(), job in ("pin", "pintrial", "chance"), job)


class Reader(unittest.TestCase):
    def test_a_gap_and_its_swing(self):
        log = ["CASE|1.0|0|Gecko|0|2|0|100|0|0|1", "BLOW|2.0|0|0|84.0|0|0|100.000|30|1", "CLIP|2.0|0|2",
               "POS|2.0|0|0|0|84|0|100.000", "POS|2.9|0|0|0|130|0|101.100", "ST|3.0|0|-1|0|0|0|0|130.0|0|101.210", "POS|4.0|0|46|0|130|0|102.300",
               "BLOW|4.0|0|0|84.0|0|0|102.400|30|9", "CLIP|4.0|0|2", "MSG|4.5|0|1", "BLOW|5.0|0|0|84.0|0|0|104.000|30|12"]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.log"
            p.write_text("\n".join(log))
            _, out = fights.gaps(p)
        (g,) = out["0"]   # the second gap has a message box in it
        self.assertAlmostEqual(g["gap"], 2.4)
        self.assertAlmostEqual(g["swing"], 1.21)


class Hits(unittest.TestCase):
    def test_hits_and_damage_per_minute(self):
        log = ["CASE|1.0|0|Gecko|0|2|0|100|0|0|1", "BLOW|2.0|0|0|84.0|0|0|100.0|30|1", "HIT|2.2|0|0|0|0|30.0", "BLOW|4.0|0|0|84.0|0|0|102.0|30|9",
               "BLOW|6.0|0|0|84.0|0|0|104.0|30|9", "MSG|6.5|0|1", "BLOW|8.0|0|0|84.0|0|0|109.0|30|9"]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.log"
            p.write_text("\n".join(log))
            n, hit, gap, _, damage = hits.line(hits.rows(p)["Gecko"])
        self.assertEqual((n, hit, gap, damage), (2, 1, 2.0, 450.0))


class Replay(unittest.TestCase):
    def test_a_blow_waits_for_the_way_back(self):
        log = ["CASE|1.0|0|Mole Rat, spore carrier style|0|2|0|100|0|0|1", "BLOW|2.0|0|0|110.0|0|0|100.0|30|1", "CLIP|2.0|0|2"]
        log += [f"POS|2.0|0|0|0|{170 - 20 * t}|0|{100 + t}" for t in range(5)]
        log += ["BLOW|5.0|0|0|110.0|0|0|103.0|30|9", "CLIP|5.0|0|2", "BLOW|6.0|0|0|150.0|0|0|104.0|30|9", "CLIP|6.0|0|2"]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.log"
            p.write_text("\n".join(log))
            ((_, real, model, far, beyond),) = replay.replay(p, n=20)
        self.assertEqual(real[0], 3.0)
        self.assertEqual(model[:20], [3.0] * 20)   # 110 units at 3 s, an attack chance of 100
        self.assertEqual((max(far), len(far), beyond), (150.0, 3, 1))


class Sixty(unittest.TestCase):
    def test_gap_push_and_frame_rate_of_a_case(self):
        log = ["CASE|1.0|0|Gecko|0|2|0|100|0|0|1"] + [f"FPS|{t}.5|0|60.0|{t}|100000" for t in range(1, 9)]
        log += [f"BLOW|{2 * i + 2}.0|0|0|84|{80 * i}|0|{100 + 2 * i}.0|30|1" for i in range(4)] + ["END|9.0|0|3"]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.log"
            p.write_text("\n".join(log))
            c, r = sixty.case(p, "Gecko"), sixty.rates(p)
        self.assertEqual((c["n"], c["gap"], c["push"], c["clock"]), (3, 2.0, 80.0, 1.0))
        self.assertEqual(r, {"Gecko": [60.0] * 8})


class Variables(unittest.TestCase):
    def test_every_variable_is_declared_before_its_use(self):
        """xNVSE refuses a script with an undeclared one; job fresh stopped on that (lk_start.gek, rFn)."""
        for job in ("trial", "swap", "rest", "pin", "pintrial", "chance", "sixty", "fresh", "freshtrial"):
            with tempfile.TemporaryDirectory() as d:
                make_scripts.main(d, job)
                for f in Path(d).rglob("*.gek"):
                    known = set()
                    for line in f.read_text("ascii").splitlines():
                        line = re.sub(r'"[^"]*"', "", line)
                        if m := re.match(r"\s*(?:int|float|ref|string_var|array_var) (\w+)", line):
                            known.add(m[1])
                        for name in re.findall(r"\blet (\w+)|\bCall (\w+)|\b([rs][A-Z]\w*)\b", line):
                            self.assertIn("".join(name), known, f"{job} {f.name}: {line}")


class Fresh(unittest.TestCase):
    def test_a_gap_with_the_player_put_back_does_not_count(self):
        log = ["CASE|1.0|0|Gecko|0|2|0|100|0|0|1"]
        for i in range(4):
            log += [f"BLOW|{2 * i + 2}.0|0|0|84|{80 * i}|0|{100 + 2 * i}.0|30|1", f"CLIP|{2 * i + 2}.0|0|2"]
        log += [f"POS|{t}.0|0|{40 * t - 84}|0|{40 * t}|0|{100 + t}" for t in range(7)] + ["RESET|4.002|0|1"]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.log"
            p.write_text("\n".join(log))
            rows = fresh.fights(p)["Gecko"]
        self.assertEqual([r[0] for r in rows], [2.0, 2.0])   # the gap from 4 s on is left out
        self.assertTrue(all(r[3] for r in rows))
        self.assertEqual(fresh.followed(rows, "Gecko"), (0, 2))

    def test_an_attack_that_goes_on_before_the_next_position_counts(self):
        way = [(0, 50), (.45, 50)]   # the key is at 0.53 s, the next position would come at 0.9 s
        rows = [(.55, False, way, 0)]
        self.assertEqual(fresh.followed(rows, "Gecko"), (0, 0))
        self.assertEqual(fresh.followed(rows, "Gecko", True), (1, 1))
        self.assertEqual(fights.at_key([(10., 1), (10.45, 2)], 10., .53), (10.45, 2))


class Recount(unittest.TestCase):
    def test_a_blow_at_the_key_counts_though_no_position_comes_before_the_next(self):
        log = ["CASE|1.0|0|Gecko, pinned|0|2|0|100|0|0|1", "POS|1.9|0|50|0|0|0|99.95", "BLOW|2.0|0|0|50|0|0|100.0|30|1", "CLIP|2.0|0|2", "POS|2.4|0|50|0|0|0|100.45",
               "BLOW|2.5|0|0|50|0|0|100.54|30|1", "CLIP|2.5|0|2", "POS|2.6|0|50|0|0|0|100.6", "BLOW|4.0|0|0|50|0|0|102.0|30|1", "CLIP|4.0|0|2", "POS|4.1|0|50|0|0|0|102.1"]
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x.log"
            p.write_text("\n".join(log))
            rows = list(recount.read(p.as_posix()))
        self.assertEqual([round(r["gap"], 2) for r in rows], [.54, 1.46])
        self.assertEqual([r["apart"] for r in rows], [50, 50])
        self.assertTrue(all(r["held"] and r["moved"] == 0 for r in rows))


class WalkBack(unittest.TestCase):
    def test_speed_between_two_moments(self):
        way = [(t / 10, 5.0 * t, 0.0, 100.0) for t in range(11)]
        self.assertAlmostEqual(walkback.speed(way, .2, .8), 50.0)
        self.assertIsNone(walkback.speed(way, .2, .21))


class Powers(unittest.TestCase):
    def test_a_share_for_a_clip_it_has(self):
        self.assertEqual(powers.rule("Deathclaw", "Deathclaw"), 55)
        self.assertEqual(powers.rule("Mole Rat", "Radroach"), 30)
        for body, style in (("Gecko", "Deathclaw"), ("Green Gecko", "Green Gecko"), ("Deathclaw", "Mole Rat"), ("Mole Rat", "Night Stalker"), ("Mole Rat", "Liberty Prime")):
            self.assertEqual(powers.rule(body, style), 0, (body, style))


class Rule(unittest.TestCase):
    def test_an_attack_chance_of_0_is_never(self):
        self.assertEqual(rule.gaps("Mole Rat", "Unaggressive"), [])

    def test_the_gaps_follow_the_clip_and_the_hold(self):
        g = rule.gaps("Mole Rat", "Liberty Prime", n=4000)
        self.assertEqual(min(g), .8)                       # at the key
        self.assertLessEqual(max(g), .8 + 1.5 + 1e-9)      # one Hold Timer after it, no more
        self.assertFalse([x for x in g if 1. <= x < 1.12])  # never while its swing plays out
        self.assertGreater(st.mean(rule.gaps("Mole Rat", "Liberty Prime", again=True, n=4000)), st.mean(g))


if __name__ == "__main__":
    unittest.main()
