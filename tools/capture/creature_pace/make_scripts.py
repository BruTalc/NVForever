"""Write the in-game scripts that trace how a creature paces its attacks (issue 9452).

Usage: python make_scripts.py OUTDIR [swap|rest|trial|pin|pintrial|chance|sixty|fresh|freshtrial] [moveto]
One creature at a time on the Searchlight Airport runway against a player who stands still with nothing worn. Lines of the log (creaturepace.log):
  RUN, JIP   the versions, and JIP LN's settings that change damage (all 0 here)
  GO, WAY, DID, ITEM, CHECK   the way there and the setup; CHECK's third field is 1 when it is right
  CASE|time|case|name|...     END|time|case   DONE|time   FAIL: a case was left out
  BLOW|time|case|0|distance|player x|y|game clock, s|TimeScale|loops    GetAnimAction became 2 or 3
  HIT|time|case|0|DT|DR|loss     AGAIN: 10 s without a blow, combat started again     QUIET: 20 s without a blow     MSG: a message box was open
  STYLE|case|style form|creature damage   SetCombatStyle (0: its own style) and SetAttackDamage (0: its own damage) were called
  CLIP|time|case|mask    sent with each blow: bit n of mask (from 1) is JIP's IsAnimPlayingEx 3 n, n 1 to 23
  POS|time|case|creature x|y|player x|y|game clock, s     every 6th loop
  FPS|time|case|frames a second|game clock, s|turns     jobs sixty and fresh, once a second
  RESET|time|case|why     job fresh: the player was put back (1 too far from the start, 2 two attacks without moving, 3 off the fence); the gap it falls in doesn't count
  ST|time|case|action|attack|block|move|idle|distance|heading|game clock, s     one line each time one of the first five changes:
        GetAnimAction, IsAnimPlayingEx 3, 1 3 and 2, IsIdlePlaying
"""
import json
import sys
from pathlib import Path

NV, HH = "FalloutNV.esm", "HonestHearts.esm"
# The spore carrier's own script keeps it unconscious until the player is within 200 units: it is placed close.
CLOSE = {"Spore Carrier": 100}
BODY, HEAD = "15EF66", "15EF67"  # never worn in these jobs; the setup script asks for them
NAME = "creaturepace"
X, Y, Z = 37000, -117160, 6096   # the runway marker 13DA13 (36149, -117388, 6056 in the plugin) plus upstream's offsets 851 228 40
# The marker is a temporary reference: it exists only once its cell is loaded, so MoveTo comes after a FAR way.
FAR = [("MoveToCell", f"Player.MoveToCell rWorld {X} {Y} {Z}"), ("console cow", 'Console "cow WastelandNV 9 -29"'), ("CenterOnWorld", "CenterOnWorld WastelandNV 9 -29")]
NEAR = [("MoveTo marker", "Player.MoveTo rSpot 851 228 40"), ("SetPosEx", f"Player.SetPosEx {X} {Y} {Z}")]
S = 50   # seconds of fight in a case
OWN = 0
def pace(name, form, style=OWN, damage=0, mod=NV, secs=S):
    STYLE[name] = (style, damage)
    return (name, mod, form, 0, 2, [0], 9999, secs, 0, 100)


STYLE = {}
RATED = ("sixty", "fresh", "freshtrial")   # held at 60 frames a second
CLAW, GECKO, SPORE, MOLE = "3BC67", "14F405", "F63EE", "3A379"   # CSDeathclaw, CSNVGecko, CSSporeCarrier, CSMolerat
SWAP = [pace("Gecko", "14F3FD"), pace("Gecko, deathclaw style", "14F3FD", CLAW), pace("Gecko, spore carrier style", "14F3FD", SPORE),
        pace("Green Gecko", "D663", mod=HH), pace("Green Gecko, gecko style", "D663", GECKO, mod=HH),
        pace("Deathclaw", "14F42C"), pace("Deathclaw, spore carrier style", "14F42C", SPORE), pace("Deathclaw, mole rat style", "14F42C", MOLE),
        pace("Giant Radscorpion", "14F401")]
REST = [pace("Mole Rat", "14F404"), pace("Mole Rat, spore carrier style", "14F404", SPORE), pace("Giant Rat", "14F3FF"), pace("Cazador", "14F3FE"),
        pace("Cazador, spore carrier style", "14F3FE", SPORE), pace("Night Stalker", "14F402"), pace("Fire Gecko", "14F400"), pace("Super Mutant, sledge", "92C4E"), pace("Spore Carrier", "E60F7")]

