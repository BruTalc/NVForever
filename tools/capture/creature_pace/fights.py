"""Per gap between two attacks: the clip, the swing's length, where the player is when it ends, how the creature comes back.
Usage: python fights.py LOG [...] [-v]"""
import sys,math,statistics as st,bisect
def at_key(way, start, key):
    """Where the two stood at a clip's key: the first position from the key on, or, when the next blow came before one was written (every 0.08 s), the last before it.
    Without the second half, most attacks that go on at the key itself were left out of the counts until December 31, 2026."""
    return next((p for p in way if p[0] >= start + key - .02), way[-1] if way else None)


def load(path):
    C={};B={};S={};P={};M=[]
    for l in open(path,encoding='latin-1'):
        p=l.strip().split('|')
        if p[0]=='CASE':C[p[2]]=p[3]
        elif p[0]=='BLOW':B.setdefault(p[2],[]).append(dict(t=float(p[1]),d=float(p[4]),g=float(p[7]),mask=None))
        elif p[0]=='CLIP' and B.get(p[2]):B[p[2]][-1]['mask']=int(float(p[3]))
        elif p[0]=='ST':S.setdefault(p[2],[]).append((float(p[10]),int(p[3]),float(p[8])))
        elif p[0]=='POS':P.setdefault(p[2],[]).append(tuple(float(x) for x in (p[7],*p[3:7])))
        elif p[0] in('MSG','AGAIN','RESET'):M.append(float(p[1]))
    return C,B,S,P,M
def at(P,g):
    i=min(max(bisect.bisect(P,(g,)),1),len(P)-1);a,b=P[i-1],P[i]
    k=min(max((g-a[0])/((b[0]-a[0]) or 1),0),1);return [a[j]+k*(b[j]-a[j]) for j in range(1,5)]
dist=lambda q:math.hypot(q[0]-q[2],q[1]-q[3])
def gaps(path):
    C,B,S,P,M=load(path);out={}
    for c,w in B.items():
        for a,b in zip(w,w[1:]):
            if any(a['t']<=m<=b['t'] for m in M): continue
            end=next((g for g,act,_ in S.get(c,[]) if a['g']<g<=b['g'] and act not in(2,3,4)),None)
            r=dict(gap=b['g']-a['g'],mask=a['mask'],d0=a['d'],d1=b['d'])
            if end and c in P:
                q0,q1,q2=at(P[c],a['g']),at(P[c],end),at(P[c],b['g'])
                r|=dict(swing=end-a['g'],dend=dist(q1),wait=b['g']-end,own=math.hypot(q1[0]-q0[0],q1[1]-q0[1]),back=math.hypot(q2[0]-q1[0],q2[1]-q1[1]))
            out.setdefault(c,[]).append(r)
    return C,out
if __name__=='__main__':
    for path in [x for x in sys.argv[1:] if x!='-v']:
        print('==',path.split('/')[-1]);C,G=gaps(path)
        for c,rs in G.items():
            print(f"{C[c]}: {len(rs)} gaps, mean {st.mean(r['gap'] for r in rs):.2f}, median {st.median(r['gap'] for r in rs):.2f}")
            K={}
            for r in rs:K.setdefault(r['mask'],[]).append(r)
            for m,v in sorted(K.items(),key=lambda x:-len(x[1])):
                w=[r for r in v if 'swing' in r];md=lambda k:st.median(r[k] for r in w)
                bits=[n for n in range(1,24) if m and m>>(n-1)&1]
                print(f"   clip {bits}: {len(v)}, from {st.median(r['d0'] for r in v):.0f}; chained {len(v)-len(w)}"+(f"; swing {md('swing'):.2f}, own move {md('own'):.0f}, player at {md('dend'):.0f} at its end, next {md('wait'):.2f} s later (moved {md('back'):.0f}) from {st.median(r['d1'] for r in w):.0f}" if w else ''))
            if '-v' in sys.argv:
                for r in rs:print('     ',' '.join(f"{k}={v:.2f}" if isinstance(v,float) else f"{k}={v}" for k,v in r.items()))
