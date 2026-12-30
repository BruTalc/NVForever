"""Of a creature's attacks: how many hit the player, the mean gap, and the damage per minute of game clock.
The damage is what the player lost from one attack's start to the next; gaps with a message box are left out, as in fights.py.
Usage: python hits.py LOG [...]"""
import sys,math,statistics as st
def rows(path):
    C={};last={};out={};box=set()
    for l in open(path,encoding='latin-1'):
        p=l.strip().split('|')
        if p[0]=='CASE':C[p[2]]=p[3]
        elif p[0] in('MSG','AGAIN'):box=set(last)
        elif p[0]=='HIT' and p[2] in last and float(p[6])>=2:last[p[2]][1]+=float(p[6])
        elif p[0]=='BLOW':
            c,g=p[2],float(p[7])
            if c in last and c not in box:out.setdefault(c,[]).append((g-last[c][0],last[c][1]))
            box.discard(c);last[c]=[g,0.0]
    return {C[c]:v for c,v in out.items()}
def line(v):
    n=len(v);T=sum(g for g,_ in v)
    return n,sum(d>0 for _,d in v),T/n,st.stdev([g for g,_ in v])/math.sqrt(n) if n>1 else 0,60*sum(d for _,d in v)/T
if __name__=='__main__':
    for path in sys.argv[1:]:
        print('==',path.split('/')[-1])
        for k,v in rows(path).items():
            n,h,m,e,d=line(v);print(f"{k:36} {h:3} of {n:3} hit ({h/n:4.0%})  gap {m:.2f} +- {e:.2f} s  damage {d:5.0f} a minute")