# pin: the player is put back on their spot every loop, so a hit's push can't take them out of reach. What is left is the pace the style sets.
PIN = [pace(n + ", pinned", f, sty, mod=m) for n, f, sty, m in (("Gecko", "14F3FD", OWN, NV), ("Green Gecko", "D663", OWN, HH), ("Deathclaw", "14F42C", OWN, NV), ("Deathclaw, mole rat style", "14F42C", MOLE, NV),
       ("Giant Radscorpion", "14F401", OWN, NV), ("Cazador", "14F3FE", OWN, NV), ("Mole Rat", "14F404", OWN, NV), ("Mole Rat, spore carrier style", "14F404", SPORE, NV), ("Giant Rat", "14F3FF", OWN, NV),
       ("Night Stalker", "14F402", OWN, NV), ("Spore Carrier", "E60F7", OWN, NV))] + [pace("Spore Carrier", "E60F7")]
CLOSE["Spore Carrier, pinned"] = 100
# sixty: two free cases with the game held at 60 frames a second by an empty loop in the script (lk_rate), so the game's clock keeps real time.
SIXTY = [pace("Gecko", "14F3FD", secs=70), pace("Deathclaw", "14F42C", secs=70)]
# fresh: new fights to test the rule on, at 60 frames a second. In the open the player is put back on the start 1000 units from it, or once two attacks in a row didn't move
# them; at the fence the player's back is to the chain-link fence at 34497 -120368 (0013E81B), where the original's green gecko held them in job swap, the creature on the other side.
FRESH = [pace(n, f, mod=m, secs=80) for n, f, m in (("Gecko", "14F3FD", NV), ("Green Gecko", "D663", HH), ("Deathclaw", "14F42C", NV), ("Giant Radscorpion", "14F401", NV), ("Mole Rat", "14F404", NV),
         ("Giant Rat", "14F3FF", NV), ("Cazador", "14F3FE", NV), ("Night Stalker", "14F402", NV), ("Fire Gecko", "14F400", NV))] + [
         pace("Giant Rat, radroach style", "14F3FF", "3A382", secs=80), pace("Night Stalker, gecko style", "14F402", GECKO, secs=80),
         pace("Green Gecko, fence", "D663", mod=HH, secs=60), pace("Deathclaw, fence", "14F42C", secs=60), pace("Night Stalker, fence", "14F402", secs=60)]
# freshtrial: one case in the open and one at the fence, to see that the scripts of job fresh work
FRESHTRIAL = [pace("Deathclaw", "14F42C", secs=45), pace("Green Gecko, fence", "D663", mod=HH, secs=45)]
FENCE, FENCE_CREATURE = (34576, -120587), (122, 258)
# chance: one body, many styles, player held in place: what the style's attack chance, block chance and Hold Timer each do (rule.py).
# VCSUnaggressive 0/0, CSLibertyPrime 50/0, CSNVNightStalker 40/30, CSRadroach 70/10 with 1.5 to 3 s, CSNVGecko 60/40, CSNVCazador 90/10.
CHANCE = [pace(f"{n}, {k} style, pinned", f, sty, secs=90) for n, f, k, sty in (("Mole Rat", "14F404", "unaggressive", "F9BA4"), ("Mole Rat", "14F404", "Liberty Prime", "5932E"), ("Mole Rat", "14F404", "night stalker", "136B12"),
          ("Mole Rat", "14F404", "radroach", "3A382"), ("Mole Rat", "14F404", "gecko", GECKO), ("Mole Rat", "14F404", "cazador", "12914B"), ("Night Stalker", "14F402", "Liberty Prime", "5932E"), ("Night Stalker", "14F402", "radroach", "3A382"))]


def g(k):
    return f'Player.AuxVarGetFlt "*lk_{k}"'


def s(k, v):
    return f'Player.AuxVarSetFlt "*lk_{k}" {v}'


def call(name, pad=" "):
    return [f'{pad}let rFn := CompileScript "{name}.gek"', f"{pad}if rFn", f"{pad}  Call rFn", f"{pad}endif"]


def s_wt(v):
    return "  " + s("wt", v)


def udf(*lines):
    return "\n".join(["begin Function {}", *[" " + x for x in lines], "end", ""])


def log(line="sOut"):
    return f'WriteStringToFile "{NAME}.log" 1 "%z%r" {line}'


