"""The pace with the player held in place: per attack clip, how often the next blow came before the attack had played out (at its "a:" key), and
how long after its end otherwise. Usage: python pinned.py LOG"""
from fights import *
C,B,S,P,M=load(sys.argv[1])
for c,w in B.items():
    K={}
    for a,b in zip(w,w[1:]):
        if any(a['t']<=m<=b['t'] for m in M): continue
        end=next((g for g,act,_ in S[c] if a['g']<g<=b['g'] and act not in(2,3,4)),None)
        if a['mask'] is None: continue
        K.setdefault(tuple(n for n in range(1,24) if a['mask']>>(n-1)&1),[]).append((b['g']-a['g'],end and end-a['g'],end and b['g']-end))
    v=[x for y in K.values() for x in y]
    print(f"{C[c]}: {len(v)} gaps, mean {st.mean(x[0] for x in v):.2f}, median {st.median(x[0] for x in v):.2f}, dist {st.median(x['d'] for x in w):.0f}")
    for k,y in sorted(K.items()):
        ch=sorted(round(x[0],2) for x in y if not x[1]); no=[x for x in y if x[1]]
        print('  ',k,f"{len(ch)} of {len(y)} without a break, gaps {ch[:3]}..{ch[-3:]}" if ch else f"0 of {len(y)}", (f"; swing {st.median(x[1] for x in no):.2f}, then waits {sorted(round(x[2],2) for x in no)}") if no else '')
