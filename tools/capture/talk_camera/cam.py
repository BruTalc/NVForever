# The original's talk camera: one picture before a talk and two during it, from a set distance in front of the speaker.
# Needs owb.py (tools/capture/shared_order; NVF_ORIGINAL_TEST set) and the game started with it. Runs beside this file.
#   python cam.py calibrate SAVE                     two pictures 20 degrees of heading apart
#   python cam.py talk NAME REF DIST SAVE|CELL [pc]  e.g. talk klein100 01003D42 100 owbcam1 ;  talk doc150 <ref> 150 coc:GSDocMitchellHouse
#       a third-person run has pc at the end. The player's height stays as loaded (coc:) or as saved; add z=N to set it.
#       bring: the speaker is moved DIST in front of the player instead, who stays where the save has them; turn=N puts
#       the speaker's front N degrees off the player. scale=N: setscale N on the speaker first.
#       hold: setrestrained 1, for a speaker who walks off. wake: setunconscious 0. greet: startconversation instead of activate.
#       front=180: stand behind the stored heading (Mr. House's model faces that way). The rest (wear=, set:, hat:, team, calm,
#       wheel) is what was tried to make Rex, Tabitha and ED-E talk in the test room; none of them did.
# Writes OUT/NAME-before.png, NAME-talk1.png (about 2 s in), NAME-talk2.png (about 4 s in) and a line in OUT/runs.jsonl.
import sys, re, math, json, time, shutil, os
from pathlib import Path
import owb
OUT = Path(os.environ.get('CAM_OUT', owb.O / 'camera')); OUT.mkdir(parents=True, exist_ok=True)
def ask(ref, *whats):
    """Console readings, e.g. ask('player', 'getpos x'); the number each prints."""
    f = owb.G / 'owb_con.txt'; f.unlink(missing_ok=True); res = []
    lines = owb.KEY(41, 40) + ['scof "owb_con.txt"']
    for w in whats: lines += [f'{ref}.{w}', '!wait 8']
    owb.send(lines + ['scof "owb_end.txt"', '!wait 4'] + owb.KEY(41, 40))
    text = f.read_text('latin-1') if f.exists() else ''
    res = [float(x) for x in re.findall(r'>>\s*(-?\d+(?:\.\d+)?)', text)]
    if len(res) != len(whats): sys.exit(f'wanted {len(whats)} readings of {ref}, got: {text!r}')
    return res
def place(ref): return ask(ref, 'getpos x', 'getpos y', 'getpos z', 'getangle z')
def picture(name):
    owb.shot(name); s = owb.S / (name + '.png')
    if not s.exists(): sys.exit('no picture ' + name)
    shutil.copy2(s, OUT / s.name)
def load(what):
    owb.send(['coc ' + what[4:], '!wait 600'] if what.startswith('coc:') else ['load ' + what, '!wait 450'])
def spot(who, d):
    """d units in front of someone at who = x, y, z, heading; the heading that looks back at them."""
    a = math.radians(who[3]); return who[0] + d * math.sin(a), who[1] + d * math.cos(a), (who[3] + 180) % 360
def main(a):
    if a[0] == 'calibrate':
        load(a[1]); h = ask('player', 'getangle z')[0]
        for i, t in enumerate((h - 10, h + 10)): owb.send([f'player.setangle z {t % 360:.2f}', '!wait 60']); picture(f'calibrate-{i}')
        return
    _, name, plain, d, start, *more = a; ref = f'"{plain}"'   # the original's console wants a number-only reference in quotes
    opt = {k: float(v) for k, v in (m.split('=') for m in more if '=' in m and not m.startswith(('wear=', 'set:', 'hat:')))}
    load(start); me = place('player')
    if 'scale' in opt: owb.send([f'{ref}.setscale {opt["scale"]}', '!wait 30'])
    if 'bring' in more:
        x, y, h = spot(me, float(d))
        owb.send([f'{ref}.moveto player {x - me[0]:.2f} {y - me[1]:.2f} 0', '!wait 90', f'{ref}.setangle z {(h + opt.get("turn", 0)) % 360:.2f}', '!wait 30'] + ([f'{ref}.setrestrained 1', '!wait 10', f'{ref}.moveto player {x - me[0]:.2f} {y - me[1]:.2f} 0', '!wait 30', f'{ref}.setangle z {(h + opt.get("turn", 0)) % 360:.2f}', '!wait 30'] if 'hold' in more else []))   # hold: for a speaker who walks off
        lines = ['!wait 30']
        for w in (m[5:] for m in more if m.startswith('wear=')): owb.send([f'{ref}.additem {w} 1', '!wait 30', f'{ref}.equipitem {w}', '!wait 90'])   # G: something on the head
        for w in (m[4:] for m in more if m.startswith('set:')): v, n = w.split(':'); owb.send([f'set {v} to {n}', '!wait 30'])   # D: a script variable the speaker's first line asks for
        for w in (m[4:] for m in more if m.startswith('hat:')): owb.send([f'player.additem {w} 1', '!wait 30', f'player.equipitem {w}', '!wait 90'])   # D: the player in a hat, which Rex has a line for
        if 'team' in more: owb.send([f'{ref}.setplayerteammate 1', '!wait 60'])   # D: a companion who only talks once hired
        if 'calm' in more: owb.send([f'{ref}.setav aggression 0', f'{ref}.stopcombat', '!wait 120'])   # D: a speaker with a weapon out
        if 'wake' in more: owb.send([f'{ref}.setunconscious 0', '!wait 60'])
    else:
        who = place(ref); x, y, h = spot((*who[:3], who[3] + opt.get('front', 0)), float(d))   # front=180: the model's face looks the other way (Mr. House)
        lines = [f'player.setpos x {x:.2f}', f'player.setpos y {y:.2f}', f'player.setpos z {opt.get("z", me[2]):.2f}', f'player.setangle z {h:.2f}', '!wait 90']
    owb.send(lines + (owb.KEY(33, 60) if 'pc' in more else []))      # 33 = F, first or third person
    me, who = place('player'), place(ref); picture(name + '-before')
    owb.send([f'{ref}.startconversation player GREETING' if 'greet' in more else f'{ref}.activate player', '!wait 120']); (owb.at(520, 375), owb.send(['!wait 120'])) if 'wheel' in more else None; picture(name + '-talk1'); owb.send(['!wait 60']); picture(name + '-talk2')
    run = dict(name=name, ref=plain, asked=float(d), start=start, options=more, player=me, speaker=who, apart=math.dist(me[:2], who[:2]), at=time.strftime('%Y-%m-%d %H:%M:%S'))
    with open(OUT / 'runs.jsonl', 'a') as f: f.write(json.dumps(run) + '\n')
    print(run)
if __name__ == '__main__': main(sys.argv[1:])