def pick(var, values, pad=""):
    """if/elseif chain on b setting an aux number per case."""
    out = []
    for i, v in enumerate(values):
        out += [f"{pad}{'if' if i == 0 else 'elseif'} b == {i}", f"{pad}  {s(var, v)}"]
    return out + [f"{pad}endif"]


def did(step):
    return [f'let sOut := sv_Construct "DID|%.3f|%g|{step}" t b', log()]

def main(outdir, kind="swap", first=""):
    global CASES, FAR
    if first == "moveto":
        FAR = [("MoveTo marker, far", NEAR[0][1]), *FAR]
    CASES = dict(swap=SWAP, rest=REST, trial=[(*c[:7], 12, *c[8:]) for c in SWAP[:2]], pin=PIN, chance=CHANCE, sixty=SIXTY, fresh=FRESH, freshtrial=FRESHTRIAL, pintrial=[(*c[:7], 12, *c[8:]) for c in (PIN[0], PIN[-2])])[kind]
    play = "mm == 0 || mm == 1023 || mm == 1002 || mm == 1028"
    loop = ["ref rFn = Player", 'string_var sOut = ""', *[f"int {k} = {g(k)}" for k in ("st", "ph", "b", "s")],
            f"float t0 = {g('t0')}", f"float wt = {g('wt')}", "float t = GetSessionTime", "float d = t - t0", "int mm = GetActiveMenuMode", s("st", "(st + 1)"),
            "if ph > 1", "  return", "endif",
            "if ph == 0", "  if mm == 1013", "    if (st % 600) == 45", "      CenterOnCell GSDocMitchellHouse", "    endif",
            f"  elseif {play}", f"    {s('ph', 1)}", f"    {s('t0', '(t + 4.5)')}", f"    {s('wt', 3)}", "    SetInChargen 0", "    EnablePlayerControls 1 1 1 1 1 1 1",
            '    SetNumericINISetting "fAutoVanityModeDelay:Camera" 100000',
            f'    let sOut := sv_Construct "RUN|%.3f|{NAME} {kind}|%g|%g" t (GetNVSEVersionFull) (GetPluginVersion "JIP LN NVSE")', "    " + log(), *call("lk_jip", "    "),
            "  elseif (st % 30) == 0", "    CloseActiveMenu", '    ClickMenuButton "MessageMenu#1" 1', "  endif", "  return", "endif",
            "int inplay = 0", f"if {play}", "  let inplay := 1", "endif",
            "if inplay == 0", "  if s == 1 || s == 4 || s == 5", f"    {s('t0', 't')}", "  endif", "  if (st % 10) == 0", '    let sOut := sv_Construct "MSG|%.3f|%g|%g" t b mm', "    " + log(), "    CloseActiveMenu",
            '    ClickMenuButton "MessageMenu#1" 1', "  endif", "  return", "endif",
            *(call("lk_rate", "") if kind in RATED else []),
            "if s == 0", "  if d < 0", "    return", "  endif",
            f"  if b >= {len(CASES)}", '    let sOut := sv_Construct "DONE|%.3f|%g" t b', "    " + log(), f"    {s('ph', 2)}", "    SetGameDifficulty 2", "    con_QuitGame", "    return", "  endif",
            f"  {s('t0', '(t - 10)')}", f"  {s('s', 1)}", f"  {s('go', 0)}", f"  {s('at', 0)}",
            "elseif s == 1 && d > wt", f"  {s('t0', 't')}", *call("lk_go", "  "), f"  int at = {g('at')}", f"  int go = {g('go')}",
            "  if at", f"    {s('s', 4)}", f"    {s('ok', 0)}", *call("lk_case", "    "),
            "  elseif go > 7", '    let sOut := sv_Construct "FAIL|%.3f|%g|place" t b', "    " + log(), f"    {s('ph', 2)}", "    con_QuitGame", "  endif",
            "elseif s == 4 && d > 0.5", f"  {s('t0', 't')}", f"  {s('s', 5)}", *call("lk_put", "  "),
            "elseif s == 5 && d > 1.2", *call("lk_check", "  "), *call("lk_items", "  "), f"  int ok = {g('ok')}", f"  {s('t0', 't')}",
            "  if ok", f"    {s('s', 2)}", *call("lk_start", "    "),
            "  else", '    let sOut := sv_Construct "FAIL|%.3f|%g" t b', "    " + log(), f"    {s('s', 3)}", *([] if "trial" not in kind else [f"    {s('ph', 2)}", "    con_QuitGame"]), "  endif",
            "elseif s == 2", *call("lk_frame", "  "),
            "elseif s == 3 && d > 0.3", *call("lk_clear", "  "), f"  {s('b', '(b + 1)')}", f"  {s('t0', '(t + 0.3)')}", f"  {s('s', 0)}",
            "endif", "sv_Destruct sOut"]
    # In a script of its own: a version of NVForever without GetOptionalPatch then only lacks the JIP line.
    jip = ['int a = GetOptionalPatch "bIgnoreDTDRFix"', 'int c = GetOptionalPatch "bProjImpactDmgFix"', 'int e = GetOptionalPatch "bLocalizedDTDR"',
           'string_var sOut = sv_Construct "JIP|bIgnoreDTDRFix %g|bProjImpactDmgFix %g|bLocalizedDTDR %g" a c e', log(), "sv_Destruct sOut"]
    forms = []
    for i, c in enumerate(CASES):
        forms += [f"{'if' if i == 0 else 'elseif'} b == {i}", f'  let rBase := GetFormFromMod "{c[1]}" "{c[2]}"']
    setdt = ["Player.SetAV DamageThreshold 0", f"float dres = {g('dres')}", "Player.SetAV DamageResist dres"]
    case = [f"int b = {g('b')}", *pick("dif", [c[4] for c in CASES]), *pick("worn", [c[8] for c in CASES]), *pick("cnd", [c[9] for c in CASES]),
            *pick("dist", [CLOSE.get(c[0], 300) for c in CASES]), *pick("need", [c[6] for c in CASES]), *pick("cap", [c[7] for c in CASES]), *pick("nstep", [len(c[5]) for c in CASES]), *pick("rec", [c[3] for c in CASES]), *pick("dres", [0 for c in CASES]),
            "float t = GetSessionTime", 'string_var sOut = ""', *did("arrived"), "KillAllActors", *did("killed"), "Player.RemoveAllItems", *did("emptied"),
            f"int dif = {g('dif')}", "SetGameDifficulty dif", "Player.SetAV Health 50000", "Player.RestoreAV Health 50000", *[f"Player.RestoreAV {x}Condition 100" for x in ("Perception", "Endurance", "LeftAttack", "RightAttack", "LeftMobility", "RightMobility")], *setdt, "Player.SetAV PoisonResist 100",
            f"int w = {g('worn')}", f"float cnd = {g('cnd')}",
            f'ref rBody = GetFormFromMod "FalloutNV.esm" "{BODY}"', f'ref rHead = GetFormFromMod "FalloutNV.esm" "{HEAD}"',
            "if w", "  Player.AddItemHealthPercent rBody 1 (cnd / 100)", "  Player.AddItemHealthPercent rHead 1 (cnd / 100)", "  Player.EquipItem rBody 0 1", "  Player.EquipItem rHead 0 1", "endif", *did("set"), "sv_Destruct sOut"]
    # The way is the last line of its script: a command that fails ends the script it is in.
    def ways(names, var, first):
        out = []
        for i, (name, line) in enumerate(names):
            out += [f"  {'if' if i == 0 else 'elseif'} {var} == {i}", f'    let sOut := sv_Construct "WAY|%.3f|%g|%g|{name}" t b go', "    " + log(), *call(f"lk_way{first + i}", "    ")]
        return out + ["  endif"]
    go = ["ref rFn = Player", f"int b = {g('b')}", f"int go = {g('go')}", "float t = GetSessionTime", "int inside = Player.IsInInterior", "float px = Player.GetPos X", "float py = Player.GetPos Y", "float pz = Player.GetPos Z",
          "int near = 0", f"if inside == 0 && px > {X - 9000} && px < {X + 9000} && py > {Y - 9000} && py < {Y + 9000}", "  let near := 1", "endif",
          "int spot = 0", f"if near && px > {X - 150} && px < {X + 150} && py > {Y - 150} && py < {Y + 150}", "  let spot := 1", "endif",
          'string_var sOut = sv_Construct "GO|%.3f|%g|%g|%g|%.1f|%.1f|%.1f|%g" t b go inside px py pz spot', log(), s("at", "spot"), s("go", "(go + 1)"), "int w = 0",
          "if spot", "  sv_Destruct sOut", "  return", "endif", f"int nf = {g('nf')}", f"int nn = {g('nn')}",
          "if near", s_wt(1), *ways(NEAR, "nn", len(FAR)), f"  let w := (nn + 1) % {len(NEAR)}", f"  {s('nn', 'w')}", "else", s_wt(3), *ways(FAR, "nf", 0), f"  let w := (nf + 1) % {len(FAR)}", f"  {s('nf', 'w')}", "endif", "sv_Destruct sOut"]
    way = {f"lk_way{i}": [*([] if "rWorld" not in line else ['ref rWorld = GetFormFromMod "FalloutNV.esm" "DA726"']), *([] if "rSpot" not in line else ['ref rSpot = GetFormFromMod "FalloutNV.esm" "13DA13"']), line]
           for i, (_, line) in enumerate(FAR + NEAR)}
    items = [f"int b = {g('b')}", "int n = Player.GetNumItems", "int i = 0", "int pl = 0", "ref rItem = Player", 'string_var sOut = ""',
             "while i < n && i < 8", "  let rItem := Player.GetInventoryObject i", "  let pl := IsPlayable rItem", '  let sOut := sv_Construct "ITEM|%g|%i|%n|%g" b rItem rItem pl', "  " + log(), "  let i := i + 1", "loop", "sv_Destruct sOut"]
    put = [f"int b = {g('b')}", "ref rBase = Player", *forms, "endif", "float t = GetSessionTime", 'string_var sOut = ""',
            f"int away = {g('dist')}", "ref rC = Player.PlaceAtMe rBase 1 away 0", "rC.SetAV Aggression 3", 'Player.AuxVarSetRef "*lk_c" rC', s("k", 0), s("n", 0), s("kn", 0), s("was", 0), *did("placed"), "sv_Destruct sOut", "ref rFn = Player", *call("lk_style", ""), *call("lk_dmg", ""), *call("lk_near", "")]
    style, dmg = [f"int b = {g('b')}", 'ref rC = Player.AuxVarGetRef "*lk_c"', "ref rSty = Player", "int has = 0"], [f"int b = {g('b')}", "int v = 0", "ref rBase = Player"]
    for i, c in enumerate(CASES):
        sty, d = STYLE[c[0]]
        if sty:
            style += [f"if b == {i}", f'  let rSty := GetFormFromMod "{NV}" "{sty}"', "  let has := 1", "endif"]
        if d:
            dmg += [f"if b == {i}", f'  let rBase := GetFormFromMod "{c[1]}" "{c[2]}"', f"  let v := {d}", "endif"]
    style += ["if has", "  rC.SetCombatStyle rSty", '  string_var sOut = sv_Construct "STYLE|%g|%i|0" b rSty', "  " + log(), "  sv_Destruct sOut", "endif"]
    dmg += ["if v", "  SetAttackDamage v rBase", '  string_var sOut = sv_Construct "STYLE|%g|0|%g" b v', "  " + log(), "  sv_Destruct sOut", "endif"]
    # PlaceAtMe picks a free spot, up to 232 units away for a distance of 100: too far to wake a spore carrier.
    near = ['ref rC = Player.AuxVarGetRef "*lk_c"', f"int b = {g('b')}", "int cls = 0", *[x for i, c in enumerate(CASES) if c[0] in CLOSE for x in (f"if b == {i}", "  let cls := 1", "endif")], "float far = rC.GetDistance Player", "if cls && far > 120", "  rC.MoveTo Player 90 0 0", "endif"]
    pin = [f"int b = {g('b')}", "int pin = 0", *[x for i, c in enumerate(CASES) if c[0].endswith("pinned") for x in (f"if b == {i}", "  let pin := 1", "endif")], "float px = Player.GetPos X", "float py = Player.GetPos Y",
           f"if pin && (px < {X - 1} || px > {X + 1} || py < {Y - 1} || py > {Y + 1})", f"  Player.SetPos X {X}", f"  Player.SetPos Y {Y}", "endif"]
    clip = ['ref rC = Player.AuxVarGetRef "*lk_c"', f"int b = {g('b')}", "float t = GetSessionTime", "int mask = 0", "int one = 1", "int n = 1", "int iOn = 0",
            "while n < 24", "  let iOn := rC.IsAnimPlayingEx 3 n", "  if iOn", "    let mask := mask + one", "  endif", "  let one := one * 2", "  let n := n + 1", "loop",
            'string_var sOut = sv_Construct "CLIP|%.3f|%g|%.0f" t b mask', log(), "sv_Destruct sOut"]
    trace = ['ref rC = Player.AuxVarGetRef "*lk_c"', f"int b = {g('b')}", f"int old = {g('code')}", "float t = GetSessionTime", "int act = rC.GetAnimAction", "int iAtk = rC.IsAnimPlayingEx 3", "int iBlk = rC.IsAnimPlayingEx 1 3",
             "int iMov = rC.IsAnimPlayingEx 2", "int iIdl = rC.IsIdlePlaying", "int code = (act + 2) + 100 * iAtk + 200 * iBlk + 400 * iMov + 800 * iIdl",
             "if code != old", "  float dist = rC.GetDistance Player", "  float ang = rC.GetHeadingAngle Player", "  float gs = GetCurrentTime * 3600 / TimeScale",
             '  string_var sOut = sv_Construct "ST|%.3f|%g|%g|%g|%g|%g|%g|%.1f|%.0f|" t b act iAtk iBlk iMov iIdl dist ang', '  string_var sMore = sv_Construct "%.3f" gs', "  let sOut := sOut + sMore", "  " + log(), "  sv_Destruct sOut sMore", "endif", s("code", "code")]
    where = ['ref rC = Player.AuxVarGetRef "*lk_c"', f"int b = {g('b')}", "float t = GetSessionTime", "float cx = rC.GetPos X", "float cy = rC.GetPos Y", "float px = Player.GetPos X", "float py = Player.GetPos Y", "float gs = GetCurrentTime * 3600 / TimeScale",
             'string_var sOut = sv_Construct "POS|%.3f|%g|%.1f|%.1f|%.1f|%.1f|%.3f" t b cx cy px py gs', log(), "sv_Destruct sOut"]
    check = [f"int b = {g('b')}", f"int w = {g('worn')}", f"int dif = {g('dif')}", f"float dres = {g('dres')}", "float t = GetSessionTime",
             "int inside = Player.IsInInterior", "float px = Player.GetPos X", "float py = Player.GetPos Y", "int kinds = Player.GetNumItems",
             *[x for n, slot in (("Arm", 5), ("Bod", 2), ("Hat", 0), ("Hair", 1)) for x in (f"ref r{n} = Player.GetEquippedObject {slot}", f"int i{n} = 0", f"if r{n}", f"  let i{n} := 1", "endif")],
             "float hp = Player.GetAV Health", "float dt = Player.GetAV DamageThreshold", "float dr = Player.GetAV DamageResist", "float pr = Player.GetAV PoisonResist", "int dnow = GetGameDifficulty",
             'ref rC = Player.AuxVarGetRef "*lk_c"', "int there = 0", "float far = -1", "if rC", "  let far := rC.GetDistance Player", "  if rC.GetDead == 0", "    let there := 1", "  endif", "endif",
             "int good = 1", f"if inside || px < {X - 250} || px > {X + 250} || py < {Y - 250} || py > {Y + 250}", "  let good := 0", "endif", "if iHair", "  let iHat := iHat + 2", "endif", "if iArm || iBod != w || hp < 20000", "  let good := 0", "endif",
             "if dnow != dif || dr < dres || pr < 80 || there == 0 || far > 1500", "  let good := 0", "endif", "if w == 0 && (dt > 0 || dr > dres)", "  let good := 0", "endif",
             s("ok", "good"), 'string_var sOut = sv_Construct "CHECK|%.3f|%g|%g|%g|%.1f|%.1f|%g" t b good inside px py kinds', 'string_var sMore = sv_Construct "|%g|%g|%g|%g|%g|%g|%g|%g|%g|%.1f" iArm iBod iHat hp dt dr pr dnow there far',
             "let sOut := sOut + sMore", log(), "sv_Destruct sOut sMore"]
    names = []
    for i, c in enumerate(CASES):
        names += [f"{'if' if i == 0 else 'elseif'} b == {i}", f'  let sN := "{c[0]}"']
    start = [f"int b = {g('b')}", 'string_var sN = ""', *names, "endif", "float t = GetSessionTime", 'ref rC = Player.AuxVarGetRef "*lk_c"', "rC.StartCombat Player",
             f"int rec = {g('rec')}", f"int w = {g('worn')}", f"int cnd = {g('cnd')}", "int dif = GetGameDifficulty", "float dt = Player.GetAV DamageThreshold", "float dr = Player.GetAV DamageResist", "int lv = Player.GetLevel",
             'string_var sOut = sv_Construct "CASE|%.3f|%g|%z|%g|%g|%g|%g|%g|%g|%g" t b sN rec dif w cnd dt dr lv', log(), "sv_Destruct sOut sN",
             "float hp = Player.GetAV Health", s("hp", "hp"), s("tk", "t"), s("lb", "t"), s("la", "t"), *([] if not kind.startswith("fresh") else [s("lx", 0), s("ly", 0), s("sk", 0), "ref rFn = Player", *call("lk_fence", "")])]
    chain = []
    for i, c in enumerate(CASES):
        chain.append(f"{'if' if i == 0 else 'elseif'} b == {i}")
        for j, v in enumerate(c[5]):
            chain += [f"  {'if' if j == 0 else 'elseif'} k == {j}", f"    let v := {v}"]
        chain.append("  endif")
    step = [f"int b = {g('b')}", f"int k = {g('k')}", "float v = 0", *chain, "endif", "Player.SetAV DamageThreshold v", "float t = GetSessionTime", f"int n = {g('n')}",
            'string_var sOut = sv_Construct "STEP|%.3f|%g|%g|%g|%g" t b k v n', log(), "sv_Destruct sOut"]
    frame = ["ref rFn = Player", *(call("lk_pin", "") if "pin" in kind or kind == "chance" else []), *[f"int {k} = {g(k)}" for k in ("b", "k", "n", "kn", "was", "need", "cap", "nstep")], f"float hp = {g('hp')}", f"float tStep = {g('tk')}", "float t = GetSessionTime",
             'ref rC = Player.AuxVarGetRef "*lk_c"', "int act = rC.GetAnimAction", "int now = 0", "if act == 2 || act == 3", "  let now := 1", "endif", 'string_var sOut = ""',
             "if now && was == 0", "  float dist = rC.GetDistance Player", "  float px = Player.GetPos X", "  float py = Player.GetPos Y", "  float tsc = TimeScale", "  float gs = GetCurrentTime * 3600 / tsc", f"  int loops = {g('st')}", '  let sOut := sv_Construct "BLOW|%.3f|%g|%g|%.1f|%.0f|%.0f|%.3f|%g|%g" t b k dist px py gs tsc loops', "  " + log(), f"  {s('lb', 't')}", f"  {s('la', 't')}", f"  {s('cl', 3)}", *([] if not kind.startswith("fresh") else call("lk_back", "  ")), "endif", s("was", "now"), *call("lk_trace", ""), f"int nst = {g('st')}", "if (nst % 6) == 0", *call("lk_where", "  "), "endif",
             f"int cl = {g('cl')}", "if cl > 0", f"  {s('cl', '(cl - 1)')}", "  if cl == 1", *call("lk_clip", "    "), "  endif", "endif",
             "float h = Player.GetAV Health",
             "if h < (hp - 0.001)", "  float lost = hp - h", "  float dt = Player.GetAV DamageThreshold", "  float dr = Player.GetAV DamageResist",              '  let sOut := sv_Construct "HIT|%.3f|%g|%g|%g|%g|%.3f" t b k dt dr lost', "  " + log(), "  if lost >= 2", "    let n := n + 1", "    let kn := kn + 1", "  endif", f"  {s('n', 'n')}", f"  {s('kn', 'kn')}", *call("lk_more", "  "), "endif", s("hp", "h"),
             f"float lb = {g('lb')}", f"float la = {g('la')}",
             "if (t - la) > 10", "  float gap = rC.GetDistance Player", "  int fights = rC.IsInCombat", "  int gone = rC.GetDead", '  let sOut := sv_Construct "AGAIN|%.3f|%g|%.1f|%g|%g" t b gap fights gone', "  " + log(), f"  {s('la', 't')}", "  rC.StartCombat Player", "endif",
             "if (t - lb) > 20", '  let sOut := sv_Construct "QUIET|%.3f|%g" t b', "  " + log(), "  let kn := need", "  let k := nstep", "endif",
             "if kn >= need || (t - tStep) > cap", f"  {s('kn', 0)}", f"  {s('tk', 't')}", "  if (k + 1) >= nstep",
             '    let sOut := sv_Construct "END|%.3f|%g|%g" t b n', "    " + log(), f"    {s('t0', 't')}", f"    {s('s', 3)}", "  else", f"    {s('k', '(k + 1)')}", *call("lk_step", "    "), "  endif", "endif", "sv_Destruct sOut"]
    more = ["int cr = Player.GetHitExtendedFlag 1", "float jd = Player.GetHitHealthDamage", "float ab = Player.GetEquippedCurrentHealth 2", "float ah = Player.GetEquippedCurrentHealth 1",
            'string_var sOut = sv_Construct "MORE|%g|%.3f|%.3f|%.3f" cr jd ab ah', log(), "sv_Destruct sOut"]
    clear = ['ref rC = Player.AuxVarGetRef "*lk_c"', "if rC.IsInCombat", "  rC.StopCombat", "endif", "rC.Disable", "rC.MarkForDelete", "Player.StopCombat", "Player.RemoveAllItems"]
    at_fence = [f"int b = {g('b')}", "int iWall = 0", *[x for i, c in enumerate(CASES) if c[0].endswith("fence") for x in (f"if b == {i}", "  let iWall := 1", "endif")]]
    fence = [*at_fence, 'ref rC = Player.AuxVarGetRef "*lk_c"', "if iWall", f"  Player.SetPosEx {FENCE[0]} {FENCE[1]} 6066", f"  rC.MoveTo Player {FENCE_CREATURE[0]} {FENCE_CREATURE[1]} 0", "endif"]
    back = [*at_fence, "float t = GetSessionTime", "float px = Player.GetPos X", "float py = Player.GetPos Y", f"float lx = {g('lx')}", f"float ly = {g('ly')}", f"int sk = {g('sk')}", "int why = 0",
            f"float hx = {X}", f"float hy = {Y}", "float lim = 1000", "if iWall", f"  let hx := {FENCE[0]}", f"  let hy := {FENCE[1]}", "  let lim := 60", "endif",
            "float far = (px - hx) * (px - hx) + (py - hy) * (py - hy)", "float dm = (px - lx) * (px - lx) + (py - ly) * (py - ly)",
            "if dm < 400", "  let sk := sk + 1", "else", "  let sk := 0", "endif",
            "if far > lim * lim", "  let why := 1 + 2 * iWall", "elseif iWall == 0 && sk >= 2", "  let why := 2", "endif", s("lx", "px"), s("ly", "py"),
            "if why", "  let sk := 0", f"  {s('lx', 0)}", "  Player.SetPosEx hx hy 6066", "  float tr = t + 0.002", '  string_var sOut = sv_Construct "RESET|%.3f|%g|%g" tr b why', "  " + log(), "  sv_Destruct sOut", "endif", s("sk", "sk")]
    rate = ['string_var sOut = ""', f"int b = {g('b')}", "float t = GetSessionTime", "float aim = 60", f"int fr = ({g('fr')}) + 1", f"float tf = {g('tf')}", f"int turns = {g('tn')}", "float per = 0", "int j = 0",
            "if (t - tf) >= 1", "  let per := fr / (t - tf)", '  let sOut := sv_Construct "FPS|%.3f|%g|%.1f|%.2f|%g" t b per (GetCurrentTime * 3600 / TimeScale) turns', "  " + log(),
            "  let turns := turns * (per / aim) * (per / aim)", "  if turns < 5000", "    let turns := 5000", "  endif", "  " + s("tn", "turns"), "  " + s("tf", "t"), "  let fr := 0", "endif", s("fr", "fr"),
            "while j < turns", "  let j += 1", "loop", "sv_Destruct sOut"]
    begin = "\n".join([s(k, 0) for k in ("st", "ph", "b", "s", "t0", "k", "n", "kn", "was", "hp", "tk", "ok", "go", "at", "nf", "nn", "cl", "code", *(("fr", "tf", "tn") if kind in RATED else ()), *(("lx", "ly", "sk") if kind.startswith("fresh") else ()))] + ['SetGameMainLoopCallback (CompileScript "lk_loop.gek") 1 1 3', ""])
    files = {f"user_defined_functions/{k}.gek": udf(*v) for k, v in dict(lk_loop=loop, lk_jip=jip, lk_go=go, lk_case=case, lk_put=put, lk_check=check, lk_more=more, lk_items=items, **way, lk_start=start, lk_step=step, lk_frame=frame, lk_clear=clear, lk_style=style, lk_dmg=dmg, lk_clip=clip, lk_trace=trace, lk_where=where, lk_near=near, **(dict(lk_rate=rate) if kind in RATED else {}), **(dict(lk_back=back, lk_fence=fence) if kind.startswith("fresh") else {}), **(dict(lk_pin=pin) if "pin" in kind or kind == "chance" else {})).items()}
    files["Plugins/Scripts/gr_casino_luck.txt"] = begin
    for rel, text in files.items():
        p = Path(outdir) / "Data/NVSE" / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(text.replace("\n", "\r\n").encode("ascii"))
    (Path(outdir) / "run.json").write_text(json.dumps({"log": NAME + ".log", "max_seconds": dict(trial=150, swap=780, rest=780, pin=960, chance=1080, pintrial=150, sixty=260, fresh=1500, freshtrial=210)[kind], "fps_clamp": 0}))


if __name__ == "__main__":
    main(*sys.argv[1:4])
