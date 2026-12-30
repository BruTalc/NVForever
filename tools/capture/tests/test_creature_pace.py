"""tools/capture/creature_pace: the in-game scripts' shape, the log reader and the rule."""
import importlib.util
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
hits, make_scripts, rule = load("hits"), load("make_scripts"), load("rule")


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
