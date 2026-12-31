"""What a creature does while the player stays in reach after a left or right attack: how often it goes on at the clip's "a:" key, beside its style's attack chance, and how
long it waits when it doesn't, beside its Hold Timer. Only gaps in which every written position is in reach. Usage: python decision.py LOG [...]     (jobs pin, chance, fresh, freshtrial)"""
import sys
from fresh import BODY, REACH, STYLE, fights, split

if __name__ == "__main__":
    total = {}
    for path in sys.argv[1:]:
        for name, rows in fights(path).items():
            body, style = (name.split(",")[0],) * 2 if name.endswith(", fence") else split(name)
            if not name.endswith((", fence", "pinned")) or body not in REACH or not STYLE.get(style, (0,))[0]:
                continue
            clips, (chance, lo, hi) = BODY[body][0], STYLE[style]
            key = min(clips)[0]
            waits = [g - key for g, power, way, _ in rows if not power and all(d <= REACH[body] + 2 for _, d in way)]
            on = max(k for k, _ in clips) - key + .09
            rest = [w for w in waits if w > on]
            if hi:   # a style without a hold can't show whether a roll failed
                t = total.setdefault(chance, [0, 0])
                t[0] += len(waits) - len(rest)
                t[1] += len(waits)
            print(f"{name:42} chance {chance:3}  went on at the key {len(waits) - len(rest):2} of {len(waits):2}" + (f"; else waited {sum(rest) / len(rest):.2f} s, middle of its Hold Timer {(lo + hi) / 2:.2f} s ({len(rest)})" if rest else ""))
    for chance, (h, n) in sorted(total.items()):
        print(f"attack chance {chance:3}: went on {h} of {n} ({100 * h / n:.0f} %)")
