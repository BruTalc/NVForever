"""Which distance splits walking back from running back? One line of evidence per gap in which the player was pushed out of reach: the deficit when the
attack's hit push peaked (distance less the distance the creature strikes from), and whether it ran (over 1.8 times its walk for 0.15 s or more, moving in).
Usage: python threshold.py LOG [...]"""
from fights import *
W={'Gecko':50,'Green':80,'Deathclaw':120,'Giant Rads':112,'Mole':42,'Giant Rat':61,'Fire':70,'Night':100,'Cazador':379}
R=[]
for path in sys.argv[1:]:
    C,B,S,P,M=load(path)
    for c in B:
        n=next((x for x in W if C[c].startswith(x)),None)
        if not n or C[c].endswith('pinned'): continue
        reach=st.median(b['d'] for b in B[c])
        for a,b in zip(B[c],B[c][1:]):
            if any(a['t']<=m<=b['t'] for m in M): continue
            pts=[x for x in P[c] if a['g']+.4<=x[0]<=b['g']]
            if len(pts)<8: continue
            run=mv=0;pk=0;at0=None
            for u,w in zip(pts,pts[1:]):
                dt=w[0]-u[0];s=math.hypot(w[1]-u[1],w[2]-u[2])/max(dt,1e-3);d=dist(u[1:])
                inward=(u[3]-u[1])*(w[1]-u[1])+(u[4]-u[2])*(w[2]-u[2])>0
                if not inward: continue
                if s>.5*W[n]: mv+=dt;pk=max(pk,d)
                if s>1.8*W[n]: run+=dt
            if mv>.15 and pk>reach+10: R.append((n,pk-reach,pk,(pk-reach)/reach,run>.15))
def scan(i,G,lab):
    best=max((sum((r[i]>=g)==r[4] for r in R)/len(R),g) for g in G);print(lab,'best split',best[1],'right in %.0f%% of %d'%(100*best[0],len(R)))
scan(1,range(20,300,5),'beyond its strike distance');scan(2,range(80,500,10),'distance');scan(3,[x/20 for x in range(1,40)],'beyond, share of strike distance')
for n in W:
    w=sorted(int(r[1]) for r in R if r[0]==n and not r[4]);q=sorted(int(r[1]) for r in R if r[0]==n and r[4])
    print(n,'walked',len(w),w[-12:],'| ran',len(q),q[:12])
