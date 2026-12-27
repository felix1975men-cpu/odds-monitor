def runs(r):
    out=[]
    for c in r:
        if out and out[-1][0]==c: out[-1][1]+=1
        else: out.append([c,1])
    return out
def opp(c): return '-' if c=='+' else '+'
def dec(s,L,lens):
    u=[m for m in lens if m>=L]
    if not u: return s
    f=sum(m>L for m in u); st=sum(m==L for m in u)
    return s if f>=st else opp(s)
def verdict(r):
    r=r.replace(' ',''); R=runs(r); s,L=R[-1]; N=len(r); m=[]
    p=r.count('+'); q=N-p
    m.append(s if p==q else ('+' if p>q else '-'))
    m.append(dec(s,L,[l for c,l in R[:-1] if c==s]))
    if len(R)>=2:
        K=R[-2][1]
        lens=[R[i+1][1] for i in range(len(R)-3) if R[i][0]!=s and R[i][1]==K]
        m.append(dec(s,L,lens))
    else: m.append(s)
    if len(R)>=3:
        P=R[-3][1]
        idx=[i for i in range(len(R)-3) if R[i][0]==s and R[i][1]==P and i+2<len(R)-1]
        if not [R[i+2][1] for i in idx if R[i+2][1]>=L]: idx=[i for i in range(len(R)-3) if R[i][0]==s and R[i][1]>=P and i+2<len(R)-1]
        m.append(dec(s,L,[R[i+2][1] for i in idx]))
    else: m.append(s)
    v=s
    for Lb in range(N-L,1,-1):
        t=r[N-Lb:]; fol=[r[i+Lb] for i in range(0,N-L-Lb+1) if r[i:i+Lb]==t and i+Lb<N]
        if fol:
            a=fol.count('+'); b=len(fol)-a
            v=s if a==b else ('+' if a>b else '-'); break
    m.append(v)
    ms=''.join(m); return ms,('+' if ms.count('+')>=3 else '-')
