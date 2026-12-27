import re
def runs(s):
    r=[]
    for ch in s:
        if r and r[-1][0]==ch: r[-1][1]+=1
        else: r.append([ch,1])
    return [tuple(x) for x in r]
def fo(lengths,L,c,o):
    f=sum(1 for x in lengths if x>L); st=sum(1 for x in lengths if x==L)
    return c if f>=st else o
V={'c4':'nextsame','c5':'last','c2w':False}
def row(s):
    R=runs(s); c,L=R[-1]; o='-' if c=='+' else '+'; n=len(R)-1
    v=[]
    p,m=s.count('+'),s.count('-')
    v.append('+' if p>m else '-' if m>p else c)
    # 2 passage
    v.append(fo([l for sg,l in R[:-1] if sg==c],L,c,o))
    # 3 after opposite run of exact length P
    if n>=1:
        P=R[-2][1]
        ls=[R[i+1][1] for i in range(len(R)-2) if R[i][0]==o and R[i][1]==P and i+1<len(R)-1]
        v.append(fo(ls,L,c,o))
    else: v.append(c)
    # 4 after same-sign run of length Q -> next same-sign run
    if n>=2:
        Q=R[-3][1]
        idx=[i for i in range(len(R)-3) if R[i][0]==c and R[i][1]==Q and i+2<len(R)-1]
        if not idx: idx=[i for i in range(len(R)-3) if R[i][0]==c and R[i][1]>=Q and i+2<len(R)-1]
        v.append(fo([R[i+2][1] for i in idx],L,c,o))
    else: v.append(c)
    # 5 rhyme
    N=len(s); r5=c
    for Lb in range(N//2,1,-1):
        t=s[-Lb:]; pre=s[:N-Lb]
        occ=[i for i in range(len(pre)-Lb+1) if pre[i:i+Lb]==t]
        if occ:
            f=[s[i+Lb] for i in occ]; pp=f.count('+'); mm=f.count('-')
            r5='+' if pp>mm else '-' if mm>pp else c; break
    v.append(r5)
    return ('+' if v.count('+')>=3 else '-'),v
def match(h,a,x):
    vh,va,vx=row(h)[0],row(a)[0],row(x)[0]
    p=[vh,va,vx].count('+'); sg='+' if p>=2 else '-'; n=max(p,3-p)
    q=n==3 or (vh==vx and va!=vh)
    return vh,va,vx,sg,n,q
def parse(path):
    t=open(path,encoding='utf-8').read().split('метод по тоталам')[1]
    t=re.sub(r'\n+\(\d/\d\)\n+','\n',t)
    out=[]; lines=[l for l in t.split('\n')]; i=0
    while i<len(lines):
        m=re.match(r"\s*\d+\. (.+?) - (.+?)\s+(\d\d:\d\d)\s+тотал ([\d.]+)",lines[i])
        if m:
            seqs=[];j=i+1
            while len(seqs)<3 and j<len(lines):
                if re.match(r"\s*(\S+ )?(дома|гости|очные) ?\S* ?\(",lines[j]):
                    k=j+1
                    while not lines[k].strip(): k+=1
                    seqs.append(re.sub(r'[^+\-]','',lines[k])); j=k+1
                else: j+=1
            out.append((m.group(1),m.group(2),m.group(3),float(m.group(4)),*seqs)); i=j
        else: i+=1
    return out
